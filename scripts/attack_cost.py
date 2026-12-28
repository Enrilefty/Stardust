"""What the attack inputs cost in time: the same positions searched with and without rows of zeros for them.

    attack_cost.py ENGINE NETWORK CORES [ROUNDS]     CORES such as 3 or 12,13,14: one copy on each, at once
"""
import os, re, subprocess, sys, threading

engine, net, cores = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 3
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "books", "natural.txt")
lines = [l.split("|")[0].split(";")[0].strip() for l in open(here) if l.strip()]
fens = [" ".join(l.split()[:4]) + " 0 1" for l in lines[:: max(1, len(lines) // 40)]][:40]


def once(core, zeros, out):
    env = dict(os.environ, **({"ATTACK_ZEROS": str(zeros)} if zeros else {}))
    p = subprocess.Popen(["taskset", "-c", core, engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
    say = lambda t: (p.stdin.write(t + "\n"), p.stdin.flush())
    say(f"uci\nsetoption name Hash value 64\nsetoption name EvalFile value {net}\nisready")
    while p.stdout.readline().strip() != "readyok":
        pass
    nodes = ms = 0
    for fen in fens:
        say(f"ucinewgame\nposition fen {fen}\ngo nodes 100000")
        last = ""
        while not (l := p.stdout.readline()).startswith("bestmove"):
            assert l, "the engine ended"
            if " nodes " in l and " time " in l:
                last = l
        nodes += int(re.search(r" nodes (\d+)", last)[1])
        ms += int(re.search(r" time (\d+)", last)[1])
    say("quit")
    p.wait()
    out.append((ms, nodes))


best = {}
for _ in range(rounds):
    for zeros in (0, 1024):
        out = []
        threads = [threading.Thread(target=once, args=(c, zeros, out)) for c in cores]
        [t.start() for t in threads]
        [t.join() for t in threads]
        ms, nodes = sum(o[0] for o in out) / len(out), sum(o[1] for o in out) / len(out)
        if zeros not in best or ms < best[zeros][0]:
            best[zeros] = ms, nodes
for zeros, (ms, nodes) in best.items():
    print(f"{len(cores)} at once, attack rows reach {zeros:4}: {nodes / ms / 1000:.2f} million a second, {nodes:,.0f} positions, time x{ms / best[0][0]:.2f}")
