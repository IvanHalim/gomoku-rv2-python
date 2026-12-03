# Source attribution and licensing status

## maximrud/rv2

- Author/project: maximrud (Java source author tag: rmr), **Gomoku Solver**.
- Source: https://github.com/maximrud/rv2
- Browser demonstration: https://maximrud.github.io/rv2/
- Pinned revision: `2b6129bac617a2bdc4a7f0735c1d0376e35f55d5`.
- Retrieved: 2026-12-03.
- Unmodified source copies: `vendor/rv2-js/{pattern,figure,line,layout,vertex,edge,board}.js`.
- Unmodified strategy data: `src/rv2_gomoku/data/gomoku.json`.
- Derived implementation: the Python pattern, line, layout, search, strategy, and move-policy modules, as mapped in `docs/PORTING_NOTES.md`.

No project-level license grant was found for these upstream solver files or strategy data at this revision. This package preserves their attribution and does **not** assert that they are MIT-, BSD-, Apache-, or otherwise openly licensed. No license grant for the original author's material is added by this adaptation. The unrelated license under upstream `org/json` applies to that Java JSON library, which is not included here.

The original JavaScript files remain unchanged. The Node test harness supplies a `BLACK=1` global for an original constructor defect and omits only the final browser DOM-instantiation statement when evaluating `board.js`. Those harness actions do not edit the copies or their hashes.

## Python dependencies

Optional learning and validation dependencies are installed separately through pip under their respective licenses. Their source is not vendored in this ZIP. The core engine needs only the Python standard library.
