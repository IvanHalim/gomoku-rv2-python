# Porting notes

## Exact source target

Source: https://github.com/maximrud/rv2

Pinned revision: `2b6129bac617a2bdc4a7f0735c1d0376e35f55d5` (retrieved 2026-12-03).

This project ports the browser engine in `docs/js` and reads the original `docs/data/gomoku.json`. The original Java sources were inspected to establish scope, but the Java servlet application, offline exhaustive strategy-generation workflow, `Apex`, `Store`, binary store formats, and Java-specific transposition cache are **not** translated. The included strategy data is reused, not regenerated. This is a working port of the published browser solver with a Python front end and teaching notebook, not a replacement for every component in the upstream repository.

## Source map

| Original | Python | Treatment |
|---|---|---|
| `pattern.js` | `patterns.py` | All 52 templates, groups, order, priorities, ratings and bit masks |
| `figure.js` | `line.py: Figure` | Stone/gain/defense/rift mapping and turn-dependent priority |
| `line.js` | `line.py: Line` and geometry helpers | Two-bit lines, inverse lines, scanner and boundary rules |
| `layout.js` | `layout.py` | Construction, incremental make/undo, filtering, ratings, candidate moves |
| `layout.js` transform helpers | `coordinates.py` | All eight transform codes and inverses |
| `vertex.js`, `edge.js` | `search.py` | Prepare, expand, compare, check, iterative tactical estimation |
| `board.js` coordinate/strategy helpers | `coordinates.py`, `book.py` | Coordinate conversion, second-move canonicalization, count propagation and suggestion filter |
| `board.js` move policy | `engine.py` | Book → own attack → opponent attack → heuristic fallback, with bounded search and defensive handling |
| Browser DOM controls | `visualize.py`, `cli.py` | Python notebook widget, plots, and terminal interface |
| `docs/data/gomoku.json` | `src/rv2_gomoku/data/gomoku.json` | Byte-for-byte copy |

The seven upstream JavaScript files are preserved unchanged under `vendor/rv2-js` solely as provenance and an executable differential oracle. The Python runtime never calls Node or JavaScript. `vendor/source_manifest.json` records SHA-256 hashes of the original files and data.

## Rules and representation

- Fixed 15×15 board. Columns a–o include i; a15 is top left.
- Black starts. Black/white constants are 1/0; empty is -1. Stored two-bit cells are 10/01/00.
- Exactly five wins for **both** colors. A same-color stone immediately beyond a five suppresses that pattern. Overlines are legal but do not themselves win. A simultaneous exact five in another direction can still win.
- No Renju forbidden-move constraints, swap rules, or special tournament opening restrictions.
- `Layout` supports synthetic analytical positions; `Game` rejects occupied cells, invalid coordinates, and moves after a win/full board.
- Opening symmetry reduction is separate from game legality: all empty board intersections are legal. The book starts at h8.

## Faithfulness and deliberate differences

1. **Immutable data:** lines, patterns, figures and layouts use frozen Python dataclasses and tuples. Stable threat sorting and template scanning order match JavaScript. Search vertices remain mutable because iterative deepening reuses the tree.
2. **Empty layout fix:** original `Layout` references a global `BLACK` instead of `Layout.BLACK` in empty constructors. Python uses its explicit constant. The Node oracle injects only `BLACK=1` to exercise the original empty/incremental paths; this harness shim does not change search logic.
3. **Undo fix:** original `removeStone` reads `this.linse`, a misspelling. Python removes stones from the four relevant lines; `Game.undo` restores the exact previous position and record order.
4. **Symmetry fix:** original `transCode` and `equals` call unqualified helper names. Python uses explicit coordinate transforms and includes side to move in symmetry keys. Hash/equality helper bugs are not emulated. Python `Layout` structural equality is not implicitly symmetry equality; use `canonical_key` or `trans_code` explicitly.
5. **Zero filter fix:** original `findFigures` uses `type || Pattern.ONE`, unintentionally ignoring a requested `FIVE=0` filter. Python defaults only when the argument is omitted. Zero-depth estimates are also honored rather than being reset to 17 by JavaScript's `||` default.
6. **Complete type alignment:** raising the pattern threshold during `swap_hand` rescans patterns if needed; upstream `swapHand` only filters the old list. Normal browser search uses the compatible narrowing path.
7. **Opening candidates:** the upstream one-stone wedge assumes the stone is Black at h8. Python only applies that reduction under that condition; an off-center single stone gets all legal empty cells.
8. **Safe quiet fallback:** the browser's quiet-position fallback can index an empty edge list. Python deduplicates candidates and falls back to the nearest legal cells (h8 on an empty board). Candidates from unfinished root edges remain explicitly heuristic.
9. **Budgets and uncertainty:** each tactical estimate has optional node/time limits. Interrupted root results and partial edges are discarded to avoid false forced outcomes. A low node budget can change moves; see the recorded example game. `estimate_depth` cutoffs can also produce unknown even when no resource limit fired.
10. **Read-only book:** Python never mutates its supplied strategy tree or attaches dynamically searched subtrees. Returning to a leaf recomputes tactical search. The browser's 35-ply cap is available through `compute_target=35`; the playable front end defaults to 225 for general positions. `estimate` itself retains the upstream default 35.
11. **Deterministic front end:** CLI auto-play and the reference game select the first candidate. The original browser randomly chooses among tied moves and randomizes some opening orientations. Candidate ordering is preserved where upstream logic applies.
12. **Bounded line cache:** Python memoizes immutable line scans (at most 32,768 entries). This does not alter candidate order or search results. There is no position transposition table in this browser port.

## What a state does and does not mean

`Vertex.state` is the original side-to-move search control value. Positive/negative values indicate success/failure from that side's perspective *within the selective attack search*. Internal `+1/-1` can mean that an attack has ended, not that five stones physically exist. The public estimator filters unsuccessful attacks back to unknown (0). For a successful returned estimate, `abs(state)-1` is the remaining-ply estimate used by the browser.

The search examines pattern-selected responses, not all legal moves at every position. A positive tactical result is therefore reported as a tactical-search finding, not a mechanically verified full-game proof. Exact-five terminal detection is checked separately. Search result principal variations include explicit expanded edges only; recognized pattern endings may omit several finishing plies.

`compute_target` limits total plies since the beginning, not remaining depth. The default estimator target of 35 may suppress results late in a game; use 225 for an arbitrary position. `all_edges=True` affects the root's expansion; recursive calls retain upstream early-stop behavior.

## Strategy data and the 35-ply claim

The data has 26,867 dictionary nodes, 23,701 integer leaves, and maximum explicitly recorded depth 27. Integer annotations plus their record lengths reach at most 35 total plies. Integer leaves do not encode their winning continuations. The browser computes those continuations as needed.

The original author claims a 35-move winning strategy. This project validates the data's structure and reproduces a complete example, but does not independently certify all defensive branches or regenerate the original solution. Neither the numeric annotations nor the passing test suite establish a universal guarantee. Board symmetries on axes have specific tie-breaking, so a raw path inside gomoku.json must be mapped back through the second-move transform before passing it as a game record.

## Performance

Core computation uses the standard library. Python object allocation, pattern scanning, and search-tree growth can dominate complex positions. Budgets are important for interactive use. Every search is synchronous; the notebook widget briefly blocks while it evaluates, with default one-second limits per estimate. The high-level solver may run two estimates plus fallback ranking, so its total latency is not capped at one second. No claim of equal throughput to the Java or JavaScript implementation is made.
