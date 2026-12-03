"""Read-only adapter for the original 35-ply strategy tree.

An integer leaf is a remaining-state annotation, not a stored continuation or
an independently verified proof. At leaves the tactical estimator takes over.
"""
from dataclasses import dataclass
from importlib.resources import files
import json
from .coordinates import to_square, to_coord, transform, opening_transform


@dataclass(frozen=True)
class BookHit:
    moves: tuple[int, ...]
    state_count: int | None
    transform_code: int
    at_leaf: bool
    found: bool

    @property
    def remaining_plies(self):
        return None if self.state_count is None else self.state_count-1


class StrategyBook:
    def __init__(self, data=None):
        self._tree = json.loads(files('rv2_gomoku').joinpath('data/gomoku.json').read_text(encoding='utf-8')) if data is None else data
        self._counts = {}
        self._fill_count(self._tree)

    def _fill_count(self, node):
        if isinstance(node, int):
            return node
        value = max((self._fill_count(child) for child in node.values()), default=0)+1
        self._counts[id(node)] = value
        return value

    def _count(self, node):
        return node if isinstance(node, int) else self._counts[id(node)]

    def lookup(self, moves=()):
        record = tuple(to_square(m) for m in moves)
        if len(set(record)) != len(record):
            raise ValueError('Duplicate move in record')
        code = opening_transform(record[1]) if len(record) >= 2 else 0
        node = self._tree
        for move in record:
            key = to_coord(transform(move, code, back=True))
            if not isinstance(node, dict) or key not in node:
                return BookHit((), None, code, False, False)
            node = node[key]
        if isinstance(node, int):
            return BookHit((), node, code, True, True)
        count = self._count(node)
        # Same longest-count filter as Board.help/auto. On White's turn this
        # selects longest resistance, not all legal replies stored in the tree.
        suggested = tuple(transform(to_square(coord), code) for coord, child in node.items()
                          if count == 226 or self._count(child) == 226 or self._count(child) == count-1)
        return BookHit(suggested, count, code, False, True)

    def statistics(self):
        result = dict(branch_nodes=0, integer_leaves=0, max_record_plies=0,
                      root_state_count=self._count(self._tree), max_annotated_total_plies=0)
        def walk(node, depth):
            result['max_record_plies'] = max(result['max_record_plies'], depth)
            if isinstance(node, int):
                result['integer_leaves'] += 1
                result['max_annotated_total_plies'] = max(result['max_annotated_total_plies'], depth+node-1)
            else:
                result['branch_nodes'] += 1
                for child in node.values():
                    walk(child, depth+1)
        walk(self._tree, 0)
        return result
