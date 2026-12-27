"""How many positions does each engine need to finish each depth, next to a reference engine?

    ladder.py POSITIONS COUNT DEPTH REFERENCE ENGINE[,Option=Value]...

One thread, the same positions, each searched once to DEPTH; the positions spent when each depth
finishes are read on the way. For every depth: the typical number of positions (geometric mean), then
its ratio to the reference (below 1: fewer). Then the depth each engine has finished after a given
number of positions. An engine's depth is its own count, so also check the moves (tools/regret.py).
"""
import math, re, subprocess, sys

path, count, depth, engines = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
lines = [l.strip().replace("|", " moves ") for l in open(path)]
lines = lines[:: max(1, len(lines) // count)][:count]
STEPS = [d for d in range(8, depth + 1, 2)]
BUDGETS = [30_000, 100_000, 300_000, 1_000_000]


def run(spec):
    exe, *options = spec.split(",")
    p = subprocess.Popen(["nice", exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    for o in ["Hash=64", "Threads=1", *options]:
        p.stdin.write("setoption name {} value {}\n".format(*o.split("=", 1)))
    out, ms, total = [], 0, 0
    for f in lines:
        p.stdin.write(f"ucinewgame\nposition {'fen ' if not f.startswith('startpos') else ''}{f}\ngo depth {depth}\n")
        done, n, t = {}, 1, 0
        for l in p.stdout:
            m = re.search(r"info depth (\d+) .*nodes (\d+)", l)
            if m and "bound" not in l and " pv " in l:
                done[int(m[1])] = n = max(int(m[2]), 1)
                t = int((re.search(r" time (\d+)", l) or [0, 0])[1])
            if l.startswith("bestmove"):
                break
        out.append(done)
        ms, total = ms + t, total + n
    p.stdin.write("quit\n")
    p.stdin.close()
    p.wait()
    return out, total / max(ms, 1)


base = None
print(f"{len(lines)} positions to depth {depth}; thousands of positions, and the ratio to the first engine")
for spec in engines:
    got, speed = run(spec)
    base = base or got
    name = spec.split("/")[-1]
    row = []
    for d in STEPS:
        both = [(g[d], b[d]) for g, b in zip(got, base) if d in g and d in b]
        if not both:
            continue
        logs = [math.log(g / b) for g, b in both]
        mean = sum(logs) / len(logs)
        err = 1.96 * math.sqrt(sum((x - mean) ** 2 for x in logs)) / len(logs)
        typical = math.exp(sum(math.log(g) for g, _ in both) / len(both))
        row.append(f"d{d}: {typical / 1000:.0f}k x{math.exp(mean):.2f} ({100 * err:.0f}%)")
    at = []
    for b in BUDGETS:
        reached = [max([d for d, n in g.items() if n <= b], default=0) for g in got]
        if all(max(g.values(), default=0) >= b or b <= BUDGETS[1] for g in got):
            at.append(f"{b // 1000}k: {sum(reached) / len(reached):.1f}")
    print(f"\n{name}  ({speed:.0f}k/s here)\n  " + "  ".join(row) + "\n  depth after " + "  ".join(at), flush=True)
