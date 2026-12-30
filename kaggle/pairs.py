"""Attack pairs (src/pairs.rs) computed on the graphics card while training, so that the data files stay as they are.

    python3 kaggle/pairs.py RECORDS.bin [N]      checks every input against tools/inputs.py, the reference

Every piece looks along eight lines to the first piece it meets, and to its eight knight's jumps. A table
over (attacker, from, target, to) knows which of those are inputs and their numbers, so no rule is
written twice: it is filled from the reference."""
import os, sys
import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import attack_pairs as reference

ROWS = reference.ROWS
LINES = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
_tables = {}


def tables(device):
    if device not in _tables:
        number = torch.full((10, 64, 10, 64), ROWS, dtype=torch.int32)
        at = torch.tensor(list(reference.NUMBER.keys()))
        number[at[:, 0], at[:, 1], at[:, 2], at[:, 3]] = torch.tensor(list(reference.NUMBER.values()), dtype=torch.int32)
        # The squares on each line from a square, nearest first; 64 is off the board, always empty.
        lines, jumps = torch.full((65, 8, 7), 64), torch.full((65, 8), 64)
        for s in range(64):
            for k, step in enumerate(LINES):
                for i, t in enumerate(sorted(reference.walk([step], s, True), key=lambda t: abs(t - s))):
                    lines[s, k, i] = t
            for k, step in enumerate(reference.KNIGHT):
                for t in reference.walk([step], s, False):
                    jumps[s, k] = t
        _tables[device] = number.flatten().to(device), lines.to(device), jumps.to(device)
    return _tables[device]


def attack_pairs(piece, empty, flip):
    """The attack inputs of both sides as (numbers, starts) for `embedding_bag`, first the side the records are
    seen from. `piece` [B, 64] holds 0 to 5 for its pieces and 6 to 11 for the other side's, `flip` [B, 1]
    turns a square into the other side's view. The lists have no fixed length, so none can overflow."""
    number, lines, jumps = tables(piece.device)
    board = torch.cat([piece.masked_fill(empty, 12), torch.full_like(piece[:, :1], 12)], 1)  # square 64: empty
    acts = ~empty & (piece % 6 != 5)  # kings neither attack nor are attacked here
    row, start = acts.nonzero(as_tuple=True)
    line = lines[start]  # [pieces, 8, 7]
    met = board[row.view(-1, 1, 1), line] != 12
    first = met.to(torch.uint8).argmax(2, keepdim=True)  # the first piece on each line, or an empty square if none
    ends = torch.cat([line.gather(2, first).squeeze(2), jumps[start]], 1)  # [pieces, 16]
    target = board[row.unsqueeze(1), ends]
    real = (target != 12) & (target % 6 != 5)
    which, k = real.nonzero(as_tuple=True)
    row, start, end, target = row[which], start[which], ends[which, k], target[which, k]
    attacker = board[row, start]
    out = []
    for other in (False, True):
        side = lambda p: p % 6 + 5 * ((p >= 6) != other).long()
        turn = flip[row, 0] if other else 0
        n = number[((side(attacker) * 64 + (start ^ turn)) * 10 + side(target)) * 64 + (end ^ turn)]
        keep = n < ROWS
        counts = torch.zeros(len(piece), dtype=torch.long, device=piece.device).index_add_(0, row[keep], torch.ones_like(row[keep]))
        out.append((n[keep], torch.cumsum(counts, 0) - counts))  # `row` is in order, so each list is in one piece
    return out


# Every input of src/inputs.rs besides the pieces themselves (tools/inputs.py is the reference).
PIECES, VERDICTS, PAWNS, PASSED, MATERIAL, ALL = 90112, 144348, 145628, 147116, 147212, 150210
WIDE = ALL + 49840  # with the rows of src/behind.rs (tools/behind.py is the reference)
LEAN_PIECES = PIECES // 2  # a lean network has two classes of material instead of four, and besides the pieces only the pairs
LEAN = LEAN_PIECES + ROWS
KING = [(f, r) for f in (-1, 0, 1) for r in (-1, 0, 1) if f or r]
_more = {}


def bit(square):
    return -(1 << 63) if square == 63 else 1 << square


def more_tables(device):
    if device not in _more:
        reach = torch.zeros(12, 64, 64, dtype=torch.bool)  # what a piece attacks if nothing is in between
        for p in range(12):
            for s in range(64):
                k, up = p % 6, 1 if p < 6 else -1
                steps = [(-1, up), (1, up)] if k == 0 else KING if k == 5 else reference.STEPS[k + 1]
                for t in reference.walk(steps, s, 2 <= k <= 4):
                    reach[p, s, t] = True
        pair = torch.full((97, 97), ALL, dtype=torch.int32)
        number = 0
        for p in range(96):
            for q in range(p + 1, 96):
                if p % 48 != q % 48 and abs(p % 8 - q % 8) <= 1:
                    pair[p, q] = pair[q, p] = PAWNS + number
                    number += 1
        assert PAWNS + number == PASSED
        # Bitboards: the squares on a line from a square, and those ahead of a pawn that stop it from being passed.
        rays, ahead = torch.zeros(64, 8, dtype=torch.long), torch.zeros(2, 64, dtype=torch.long)
        for s in range(64):
            for d, step in enumerate(LINES):
                rays[s, d] = sum(bit(t) for t in reference.walk([step], s, True))
            for side in (0, 1):
                ahead[side, s] = sum(bit(t) for t in range(64) if abs(t % 8 - s % 8) <= 1 and (t // 8 < s // 8 if side else t // 8 > s // 8))
        up = torch.tensor([8 * r + f > 0 for f, r in LINES])  # the nearest piece is the lowest bit, or else the highest
        jumps = torch.full((64, 8), -1)
        for s in range(64):
            for d, step in enumerate(reference.KNIGHT):
                for t in reference.walk([step], s, False):
                    jumps[s, d] = t
        i, j = torch.triu_indices(16, 16, 1)
        import behind

        assert ALL + behind.ROWS == WIDE
        beyond = torch.full((12, 64, 12, 64), WIDE, dtype=torch.int32)
        at = torch.tensor(list(behind.NUMBER.keys()))
        beyond[at[:, 0], at[:, 1], at[:, 2], at[:, 3]] = ALL + torch.tensor(list(behind.NUMBER.values()), dtype=torch.int32)
        _more[device] = {k: v.to(device) for k, v in dict(
            reach=reach.flatten(), pair=pair.flatten(), rays=rays, ahead=ahead, up=up, jumps=jumps, beyond=beyond.flatten(), i=i, j=j,
            slides=torch.tensor([[k in (2, 4) and f * r != 0 or k in (3, 4) and f * r == 0 for f, r in LINES] for k in range(6)]),
            bits=torch.tensor([bit(s) for s in range(64)]), worth=torch.tensor([0, 1, 1, 2, 3, 9], dtype=torch.int8)).items()}
    return _more[device]


def contacts(piece, empty, behind=False):
    """Every attack or protection on the board, kings included, as (position, from, to). With `behind` also the
    second pieces on the lines of bishops, rooks and queens."""
    t = more_tables(piece.device)
    full = ((~empty) * t["bits"]).sum(1)
    row, start = ((piece % 6 != 1) & ~empty).nonzero(as_tuple=True)
    line = t["rays"][start] & full[row].unsqueeze(1)

    def nearest(line):
        line = torch.where(t["up"], line & -line, line)  # at most 7 bits, so the exponent of a double is exact
        # The highest square alone is the sign bit; with other bits set below it, its line runs down from it.
        return torch.where(line < 0, 63, torch.frexp(line.double().abs())[1].long() - 1)

    end = nearest(line)
    second = None
    if behind:
        kind = piece[row, start] % 6
        ways = t["slides"][kind]
        left = torch.where(ways & (line != 0), line & ~t["bits"][end.clamp(min=0)], 0)
        n, d = (left != 0).nonzero(as_tuple=True)
        second = row[n], start[n], nearest(left)[n, d]
    n, d = (line != 0).nonzero(as_tuple=True)
    row, start, end = row[n], start[n], end[n, d]
    keep = t["reach"][(piece[row, start] * 64 + start) * 64 + end]
    r, s = ((piece % 6 == 1) & ~empty).nonzero(as_tuple=True)
    e = t["jumps"][s]
    hit = (e >= 0) & ~empty[r.unsqueeze(1), e.clamp(min=0)]
    n, d = hit.nonzero(as_tuple=True)
    touch = torch.cat([row[keep], r[n]]), torch.cat([start[keep], s[n]]), torch.cat([end[keep], e[n, d]])
    return (touch, second) if behind else touch


def verdicts(piece, empty, touch):
    """[B, 64]: 1 where the piece is lost, 2 where its exchange is even, else 0. The same from both sides."""
    worth = more_tables(piece.device)["worth"]
    row, start, end = touch
    at, attacker, target = row * 64 + end, piece[row, start], piece[row, end]
    foe = (attacker >= 6) != (target >= 6)
    a, t = worth[attacker % 6], worth[target % 6]  # a king is worth 9 here: never cheaper than its target, nor equal to it
    # One number a contact, the bits of one kind of contact each; a square then needs to know which bits occur.
    kinds = torch.stack([foe & (a < t), foe, ~foe, foe & (a == t)])
    found = torch.zeros(4, len(piece) * 64, dtype=torch.int32, device=piece.device).index_add_(1, at, kinds.int()) > 0
    lost = found[0] | found[1] & ~found[2]
    even = found[3] & ~lost
    return (lost.long() + 2 * even.long()).view(-1, 64).masked_fill(empty | (piece % 6 == 5), 0)


def all_inputs(piece, empty, flip, with_verdicts=True, wide=False, lean=False):
    """Everything but the pieces, for both sides at once: (rows, positions), the second side's positions after the first's."""
    size, device = len(piece), piece.device
    t, number = more_tables(device), tables(device)[0]
    rows, places = [], []

    def add(r, p):
        rows.append(r.long())
        places.append(p)

    touch = contacts(piece, empty, wide)
    if wide:
        touch, second = touch
        crowned = piece[touch[0], touch[1]] % 6 == 5
        second = [torch.cat([a, b[crowned]]) for a, b in zip(second, touch)]
        wr, ws, we = second
        wa, wt = piece[wr, ws], piece[wr, we]
    if with_verdicts and not lean:
        judged = verdicts(piece, empty, touch)
        jr, js = judged.nonzero(as_tuple=True)
        jv, jp = judged[jr, js] - 1, piece[jr, js]
    row, start, end = touch
    attacker, target = piece[row, start], piece[row, end]
    real = (attacker % 6 != 5) & (target % 6 != 5)
    row, start, end, attacker, target = (x[real] for x in (row, start, end, attacker, target))
    if lean:
        for other in (0, 1):
            side = lambda p: p % 6 + 5 * ((p >= 6) != bool(other)).long()
            turned = flip[row, 0] if other else 0
            n = number[((side(attacker) * 64 + (start ^ turned)) * 10 + side(target)) * 64 + (end ^ turned)]
            known = n < ROWS
            add(n[known] + LEAN_PIECES, other * size + row[known])
        return torch.cat(rows), torch.cat(places)
    # Pawns: [B, 16], and all pairs of them found once for both sides, as neither the turn nor the order matters for that.
    own, foe = (((piece == k) & ~empty) for k in (0, 6))
    pr, ps = (own | foe).nonzero(as_tuple=True)
    pc = (piece[pr, ps] >= 6).long()
    each = torch.bincount(pr, minlength=size)
    nth = torch.arange(len(pr), device=device) - (each.cumsum(0) - each)[pr]
    pawns = torch.full((size, 16), 96, device=device)
    pawns[pr, nth] = pc * 48 + ps - 8
    first, second = pawns[:, t["i"]], pawns[:, t["j"]]
    near = t["pair"][first * 97 + second]
    qr, k = (near != ALL).nonzero(as_tuple=True)
    first, second, near = first[qr, k], second[qr, k], near[qr, k]
    boards = torch.stack([(x * t["bits"]).sum(1) for x in (own, foe)])
    free = boards[1 - pc, pr] & t["ahead"][pc, ps] == 0
    fr, fs, fc = pr[free], ps[free], pc[free]
    count = torch.stack([((piece == k) & ~empty).sum(1) for k in range(12)], 1)
    dark = (torch.arange(64, device=device) // 8 + torch.arange(64, device=device) % 8) % 2
    shade = lambda k: (((piece == k) & ~empty) * dark).sum(1)  # with one bishop: the colour of its square
    opposite = ((count[:, 2] == 1) & (count[:, 8] == 1) & (shade(2) != shade(8))).nonzero().squeeze(1)
    capped = lambda s: (count[:, s + 1].clamp(max=2) + 3 * count[:, s + 2].clamp(max=2) + 9 * count[:, s + 3].clamp(max=2)
                        + 27 * count[:, s + 4].clamp(max=1))
    for other in (0, 1):
        here = other * size
        turn = lambda r: flip[r, 0] if other else 0
        side = lambda p: p % 6 + 5 * ((p >= 6) != bool(other)).long()
        turned = turn(row)
        n = number[((side(attacker) * 64 + (start ^ turned)) * 10 + side(target)) * 64 + (end ^ turned)]
        known = n < ROWS
        add(n[known] + PIECES, here + row[known])
        if with_verdicts:
            whose = ((jp >= 6) != bool(other)).long()
            add(VERDICTS + ((jv * 2 + whose) * 5 + jp % 6) * 64 + (js ^ turn(jr)), here + jr)
        if wide:
            turned, swap = turn(wr), 6 * other
            n = t["beyond"][(((wa + swap) % 12 * 64 + (ws ^ turned)) * 12 + (wt + swap) % 12) * 64 + (we ^ turned)]
            known = n < WIDE
            add(n[known], here + wr[known])
        if other:  # the same pawns as the other side numbers them
            again = lambda p: ((p < 48).long() * 48) + (((p % 48 + 8) ^ turn(qr)) - 8)
            near = t["pair"][again(first) * 97 + again(second)]
        add(near, here + qr)
        add(PASSED + (fc ^ other) * 48 + (fs ^ turn(fr)) - 8, here + fr)
        me, them = (6, 0) if other else (0, 6)
        every = here + torch.arange(size, device=device)
        add(MATERIAL + capped(me) * 54 + capped(them), every)
        add(MATERIAL + 2916 + count[:, me] * 9 + count[:, them], every)
        add(torch.full_like(opposite, MATERIAL + 2997), here + opposite)
    return torch.cat(rows), torch.cat(places)


if __name__ == "__main__":
    import numpy as np
    import inputs as second
    import train_gpu as T
    assert second.ROWS == ALL
    T.NOVA = True
    T.big()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    data = np.fromfile(sys.argv[1], dtype=np.uint8).reshape(-1, T.RECORD)
    data = torch.from_numpy(data[np.random.default_rng(1).permutation(len(data))[:n]].copy())
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    piece, empty, flip = T.squares_of(data.long())[:3]
    got = {v: [[] for _ in range(2 * n)] for v in (True, False, "wide")}
    for v in got:
        for rows, places in (T.rows_of(data.to(dev), torch.arange(32, device=dev), bool(v), v == "wide"),):
            for r, p in zip(rows.tolist(), places.tolist()):
                got[v][p].append(r)
    total = longest = wide = most = 0
    for i in range(n):
        fen = "/".join("".join("1" if empty[i, r * 8 + f] else "PNBRQKpnbrqk"[piece[i, r * 8 + f]] for f in range(8)) for r in range(7, -1, -1))
        for other in (0, 1):
            want = second.inputs(fen, bool(other))
            assert sorted(got[True][other * n + i]) == want, (i, other, fen)
            assert sorted(got[False][other * n + i]) == [r for r in want if not VERDICTS <= r < PAWNS], (i, other, fen)
            both = second.inputs(fen, bool(other), True)
            assert sorted(got["wide"][other * n + i]) == both, (i, other, fen)
            wide, most = wide + len(both), max(most, len(both))
            total, longest = total + len(want), max(longest, len(want))
    T.big(True)
    rows, places = T.rows_of(data.to(dev), torch.arange(32, device=dev))
    slim = [[] for _ in range(2 * n)]
    for r, p in zip(rows.tolist(), places.tolist()):
        slim[p].append(r)
    for i in range(n):
        fen = "/".join("".join("1" if empty[i, r * 8 + f] else "PNBRQKpnbrqk"[piece[i, r * 8 + f]] for f in range(8)) for r in range(7, -1, -1))
        for other in (0, 1):
            assert sorted(slim[other * n + i]) == second.lean(fen, bool(other)), (i, other, fen)
    print(f"{LEAN} rows lean, {sum(map(len, slim)) / n / 2:.1f} on a side, alike; {ALL} rows; {n} positions alike from both sides, with and without verdicts; {total / n / 2:.1f} on a side, at most {longest}; "
          f"{WIDE} rows wide: {wide / n / 2:.1f}, at most {most}")
