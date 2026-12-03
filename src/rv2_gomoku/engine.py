"""Playable, bounded front end around the translated rv2 primitives."""
from dataclasses import dataclass
from functools import cmp_to_key
from .coordinates import BLACK, to_square, to_coord
from .layout import Layout, unique
from .patterns import PatternType as T
from .search import Vertex, SearchResult, SearchLimits, estimate
from .book import StrategyBook, BookHit


@dataclass(frozen=True)
class Recommendation:
    moves: tuple[int, ...]
    source: str
    explanation: str
    state: int = 0
    searches: tuple[SearchResult, ...] = ()
    book_hit: BookHit | None = None

    @property
    def coordinates(self):
        return tuple(to_coord(s) for s in self.moves)


class Solver:
    def __init__(self, *, use_book=True, estimate_depth=17, compute_target=225,
                 limits=SearchLimits()):
        self.book = StrategyBook() if use_book else None
        self.estimate_depth, self.compute_target, self.limits = estimate_depth, compute_target, limits

    def recommend(self, moves=(), *, layout=None):
        """Use a record (book enabled), or an arbitrary Layout (book bypassed)."""
        record = tuple(to_square(m) for m in moves)
        if layout is not None and record:
            raise ValueError('Supply either a record or a layout, not both')
        pos = layout if layout is not None else Game(record).layout
        if pos.terminal:
            who = pos.winner
            reason = 'Board is full: draw.' if who is None else f"{'Black' if who == BLACK else 'White'} already has exactly five."
            return Recommendation((), 'terminal', reason)
        hit = self.book.lookup(record) if self.book is not None and layout is None else None
        if hit and hit.moves:
            legal = set(pos.legal_moves())
            moves = tuple(s for s in hit.moves if s in legal)
            if moves:
                return Recommendation(moves, 'book',
                    'Continuation from the supplied rv2 strategy tree; its annotations have not been exhaustively proved here.', book_hit=hit)
        searches = []
        for attacker in (pos.hand, 1-pos.hand):
            result = estimate(pos, attacker, all_edges=True, compute_target=self.compute_target,
                              estimate_depth=self.estimate_depth, limits=self.limits)
            searches.append(result)
            if result.state and result.moves:
                return Recommendation(result.moves, 'tactical',
                    ('The selective threat search found an attacking continuation.' if result.state > 0 else
                     'The selective threat search found an opponent attack; these are resistance moves.'),
                    result.state, tuple(searches), hit)
        # Mirror Board.estimate's quiet-move ranking, with deduplication and
        # a legal fallback for sparse positions where the JS UI crashes.
        root = searches[-1].root
        if root.edges:
            candidates = unique(e.square for e in root.edges)
        else:
            moves = unique((*pos.gains(T.ONE), *pos.downs(T.TWO)))
            edges = [root.make_edge(s) for s in moves]
            edges.sort(key=cmp_to_key(lambda a, b: a.vertex.compare_to(b.vertex)))
            if edges:
                best = edges[0].vertex
                candidates = tuple(e.square for e in edges if (e.vertex.state, e.vertex.rating) == (best.state, best.rating))
            else:
                legal, occupied = pos.legal_moves(), pos.stones()
                if not occupied:
                    candidates = (0x77,)
                else:
                    def distance(s):
                        return min(max(abs((s >> 4)-(t >> 4)), abs((s & 15)-(t & 15))) for t in occupied)
                    closest = min(map(distance, legal))
                    candidates = tuple(s for s in legal if distance(s) == closest)
        reason = 'Heuristic suggestions: no forced result was established within this search.'
        if any(s.limited for s in searches):
            reason += ' A search budget was reached.'
        return Recommendation(candidates, 'heuristic', reason, searches=tuple(searches), book_hit=hit)


class Game:
    """Legal alternating game with undo; unlike Layout, stops when a game ends."""
    def __init__(self, moves=()):
        self._record, self._positions = [], [Layout()]
        for move in moves:
            self.play(move)

    @property
    def layout(self):
        return self._positions[-1]

    @property
    def record(self):
        return tuple(self._record)

    def play(self, move):
        if self.layout.terminal:
            raise ValueError('Game is over; undo or start a new game')
        square = to_square(move)
        position = self.layout.make_move(square)
        self._record.append(square)
        self._positions.append(position)
        return position

    def undo(self):
        if not self._record:
            raise ValueError('No move to undo')
        self._positions.pop()
        return self._record.pop()

    def suggest(self, solver=None):
        return (solver or Solver()).recommend(self.record)
