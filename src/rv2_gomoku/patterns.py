"""Faithful translation of docs/js/pattern.js at the pinned rv2 revision.

All symbols other than x require an EMPTY cell. The symbols annotate its
role: + attack and defense, - attack only, ! defense only, . spacing only.
Order matters: scanning chooses the first match within each stone-count group.
"""
from dataclasses import dataclass, field
from enum import IntEnum


class PatternType(IntEnum):
    FIVE = 0
    OPEN_FOUR = 3
    FOUR = 4
    OPEN_THREE = 7
    THREE = 10
    OPEN_TWO = 11
    TWO = 14
    ONE = 15


@dataclass(frozen=True, slots=True)
class Pattern:
    type: PatternType
    template: str
    rating: int
    moves: tuple[int, ...] = field(init=False)
    gains: tuple[int, ...] = field(init=False)
    downs: tuple[int, ...] = field(init=False)
    rifts: tuple[int, ...] = field(init=False)
    length: int = field(init=False)
    mask: int = field(init=False)
    white: int = field(init=False)
    black: int = field(init=False)
    move: int = field(init=False)

    def __post_init__(self):
        if not self.template or 'x' not in self.template or set(self.template) - set('x+-!.'):
            raise ValueError("A pattern needs stones and valid pattern symbols")
        for name, symbols in [('moves', 'x'), ('gains', '+-'), ('downs', '+!'), ('rifts', '+-!.')]:
            object.__setattr__(self, name, tuple(i for i, ch in enumerate(self.template) if ch in symbols))
        object.__setattr__(self, 'length', len(self.template))
        object.__setattr__(self, 'mask', (1 << (2*self.length)) - 1)
        object.__setattr__(self, 'white', sum(1 << (2*i) for i in self.moves))
        object.__setattr__(self, 'black', self.white << 1)
        object.__setattr__(self, 'move', self.moves[0])


T = PatternType
# Transcribed from the original catalog, including its priority and ratings.
SOLVER_PATTERNS = (
    (Pattern(T.FIVE, 'xxxxx', 0),),
    (Pattern(T.OPEN_FOUR, '+xxxx+', 0),
     Pattern(T.FOUR, 'xxxx+', 5), Pattern(T.FOUR, '+xxxx', 5),
     Pattern(T.FOUR, 'xxx+x', 5), Pattern(T.FOUR, 'x+xxx', 5), Pattern(T.FOUR, 'xx+xx', 5)),
    (Pattern(T.OPEN_THREE, '.+xxx+.', 4), Pattern(T.OPEN_THREE, '!xxx+!', 3),
     Pattern(T.OPEN_THREE, '!+xxx!', 3), Pattern(T.OPEN_THREE, '!xx+x!', 2), Pattern(T.OPEN_THREE, '!x+xx!', 2),
     *(Pattern(T.THREE, s, 1) for s in ('xxx++', '++xxx', '+xxx+', 'x+xx+', '+xx+x', 'xx+x+', '+x+xx', 'xx++x', 'x++xx', 'x+x+x'))),
    (*(Pattern(T.OPEN_TWO, s, 2) for s in ('.-+xx+-.', '.+xx+-.', '.-+xx+.', '.+xx+.', '!xx+-.', '.-+xx!')),
     *(Pattern(T.OPEN_TWO, s, 1) for s in ('.+x+x+.', '!x+x+.', '.+x+x!', '!x++x!')),
     *(Pattern(T.TWO, s, 0) for s in ('xx+--', '--+xx', '+xx+-', '-+xx+', 'x+x+-', '-+x+x', '+x+x+', 'x++x+', '+x++x', 'x+++x'))),
    tuple(Pattern(T.ONE, s, 0) for s in ('..--x--..', '..-x--..', '..--x-..', '..-x-..', '.-x--..', '.--x-..', '.-x-..', '..-x-.', '.x-...', '...-x.')),
)
PATTERNS = tuple(p for group in SOLVER_PATTERNS for p in group)
