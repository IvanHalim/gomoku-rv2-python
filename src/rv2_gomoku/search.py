"""rv2's selective threat search, not a full-width minimax or proof checker.

`state` is the upstream control value from the side-to-move perspective.
In a successful tactical estimate abs(state)-1 is a remaining-ply estimate.
Internal +/-1 also mean failure/success of the selected ATTACK, not necessarily
an actual terminal board. The public estimate filters those failure states.
"""
from dataclasses import dataclass, field
from functools import cmp_to_key
from time import perf_counter
from .coordinates import validate_hand
from .layout import Layout, unique
from .patterns import PatternType as T


@dataclass(frozen=True)
class SearchLimits:
    max_nodes: int | None = 20000
    seconds: float | None = 3.0

    def __post_init__(self):
        if self.max_nodes is not None and (type(self.max_nodes) is not int or self.max_nodes < 1):
            raise ValueError("max_nodes must be positive or None")
        if self.seconds is not None and (self.seconds <= 0 or self.seconds != self.seconds):
            raise ValueError("seconds must be positive or None")


class _BudgetExceeded(Exception):
    pass


class _Budget:
    def __init__(self, limits):
        self.limits = limits
        self.nodes = 0
        self.started = perf_counter()

    def check(self, allocate=False):
        if self.limits.seconds is not None and perf_counter()-self.started >= self.limits.seconds:
            raise _BudgetExceeded('time limit')
        if allocate:
            if self.limits.max_nodes is not None and self.nodes >= self.limits.max_nodes:
                raise _BudgetExceeded('node limit')
            self.nodes += 1


@dataclass
class Edge:
    square: int
    vertex: 'Vertex'


@dataclass
class Vertex:
    layout: Layout
    attacker: int
    state: int = 0
    rating: int = 0
    edges: list[Edge] | None = None

    def prepare(self):
        top = self.layout.top()
        own_attack = self.attacker == self.layout.hand
        if top is None:
            self.state = -1 if own_attack else 1
        elif top.hand == self.layout.hand:
            t = top.pattern.type
            if t == T.FIVE:
                self.state = 1
            elif t in (T.OPEN_FOUR, T.FOUR):
                self.state = 2
            elif t == T.OPEN_THREE:
                self.state = 4
            elif t in (T.THREE, T.OPEN_TWO):
                self.state = 0 if own_attack else 1
            else:
                self.state = -1 if own_attack else 1
        else:
            t = top.pattern.type
            if t == T.FIVE:
                self.state = -1
            elif t == T.OPEN_FOUR:
                self.state = -3
            elif t in (T.FOUR, T.OPEN_THREE):
                self.state = 0
            else:
                self.state = -1 if own_attack else 1
        self.rating = self.layout.rate()

    def moves(self):
        if self.edges is None:
            if 0 < self.state < 4:
                return self.layout.gains(T.FOUR)
            if 4 <= self.state < 6:
                return self.layout.gains(T.OPEN_THREE)
            if -5 < self.state < 0:
                return self.layout.downs(T.OPEN_FOUR)
            return None
        if not self.edges:
            return ()
        top = self.edges[0].vertex.state
        result = []
        for e in self.edges:
            if e.vertex.state != top:
                break
            result.append(e.square)
        return tuple(result)

    def compare_to(self, other):
        if other.state == self.state:
            return self.rating - other.rating
        if (other.state >= 0 and self.state <= 0) or (other.state <= 0 and self.state >= 0):
            return self.state - other.state
        return other.state - self.state

    def make_edge(self, square, budget=None):
        if budget is not None:
            budget.check(allocate=True)
        v = Vertex(self.layout.make_move(square), self.attacker)
        v.prepare()
        return Edge(square, v)

    def expand(self, all_edges, compute_target, budget):
        top = self.layout.top()
        if top is None:
            return
        if top.pattern.type == T.FOUR:
            moves = self.layout.downs(T.FOUR)
        elif top.pattern.type == T.OPEN_THREE:
            moves = unique((*self.layout.gains(T.THREE), *self.layout.downs(T.OPEN_THREE)))
        else:
            moves = self.layout.gains(T.OPEN_TWO)
        self.edges = []
        for square in moves:
            e = self.make_edge(square, budget)
            target = compute_target - self.layout.count + 1
            if abs(e.vertex.state) > target:
                e.vertex.state, e.vertex.edges = 0, None
            if not all_edges and e.vertex.state < 0:
                self.edges = [e]
                break
            self.edges.append(e)
        self.check()

    def check(self):
        if not self.edges or self.state == -128:
            return
        self.edges.sort(key=cmp_to_key(lambda a, b: a.vertex.compare_to(b.vertex)))
        top = self.edges[0].vertex
        if self.attacker == self.layout.hand:
            if top.state < 0 and top.state != -128:
                self.state = -top.state + 1
                kept = []
                for edge in self.edges:
                    if edge.vertex.state != top.state:
                        break
                    kept.append(edge)
                self.edges = kept
            elif top.state > 0:
                self.state, self.edges = -1, None
        else:
            if top.state < 0 and top.state != -128:
                self.state, self.edges = 1, None
            elif top.state > 0:
                self.state = -top.state - 1
                self.edges = [e for e in self.edges if e.vertex.edges is not None or e.vertex.state == top.state]

    def deepen(self, level, all_edges, compute_target, budget):
        budget.check()
        if self.state == 0 and self.edges is None and level > 0:
            self.expand(all_edges, compute_target, budget)
        if self.state == 0 and self.edges is not None and level > 1:
            for e in self.edges:
                v = e.vertex
                v.deepen(level-1, False, compute_target, budget)
                if not all_edges and (v.state < 0 or (self.attacker != self.layout.hand and v.state == 0)):
                    break
            self.check()


@dataclass
class SearchResult:
    root: Vertex
    nodes: int
    completed_depth: int
    elapsed_seconds: float
    limited: bool = False
    limit_reason: str | None = None

    @property
    def state(self):
        return self.root.state

    @property
    def moves(self):
        return self.root.moves() or ()

    def principal_variation(self):
        """Explicit searched edges only; terminal template continuations are omitted."""
        v, result = self.root, []
        while v.edges:
            e = v.edges[0]
            result.append(e.square)
            v = e.vertex
        return tuple(result)


def estimate(layout: Layout, attacker=None, *, all_edges=True, compute_target=35,
             estimate_depth=17, limits=SearchLimits()) -> SearchResult:
    """Iteratively deepen the original threat estimator with optional budgets.

    compute_target is a TOTAL ply count from the start of the game, not search
    depth. Use 225 for arbitrary midgame positions. Limits(None, None) reproduces
    unrestricted upstream execution; that can be very expensive.
    """
    attacker = layout.hand if attacker is None else validate_hand(attacker)
    if type(estimate_depth) is not int or estimate_depth < 0:
        raise ValueError("estimate_depth must be a nonnegative integer")
    if type(compute_target) is not int or not 1 <= compute_target <= 225:
        raise ValueError("compute_target must be in 1..225")
    budget = _Budget(limits)
    budget.nodes = 1
    root = Vertex(layout.align_type(T.OPEN_TWO), attacker)
    root.prepare()
    target = compute_target - root.layout.count + 1
    depth = max(min(target-2, estimate_depth), 0)
    completed, limited, reason = -1, False, None
    try:
        for level in range(depth+1):
            root.deepen(level, all_edges, compute_target, budget)
            completed = level
            if root.state != 0:
                break
    except _BudgetExceeded as exc:
        # A partially expanded defender must never become an apparent forced win.
        root.state, root.edges = 0, None
        limited, reason = True, str(exc)
    if (attacker == layout.hand and root.state < 0) or (attacker != layout.hand and root.state > 0):
        root.state = 0
    if abs(root.state) > target:
        root.state = 0
    return SearchResult(root, budget.nodes, completed, perf_counter()-budget.started, limited, reason)
