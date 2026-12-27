"""One hour of games in the rating lists' formats, beside a training.

    python3 scripts/formats.py DIR [MINUTES]     DIR holds compact*.nnue saved whole (scripts/resave.py)
    python3 scripts/formats.py report DIR

Six cores play one long game each (40 moves in 15 minutes: every network once as White, once as Black,
against Stockfish at full strength). The others play blitz (2 minutes + 1 second) and 40 moves in 2 minutes
against Stockfish and against the newest search with its own network, in turns, always both colours of an
opening. One thread, 256 MB, five-piece tables, level openings; both engines of a game on the same core."""
import glob, itertools, os, re, shutil, subprocess, sys, threading, time
from collections import Counter

ENGINE = os.environ.get("ENGINE", os.path.abspath("target/release/stardust"))
STOCKFISH = os.environ.get("STOCKFISH", "/workspace/sf/src/stockfish")
TABLES = os.environ.get("TABLES", "/workspace/tb")
LONG = [int(c) for c in os.environ.get("LONG", "14 15 16 17 18 19").split()]
FAST = [int(c) for c in os.environ.get("FAST", "12 13 6 7 8 9 10 11").split()]
NETS = ["compact", "compact32", "compact704"]


def report(folder):
    table, lost = {}, Counter()
    for f in sorted(glob.glob(f"{folder}/games/*.pgn")):
        clock, net, foe = os.path.basename(f).split("_")[:3]
        for white, result, why in re.findall(r'\[White "(\S+)[^\n]*\n\[Black[^\n]*\n\[Result "([^"]+)"\]\n\[TimeControl[^\n]*\n\[Termination "([^"]+)"', open(f).read()):
            ours = white.startswith("v4-")
            points = {"1-0": 1, "0-1": 0}.get(result, 0.5)
            points = points if ours else 1 - points
            table.setdefault((clock, foe, net), Counter())[points] += 1
            if why == "time forfeit":
                lost["us" if points == 0 else "them"] += 1
    for (clock, foe, net), c in sorted(table.items()):
        print(f"{clock:7} {net:11} against {foe:10} +{c[1]} ={c[0.5]} -{c[0]}")
    print("lost on time:", dict(lost) or "none")


def main(folder, minutes):
    until = time.time() + minutes * 60
    os.makedirs(f"{folder}/games", exist_ok=True)
    for net in NETS:  # a name of its own for each side, for the game records
        shutil.copy(ENGINE, f"{folder}/v4-{net}")
    shutil.copy(ENGINE, f"{folder}/newest-search")
    shared = f"Threads=1,Hash=256,SyzygyPath={TABLES}"
    running, lock = set(), threading.Lock()

    def play(core, clock, tc, net, foe, seed, swap=False):
        a = (f"{folder}/v4-{net}", f"EvalFile={folder}/{net}.nnue,{shared}")
        b = (STOCKFISH if foe == "stockfish" else f"{folder}/newest-search", shared)
        if swap:
            a, b = b, a
        name = f"{folder}/games/{clock}_{net}_{foe}_{seed:03}{'b' if swap else ''}"
        with open(name + ".txt", "w") as out:
            p = subprocess.Popen(["taskset", "-c", str(core), ENGINE, "versus", "--a", a[0], "--a-options", a[1], "--b", b[0], "--b-options", b[1],
                                  "--tc", tc, "--pairs", "1", "--threads", "1", "--elo0", "0", "--elo1", "0.01", "--seed", str(seed),
                                  "--book", "books/natural.txt", "--pgn", name + ".pgn"], stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        with lock:
            running.add(p)
        while p.poll() is None and time.time() < until:
            time.sleep(1)
            if clock == "40in15" and os.path.exists(name + ".pgn"):
                break  # the other colour has a core of its own
        if p.poll() is None:
            os.killpg(p.pid, 9)

    jobs = itertools.chain.from_iterable(
        [(c, tc, n, foe, i) for c, tc, foe in (("blitz", "120+1", "stockfish"), ("40in2", "40/120", "stockfish"), ("blitz", "120+1", "search"), ("40in2", "40/120", "search")) for n in NETS]
        for i in itertools.count(1))

    def fast(core):
        while time.time() < until:
            with lock:
                job = next(jobs)
            play(core, *job)
    work = [threading.Thread(target=fast, args=(c,)) for c in FAST]
    work += [threading.Thread(target=play, args=(c, "40in15", "40/900", n, "stockfish", 1, swap))
             for c, (n, swap) in zip(LONG, itertools.product(NETS, (False, True)))]
    [w.start() for w in work]
    [w.join() for w in work]
    print("finished")
    report(folder)
    open(f"{folder}/done", "w").close()


if __name__ == "__main__":
    report(sys.argv[2]) if sys.argv[1] == "report" else main(os.path.abspath(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 58)
