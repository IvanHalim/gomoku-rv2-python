"""Packed lines and pattern recognition, translated from rv2 line/figure.js."""
from dataclasses import dataclass
from functools import lru_cache
from .coordinates import validate_square, validate_hand
from .patterns import Pattern, PatternType, SOLVER_PATTERNS


def line_number(direction: int, square: int) -> int:
    r, c = square >> 4, square & 15
    return (direction << 5) | (r, c, c-r+14, c+r)[direction]


def line_length(number: int) -> int:
    n = number & 31
    return (29-n if n > 14 else n+1) if number >> 5 in (2, 3) else 15


def line_offset(direction: int, square: int) -> int:
    r, c = square >> 4, square & 15
    return (c, r, min(r, c), 14-c if c+r > 14 else r)[direction]


def pos_square(number: int, offset: int) -> int:
    d, n = number >> 5, number & 31
    if d == 0:
        return (n << 4) | offset
    if d == 1:
        return (offset << 4) | n
    if d == 2:
        return (offset << 4) | (n+offset-14) if n > 14 else ((offset-n+14) << 4) | offset
    return ((n+offset-14) << 4) | (14-offset) if n > 14 else (offset << 4) | (n-offset)


@dataclass(frozen=True, slots=True)
class Figure:
    number: int
    offset: int
    hand: int
    pattern: Pattern

    def squares(self, offsets=None) -> tuple[int, ...]:
        return tuple(pos_square(self.number, self.offset+i) for i in (self.pattern.moves if offsets is None else offsets))

    def moves(self):
        return self.squares()

    def gains(self):
        return self.squares(self.pattern.gains)

    def downs(self):
        return self.squares(self.pattern.downs)

    def rifts(self):
        return self.squares(self.pattern.rifts)

    def contains(self, square):
        return square in self.moves()

    def on_same_line(self, square):
        return self.number == line_number(self.number >> 5, square)

    def priority(self, hand):
        return self.pattern.type + (0 if self.hand == hand else 2)


@dataclass(frozen=True, slots=True)
class Line:
    number: int
    blen: int = 0
    wlen: int = 0
    stroke: int = 0
    inverse: int = 0

    def _offset(self, offset):
        if type(offset) is not int or not 0 <= offset < line_length(self.number):
            raise ValueError("Offset outside this line")
        return offset

    def get_stone(self, offset):
        bits = (self.stroke >> (2*self._offset(offset))) & 3
        return 0 if bits == 1 else 1 if bits == 2 else -1

    def put_stone(self, offset, hand):
        validate_hand(hand)
        if self.get_stone(offset) != -1:
            raise ValueError("Square already occupied")
        shift = 2*offset
        right = 2*(line_length(self.number)-1)
        return Line(self.number, self.blen + hand, self.wlen + 1-hand,
                    self.stroke | (1 << (shift+hand)), self.inverse | (1 << (right-shift+hand)))

    def remove_stone(self, offset, hand):
        validate_hand(hand)
        if self.get_stone(offset) != hand:
            raise ValueError("No stone of that color at this offset")
        shift = 2*offset
        right = 2*(line_length(self.number)-1)
        return Line(self.number, self.blen - hand, self.wlen - (1-hand),
                    self.stroke & ~(3 << shift), self.inverse & ~(3 << (right-shift)))

    def find_figures(self, max_type=PatternType.ONE):
        return _find_figures(self, max_type)


@lru_cache(maxsize=32768)
def _find_figures(line: Line, max_type: int) -> tuple[Figure, ...]:
    """First matching template in each group, anchored at each occupied cell.

    Same-color stones just outside the template prevent a match. In particular,
    xxxxx matches exactly five, not a substring of a six-stone overline.
    """
    figures = []
    remaining = [line.wlen, line.blen]
    length = line_length(line.number)
    probe, move = line.stroke, 0
    while probe:
        for hand in (1, 0):  # preserve upstream ordering
            if not (probe & (1 << hand)):
                continue
            for group in SOLVER_PATTERNS:
                for pattern in group:
                    offset = move - pattern.move
                    if pattern.type > max_type or remaining[hand] < len(pattern.moves):
                        continue
                    if offset < 0 or offset + pattern.length > length:
                        continue
                    if offset > 0 and (line.stroke >> (2*(offset-1))) & (1 << hand):
                        continue
                    if (line.stroke >> (2*(offset+pattern.length))) & (1 << hand):
                        continue
                    if (line.stroke >> (2*offset)) & pattern.mask == (pattern.black if hand else pattern.white):
                        figures.append(Figure(line.number, offset, hand, pattern))
                        break
            remaining[hand] -= 1
        probe >>= 2
        move += 1
    return tuple(figures)
