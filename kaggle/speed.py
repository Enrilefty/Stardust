"""Speed of engine versions on this machine: the same searches in turns, best time of each.

    python3 speed.py [depth=N,N] REF[=NETWORK FILE]...

Versions with the same network should print the same position count; compare their speeds.
Short searches also time memory being used for the first time; deep ones show the lasting speed.
"""
import os, re, subprocess, sys

FENS = ["startpos", "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "fen r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8",
        "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"]
args = sys.argv[1:]
DEPTHS = [int(d) for a in args if a.startswith("depth=") for d in a[6:].split(",")] or [15]
sides = [a.partition("=") for a in args if not a.startswith("depth=")]
for ref, _, _ in sides:
    if not os.path.exists(f"/tmp/{ref}"):
        subprocess.run(f"git clone -q https://github.com/farilyaz/Stardust /tmp/{ref} && cd /tmp/{ref} && git checkout -q {ref}"
                       " && RUSTFLAGS='-C target-cpu=native' cargo build --release -q --bin stardust", shell=True, check=True)


def search(ref, net, depth):
    p = subprocess.Popen([f"/tmp/{ref}/target/release/stardust"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    say = lambda s: (p.stdin.write(s + "\n"), p.stdin.flush())
    if net:
        say(f"setoption name EvalFile value {net}")
    found = []
    for fen in FENS:
        say(f"ucinewgame\nposition {fen}\ngo depth {depth}")
        last = ""
        for line in p.stdout:
            if line.startswith("bestmove"):
                break
            if " nodes " in line and " nps " in line:
                last = line
        found.append([int(re.search(rf" {k} (\d+)", last)[1]) for k in ("nodes", "nps")])
    say("quit")
    p.wait()
    return found


print(subprocess.run("grep -m1 'model name' /proc/cpuinfo", shell=True, capture_output=True, text=True).stdout.strip())
for depth in DEPTHS:
    rounds = 9 if depth <= 15 else 3
    print(f"depth {depth}, best of {rounds}")
    runs = [[] for _ in sides]
    for r in range(rounds):
        order = range(len(sides)) if r % 2 == 0 else reversed(range(len(sides)))
        for i in order:
            runs[i].append(search(sides[i][0], sides[i][2], depth))
    base = None
    for (ref, _, net), rs in zip(sides, runs):
        nodes = [n for n, _ in rs[0]]
        seconds = sum(n / max(r[k][1] for r in rs) for k, n in enumerate(nodes))
        nps = sum(nodes) / seconds
        base = base or nps
        print(f"{ref} {os.path.basename(net) or 'own network'}: {sum(nodes)} positions, {nps:,.0f} a second, {nps / base:.3f} of the first", flush=True)
