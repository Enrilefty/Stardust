"""Speed of engine versions on this machine: the same searches in turns, best time of each.

    python3 speed.py REF[=NETWORK FILE]...

Versions with the same network should print the same position count; compare their speeds.
"""
import os, re, subprocess, sys

FENS = ["startpos", "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "fen r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8",
        "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"]
DEPTH, ROUNDS = 15, 9

sides = [a.partition("=") for a in sys.argv[1:]]
for ref, _, _ in sides:
    if not os.path.exists(f"/tmp/{ref}"):
        subprocess.run(f"git clone -q https://github.com/farilyaz/Stardust /tmp/{ref} && cd /tmp/{ref} && git checkout -q {ref}"
                       " && RUSTFLAGS='-C target-cpu=native' cargo build --release -q --bin stardust", shell=True, check=True)


def search(ref, net):
    p = subprocess.Popen([f"/tmp/{ref}/target/release/stardust"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    say = lambda s: (p.stdin.write(s + "\n"), p.stdin.flush())
    if net:
        say(f"setoption name EvalFile value {net}")
    found = []
    for fen in FENS:
        say(f"ucinewgame\nposition {fen}\ngo depth {DEPTH}")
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
runs = [[] for _ in sides]
for r in range(ROUNDS):
    order = range(len(sides)) if r % 2 == 0 else reversed(range(len(sides)))
    for i in order:
        runs[i].append(search(sides[i][0], sides[i][2]))
base = None
for (ref, _, net), rs in zip(sides, runs):
    nodes = [n for n, _ in rs[0]]
    seconds = sum(n / max(r[k][1] for r in rs) for k, n in enumerate(nodes))
    nps = sum(nodes) / seconds
    base = base or nps
    print(f"{ref} {os.path.basename(net) or 'own network'}: {sum(nodes)} positions, {nps:,.0f} a second, {nps / base:.3f} of the first", flush=True)
