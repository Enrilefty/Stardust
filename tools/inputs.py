"""Every input of src/inputs.rs, written a second time from its description.

Compares both on the positions of a file:
    stardust inputs-list --positions FENS > LIST
    python3 tools/inputs.py FENS LIST
With `--set wide` and a third argument `wide`: the rows of src/behind.rs too. With `lean` in both places: those of a lean network.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attack_pairs as ap
import behind

PAIRS, VERDICTS, PAWNS, PASSED, MATERIAL, ROWS = 90112, 144348, 145628, 147116, 147212, 150210
WORTH = [0, 1, 1, 2, 3]
KING = [(f, r) for f in (-1, 0, 1) for r in (-1, 0, 1) if f or r]

PAWN_PAIR = {}
for p in range(96):
    for q in range(p + 1, 96):
        if p % 48 != q % 48 and abs(p % 8 - q % 8) <= 1:
            PAWN_PAIR[p, q] = len(PAWN_PAIR)


def seen(fen, black):
    """{square: (other side, kind)} as this side sees the board."""
    pieces = {}
    for r, row in enumerate(fen.split()[0].split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
                continue
            pieces[(7 - r) * 8 + f] = (int(c.islower() != black), "pnbrqk".index(c.lower()))
            f += 1
    king = next(s for s, p in pieces.items() if p == (0, 5))
    flip = (56 if black else 0) ^ (7 if king % 8 >= 4 else 0)
    return {s ^ flip: p for s, p in pieces.items()}


def reaches(board, square):
    side, kind = board[square]
    if kind == 0:
        up = -1 if side else 1
        return ap.walk([(-1, up), (1, up)], square, False)
    if kind == 5:
        return ap.walk(KING, square, False)
    return ap.walk(ap.STEPS[kind + 1], square, kind > 1, board)


def lean(fen, black):
    """Only the pieces, by king square and whether the other side has a queen, and the attack pairs."""
    board = seen(fen, black)
    king = next(s for s, p in board.items() if p == (0, 5))
    block = (king // 8 * 4 + king % 8) * 2 + ((1, 4) in board.values())
    rows = [(block * 11 + (5 if k == 5 else side * 6 + k)) * 64 + s for s, (side, k) in board.items()]
    return sorted(rows + [PAIRS // 2 + x for x in ap.inputs(fen, black)])


def inputs(fen, black, wide=False):
    board = seen(fen, black)
    rows = [PAIRS + x for x in ap.inputs(fen, black)]
    king = next(s for s, p in board.items() if p == (0, 5))
    count = [[sum(p == (side, k) for p in board.values()) for k in range(6)] for side in (0, 1)]
    other = count[1]
    group = 2 * (other[4] > 0) + (2 * other[3] + other[1] + other[2] >= 5)
    block = (king // 8 * 4 + king % 8) * 4 + group
    hits = {s: [] for s in board}
    for s in board:
        for t in reaches(board, s):
            if t in board:
                hits[t].append(board[s])
    for s, (side, kind) in board.items():
        plane = 5 if kind == 5 else side * 6 + kind
        rows.append((block * 11 + plane) * 64 + s)
        if kind == 5:
            continue
        attackers = [k for d, k in hits[s] if d != side]
        protected = any(d == side for d, _ in hits[s])
        cheaper = any(k < 5 and WORTH[k] < WORTH[kind] for k in attackers)
        same = any(k < 5 and WORTH[k] == WORTH[kind] for k in attackers)
        if cheaper or attackers and not protected:
            rows.append(VERDICTS + (side * 5 + kind) * 64 + s)
        elif same:
            rows.append(VERDICTS + ((2 + side) * 5 + kind) * 64 + s)
    pawns = sorted(side * 48 + s - 8 for s, (side, k) in board.items() if k == 0)
    rows += [PAWNS + PAWN_PAIR[p, q] for p in pawns for q in pawns if (p, q) in PAWN_PAIR]
    for p in pawns:
        side, rank, file = p // 48, p % 48 // 8, p % 8
        rivals = [(q % 48 // 8, q % 8) for q in pawns if q // 48 != side]
        if not any(abs(f - file) <= 1 and (r < rank if side else r > rank) for r, f in rivals):
            rows.append(PASSED + p)
    sign = [min(c[1], 2) + 3 * min(c[2], 2) + 9 * min(c[3], 2) + 27 * min(c[4], 1) for c in count]
    rows.append(MATERIAL + sign[0] * 54 + sign[1])
    rows.append(MATERIAL + 2916 + count[0][0] * 9 + count[1][0])
    bishops = [[s for s, p in board.items() if p == (side, 2)] for side in (0, 1)]
    if [len(b) for b in bishops] == [1, 1]:
        a, b = (sum(divmod(b[0], 8)) % 2 for b in bishops)
        if a != b:
            rows.append(MATERIAL + 2997)
    if wide:
        rows += [ROWS + x for x in behind.inputs(board)]
    return sorted(rows)


if __name__ == "__main__":
    fens, engine = (open(p).read().splitlines() for p in sys.argv[1:3])
    assert len(fens) == len(engine) and len(PAWN_PAIR) == PASSED - PAWNS
    for fen, line in zip(fens, engine):
        see = lean if sys.argv[3:] == ["lean"] else lambda f, b: inputs(f, b, len(sys.argv) > 3)
        ours = [see(fen.split("|")[0], black) for black in (False, True)]
        assert ours == [[int(n) for n in side.split()] for side in line.split(";")], fen
    print(f"{sys.argv[3] if len(sys.argv) > 3 else 'v5'} inputs, {len(fens)} positions alike")
