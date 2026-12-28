"""Attack pairs (src/pairs.rs) computed on the graphics card while training, so that the data files stay as they are.

    python3 kaggle/pairs.py RECORDS.bin [N]      checks them against scripts/attack_pairs.py, the reference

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


if __name__ == "__main__":
    import numpy as np
    import train_gpu as T
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    data = np.fromfile(sys.argv[1], dtype=np.uint8).reshape(-1, T.RECORD)
    data = data[np.random.default_rng(1).permutation(len(data))[:n]]
    piece, empty, flip = T.squares_of(torch.from_numpy(data.copy()).long())[:3]
    got = attack_pairs(piece, empty, flip)
    longest = total = 0
    for i in range(n):
        rows = []
        for r in range(7, -1, -1):
            rows.append("".join("1" if empty[i, r * 8 + f] else "PNBRQKpnbrqk"[piece[i, r * 8 + f]] for f in range(8)))
        fen = "/".join(rows)
        for other in (False, True):
            numbers, starts = got[other]
            end = starts[i + 1] if i + 1 < n else len(numbers)
            ours = sorted(numbers[starts[i]:end].tolist())
            assert ours == reference.inputs(fen, other), (i, other, fen)
            longest, total = max(longest, len(ours)), total + len(ours)
    print(f"{ROWS} inputs; {n} positions alike from both sides; {total / n / 2:.1f} on per side, at most {longest}")
