"""Where a training step of the big network spends its time. big_time.py RECORDS.bin [BATCH]"""
import os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T, pairs as P
T.NOVA, T.NOVA_L2, d, B = True, 32, "cuda", int(sys.argv[2]) if len(sys.argv) > 2 else 65536
T.big()
rec = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8, count=32 * B).reshape(-1, 32)).to(d)
kings, net = torch.arange(32, device=d), T.Nova(1024, list(range(32))).to(d)
opt = torch.optim.Adam(net.parameters(), fused=True)


def clock(name, f, n=8):
    f(); torch.cuda.synchronize(); t = time.time()
    for _ in range(n):
        out = f()
    torch.cuda.synchronize()
    print(f"{name:34} {(time.time() - t) / n * 1000:7.1f} ms", flush=True)
    return out


sq = clock("records to squares", lambda: T.squares_of(rec.long())[:3])
clock("pieces (decode)", lambda: T.decode(rec, kings, net.rows))
touch = clock("contacts", lambda: P.contacts(sq[0], sq[1]))
clock("verdicts", lambda: P.verdicts(sq[0], sq[1], touch))
clock("all but the pieces", lambda: P.all_inputs(*sq))
rows, places = clock("all rows, in order", lambda: T.rows_of(rec, kings))
print(f"{len(rows) / B / 2:.1f} rows a side")
table = torch.randn(150210, 1024, device=d, requires_grad=True)
out = clock("lookup", lambda: T.RowSum.apply(table, rows, places, 2 * B))
g = torch.ones_like(out)
clock("lookup and way back", lambda: torch.autograd.grad(T.RowSum.apply(table, rows, places, 2 * B), table, g))
clock("whole step without changing weights", lambda: (net.zero_grad(set_to_none=True), T.loss_of(net, rec, kings, train=True).backward()))
clock("changing weights", lambda: (opt.step(), net.clamp_weights()))
