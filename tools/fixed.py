"""One fixed yardstick for the search: the same positions, one thread, a set depth, no games.

    fixed.py POSITIONS COUNT DEPTH ENGINE[,Option=Value]...

For every engine: positions searched to finish DEPTH, and the ratio to the first engine (geometric mean
over the positions, so no single one decides). That number is the same on every run and machine. Depth is
each engine's own count: a smaller tree at the same depth is only better if the moves stay as good
(tools/regret.py). Speed is measured apart, by kaggle/speed.py.
"""
import math, re, subprocess, sys

path, count, depth, engines = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
lines = [l.strip().replace("|", " moves ") for l in open(path)]
lines = lines[:: max(1, len(lines) // count)][:count]


def run(spec):
    exe, *options = spec.split(",")
    p = subprocess.Popen(["nice", exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    for o in ["Hash=64", "Threads=1", *options]:
        p.stdin.write("setoption name {} value {}\n".format(*o.split("=", 1)))
    p.stdin.write("isready\n")
    while not p.stdout.readline().startswith("readyok"):
        pass
    nodes = []
    for f in lines:
        p.stdin.write(f"ucinewgame\nposition {'fen ' if not f.startswith('startpos') else ''}{f}\ngo depth {depth}\n")
        n = 1
        for l in p.stdout:
            m = re.search(r" nodes (\d+)", l)
            n = max(int(m[1]), 1) if m else n
            if l.startswith("bestmove"):
                break
        nodes.append(n)
    p.stdin.write("quit\n")
    p.stdin.close()
    p.wait()
    return nodes


base = None
print(f"{len(lines)} positions to depth {depth}\n{'engine':44} {'typical':>9} {'work ratio':>16}")
for e in engines:
    nodes = run(e)
    base = base or nodes
    d = [math.log(a / b) for a, b in zip(nodes, base)]
    m = sum(d) / len(d)
    s = 1.96 * math.sqrt(sum((x - m) ** 2 for x in d)) / len(d)
    typical = math.exp(sum(map(math.log, nodes)) / len(nodes))
    name = e.split("/")[-1]
    print(f"{name[:44]:44} {typical / 1e3:8.0f}k {math.exp(m):8.3f} ±{100 * s:5.1f}%", flush=True)
