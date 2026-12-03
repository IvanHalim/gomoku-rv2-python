"""Immutable positions, incremental line updates, and threat move generation."""
from dataclasses import dataclass
from .coordinates import ALL_SQUARES, BLACK, WHITE, to_square, validate_square, validate_hand, transform
from .line import Line, Figure, line_number, line_offset
from .patterns import PatternType


def unique(values):
    return tuple(dict.fromkeys(values))


@dataclass(frozen=True, slots=True, init=False)
class Layout:
    lines: tuple[Line, ...]
    hand: int
    figures: tuple[Figure, ...]
    type: int
    count: int

    def __init__(self, moves=(), max_type=PatternType.ONE):
        """Build an analytical position from alternating moves, Black first.

        Does not reject moves made after a win, so synthetic positions can be
        studied. Use Game for a legal game record that stops at terminal states.
        """
        lines = {}
        hand, count = BLACK, 0
        for move in moves:
            square = to_square(move)
            for d in range(4):
                n = line_number(d, square)
                lines[n] = lines.get(n, Line(n)).put_stone(line_offset(d, square), hand)
            hand, count = 1-hand, count+1
        ls = tuple(sorted(lines.values(), key=lambda x: x.number))
        fs = sorted((f for line in ls for f in line.find_figures(max_type)), key=lambda f: f.priority(hand))
        self._set(ls, hand, fs, max_type, count)

    def _set(self, lines, hand, figures, max_type, count):
        for k, v in [('lines', tuple(lines)), ('hand', hand), ('figures', tuple(figures)), ('type', max_type), ('count', count)]:
            object.__setattr__(self, k, v)

    @classmethod
    def _parts(cls, lines, hand, figures, max_type, count):
        obj = object.__new__(cls)
        obj._set(lines, hand, figures, max_type, count)
        return obj

    @classmethod
    def from_stones(cls, black=(), white=(), hand=BLACK, max_type=PatternType.ONE):
        """Set up an arbitrary tactical exercise; no parity requirement."""
        validate_hand(hand)
        lines, count = {}, 0
        for color, moves in ((BLACK, black), (WHITE, white)):
            for move in moves:
                square = to_square(move)
                for d in range(4):
                    n = line_number(d, square)
                    lines[n] = lines.get(n, Line(n)).put_stone(line_offset(d, square), color)
                count += 1
        ls = tuple(sorted(lines.values(), key=lambda x: x.number))
        fs = sorted((f for line in ls for f in line.find_figures(max_type)), key=lambda f: f.priority(hand))
        return cls._parts(ls, hand, fs, max_type, count)

    def get_stone(self, square):
        square = to_square(square)
        row = square >> 4
        for line in self.lines:
            if line.number == row:
                return line.get_stone(square & 15)
            if line.number > row:
                break
        return -1

    def stones(self):
        return {s: line.get_stone(c) for line in self.lines if line.number < 15
                for c in range(15) if line.get_stone(c) != -1
                for s in [(line.number << 4) | c]}

    def _change(self, square, remove=False):
        square = to_square(square)
        lines = {line.number: line for line in self.lines}
        touched = set()
        for d in range(4):
            n = line_number(d, square)
            touched.add(n)
            line = lines.get(n, Line(n))
            line = (line.remove_stone(line_offset(d, square), 1-self.hand) if remove
                    else line.put_stone(line_offset(d, square), self.hand))
            if line.stroke:
                lines[n] = line
            else:
                lines.pop(n, None)
        ls = tuple(sorted(lines.values(), key=lambda x: x.number))
        fs = [f for f in self.figures if f.number not in touched]
        for line in ls:
            if line.number in touched:
                fs.extend(line.find_figures(self.type))
        hand = 1-self.hand
        fs.sort(key=lambda f: f.priority(hand))
        return self._parts(ls, hand, fs, self.type, self.count + (-1 if remove else 1))

    def make_move(self, square):
        """Return a new position; the original position is never mutated."""
        return self._change(square)

    def back_move(self, square):
        """Remove a previous-player stone. Game.undo also enforces record order."""
        return self._change(square, remove=True)

    def align_type(self, max_type):
        if self.type == max_type:
            return self
        fs = ([f for f in self.figures if f.pattern.type <= max_type] if self.type > max_type else
              [f for line in self.lines for f in line.find_figures(max_type)])
        fs.sort(key=lambda f: f.priority(self.hand))
        return self._parts(self.lines, self.hand, fs, max_type, self.count)

    def swap_hand(self, max_type=None):
        layout = self.align_type(self.type if max_type is None else max_type)
        return self._parts(layout.lines, 1-self.hand,
                           sorted(layout.figures, key=lambda f: f.priority(1-self.hand)), layout.type, self.count)

    def top(self):
        return self.figures[0] if self.figures else None

    def rate(self):
        return sum(f.pattern.rating * (1 if f.hand == self.hand else -1) for f in self.figures)

    def gains(self, max_type):
        return unique(s for f in self.figures if f.hand == self.hand and f.pattern.type <= max_type for s in f.gains())

    def downs(self, max_type):
        return unique(s for f in self.figures if f.hand != self.hand and f.pattern.type <= max_type for s in f.downs())

    def legal_moves(self):
        occupied = self.stones()
        return tuple(s for s in ALL_SQUARES if s not in occupied)

    def availables(self):
        """Upstream's opening reduction, applied only when centered at h8."""
        if self.count == 0:
            return (0x77,)
        if self.count == 1 and self.get_stone(0x77) == BLACK:
            return tuple((r << 4) | c for r in range(7) for c in range(7, 15-r))
        return self.legal_moves()

    def winning_figures(self):
        return tuple(f for f in self.figures if f.pattern.type == PatternType.FIVE)

    @property
    def winner(self):
        winners = {f.hand for f in self.winning_figures()}
        if len(winners) > 1:
            raise ValueError("Invalid position: both colors have already won")
        return next(iter(winners), None)

    @property
    def terminal(self):
        return self.winner is not None or self.count == 225

    def canonical_key(self):
        """Collision-free symmetry key, including side to move (no JS hash bugs)."""
        stones = self.stones()
        return self.hand, min(tuple(sorted((transform(s, code), h) for s, h in stones.items())) for code in range(8))

    def trans_code(self, other):
        """Return a symmetry taking this board to other, or -1."""
        if not isinstance(other, Layout) or self.hand != other.hand or self.count != other.count:
            return -1
        target = other.stones()
        for code in range(8):
            if {transform(s, code): h for s, h in self.stones().items()} == target:
                return code
        return -1
