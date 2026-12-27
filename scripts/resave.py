"""Writes a hidden-layer network again from its checkpoint, with the first layer's weights whole.

    python3 scripts/resave.py NET.nnue OUT.nnue      (reads NET.nnue.pt)

Until 28 December 2026 the trainer cut the first layer's weights at 1.98 when it saved, although they are
sums of two weights of up to 1.98 each. The checkpoints were never cut."""
import struct, sys
import torch
sys.path.insert(0, "kaggle")
import train_gpu as T

path, out = sys.argv[1:3]
raw = open(path, "rb").read(52)
assert raw[:8] in (b"SDNNUE05", b"SDNNUE10"), "only plain hidden-layer networks"
h, kings, deep = struct.unpack("<I", raw[8:12])[0], list(raw[12:44]), raw[:8] == b"SDNNUE10"
T.NOVA, T.NOVA_L2, T.NOVA_L3 = True, raw[45], raw[46]
clash, l4 = (raw[47], 0) if deep else (0, raw[47])
blocks, panels, pool = (raw[48], max(raw[49], 1), max(raw[50], 1)) if deep else (0, 1, 1)
net = T.Nova(h, kings, l4, clash, blocks, 0, panels, pool, -1)
state = torch.load(path + ".pt", map_location="cpu")
net.load_state_dict(state["net"])
if state["loss"] > state["best"]:
    print("careful: this checkpoint is not the best pass")
cut = float((net.merged().abs() > T.LIMIT).float().mean())
T.save_nova(net, out)
print(f"{out}: pass {state['epoch']}, error {state['loss']:.5f}, {cut:.2%} of the first layer had been cut")
