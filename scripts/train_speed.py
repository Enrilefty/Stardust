"""Training speed of network shapes on this machine's card, one after the other, on the same records.

    python3 scripts/train_speed.py RECORDS.bin [SECONDS]"""
import os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T

T.NOVA, seconds = True, float(sys.argv[2]) if len(sys.argv) > 2 else 15
dev, batch = "cuda" if torch.cuda.is_available() else "cpu", 16384
data = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8, count=T.RECORD * batch * 80).reshape(-1, T.RECORD)).to(dev)
wait = torch.cuda.synchronize if dev == "cuda" else lambda: None
def step_speed(name, layout, pairs, batch, l2=16):
    torch.manual_seed(1)
    T.NOVA_L2 = l2
    net = T.Nova(1024, layout, pairs=pairs, clash=2 if l2 == 32 else 0).to(dev)
    opt, kings = torch.optim.Adam(net.parameters(), lr=0.001, fused=dev == "cuda"), torch.tensor(layout, device=dev)
    steps, stepping = 0, 0.0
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
    rate = (steps - 5) * batch / (time.time() - start)
    wait(); t = time.time()
    for _ in range(10):
        opt.step(); net.clamp_weights()
    wait()
    memory = torch.cuda.max_memory_allocated() / 2**30 if dev == "cuda" else 0
    print(f"{name:28} batch {batch:6}: {rate:9,.0f} positions a second; changing the weights takes {(time.time() - t) * 100:5.1f} ms of {batch / rate * 1000:5.1f}; {memory:.1f} GB", flush=True)
    del net, opt
    if dev == "cuda":
        torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()


step_speed("flat, 16", T.FLAT, False, batch)
T.big()
for b in (16384, 32768, 65536):
    step_speed("v5 without attack pairs, 32", list(range(32)), False, b, 32)
    step_speed("v5 with attack pairs, 32", list(range(32)), True, b, 32)
