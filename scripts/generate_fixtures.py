"""Regenerate golden results using the vendored original JavaScript (needs Node)."""
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
rng = random.Random(20261203)
squares = [(r << 4) | c for r in range(15) for c in range(15)]
cluster = [(r << 4) | c for r in range(4, 11) for c in range(4, 11)]
cases = []
# Catalog-derived inputs, but EXPECTED results are computed by original JS.
text = (ROOT/'vendor/rv2-js/pattern.js').read_text()
templates = re.findall(r'new Pattern\(Pattern\.\w+, "([x+!.\-]+)", \d+\)', text)
for template in templates:
    for color in (0, 1):
        for offset in (0, 3, 15-len(template)):
            cells = [-1]*15
            for i, ch in enumerate(template):
                if ch == 'x':
                    cells[offset+i] = color
            cases.append(dict(kind='line', number=7, cells=cells))
for _ in range(400):
    number = rng.choice(list(range(15))+list(range(32, 47))+list(range(64,93))+list(range(96,125)))
    n = number & 31
    length = (29-n if n > 14 else n+1) if number >> 5 in (2, 3) else 15
    cells = rng.choices([-1, 0, 1], weights=[6,2,2], k=length)
    cases.append(dict(kind='line', number=number, cells=cells))
for i in range(100):
    moves = rng.sample(cluster if i % 2 else squares, rng.randrange(0,40))
    cases.append(dict(kind='layout', moves=moves, incremental=False))
    cases.append(dict(kind='layout', moves=moves, incremental=True))
    cases.append(dict(kind='layout', moves=moves, align=rng.choice([0,3,4,7,10,11,14,15])))
    cases.append(dict(kind='layout', moves=moves, swap=15))
# Sample published strategy leaves plus random clustered records.
book = json.loads((ROOT/'src/rv2_gomoku/data/gomoku.json').read_text())
leaves=[]
def walk(node, record):
    if isinstance(node,int):
        leaves.append((record,node))
    else:
        for coord, child in node.items():
            s=((15-int(coord[1:]))<<4)|(ord(coord[0])-97)
            walk(child,record+[s])
walk(book,[])
records = [r for r,n in rng.sample([v for v in leaves if v[1]<=9],30)]
records += [rng.sample(cluster,rng.randrange(8,30)) for _ in range(40)]
records += [[],[119],[119,87],[118,224,119,225,120,226,121,208]]
for i, moves in enumerate(records):
    for attacker in (0,1):
        cases.append(dict(kind='search',moves=moves,attacker=attacker,all_edges=(i%2==0),target=225,depth=3))
# Deeper endgame positions from a reproducible complete game.
reference=json.loads((ROOT/'examples/reference_game.json').read_text())
for end in range(20,len(reference['moves'])):
    moves=[((15-int(c[1:]))<<4)|(ord(c[0])-97) for c in reference['moves'][:end]]
    for attacker in (0,1):
        cases.append(dict(kind='search',moves=moves,attacker=attacker,all_edges=True,target=225,depth=17))
cases.append(dict(kind='transforms', squares=squares))
p = subprocess.run(['node',str(ROOT/'scripts/js_oracle.cjs')], input=json.dumps(cases),capture_output=True,text=True,check=True,timeout=130)
expected = json.loads(p.stdout)
files={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((ROOT/'vendor/rv2-js').glob('*.js'))}
output=dict(upstream_commit='2b6129bac617a2bdc4a7f0735c1d0376e35f55d5',seed=20261203,source_sha256=files,cases=cases,expected=expected)
path=ROOT/'tests/fixtures/javascript_oracle.json'
path.write_text(json.dumps(output,separators=(',',':'))+'\n')
print(f'Generated {len(cases)} cases in {path.name} ({path.stat().st_size:,} bytes)')
