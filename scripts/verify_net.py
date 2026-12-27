"""Checks a hidden-layer network (SDNNUE05, 09, 10) before and after training: does the engine compute what
the trainer does, does every integer fit, do the neurons work, does storing it in small numbers cost anything?

    python3 scripts/verify_net.py ENGINE NET.nnue FENS.txt DATA.bin [CHECKPOINT.pt]

FENS.txt has one `m fen`, `q fen` or `fen` a line, DATA.bin positions the network never trained on.
Ends with PASSED or FAILED and the reasons. No GPU needed."""
import os, struct, subprocess, sys
import numpy as np, torch
sys.path.insert(0, "kaggle")
import train_gpu as T

engine, path, fens, data = sys.argv[1:5]
bad = []
def check(ok, text):
    print(("ok    " if ok else "WRONG ") + text)
    if not ok: bad.append(text)

raw = open(path, "rb").read()
h, kings, last = struct.unpack("<I", raw[8:12])[0], list(raw[12:44]), raw[47]
counts = raw[:8] in (b"SDNNUE11", b"SDNNUE12")
mid = raw[51] if raw[:8] in (b"SDNNUE12", b"SDNNUE13") else -1
deep = counts or raw[:8] in (b"SDNNUE10", b"SDNNUE13")
clash, l4 = (last, 0) if deep or raw[:8] == b"SDNNUE09" else (0, last)
blocks, panels, pool = (raw[48], max(raw[49], 1), max(raw[50], 1)) if deep else (0, 1, 1)
T.NOVA, T.NOVA_L2, T.NOVA_L3 = True, raw[45], raw[46]
torch.set_num_threads(int(os.environ.get("VERIFY_THREADS", 1)))
net = T.Nova(h, kings, l4, clash, blocks, 3 if counts else 0, panels, pool, mid); T.load_nova(net, path)
print(f"{h} neurons a side, {max(kings) + 1} king buckets, L2 {T.NOVA_L2}, L3 {T.NOVA_L3}, L4 {l4}, {blocks} blocks, products across the sides: {("none", "added", "half")[clash]}, {panels} panels, {pool} products to an input, {"no middle stage" if mid < 0 else f"64 in the middle with {mid} blocks"}, {len(raw) / 1e6:.2f} MB")
K = torch.tensor(kings)

# 1. The same number from both programs, on every sample position (records as the engine writes them).
lines = [l.strip() for l in open(fens) if l.strip()]
lines = [l[2:] if l[:2] in ("m ", "q ") else l for l in lines]
rust = subprocess.run([engine, "nnue-eval", "--net", path], input="\n".join(lines) + "\n", capture_output=True, text=True).stdout.split("\n")
rust = np.array([[int(x) for x in l.split()] for l in rust if l])
def record(fen):
    board, stm = fen.split()[:2]
    v = np.zeros(32, np.uint8); at = []
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit(): f += int(c)
            else: at.append(((7 - r) * 8 + f, "pnbrqk".index(c.lower()), c.isupper())); f += 1
    white = stm == "w"
    if not white: at = [(s ^ 56, k, not w) for s, k, w in at]  # the side to move plays up the board
    king = lambda mine: next(s for s, k, w in at if k == 5 and w == mine)
    if king(True) % 8 > 3: at = [(s ^ 7, k, w) for s, k, w in at]
    flip = 56 ^ (7 if king(False) % 8 > 3 else 0)
    at.sort()
    occ = sum(1 << s for s, _, _ in at)
    v[:8] = np.frombuffer(struct.pack("<Q", occ), np.uint8)
    for i, (s, k, w) in enumerate(at): v[8 + i // 2] |= (k + (0 if w else 6)) << (4 * (i % 2))
    v[24], v[25], v[28] = flip, (len(at) - 2) // 4, 1
    return v
rec = torch.from_numpy(np.stack([record(l) for l in lines]))
def run(net, rec):
    with torch.no_grad():
        o = [net(*T.decode(r, K, net.rows)[:5]) for r in rec.split(8192)]
    return torch.cat([x for x, _ in o]).double(), torch.cat([u for _, u in o]).double()
x, u = run(net, rec)
d = np.abs(np.stack([(x * 400).clamp(-20000, 20000), (u * 400).clamp(0, 400)], 1) - rust)
check(d[:, 0].mean() < 1.5 and np.quantile(d[:, 0], .99) < 8, f"engine against trainer on {len(rust)} search positions: score differs by {d[:,0].mean():.2f} cp on average, 99% within {np.quantile(d[:,0], .99):.1f}, worst {d[:,0].max():.1f}; expected error {d[:,1].mean():.2f}")

# 2. Every sum fits its integer: the first layer on real positions and in the worst case, L2 in the worst case.
w = net.merged().detach(); fb = net.fb.detach()
if counts:
    unit = net.stored_step()[1]
    w, fb = (w / unit).round() / 255, (fb / unit).round() / 255  # counts, whose sums must stay within a byte
test = torch.from_numpy(np.fromfile(data, dtype=np.uint8).reshape(-1, 32)[:50_000].copy())
top = 0
with torch.no_grad():
    for r in torch.cat([rec, test[:20000]]).split(4096):
        ob, pb, *_ = T.decode(r, K, net.rows)
        full = torch.cat([w, torch.zeros(1, h)])
        for i in (ob, pb): top = max(top, float((torch.nn.functional.embedding_bag(i, full, mode="sum") + fb).abs().max()) * 255)
each = torch.stack([b.abs().topk(32, 0)[0].sum(0) for b in w.split(768)]).max(0)[0]
worst = float((each + fb.abs()).max()) * 255
limit = 127 if counts else 32767
check(top <= limit + .01 and (worst <= limit + .01 or not counts), f"first layer: largest sum seen {top:.0f}, any 32 pieces at most {worst:.0f}, limit {limit}")
if counts: w, fb = net.merged().detach(), net.bias().detach()
check(net.products * 127 * 127 < 2**31 and 2 * 127 * 127 < 2**15, f"L2: at most {net.products * 127 * 127:,} of 2,147,483,647, pairs {2*127*127} of 32,767")

# 3. Weights against their caps, and the neurons.
at_cap = lambda t, cap=T.LIMIT: float((t.abs() > cap - 0.01).float().mean())
first_cap = at_cap(w, T.LIMIT if counts else 2 * T.LIMIT)
check(at_cap(net.w2) < 0.01 and first_cap < 0.001, f"weights at their cap: first layer {first_cap:.3%}, L2 {at_cap(net.w2):.3%}")
with torch.no_grad():
    seen = torch.zeros(16); on = {k: 0 for k in ("first layer", "L2", "L3")}; full_on = 0
    for r in test.split(8192):
        ob, pb, o, p, b, _, _ = T.decode(r, K, net.rows); n = len(b)
        a = [T.F.embedding_bag(i, torch.cat([w, torch.zeros(1, h)]), mode="sum") + fb for i in (ob, pb)]
        a = [v.clamp(0, 1) for v in a]
        on["first layer"] = on["first layer"] + (a[0] > 0).float().sum(0) + (a[1] > 0).float().sum(0)
        net(ob, pb, o, p, b); busy = float(net.busy); y, z = net.values
        seen.index_add_(0, b, torch.ones(n))
        for name, v in (("L2", y), ("L3", z)):
            on[name] = on[name] + torch.zeros(16, v.shape[1]).index_add_(0, b, (v > 0).float())
known = seen > 200
check(float((on["first layer"] > 0).float().mean()) > .99, f"first layer: {float((on['first layer'] > 0).float().mean()):.1%} of neurons ever on; {busy:.0%} of the products are not zero")
for name in ("L2", "L3"):
    share = float((on[name][known] > 0).float().mean())
    check(share > .95, f"{name}: {share:.1%} of neurons ever on, in the {int(known.sum())} of 16 buckets with 200 positions")

# 4. What rounding the weights costs, when the trainer's own state is at hand.
loss = lambda n: float(np.mean([T.loss_of(n, r, K).item() for r in test.split(10000)]))
with torch.no_grad(): stored = loss(net)
print(f"      held-out loss as stored {stored:.6f}")
if len(sys.argv) > 5:
    state = torch.load(sys.argv[5], map_location="cpu")
    layers = list(state["layers"]); levels = layers[layers.index("levels") + 1] if "levels" in layers else 0
    fine = T.Nova(h, kings, l4, clash, blocks, levels, panels, pool, mid); fine.load_state_dict(state["net"])
    with torch.no_grad(): exact = loss(fine)
    check(stored < exact * 1.02, f"rounding costs {stored / exact - 1:+.2%} of the loss ({exact:.6f} before)")
    m = fine.merged().detach()
    check(float((m.abs() > (T.LIMIT if counts else 2 * T.LIMIT) + 1e-6).float().mean()) == 0, "no first-layer weight is cut when saved")
print("FAILED: " + "; ".join(bad) if bad else "PASSED")
sys.exit(bool(bad))
