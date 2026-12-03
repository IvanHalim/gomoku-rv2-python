"""Python translation of maximrud/rv2's browser solver. See docs/PORTING_NOTES.md."""
from .coordinates import BLACK, WHITE, EMPTY, to_square, to_coord, transform
from .patterns import Pattern, PatternType, PATTERNS
from .line import Line, Figure
from .layout import Layout
from .search import Vertex, SearchLimits, SearchResult, estimate
from .book import StrategyBook
from .engine import Game, Solver, Recommendation

__all__ = ['BLACK', 'WHITE', 'EMPTY', 'to_square', 'to_coord', 'transform',
           'Pattern', 'PatternType', 'PATTERNS', 'Line', 'Figure', 'Layout',
           'Vertex', 'SearchLimits', 'SearchResult', 'estimate', 'StrategyBook',
           'Game', 'Solver', 'Recommendation']
__version__ = '1.0.0'
