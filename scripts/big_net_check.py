"""The big network: lookups and gradients against plain ones, and the file against the network it came from.

    big_net_check.py RECORDS.bin"""
import os, sys, tempfile
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

T.NOVA, T.NOVA_L2 = True, 32
T.big()
rec = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8, count=32 * 1024).reshape(-1, 32))
kings, h = torch.arange(32), 64
torch.manual_seed(1)


def make(verdicts=True):
    net = T.Nova(h, list(range(32)), verdicts=verdicts)
    with torch.no_grad():
        net.ft[:-1].normal_(0, 0.1); net.rest.normal_(0, 0.05)
        if not verdicts:
            net.rest[144348 - 90112 : 145628 - 90112] = 0
    net.clamp_weights()
    return net


net = make()
rows, places = T.rows_of(rec, kings)
weight = torch.randn(150210, h, dtype=torch.float64, requires_grad=True)
want = torch.zeros(2048, h, dtype=torch.float64).index_add(0, places, weight[rows])
got = T.RowSum.apply(weight, rows, places, 2048)
a, = torch.autograd.grad(want.pow(3).sum(), weight, retain_graph=True)
b, = torch.autograd.grad(got.pow(3).sum(), weight)
print(f"lookups differ by {(want - got).abs().max().item():.1e}, gradients by {(a - b).abs().max().item():.1e} of {a.abs().max().item():.1e}")
for verdicts in (True, False):
    net = make(verdicts)
    T.loss_of(net, rec, kings, train=True).backward()
    dead = [n for n, p in net.named_parameters() if p.grad is None or not p.grad.any()]
    v = net.rest.grad[144348 - 90112 : 145628 - 90112].abs().sum().item()
    out = lambda n: n(*T.decode(rec, kings, n.rows)[:5], T.rows_of(rec, kings, n.verdicts))
    with tempfile.TemporaryDirectory() as d, torch.no_grad():
        T.save(net, d + "/a.nnue")
        size, back = os.path.getsize(d + "/a.nnue"), T.Nova(h, list(range(32)), verdicts=verdicts)
        T.load_big(back, d + "/a.nnue")
        T.save(back, d + "/b.nnue")
        same = open(d + "/a.nnue", "rb").read() == open(d + "/b.nnue", "rb").read()
        x, y = out(net), out(back)
    print(f"verdicts {verdicts}: parts that learn nothing {dead}, verdict gradient {v:.1e}; file {size:,} bytes, saved again alike {same}, "
          f"score differs by {(x[0] - y[0]).abs().mean().item() * 400:.2f} centipawns of {x[0].abs().mean().item() * 400:.0f}")
