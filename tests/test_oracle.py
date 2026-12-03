"""Differential tests against outputs computed by the upstream JS, not Python."""
import hashlib
import json
from pathlib import Path
import pytest
from rv2_gomoku import Layout, Line, estimate, SearchLimits, transform
from rv2_gomoku.coordinates import opening_transform

ROOT = Path(__file__).resolve().parents[1]
FIX = json.loads((ROOT/'tests/fixtures/javascript_oracle.json').read_text())


def fig(f):
    return [f.number,f.offset,f.hand,int(f.pattern.type),f.pattern.white,f.pattern.length,f.pattern.rating]


def snapshot(l):
    return dict(hand=l.hand,count=l.count,type=int(l.type),rate=l.rate(),
                lines=[[x.number,x.blen,x.wlen,x.stroke,x.inverse] for x in l.lines],
                figures=[fig(f) for f in l.figures],gains=list(l.gains(15)),downs=list(l.downs(15)))


def test_original_sources_unchanged():
    for name,sha in FIX['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha


@pytest.mark.parametrize('case,expected',list(zip(FIX['cases'],FIX['expected'])))
def test_javascript_parity(case,expected):
    if case['kind']=='line':
        l=Line(case['number'])
        for i,h in enumerate(case['cells']):
            if h>=0:l=l.put_stone(i,h)
        actual=dict(figures=[fig(f) for f in l.find_figures(case.get('type',15))],stroke=l.stroke,inverse=l.inverse)
    elif case['kind']=='transforms':
        actual=[[opening_transform(s),*[[transform(s,k),transform(s,k,True)] for k in range(8)]] for s in case['squares']]
    else:
        l=Layout(case['moves'])
        if case.get('incremental'):
            l=Layout()
            for s in case['moves']:l=l.make_move(s)
        if case['kind']=='search':
            r=estimate(l,case['attacker'],all_edges=case['all_edges'],compute_target=case['target'],estimate_depth=case['depth'],limits=SearchLimits(None,None))
            v=r.root
            actual=dict(state=v.state,rating=v.rating,moves=None if v.moves() is None else list(v.moves()),
                        edges=None if v.edges is None else [[e.square,e.vertex.state,e.vertex.rating] for e in v.edges])
        else:
            if 'align' in case:l=l.align_type(case['align'])
            if 'swap' in case:l=l.swap_hand(case['swap'])
            actual=snapshot(l)
    assert actual==expected
