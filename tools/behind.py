"""The inputs of src/behind.rs, written a second time from its description. Pieces are side * 6 + kind."""
import attack_pairs as ap

KING = [(f, r) for f in (-1, 0, 1) for r in (-1, 0, 1) if f or r]
LINES = {2: ap.DIAGONAL, 3: ap.STRAIGHT, 4: ap.DIAGONAL + ap.STRAIGHT}


def far(kind, square):
    near = ap.walk(LINES[kind], square, False)
    return [t for t in ap.walk(LINES[kind], square, True) if t not in near]


def block(a, b):
    """What the attacker can reach for a pair of pieces, for each square; None if the pair has no rows."""
    (side, kind), (other, on) = divmod(a, 6), divmod(b, 6)
    if kind == 5:
        return None if on == 5 else [ap.walk(KING, s, False) for s in range(64)]
    if kind == on and side != other and side == 1:
        return None
    if kind == on and side == other:
        return [[t for t in far(kind, s) if t > s] for s in range(64)]
    if kind == 4 and on in (2, 3):  # the other piece says it where it sees the queen too
        kind = 5 - on
    return [far(kind, s) for s in range(64)]


NUMBER, ROWS = {}, 0
for a in (2, 3, 4, 8, 9, 10, 5, 11):
    for b in range(12):
        for start, ends in enumerate(block(a, b) or []):
            for end in ends:
                NUMBER[a, start, b, end] = ROWS
                ROWS += 1


def inputs(board):
    """`board`: {square: (other side, kind)} as this side sees it."""
    found = []
    for start, (side, kind) in board.items():
        ends = []
        if kind == 5:
            ends = [t for t in ap.walk(KING, start, False) if t in board]
        elif kind > 1:
            for step in LINES[kind]:
                line = sorted(ap.walk([step], start, True), key=lambda t: abs(t - start))
                ends += [t for t in line if t in board][1:2]
        for end in ends:
            n = NUMBER.get((side * 6 + kind, start, board[end][0] * 6 + board[end][1], end))
            if n is not None:
                found.append(n)
    return found
