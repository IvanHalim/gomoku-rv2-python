"""Create a deterministic source ZIP, excluding environments and build debris."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT.parent/'Gomoku_RV2_Python.zip')
args=parser.parse_args()
output=args.output.resolve()
blocked={'.git','.venv','__pycache__','.pytest_cache','.ipynb_checkpoints','build','dist'}
def included(path):
    relative=path.relative_to(ROOT)
    return path.is_file() and not any(p in blocked or p.endswith('.egg-info') for p in relative.parts) and path.suffix not in {'.pyc','.pyo','.zip'} and path.name!='SHA256SUMS.txt'
paths=sorted(p for p in ROOT.rglob('*') if included(p))
checksums=''.join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n" for p in paths)
manifest=ROOT/'SHA256SUMS.txt'
manifest.write_text(checksums,encoding='utf-8')
paths=sorted([*paths,manifest])
output.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
    for path in paths:
        info=zipfile.ZipInfo('gomoku-rv2-python/'+path.relative_to(ROOT).as_posix(),date_time=(2026,12,3,0,0,0))
        info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=0o100644 << 16
        archive.writestr(info,path.read_bytes(),compresslevel=9)
with zipfile.ZipFile(output) as archive:
    assert archive.testzip() is None
    assert all(not n.startswith('/') and '..' not in Path(n).parts for n in archive.namelist())
print(json.dumps(dict(file=str(output),files=len(paths),bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest())))
