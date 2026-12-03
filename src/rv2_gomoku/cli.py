"""Analyze a record or play locally without notebook dependencies."""
import argparse
import json
from .coordinates import to_coord, BLACK
from .engine import Solver, Game
from .search import SearchLimits


def board_text(game):
    rows = ['    ' + ' '.join('abcdefghijklmno')]
    for r in range(15):
        rows.append(f'{15-r:2}  ' + ' '.join({-1: '.', 1: 'X', 0: 'O'}[game.layout.get_stone((r << 4) | c)] for c in range(15)))
    return '\n'.join(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Analyze or play exact-five Gomoku using the rv2 Python port.')
    parser.add_argument('moves', nargs='*', help='Alternating coordinates, e.g. h8 h10 g7')
    parser.add_argument('--play', action='store_true', help='Interactive game: enter a move, hint, auto, undo, or quit')
    parser.add_argument('--no-book', action='store_true')
    parser.add_argument('--depth', type=int, default=17)
    parser.add_argument('--nodes', type=int, default=20000)
    parser.add_argument('--seconds', type=float, default=3.0)
    args = parser.parse_args(argv)
    try:
        game = Game(args.moves)
        solver = Solver(use_book=not args.no_book, estimate_depth=args.depth,
                        limits=SearchLimits(args.nodes, args.seconds))
        if args.depth < 0:
            raise ValueError('depth must be nonnegative')
    except ValueError as exc:
        parser.error(str(exc))
    if not args.play:
        rec = game.suggest(solver)
        print(json.dumps(dict(moves=rec.coordinates, source=rec.source, state=rec.state,
                              explanation=rec.explanation, searches=[dict(nodes=s.nodes, depth=s.completed_depth,
                              limited=s.limited, limit_reason=s.limit_reason) for s in rec.searches]), indent=2))
        return
    print('X = Black; O = White. Enter hint, auto, undo, quit, or a coordinate.')
    print(board_text(game))
    while True:
        try:
            entry = input(('Black' if game.layout.hand == BLACK else 'White') + '> ').strip().lower()
            if entry in ('quit', 'q', 'exit'):
                break
            if entry == 'undo':
                game.undo()
            elif entry in ('hint', 'auto'):
                rec = game.suggest(solver)
                print(rec.source, rec.coordinates, rec.explanation)
                if entry == 'auto' and rec.moves:
                    game.play(rec.moves[0])
            else:
                game.play(entry)
            print(board_text(game))
            if game.layout.terminal:
                print(game.suggest(solver).explanation)
        except (ValueError, EOFError, KeyboardInterrupt) as exc:
            if isinstance(exc, (EOFError, KeyboardInterrupt)):
                break
            print(exc)


if __name__ == '__main__':
    main()
