"""The attack inputs of src/pairs.rs, written a second time from its description.

Compares both on the positions of a file:
    stardust attack-pairs-list --positions FENS > LIST
    python3 scripts/attack_pairs.py FENS LIST
"""
import sys

KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
DIAGONAL = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
STRAIGHT = [(1, 0), (-1, 0), (0, 1), (0, -1)]
STEPS = {2: KNIGHT, 3: DIAGONAL, 4: STRAIGHT, 5: DIAGONAL + STRAIGHT}


def walk(steps, square, far, stop=()):
    found = []
    for df, dr in steps:
        f, r = square % 8 + df, square // 8 + dr
        while 0 <= f < 8 and 0 <= r < 8:
            found.append(r * 8 + f)
            if not far or found[-1] in stop:
                break
            f, r = f + df, r + dr
    return sorted(found)


def reach(kind, square):
    """Kinds: 0 pawn up, 1 pawn down, 2 to 5 knight to queen, 6 to 9 to higher squares only."""
    if kind < 2:
        steps = [(-1, 1 - 2 * kind), (1, 1 - 2 * kind)]
        return walk(steps, square, False) if 8 <= square < 56 else []
    k = kind if kind < 6 else kind - 4
    return [t for t in walk(STEPS[k], square, k > 2) if kind < 6 or t > square]


REACH = [[reach(k, s) for s in range(64)] for k in range(10)]


def rule(attacker, target):
    """The reach used by a pair of pieces (side * 5 + kind), None if the other piece says it."""
    side, kind, other = attacker // 5, attacker % 5, target % 5
    friends = side == target // 5
    if kind == other and not friends and side == 1:
        return None
    if kind == other and friends and kind:
        return 5 + kind
    if kind == 4 and other in (2, 3):
        return {3: 3, 2: 4}[other]
    return side if kind == 0 else 1 + kind


NUMBER, ROWS = {}, 0
for a in range(10):
    for b in range(10):
        if (k := rule(a, b)) is not None:
            for start in range(64):
                for end in REACH[k][start]:
                    NUMBER[a, start, b, end] = ROWS
                    ROWS += 1


def inputs(fen, black):
    pieces, king = {}, [0, 0]
    for r, row in enumerate(fen.split()[0].split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
                continue
            kind, dark = "pnbrqk".index(c.lower()), c.islower()
            pieces[(7 - r) * 8 + f] = (dark, kind)
            if kind == 5:
                king[dark] = (7 - r) * 8 + f
            f += 1
    flip = (56 if black else 0) ^ (7 if king[black] % 8 >= 4 else 0)
    found = []
    for start, (dark, kind) in pieces.items():
        if kind == 5:
            continue
        steps = STEPS[kind + 1] if kind else [(-1, -1 if dark else 1), (1, -1 if dark else 1)]
        for end in walk(steps, start, kind > 1, pieces):
            if end in pieces and pieces[end][1] != 5:
                other = pieces[end]
                a, b = (dark != black) * 5 + kind, (other[0] != black) * 5 + other[1]
                n = NUMBER.get((a, start ^ flip, b, end ^ flip))
                if n is not None:
                    found.append(n)
    return sorted(found)


if __name__ == "__main__":
    fens, engine = (open(p).read().splitlines() for p in sys.argv[1:3])
    assert len(fens) == len(engine)
    for fen, line in zip(fens, engine):
        ours = [inputs(fen.split("|")[0], black) for black in (False, True)]
        assert ours == [[int(n) for n in side.split()] for side in line.split(";")], fen
    print(f"{ROWS} inputs, {len(fens)} positions alike")
