"""Puts one small trained network inside bigger ones, so that every size searches the same tree and only the cost
differs:  python3 scripts/widen.py SMALL.nnue.pt OUT.nnue NEURONS [PANELS] [BANKS a panel] [BLOCKS] [bytes|shorts|pooled]

With `pooled` each small neuron is alone among four, so the tree differs, by the rounding of steps to powers of two.

SMALL must be trained with --levels and --clash 2, one panel and 32 neurons in the first hidden layer."""
import struct, sys
import numpy as np, torch
out, H = sys.argv[2], int(sys.argv[3])
P, B, blocks = (int(x) for x in (sys.argv[4:7] + ["1", "2", "4"][len(sys.argv[4:7]):]))
kind = sys.argv[7] if len(sys.argv) > 7 else "bytes"
n = torch.load(sys.argv[1], map_location="cpu")["net"]
h, nb, l2 = n["fb"].numel(), 16, 16 * P * B
pool = 4 if kind == "pooled" else 1
a = n["step"].clamp_min(1 / 255); step = torch.log2(a * 127).round().clamp(0, 6) if pool > 1 else (a * 255).round().clamp(1, 255)
k = ((n["ft"][:768] + n["factor"][:768]) / a).round().clamp(-3, 3); kb = (n["fb"] / a).round().clamp(-31, 31)
rng = np.random.default_rng(1)
W, FB, S = rng.integers(-3, 4, (768, H)).astype("i1"), rng.integers(0, 32, H).astype("i1"), np.full(H, 2 if kind == "pooled" else 9, "u1")
p, q, Q = H // P, h // 4, H // P // 4 // pool   # neurons and products come in quarters: low own, low across, high own, high across
w2, b2, w3 = np.zeros((nb, P * B, p // pool, 16), "f4"), np.zeros((nb, l2), "f4"), np.zeros((nb, 32, 2, l2), "f4")
w4 = np.zeros((nb, 2, 32 + 2 * l2), "f4"); w4[:, :, :32] = n["w4"][:, :, :32]
home = [(0, 0), (0, 1)] if B > 1 else [(0, 0), (1 % P, 0)]  # where the small network's two banks go
assert B > 1 or P > 1
for bank, (panel, b) in enumerate(home):
    at = panel * p
    for i in range(4):
        to = at + pool * (i * Q + np.arange(q))
        for other in range(1, pool): W[:, to + other] = FB[to + other] = 0
        W[:, to], FB[to], S[to] = k[:, i * q : (i + 1) * q], kb[i * q : (i + 1) * q], step[i * q : (i + 1) * q]
        w2[:, panel * B + b, i * Q : i * Q + q] = n["w2"][:, bank * 16 : bank * 16 + 16, i * q : (i + 1) * q].permute(0, 2, 1)
    to = slice((panel * B + b) * 16, (panel * B + b + 1) * 16); old = slice(bank * 16, bank * 16 + 16)
    b2[:, to] = n["b2"][:, old]
    for half in (0, 1):
        w3[:, :, half, to] = n["w3"][:, :, half * 32 + old.start : half * 32 + old.stop]
        w4[:, :, 32 + half * l2 + to.start : 32 + half * l2 + to.stop] = n["w4"][:, :, 32 + half * 32 + old.start : 32 + half * 32 + old.stop]
f = lambda t: np.asarray(t, "<f4").tobytes()
i8 = lambda t: np.clip(np.rint(np.asarray(t) * 64), -127, 127).astype("i1").tobytes()
first = [W.tobytes(), FB.tobytes(), S.tobytes()] if kind != "shorts" else [(W.astype("<i2") * S).tobytes(), (FB.astype("<i2") * S).tobytes()]
parts = [b"SDNNUE11" if kind != "shorts" else b"SDNNUE10", struct.pack("<I", H), bytes(32), bytes([nb, l2, 32, 2, blocks, P, 4 if kind == "pooled" else 0, 0]), *first,
         i8(w2), f(b2), f(w3), f(n["b3"]), f(w4), f(n["b4"])]
for i in range(blocks):
    u = torch.cat([n["wu"][i % 4], n["wv"][i % 4] if i < 4 else 0 * n["wv"][0]], 1)
    parts += [i8(u.unflatten(1, (4, 16)).permute(0, 1, 3, 2)), f(torch.cat([n["bu"][i % 4], n["bv"][i % 4] if i < 4 else 0 * n["bv"][0]], 1))]
open(out, "wb").write(b"".join(parts))
print(out, f"{sum(map(len, parts)) / 1e6:.1f} MB")
