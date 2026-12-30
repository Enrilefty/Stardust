# The old training step against the new one: same loss and gradients, and how long each takes. Pauses the trainer (PID).
import sys, time, os, signal, glob, importlib.util, numpy as np, torch
pid = int(sys.argv[1]); dev = "cuda"; sys.path.insert(0, "/workspace/v5src/kaggle")
def module(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    m.NOVA, m.NOVA_L2 = True, 32; m.big(); return m
Old, New = module("old", "/workspace/v5src/kaggle/train_gpu.py"), module("new", "/workspace/v5fast/train_gpu.py")
kings = torch.arange(32, device=dev); state = torch.load("/workspace/v7/out/full.nnue.pt", map_location="cpu", mmap=True)["net"]
f = sorted(glob.glob("/feed/*.bin"))[-1]; m = np.memmap(f, dtype=np.uint8, mode="r").reshape(-1, 32)
data = torch.from_numpy(np.array(m[: 32768 * 24])).to(dev); data = data[torch.randperm(len(data), device=dev)]
def now(): torch.cuda.synchronize(); return time.perf_counter()
def fresh(M):
    net = M.Nova(1024, list(range(32))); net.load_state_dict(state); return net.to(dev)
def steps(name, M, batch, every, n=16, lr=1e-3):
    net = fresh(M); params = [p for p in net.parameters() if p.requires_grad]
    opt = torch.optim.Adam(params, lr=lr, fused=True); ema = [p.detach().clone() for p in params]; losses = []
    for i in range(n + 4):
        if i == 4: a = now()
        b = data[(i * batch) % (len(data) - batch + 1):][:batch]
        opt.zero_grad(set_to_none=True); loss = M.loss_of(net, b, kings, train=True); loss.backward(); opt.step(); net.clamp_weights(); net.zero_padding(); losses.append(loss.detach())
        if i % every == 0:
            with torch.no_grad(): torch._foreach_lerp_(ema, [p.detach() for p in params], 1 - 0.9995**every)
    t = (now() - a) / n
    print(f"{name}, {batch:,}: {1000 * t:.1f} ms a step, {batch / t / 1000:.0f}k a second, losses {[round(x.item(), 6) for x in losses[-3:]]}", flush=True)
try:
    os.kill(pid, signal.SIGSTOP); time.sleep(1.5); got = []
    for M in (Old, New):
        net = fresh(M); l = M.loss_of(net, data[:32768], kings, train=True); l.backward(); got.append((l.item(), {n: p.grad.clone() for n, p in net.named_parameters() if p.grad is not None})); del net
    print("loss", got[0][0], got[1][0]); print({k: f"{((got[1][1][k] - g).norm() / g.norm().clamp_min(1e-30)).item():.1e}" for k, g in got[0][1].items()}, "same names", got[0][1].keys() == got[1][1].keys()); del got
    torch.cuda.empty_cache()
    for M, name, e in ((Old, "old", 1), (New, "new", 8), (Old, "old", 1), (New, "new", 8)): steps(name, M, 32768, e); torch.cuda.empty_cache()
    steps("new", New, 65536, 8, 8)
finally:
    os.kill(pid, signal.SIGCONT); print("training goes on")
