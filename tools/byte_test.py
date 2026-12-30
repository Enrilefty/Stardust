"""What storing the piece rows in one byte costs: the held-out loss of a trained king-bucket network (SDNNUE03)
with its rows as they are, limited to a byte, and as a two-byte shared row plus a one-byte correction.

    byte_test.py NETWORK RECORDS.bin [N]"""
import os, sys
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T
n = int(sys.argv[3]) if len(sys.argv) > 3 else 100000
rec = torch.from_numpy(np.fromfile(sys.argv[2], dtype=np.uint8).reshape(-1, 32)[:n].copy())
net = T.Net(1024, T.KING_LAYOUT); T.load_network(net, sys.argv[1])
kings = torch.tensor(T.KING_LAYOUT)
exact = None


def scores():
    with torch.no_grad():
        return torch.cat([net(*T.decode(r, kings, net.rows)[:5])[0] for r in rec[:20000].split(4096)]) * 400


loss = lambda: sum(T.loss_of(net, r, kings).item() * len(r) for r in rec.split(4096)) / len(rec)
with torch.no_grad():
    w = net.merged().clone(); net.factor.zero_()
    def put(name, v):
        global exact
        net.ft[:-1] = v
        x = scores()
        exact = x if exact is None else exact
        near = exact.abs() < 600
        print(f"{name:44} loss {loss():.6f}, scores off by {(x - exact)[near].square().mean().sqrt():.1f} (rms, centipawns)", flush=True)
    put("as trained", w)
    byte = 127 / 255
    put("one byte, steps of 1/255", w.clamp(-byte, byte))
    for shift in (1, 2, 3):
        step = (1 << shift) / 255
        put(f"one byte, steps of {1 << shift}/255", (w / step).round().clamp(-127, 127) * step)
    b = w.view(-1, 768, 1024); mid = (b.amax(0) + b.amin(0)) / 2
    put("shared two bytes + one byte, 1/255", (mid + (b - mid).clamp(-byte, byte)).flatten(0, 1))
