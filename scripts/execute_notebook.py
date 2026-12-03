"""Execute every cell and export HTML with a fresh Jupyter kernel.

Normal mode uses nbclient and a subprocess kernel. --in-process uses Jupyter's
InProcessKernelManager (same fresh Python process as this script) when the host
forbids TCP/Unix sockets. It still captures real Jupyter display/stream messages.
"""
from pathlib import Path
import argparse
import json
import os
import sys
import tempfile
from time import perf_counter
import nbformat
from nbconvert import HTMLExporter

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--in-process',action='store_true',help='Use a socket-free Jupyter kernel in this fresh process')
args=parser.parse_args()
path=ROOT/'notebooks/Gomoku_RV2_Walkthrough.ipynb'
nb=nbformat.read(path,as_version=4)
for cell in nb.cells:
    if cell.cell_type=='code':
        cell.outputs=[];cell.execution_count=None
start=perf_counter()
if args.in_process:
    from ipykernel.inprocess.manager import InProcessKernelManager
    os.chdir(ROOT)
    manager=InProcessKernelManager()
    manager.start_kernel()
    client=manager.client()
    client.start_channels()
    try:
        manager.kernel.shell.enable_matplotlib('inline')
        for i,cell in enumerate(nb.cells):
            if cell.cell_type!='code':
                continue
            msg_id=client.execute(cell.source,allow_stdin=False,stop_on_error=True)
            reply=client.get_shell_msg(timeout=120)
            assert reply['parent_header']['msg_id']==msg_id
            cell.execution_count=reply['content']['execution_count']
            while client.iopub_channel.msg_ready():
                msg=client.get_iopub_msg()
                # In-process stdout/stderr messages have an empty parent header.
                # Execution is synchronous, so these belong to the current cell.
                parent=msg.get('parent_header',{}).get('msg_id')
                if parent is not None and parent!=msg_id:
                    continue
                if msg['msg_type'] in ('stream','display_data','execute_result','error'):
                    cell.outputs.append(nbformat.v4.output_from_msg(msg))
            if reply['content']['status']!='ok':
                raise RuntimeError(f"Notebook cell {i} failed: {reply['content']}")
    finally:
        client.stop_channels()
        manager.shutdown_kernel()
    mode='fresh-process Jupyter in-process kernel (socket-free)'
else:
    from nbclient import NotebookClient
    from jupyter_client import KernelManager
    from jupyter_client.kernelspec import KernelSpecManager
    with tempfile.TemporaryDirectory(prefix='rv2-kernel-') as temporary:
        kernel_dir=Path(temporary)/'rv2-validation'
        kernel_dir.mkdir()
        (kernel_dir/'kernel.json').write_text(json.dumps(dict(argv=[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],
            display_name='RV2 validation',language='python',env={'MPLBACKEND':'module://matplotlib_inline.backend_inline','PYTHONNOUSERSITE':'1'})))
        manager=KernelManager(kernel_name='rv2-validation',ip='127.0.0.1',kernel_spec_manager=KernelSpecManager(kernel_dirs=[temporary]))
        NotebookClient(nb,km=manager,timeout=120,resources={'metadata':{'path':str(ROOT)}},allow_errors=False).execute()
    mode='nbclient subprocess Jupyter kernel'
nbformat.validate(nb)
nbformat.write(nb,path)
exporter=HTMLExporter(template_name='lab')
exporter.exclude_input_prompt=True
exporter.exclude_output_prompt=True
html,_=exporter.from_notebook_node(nb)
(ROOT/'notebooks/Gomoku_RV2_Walkthrough.html').write_text(html,encoding='utf-8')
counts=[c.execution_count for c in nb.cells if c.cell_type=='code']
assert counts==list(range(1,len(counts)+1))
assert not any(o.output_type=='error' for c in nb.cells if c.cell_type=='code' for o in c.outputs)
summary=dict(mode=mode,code_cells=len(counts),executed=len(counts),errors=0,
             image_outputs=sum('image/png' in o.get('data',{}) for c in nb.cells if c.cell_type=='code' for o in c.outputs),
             seconds=round(perf_counter()-start,3),python=sys.version.split()[0])
(ROOT/'docs/notebook_execution.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
