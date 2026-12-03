"""The original 15 x 15 board packed into a 16 x 16 coordinate space.

Row 0 is at the top (rank 15); columns a through o include the letter i.
Black is 1, white is 0, and an empty square is -1 throughout this package.
"""
import re

SIZE = 15
BLACK, WHITE, EMPTY = 1, 0, -1
ALL_SQUARES = tuple((r << 4) | c for r in range(SIZE) for c in range(SIZE))


def validate_square(square: int) -> int:
    if type(square) is not int or not (0 <= square < 240) or (square & 15) >= 15:
        raise ValueError(f"Invalid packed square: {square!r}")
    return square


def validate_hand(hand: int) -> int:
    if type(hand) is not int or hand not in (BLACK, WHITE):
        raise ValueError("Hand must be BLACK (1) or WHITE (0)")
    return hand


def to_square(coord: str | int) -> int:
    """Convert e.g. 'h8' to 0x77 (119); accept validated packed integers."""
    if type(coord) is int:
        return validate_square(coord)
    if not isinstance(coord, str) or not re.fullmatch(r"[a-oA-O](?:[1-9]|1[0-5])", coord):
        raise ValueError(f"Expected a coordinate from a1 to o15, got {coord!r}")
    return ((15 - int(coord[1:])) << 4) | (ord(coord[0].lower()) - ord('a'))


def to_coord(square: int) -> str:
    validate_square(square)
    return chr(ord('a') + (square & 15)) + str(15 - (square >> 4))


def transform(square: int, code: int, back: bool = False) -> int:
    """All eight rv2 symmetries; `back` applies the inverse transform."""
    validate_square(square)
    if type(code) is not int or not 0 <= code < 8:
        raise ValueError("Symmetry code must be in 0..7")
    r, c = square >> 4, square & 15
    if back:
        code = {3: 7, 7: 3}.get(code, code)
    rr, cc = ((r, c), (c, r), (14-r, c), (c, 14-r),
              (14-r, 14-c), (14-c, 14-r), (r, 14-c), (14-c, r))[code]
    return (rr << 4) | cc


def opening_transform(square: int) -> int:
    """Board.squareTransCode: canonicalize White's second move around h8."""
    validate_square(square)
    r, c = square >> 4, square & 15
    if r <= 7:
        return (7 if c <= r else 6) if c <= 7 else (5 if 14-c <= r else 0)
    return (1 if c <= 14-r else 4) if c <= 7 else (3 if 14-c <= 14-r else 2)
