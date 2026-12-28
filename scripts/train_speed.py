"""Training speed of network shapes on this machine's card, one after the other, on the same records.

    python3 scripts/train_speed.py RECORDS.bin [SECONDS]"""
import os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

T.NOVA, seconds = True, float(sys.argv[2]) if len(sys.argv) > 2 else 15
dev, batch = "cuda" if torch.cuda.is_available() else "cpu", 16384
data = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8, count=T.RECORD * batch * 40).reshape(-1, T.RECORD)).to(dev)
wait = torch.cuda.synchronize if dev == "cuda" else lambda: None
shapes = [("flat", T.FLAT, False), ("king buckets", T.NOVA_KINGS, False), ("flat + pairs", T.FLAT, True), ("king buckets + pairs", T.NOVA_KINGS, True), ("flat again", T.FLAT, False)]
for name, layout, pairs in shapes:
    torch.manual_seed(1)
    net = T.Nova(1024, layout, pairs=pairs).to(dev)
    opt, kings = torch.optim.Adam(net.parameters(), lr=0.001), torch.tensor(layout, device=dev)
    steps, first = 0, None
    while True:
        i = steps * batch % (len(data) - batch + 1)
        opt.zero_grad(set_to_none=True)
        loss = T.loss_of(net, data[i : i + batch], kings, train=True)
        loss.backward(); opt.step(); net.clamp_weights(); net.zero_padding()
        steps += 1
        if steps == 5:
            wait(); start = time.time()
        if steps > 5 and steps % 5 == 0:
            wait()
            if time.time() - start > seconds:
                break
    memory = torch.cuda.max_memory_allocated() / 2**30 if dev == "cuda" else 0
    print(f"{name:22} {(steps - 5) * batch / (time.time() - start):10,.0f} positions a second, loss {loss.item():.5f}, {memory:.1f} GB", flush=True)
    del net, opt
    if dev == "cuda":
        torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()
