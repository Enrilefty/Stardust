"""Attack pairs (src/pairs.rs) computed on the graphics card while training, so that the data files stay as they are.

    python3 kaggle/pairs.py RECORDS.bin [N]      checks every input against scripts/inputs.py, the reference

Every piece looks along eight lines to the first piece it meets, and to its eight knight's jumps. A table
over (attacker, from, target, to) knows which of those are inputs and their numbers, so no rule is
written twice: it is filled from the reference."""
import os, sys
import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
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


# Every input of src/inputs.rs besides the pieces themselves (scripts/inputs.py is the reference).
PIECES, VERDICTS, PAWNS, PASSED, MATERIAL, ALL = 90112, 144348, 145628, 147116, 147212, 150210
KING = [(f, r) for f in (-1, 0, 1) for r in (-1, 0, 1) if f or r]
_more = {}


def more_tables(device):
    if device not in _more:
        reach = torch.zeros(12, 65, 65, dtype=torch.bool)  # what a piece attacks if nothing is in between
        for p in range(12):
            for s in range(64):
                k, up = p % 6, 1 if p < 6 else -1
                steps = [(-1, up), (1, up)] if k == 0 else KING if k == 5 else reference.STEPS[k + 1]
                for t in reference.walk(steps, s, 2 <= k <= 4):
                    reach[p, s, t] = True
        pair, stops = torch.full((97, 97), ALL), torch.zeros(97, 97, dtype=torch.bool)
        number = 0
        for p in range(96):
            for q in range(96):
                if p < q and p % 48 != q % 48 and abs(p % 8 - q % 8) <= 1:
                    pair[p, q] = PAWNS + number
                    number += 1
                ahead = q % 48 // 8 < p % 48 // 8 if p >= 48 else q % 48 // 8 > p % 48 // 8
                stops[p, q] = p // 48 != q // 48 and abs(p % 8 - q % 8) <= 1 and ahead
        assert PAWNS + number == PASSED
        _more[device] = reach.to(device), pair.to(device), stops.to(device), torch.tensor([0, 1, 1, 2, 3, 9], device=device)
    return _more[device]


def verdicts(piece, empty):
    """[B, 64]: 1 where the piece is lost, 2 where its exchange is even, else 0. The same from both sides."""
    reach, _, _, worth = more_tables(piece.device)
    _, lines, jumps = tables(piece.device)
    board = torch.cat([piece.masked_fill(empty, 12), torch.full_like(piece[:, :1], 12)], 1)
    row, start = (~empty).nonzero(as_tuple=True)
    line = lines[start]
    first = (board[row.view(-1, 1, 1), line] != 12).to(torch.uint8).argmax(2, keepdim=True)
    ends = torch.cat([line.gather(2, first).squeeze(2), jumps[start]], 1)
    target, attacker = board[row.unsqueeze(1), ends], board[row, start].unsqueeze(1).expand(-1, 16)
    hits = (target != 12) & reach[attacker, start.unsqueeze(1), ends]
    at = (row.unsqueeze(1) * 64 + ends)[hits]
    target, attacker = target[hits], attacker[hits]
    foe = (attacker >= 6) != (target >= 6)
    a, t = worth[attacker % 6], worth[target % 6]  # a king is worth 9 here: never cheaper than its target, nor equal to it

    def some(which):
        found = torch.zeros(len(piece) * 64, dtype=torch.bool, device=piece.device)
        found[at[which]] = True
        return found.view(-1, 64)

    lost = some(foe & (a < t)) | some(foe) & ~some(~foe)
    even = some(foe & (a == t)) & ~lost
    return (lost.long() + 2 * even.long()).masked_fill(empty | (piece % 6 == 5), 0)


def all_inputs(piece, empty, flip, with_verdicts=True):
    """Everything but the pieces, for both sides at once: (rows, positions), the second side's positions after the first's."""
    size, device = len(piece), piece.device
    _, pair, stops, _ = more_tables(device)
    rows, places = [], []

    def add(r, p):
        rows.append(r.long())
        places.append(p)

    judged = verdicts(piece, empty) if with_verdicts else None
    if with_verdicts:
        jr, js = judged.nonzero(as_tuple=True)
        jv, jp = judged[jr, js] - 1, piece[jr, js]
    pr, ps = ((piece % 6 == 0) & ~empty).nonzero(as_tuple=True)
    nth = torch.arange(len(pr), device=device)
    starts = torch.bincount(pr, minlength=size).cumsum(0)
    nth = nth - (starts - torch.bincount(pr, minlength=size))[pr]
    count = torch.stack([((piece == k) & ~empty).sum(1) for k in range(12)], 1)
    dark = (torch.arange(64, device=device) // 8 + torch.arange(64, device=device) % 8) % 2
    shade = lambda k: (((piece == k) & ~empty) * dark).sum(1)  # with one bishop: the colour of its square
    opposite = (count[:, 2] == 1) & (count[:, 8] == 1) & (shade(2) != shade(8))
    capped = lambda s: (count[:, s + 1].clamp(max=2) + 3 * count[:, s + 2].clamp(max=2) + 9 * count[:, s + 3].clamp(max=2)
                        + 27 * count[:, s + 4].clamp(max=1))
    for other, (numbers, begin) in enumerate(attack_pairs(piece, empty, flip)):
        here = other * size
        per = torch.diff(torch.cat([begin, begin.new_tensor([len(numbers)])]))
        add(numbers + PIECES, here + torch.repeat_interleave(torch.arange(size, device=device), per, output_size=len(numbers)))
        turn = lambda r: flip[r, 0] if other else 0
        if with_verdicts:
            side = ((jp >= 6) != bool(other)).long()
            add(VERDICTS + ((jv * 2 + side) * 5 + jp % 6) * 64 + (js ^ turn(jr)), here + jr)
        pawns = torch.full((size, 16), 96, device=device)
        pawns[pr, nth] = ((piece[pr, ps] >= 6) != bool(other)).long() * 48 + (ps ^ turn(pr)) - 8
        x, y = pawns.unsqueeze(2), pawns.unsqueeze(1)
        found = pair[x, y]
        r, i, j = (found != ALL).nonzero(as_tuple=True)
        add(found[r, i, j], here + r)
        r, i = ((pawns != 96) & ~stops[x, y].any(2)).nonzero(as_tuple=True)
        add(PASSED + pawns[r, i], here + r)
        me, foe = (6, 0) if other else (0, 6)
        every = here + torch.arange(size, device=device)
        add(MATERIAL + capped(me) * 54 + capped(foe), every)
        add(MATERIAL + 2916 + count[:, me] * 9 + count[:, foe], every)
        add(torch.full((int(opposite.sum()),), MATERIAL + 2997, device=device), here + opposite.nonzero().squeeze(1))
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
    got = {v: [[] for _ in range(2 * n)] for v in (True, False)}
    for v in got:
        for rows, places in (T.rows_of(data.to(dev), torch.arange(32, device=dev), v),):
            for r, p in zip(rows.tolist(), places.tolist()):
                got[v][p].append(r)
    total = longest = 0
    for i in range(n):
        fen = "/".join("".join("1" if empty[i, r * 8 + f] else "PNBRQKpnbrqk"[piece[i, r * 8 + f]] for f in range(8)) for r in range(7, -1, -1))
        for other in (0, 1):
            want = second.inputs(fen, bool(other))
            assert sorted(got[True][other * n + i]) == want, (i, other, fen)
            assert sorted(got[False][other * n + i]) == [r for r in want if not VERDICTS <= r < PAWNS], (i, other, fen)
            total, longest = total + len(want), max(longest, len(want))
    print(f"{ALL} rows; {n} positions alike from both sides, with and without verdicts; {total / n / 2:.1f} on a side, at most {longest}")
