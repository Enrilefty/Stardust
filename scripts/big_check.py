"""The inputs of --kings squares, compared with a slow second version, piece by piece, on random records.

    big_check.py RECORDS.bin [N]"""
import os, sys
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

T.NOVA = True
T.big()
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
data = np.fromfile(sys.argv[1], dtype=np.uint8).reshape(-1, 32)
data = data[np.random.default_rng(2).permutation(len(data))[:n]]
rows = 32 * T.CLASSES * T.FEATURES
own_b, opp_b, own, opp, bucket, _, _ = T.decode(torch.from_numpy(data.copy()), torch.arange(32), rows)
for i, r in enumerate(data):
    bits, flip = int.from_bytes(bytes(r[:8]), "little"), int(r[24])
    squares = [s for s in range(64) if bits >> s & 1]
    board = {s: r[8 + k // 2] >> 4 * (k % 2) & 15 for k, s in enumerate(squares)}
    for got_b, got, view in ((own_b, own, 0), (opp_b, opp, 1)):
        see = {s ^ (flip if view else 0): (int(p) + 6 * view) % 12 for s, p in board.items()}
        king = next(s for s, p in see.items() if p == 5)
        assert king % 8 < 4
        count = [sum(p == 6 + k for p in see.values()) for k in range(6)]
        group = 2 * (count[4] > 0) + (2 * count[3] + count[1] + count[2] >= 5)
        base = sorted(min(p, 5) * 64 + s if p in (5, 11) else p * 64 + s for s, p in see.items())
        block = (king // 8 * 4 + king % 8) * T.CLASSES + group
        assert base == sorted(x for x in got[i].tolist() if x < T.FEATURES), i
        assert [block * T.FEATURES + x for x in base] == sorted(x for x in got_b[i].tolist() if x < rows), i
    mine, theirs = (any(p == q for p in board.values()) for q in (4, 10))
    assert bucket[i] == min(max(len(board) - 2, 0), 31) // 4 + 8 * mine + 16 * theirs
print(f"{rows} rows: {n} positions alike from both sides")
