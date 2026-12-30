"""Do the engine and the trainer give a v5 network file the same scores?

    verify_big.py ENGINE NETWORK RECORDS.bin [N]"""
import os, subprocess, sys
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

engine, path, n = sys.argv[1], sys.argv[2], int(sys.argv[4]) if len(sys.argv) > 4 else 1000
T.NOVA, T.NOVA_L2 = True, open(path, "rb").read(17)[16]
head = open(path, "rb").read(16)
rows = int.from_bytes(head[12:], "little")
wide, lean = rows > 150210, rows == 99292
T.big(lean)
data = np.fromfile(sys.argv[3], dtype=np.uint8).reshape(-1, 32)
data = torch.from_numpy(data[np.random.default_rng(3).permutation(len(data))[:n]].copy())
net, kings = T.Nova(int.from_bytes(head[8:12], "little"), list(range(32)), 32 if lean else 0, wide=wide), torch.arange(32)
T.load_big(net, path)
with torch.no_grad():
    out = [net(*T.decode(r, kings, net.rows)[:5], T.rows_of(r, kings, True, wide)) for r in data.split(500)]
    ours = torch.stack([torch.cat([o[i] for o in out]) for i in (0, 1)]).numpy() * T.SCALE
piece, empty, _ = T.squares_of(data.long())[:3]
fens = []
for i in range(n):
    text = "/".join("".join("1" if empty[i, r * 8 + f] else "PNBRQKpnbrqk"[piece[i, r * 8 + f]] for f in range(8)) for r in range(7, -1, -1))
    fens.append(text + " w - - 0 1")  # the side to move is always written as White: the network sees no difference
said = subprocess.run([engine, "nnue-eval", "--net", path], input="\n".join(fens) + "\n", capture_output=True, text=True)
theirs = np.array([l.split() for l in said.stdout.split("\n") if l and "error" not in l], dtype=float).T
assert theirs.shape == (2, n), (theirs.shape, said.stderr[-500:], said.stdout[:300])
off = abs(ours - theirs)
print(f"{n} positions: scores {abs(theirs[0]).mean():.0f} centipawns on average, off by {off[0].mean():.2f} on average, {off[0].max():.1f} at most; "
      f"expected error {theirs[1].mean():.0f}, off by {off[1].mean():.2f}, {off[1].max():.1f} at most")
sys.exit(int(off[0].mean() > 1 or off[1].mean() > 1))
