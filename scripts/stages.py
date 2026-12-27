"""Held-out error of networks by game stage and by how balanced the position is.

    python3 scripts/stages.py POSITIONS.bin NET.nnue...

One average hides where a network is better: easy endgames can outweigh the middlegames that decide games.
"""
import os, sys
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

rec = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8).reshape(-1, 32).copy())[:50000]
count = np.unpackbits(rec[:, :8].numpy(), axis=1).sum(1)
rows = {}
for path in sys.argv[2:]:
    data = open(path, "rb").read()
    T.NOVA = data[:8] == b"SDNNUE05"
    kings = list(data[12:44])
    hidden = int.from_bytes(data[8:12], "little")
    net = T.Nova(hidden, kings, data[47]) if T.NOVA else T.Net(hidden, kings)
    (T.load_nova if T.NOVA else T.load_network)(net, path)
    out = []
    with torch.no_grad():
        for part in rec.split(5000):
            own_b, opp_b, own, opp, bucket, score, result = T.decode(part, torch.tensor(kings), net.rows)
            out.append(torch.stack([*net(own_b, opp_b, own, opp, bucket), score, result]).numpy())
    rows[os.path.basename(path)] = np.concatenate(out, 1)
sig = lambda v: 1 / (1 + np.exp(-v))
score, result = next(iter(rows.values()))[2:]
target = (1 - T.RESULT_WEIGHT) * sig(score) + T.RESULT_WEIGHT * result
cp = np.abs(score) * 400
groups = [("all", count > 0)] + [(f"{a}-{b} pieces", (count >= a) & (count <= b)) for a, b in ((2, 8), (9, 14), (15, 20), (21, 26), (27, 32))]
groups += [(f"|label| {a}-{b}", (cp >= a) & (cp < b)) for a, b in ((0, 20), (20, 60), (60, 150), (150, 400), (400, 10**6))]
print(f"{'':16}{'share':>7}" + "".join(f"{n[:22]:>30}" for n in rows))
print(f"{'':23}" + "".join(f"{'error x1e5':>12}{'cp miss':>9}{'slope':>9}" for _ in rows))
for name, pick in groups:
    line = f"{name:16}{pick.mean():7.1%}"
    for x, u, _, _ in rows.values():
        miss = np.abs(x - score)[pick] * 400
        near = pick & (np.abs(score) < 1.5)
        slope = np.polyfit(score[near], x[near], 1)[0] if near.sum() > 50 else float("nan")
        line += f"{1e5 * ((sig(x) - target)[pick] ** 2).mean():12.0f}{np.median(miss):9.1f}{slope:9.2f}"
    print(line)
