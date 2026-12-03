import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import pytest
from rv2_gomoku import Game, Solver, SearchLimits, BLACK, to_coord

ROOT=Path(__file__).resolve().parents[1]


def test_reference_game_reproduces():
    reference=json.loads((ROOT/'examples/reference_game.json').read_text())
    game=Game()
    solver=Solver(limits=SearchLimits(15000,None))
    for row in reference['steps']:
        rec=game.suggest(solver)
        assert to_coord(rec.moves[0])==row['move']
        assert rec.source==row['source'] and rec.state==row['state']
        assert sum(r.nodes for r in rec.searches)==row['nodes']
        assert any(r.limited for r in rec.searches)==row['limited']
        game.play(rec.moves[0])
    assert game.layout.winner==BLACK and len(game.record)==29


def test_cli_analysis_and_validation():
    p=subprocess.run([sys.executable,'-m','rv2_gomoku','h8','h10'],capture_output=True,text=True,check=True)
    assert json.loads(p.stdout)['source']=='book'
    p=subprocess.run([sys.executable,'-m','rv2_gomoku','p1'],capture_output=True,text=True)
    assert p.returncode!=0 and 'coordinate' in p.stderr


def test_cli_play_undo():
    p=subprocess.run([sys.executable,'-m','rv2_gomoku','--play'],input='h8\nundo\nquit\n',capture_output=True,text=True,check=True)
    assert 'White>' in p.stdout and p.stdout.count('Black>')==2


@pytest.mark.skipif(importlib.util.find_spec('matplotlib') is None,reason='Install [learn] to test visualization')
def test_plot_and_widget_callbacks():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from rv2_gomoku.visualize import plot_board, explorer
    ax=plot_board(['h8','h10'],highlights=['i7'])
    assert len(ax.patches)==3
    plt.close(ax.figure)
    if importlib.util.find_spec('ipywidgets') is None:
        pytest.skip('Install [learn] for widget callback tests')
    widget=explorer(['h8'])
    status,grid,controls,hint=widget.children[1:]
    assert 'White to move' in status.value
    # Click a legal square; undo; request a book suggestion; play it; reset.
    grid.children[0].click()
    assert 'Black to move' in status.value
    controls.children[2].click()
    assert 'White to move' in status.value
    controls.children[0].click()
    assert 'book' in hint.value
    controls.children[1].click()
    assert 'Black to move' in status.value
    controls.children[3].click()
    assert 'White to move' in status.value
    widget.close()
