"""Searched positions a second of processor time, against Stockfish, one thread each, on positions from inside the search:
    python3 scripts/speed-cpu.py ENGINE STOCKFISH NET.nnue...
First each engine alone, then with a copy on every other core, as in a tournament with several games on one machine."""
import os, random, resource, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
engine, stockfish, *nets = sys.argv[1:]
runs = {"Stockfish": (stockfish, None), "built-in network": (engine, None), **{os.path.basename(n): (engine, os.path.abspath(n)) for n in nets}}
lines = [l.strip() for l in open(os.path.join(os.path.dirname(__file__), "visited-sample.txt"))]
lines = [l[2:] if l[:2] in ("m ", "q ") else l for l in lines]
random.seed(11)
fens = random.sample([l for l in lines if sum(c.isalpha() for c in l.split()[0]) >= 8], 48)
def seconds(who, fens, nodes):
    """Processor seconds and positions for these searches, without starting the engine."""
    exe, net = who
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    tell = lambda s: (p.stdin.write(s + "\n"), p.stdin.flush())
    used = lambda: sum(int(x) for x in open(f"/proc/{p.pid}/stat").read().rsplit(")", 1)[1].split()[11:13]) / os.sysconf("SC_CLK_TCK")
    if net: tell(f"setoption name EvalFile value {net}")
    tell("setoption name Threads value 1"); tell("setoption name Hash value 16")
    count = time = 0
    for f in fens:
        tell("ucinewgame"); tell(f"position fen {f}"); tell("isready")
        while "readyok" not in p.stdout.readline(): pass
        before, n = used(), 0
        tell(f"go nodes {nodes}")
        for l in p.stdout:
            w = l.split()
            if l.startswith("info") and "nodes" in w: n = int(w[w.index("nodes") + 1])
            if l.startswith("bestmove"): break
        time += used() - before; count += max(n, nodes)
    tell("quit"); p.wait()
    return count / time
print(subprocess.run("lscpu | grep -E 'Model name|L2|L3'", shell=True, capture_output=True, text=True).stdout.strip())
for copies in (1, os.cpu_count()):
    rate = {k: [] for k in runs}
    for part in range(0, 48, 12):
        for k in random.sample(list(runs), len(runs)):
            with ThreadPoolExecutor(copies) as pool:
                rate[k].append(statistics.mean(pool.map(lambda _: seconds(runs[k], fens[part:part + 12], 200000), range(copies))))
    for k in runs:
        q = [a / b for a, b in zip(rate[k], rate["Stockfish"])]
        print(f"SPEED {copies} at once | {k:20} {statistics.mean(rate[k]) / 1e3:7.0f} thousand a second, {statistics.geometric_mean(q):.2f}x Stockfish ({min(q):.2f} to {max(q):.2f})", flush=True)
