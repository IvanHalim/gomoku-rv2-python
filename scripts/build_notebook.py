"""Build the teaching notebook. Execution is a separate, explicit step."""
from pathlib import Path
from textwrap import dedent
import nbformat as nbf

ROOT=Path(__file__).resolve().parents[1]
cells=[]
def md(s): cells.append(nbf.v4.new_markdown_cell(dedent(s).strip()))
def code(s): cells.append(nbf.v4.new_code_cell(dedent(s).strip()))

md('''
# Gomoku RV2: from bit patterns to tactical search
### A guided Python translation of maximrud's browser solver

This notebook follows the real implementation: **coordinates → packed lines → threat patterns → incremental positions → selective search → symmetry-aware strategy lookup → play**.

The Python code is a port of [`maximrud/rv2`](https://github.com/maximrud/rv2), pinned at commit `2b6129bac617a2bdc4a7f0735c1d0376e35f55d5`. Its original strategy data is included. This is **not** an AlphaZero model: there is no training, neural network, or learned evaluation.

**What you will learn**
- How two bits per intersection represent a 15-cell line.
- Why an open four differs from a four, and how templates generate attacks and defenses.
- How the original search propagates attack success and failure.
- Where the supplied strategy tree ends and live search begins.
- How to test a port without trusting it merely because it appears to play well.

**Scope:** we translate the browser engine in `docs/js`, not the separate Java offline strategy-generation server. We do not recompute or independently prove the complete opening solution. The upstream 35-move claim is an author claim; a successful example game and structural data checks are not a universal proof. A *move/ply* in this notebook means one stone placed by one player.
''')
md('''
## 1. Setup and reproducibility

From the extracted project root:
```bash
python -m venv .venv
# Activate it: source .venv/bin/activate (macOS/Linux), .venv\\Scripts\\activate (Windows)
python -m pip install -e ".[learn,dev]"
python -m ipykernel install --user --name rv2-gomoku --display-name "Python (Gomoku RV2)"
jupyter lab
```
Select **Python (Gomoku RV2)** and use **Restart Kernel and Run All**. No network is needed after installation. The notebook's default run never waits for interactive input. An executed copy and HTML reading copy are supplied.

The notebook calls the package instead of maintaining a second, potentially divergent solver. Small teaching functions below are deliberately independent checks.
''')
code('''
from pathlib import Path
import json, sys
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
import rv2_gomoku
from rv2_gomoku import (
    BLACK, WHITE, Layout, Game, Solver, StrategyBook, PatternType as T,
    PATTERNS, SearchLimits, estimate, to_square, to_coord, transform,
)
from rv2_gomoku.line import Line, line_number, line_offset, pos_square
from rv2_gomoku.visualize import plot_board, figure_rows, explorer

ROOT = next(p for p in (Path.cwd(), *Path.cwd().parents)
            if (p / 'examples' / 'positions.json').exists())
examples = {x['name']: x for x in json.loads((ROOT / 'examples/positions.json').read_text())}
plt.rcParams.update({'figure.dpi': 105, 'font.size': 10})
print(f"Python {sys.version.split()[0]} · rv2-gomoku {rv2_gomoku.__version__}")
print(f"{len(PATTERNS)} original templates loaded; core uses only the Python standard library.")
''')
md(r'''
## 2. Rules and coordinates

The board has **15 × 15 intersections**. Black starts; players alternate. A line of **exactly five** of one color wins. An overline of six or more is not a winning five. This matches the original scanner's boundary checks for both colors. No Renju forbidden-move rules, swap opening rule, or tournament opening restrictions are implemented.

The original coordinates include the letter **i**. `a15` is the upper left, `o1` the lower right, and `h8` the center. A square packs the zero-based row and column into one integer:

\[
\text{square} = 16\,\text{row} + \text{column}.
\]

Only columns 0–14 are legal. The unused sixteenth column makes bitwise indexing convenient; it is not another playable column.
''')
code('''
s = to_square('h8')
print({'coordinate': to_coord(s), 'packed': s, 'hex': hex(s),
       'row': s >> 4, 'column': s & 15})
assert s == 0x77 == 119
assert to_square('a15') == 0
assert to_square('o1') == 0xEE

record = examples['Win in one']['moves']
plot_board(record, highlights=['e8', 'j8'], title='Black to move: two ways to complete five')
plt.show()
''')
md('''
## 3. Two bits per cell

The public color constants are `WHITE = 0` and `BLACK = 1`; the stored line codes are different: **00 empty, 01 white, 10 black**. Placing color `hand` at offset `i` sets bit `2*i + hand`. A full 15-cell line occupies 30 bits.

Each `Line` stores its normal and reversed bit strings plus stone counts. Python integers do not overflow, so no signed-32-bit emulation is required for these 30-bit line values. A `Line` is immutable: placing or removing a stone returns another line.
''')
code('''
line = Line(number=7)
for coord, hand in [('f8', BLACK), ('g8', BLACK), ('h8', BLACK), ('k8', WHITE)]:
    line = line.put_stone(to_square(coord) & 15, hand)
# Print cells in increasing offset order; normal binary formatting reverses that order.
cells = [format((line.stroke >> (2*i)) & 3, '02b') for i in range(15)]
print('Columns:', ' '.join('abcdefghijklmno'))
print('Cells:  ', ' '.join(cells))
print('Black count:', line.blen, 'White count:', line.wlen)
assert line.get_stone(5) == BLACK and line.get_stone(10) == WHITE
assert line.remove_stone(10, WHITE).wlen == 0
''')
md('''
## 4. Four directions without scanning the whole board

Every square belongs to one row, one column, and two diagonals. `line_number` packs a direction and line index; `line_offset` finds the square's offset on that line. `pos_square` reverses the mapping.

A move changes only these four lines. `Layout.make_move` keeps figures on other lines, rescans the touched lines, and sorts threats for the new side to move. This is the original incremental update, not a full board rescan at every search node.
''')
code('''
s = to_square('j6')
names = ['horizontal', 'vertical', 'down-right diagonal', 'down-left diagonal']
for direction, name in enumerate(names):
    number, offset = line_number(direction, s), line_offset(direction, s)
    assert pos_square(number, offset) == s
    print(f'{name:20} line={number:3}, offset={offset:2}')

before = Layout(['h8', 'h10'])
after = before.make_move('i7')
assert before.count == 2 and after.count == 3
assert after.back_move('i7').stones() == before.stones()
print('Original position remains unchanged after make/undo.')
''')
md('''
## 5. Read the pattern language

All non-`x` symbols require an **empty** intersection; they are annotations, not wildcards.

| Symbol | Meaning |
|---|---|
| `x` | Stone of the pattern's color |
| `+` | Attacking move and defensive response |
| `-` | Attacking move only |
| `!` | Defensive response only |
| `.` | Empty spacing cell, neither direct attack nor defense |

A template contains **gains** (attack cells), **downs** (defense cells), and **rifts** (all its empty cells). For example, `. + x x x + .` describes a well-spaced open three. Its `+` cells can produce an open four.

The 52 templates are grouped by stone count. At each stone the scanner accepts the **first** matching template within each group. Template order therefore affects behavior; matching every template would not be a faithful port.
''')
code('''
p = next(p for p in PATTERNS if p.template == '.+xxx+.')
print('Template:', p.template)
print('Stone offsets:', p.moves, 'attack offsets:', p.gains, 'defense offsets:', p.downs)
print('Length mask:', bin(p.mask), 'white bits:', bin(p.white), 'black bits:', bin(p.black))
assert p.moves == (2, 3, 4) and p.gains == (1, 5)

# What the scanner compares when the template starts at offset zero:
stroke = sum(1 << (2*i + BLACK) for i in p.moves)
assert (stroke & p.mask) == p.black
print('The packed black stones match the template exactly.')
''')
md('''
## 6. Inspect threats and their candidate moves

The original numeric priorities are deliberately spaced: five `0`, open four `3`, four `4`, open three `7`, three `10`, open two `11`, two `14`, and one `15`. Opponent patterns receive a priority penalty of **2** when sorting. A lower number is considered first.

This makes an immediate win take priority over blocking another threat. The separate `rating` sums template points for move ordering. It is **not a probability**, a learned value, or a proven game-theoretic score.
''')
code('''
open_three = Layout(examples['Open three']['moves'])
rows = figure_rows(open_three)
header = '| Color | Pattern | Template | Stones | Attack | Defense | Rating |\\n|---|---|---|---|---|---|---|'
table = '\\n'.join(f"| {r['color']} | {r['type']} | `{r['template']}` | {r['stones']} | {r['attack']} | {r['defense']} | {r['rating']} |" for r in rows[:12])
display(Markdown(header + '\\n' + table))
plot_board(examples['Open three']['moves'], highlights=open_three.gains(T.OPEN_THREE),
           title='An open three: inspect e8 and i8')
plt.show()
''')
md('''
## 7. Selective tactical search

The browser engine is a **pattern-directed attack/defense search**. It is not generic full-width alpha–beta search and should not be described as a complete solver for arbitrary positions.

1. Restrict search patterns to `OPEN_TWO` or stronger.
2. `prepare` recognizes immediate outcomes and simple forcing patterns.
3. `expand` chooses defensive responses to a four, attacks plus defenses against an open three, or attacking gains from open twos and stronger patterns.
4. `check` propagates results. On the attacking side, one successful continuation suffices; on the defending side, a surviving defense defeats that particular attack attempt.
5. Iterative deepening reuses the already expanded search tree.

`state = 0` means **unknown / attack not established**. A nonzero returned state reports a tactical result from the side-to-move perspective. For successful estimates, `abs(state)-1` is the remaining-ply estimate. Internal `+1/-1` are also attack-search control states; they do not always mean the board literally has a winner.

`compute_target` is a cap on the **total ply count from the start**, while `estimate_depth` controls recursive expansion. `compute_target=225` avoids the browser demo's 35-ply cap for arbitrary exercises.
''')
code('''
win = estimate(Layout(record), compute_target=225)
three = estimate(open_three, compute_target=225)
for name, result in [('Immediate win', win), ('Open three', three)]:
    print(name, {'state': result.state, 'remaining_plies': abs(result.state)-1,
                 'moves': list(map(to_coord, result.moves)), 'nodes': result.nodes})
assert win.state == 2 and set(map(to_coord, win.moves)) == {'e8', 'j8'}
assert three.state == 4 and set(map(to_coord, three.moves)) == {'e8', 'i8'}
''')
md('''
## 8. Independently check the tactical claim

A faithful translation could faithfully preserve a bug. We therefore also check some results using plain coordinate logic independent of the pattern scanner. The following teaching function finds moves making exactly five through the newly placed stone.

For each suggested open-three attack, we enumerate **every legal White response** and verify that Black still has an immediate winning move. We also check that White cannot win immediately. This establishes this particular example, not the general correctness of every search result.
''')
code('''
from rv2_gomoku.coordinates import ALL_SQUARES

def direct_winning_moves(stones, hand):
    board = {(s >> 4, s & 15): color for s, color in stones.items()}
    winning = []
    for s in ALL_SQUARES:
        if s in stones:
            continue
        row, col = s >> 4, s & 15
        for dr, dc in [(0, 1), (1, 0), (1, 1), (1, -1)]:
            length = 1
            for sign in [-1, 1]:
                k = 1
                while board.get((row + sign*k*dr, col + sign*k*dc)) == hand:
                    length += 1
                    k += 1
            if length == 5:
                winning.append(s)
                break
    return tuple(winning)

assert set(direct_winning_moves(Layout(record).stones(), BLACK)) == set(win.moves)
checks = 0
for attack in three.moves:
    attacked = {**open_three.stones(), attack: BLACK}
    assert not direct_winning_moves(attacked, WHITE)
    for defense in ALL_SQUARES:
        if defense in attacked:
            continue
        defended = {**attacked, defense: WHITE}
        assert direct_winning_moves(defended, BLACK)
        checks += 1
print(f'Independently checked {checks} legal defensive branches across both attacks.')
''')
md('''
## 9. Follow a deeper attack

Here is a position whose combination needs actual recursive expansion. Compare depth limits, node allocations, and the resulting state. Nodes count created `Vertex` objects including the root. Repeated work across iterative depths does not allocate a fresh tree each time.

The principal variation shows explicit searched edges only. Simple pattern endings are recognized without expanding their remaining moves, so the displayed variation may be shorter than `abs(state)-1`.
''')
code('''
reference = json.loads((ROOT / 'examples/reference_game.json').read_text())
puzzle_record = reference['moves'][:20]
puzzle = Layout(puzzle_record)
measurements = []
for depth in range(0, 9):
    result = estimate(puzzle, compute_target=225, estimate_depth=depth,
                      limits=SearchLimits(max_nodes=20000, seconds=None))
    measurements.append((depth, result.nodes, result.state, result.limited))
print('depth, nodes, state, budget-limited')
for row in measurements:
    print(row)
result = estimate(puzzle, compute_target=225, limits=SearchLimits(20000, None))
assert result.state == 10 and not result.limited
print('Searched variation:', ' → '.join(map(to_coord, result.principal_variation())))
plot_board(puzzle_record, highlights=result.moves, title='A deeper combination: Black to move')
plt.show()
fig, ax = plt.subplots(figsize=(7, 3))
ax.plot([r[0] for r in measurements], [r[1] for r in measurements], 'o-', color='#007e87')
ax.set(xlabel='Maximum recursive search depth', ylabel='Vertices allocated',
       title='Search effort on this fixed position')
ax.grid(alpha=.2)
plt.tight_layout()
plt.show()
''')
md('''
## 10. Search budgets and honest uncertainty

Pure Python search can grow quickly on difficult positions. Node/time limits bound each tactical estimate. The high-level solver may run two estimates, one for each attacker, so its total time is not a strict single-estimate deadline. Pattern scanning between checks can also slightly exceed a time limit.

If a limit interrupts expansion, we discard the partial root result. In particular, exploring only some defender replies must never be reported as a forced win. The fallback returns **heuristic** suggestions and explicitly says that no forced result was established. A depth cutoff can also leave state zero without triggering a resource-limit flag.
''')
code('''
quiet = Layout(['f8', 'a1', 'g8', 'a3'])
limited = estimate(quiet, compute_target=225, limits=SearchLimits(1, None))
assert limited.limited and limited.state == 0 and limited.root.edges is None
print({'state': limited.state, 'limit': limited.limit_reason, 'nodes': limited.nodes})
rec = Solver(use_book=False, limits=SearchLimits(1, None)).recommend(layout=quiet)
print(rec.source, rec.coordinates, rec.explanation)
assert rec.source == 'heuristic'
''')
md('''
## 11. Board symmetry and the original strategy tree

The square board has eight rotations/reflections. The browser fixes Black's first stone at `h8` and uses White's second move to choose a canonical orientation. The Python lookup uses the same transform codes, including tie-breaking on symmetry axes.

`gomoku.json` is a nested move tree. Dictionaries provide continuations; **integer leaves provide only a remaining-state annotation**. At such a leaf the engine must search; a number is not an explicit proof tree. `StrategyBook.lookup` is read-only, unlike the original browser's expanding in-memory tree.

The file contains 26,867 dictionary nodes and 23,701 integer leaves. Its deepest stored record has 27 plies; annotations extend to at most 35 total plies. Those are structural properties of the supplied data, not independently verified guarantees.
''')
code('''
book = StrategyBook()
print(book.statistics())
hit = book.lookup(['h8', 'h10'])
print('Book suggestion:', [to_coord(s) for s in hit.moves],
      'annotated plies remaining:', hit.remaining_plies)
assert hit.found and hit.moves

base_record = [to_square(c) for c in ['h8', 'j11']]
fig, axes = plt.subplots(1, 3, figsize=(12, 4))
for ax, symmetry in zip(axes, [0, 3, 6]):
    rotated = [transform(s, symmetry) for s in base_record]
    rotated_hit = book.lookup(rotated)
    plot_board(rotated, highlights=rotated_hit.moves, title=f'Symmetry {symmetry}', ax=ax)
plt.tight_layout()
plt.show()
''')
md('''
## 12. Three kinds of recommendation

| Source | What it means |
|---|---|
| `book` | A continuation supplied in the original strategy tree |
| `tactical` | A nonzero result from the selective attack search |
| `heuristic` | A plausible legal move; no forced result established |
| `terminal` | An exact five already exists, or the board is full |

`Layout.from_stones` lets you study arbitrary positions. `Game` enforces alternating play, legal empty intersections, and stopping at a terminal position. Supplying an arbitrary `Layout` to `Solver.recommend` bypasses history-dependent book lookup.
''')
code('''
solver = Solver(limits=SearchLimits(15000, None))
for name in ['Book opening', 'Win in one', 'Forced block', 'Quiet off-book']:
    recommendation = solver.recommend(examples[name]['moves'])
    print(f'{name:18} {recommendation.source:10} {recommendation.coordinates}')
    assert recommendation.moves
assert solver.recommend(examples['Forced block']['moves']).coordinates == ('j8',)
''')
md('''
## 13. Reproduce a complete game

Both sides choose the first recommended move, preserving upstream ordering. We use a deterministic node cap rather than a wall-clock cutoff. This particular game finishes in **29 plies** with Black winning. One defender turn reaches the node budget and uses a heuristic response; this is an example run, not a proof of optimal defense or the 35-ply claim.

The supplied record is checked against a fresh run below. A different policy among tied moves, a different budget, or a different opponent can produce a different game.
''')
code('''
game = Game()
played = []
for expected in reference['steps']:
    recommendation = game.suggest(solver)
    assert recommendation.moves
    chosen = recommendation.moves[0]
    assert to_coord(chosen) == expected['move']
    assert recommendation.source == expected['source']
    assert recommendation.state == expected['state']
    game.play(chosen)
    played.append((len(game.record), to_coord(chosen), recommendation.source,
                   any(s.limited for s in recommendation.searches)))
assert list(map(to_coord, game.record)) == reference['moves']
assert game.layout.winner == BLACK and len(game.record) == 29
for row in played:
    print(row)
winning = [s for f in game.layout.winning_figures() for s in f.moves()]
plot_board(game.record, highlights=winning, title='Reproduced game: Black wins on move 29')
plt.show()
''')
md('''
## 14. Explore your own position or play

Edit the move list to investigate a position. To play on a clickable board, set `RUN_WIDGET = True` and rerun the second cell. **Suggest** highlights recommendations and describes their source. **Play suggestion** plays one move; **Undo** and **Reset** are available. Construction does not start a search or block Run All.

For a terminal game instead, run `python -m rv2_gomoku --play`. Commands include a coordinate, `hint`, `auto`, `undo`, and `quit`.
''')
code('''
my_moves = ['h8', 'h10', 'i7', 'k11']
my_solver = Solver(limits=SearchLimits(6000, 1.0))
my_recommendation = my_solver.recommend(my_moves)
print(my_recommendation.source, my_recommendation.coordinates)
print(my_recommendation.explanation)
plot_board(my_moves, highlights=my_recommendation.moves, title='Your position')
plt.show()
''')
code('''
RUN_WIDGET = False  # Change to True for the clickable board in JupyterLab.
if RUN_WIDGET:
    display(explorer(my_moves, solver=my_solver))
else:
    print('Interactive board is optional; the full notebook runs without clicking anything.')
''')
md('''
## 15. Verify the port and continue learning

Run the test suite from the project root:
```bash
python -m pytest -q
```
Golden fixtures were generated by executing the **vendored original JavaScript** under Node, not by this Python port. Tests compare packed lines, detected figures and ordering, attack/defense candidates, incremental updates, all eight transforms, and tactical states/edges. Independent tests cover exact-five rules, undo, resource limits, and complete legal-defense enumeration for the open-three example.

To regenerate the JavaScript expectations (Node required):
```bash
python scripts/generate_fixtures.py
python -m pytest -q
```
To execute and export this notebook in a fresh kernel:
```bash
python scripts/execute_notebook.py
```

**Intentional corrections** include the original empty-position global reference, undo typo, symmetry helper references, and the `type=0` defaulting trap. The Python front end also safely handles sparse positions and invalid input. See `docs/PORTING_NOTES.md` for the exact mapping and differences.

**Exercises**
1. Replace one open-three stone with White. Predict how the pattern and candidate set change before running it.
2. Place six Black stones in a row. Confirm that the independent detector and translated scanner both reject an overline as a win.
3. Lower the node cap in the complete-game example. Find the first policy decision that changes and explain why it remains heuristic.
4. Inspect `Vertex.check` in `src/rv2_gomoku/search.py`. Explain why success needs one child at an attacker node but all relevant defenses at a defender node.
5. Add a cache keyed by `(canonical_position, attacker, depth, target)` and compare search results before comparing speed. A cached unknown must not be mistaken for a proven result.

**Limits:** no complete 35-ply proof regeneration, no Java server/store port, no tournament-strength benchmark, and no guarantee that a selective-search result is a full-game proof. Learning from and validating the actual algorithm is the purpose of this project.
''')
nb=nbf.v4.new_notebook(cells=cells, metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.12'}})
# Stable cell IDs keep regenerated notebooks diff-friendly.
for i,c in enumerate(nb.cells):c.id=f'rv2-{i:03d}'
path=ROOT/'notebooks/Gomoku_RV2_Walkthrough.ipynb'
nbf.write(nb,path)
print(f'Wrote {len(cells)} cells ({sum(c.cell_type=="code" for c in cells)} code cells)')
