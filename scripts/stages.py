"""Tests networks while they train, on the rented machine: at 6, 12 and 18 hours and at the end.

    python3 scripts/stages.py HOUR            HOUR: 6, 12, 18 or end; waits until then
    python3 scripts/stages.py report DIR      the table so far

At each stage: every network and its checkpoint are kept in $STAGES/hHOUR and saved whole; then
1. equal positions: 800 games a network at 30,000 positions a move against the newest search with its own network;
2. CCRL's kind of clock: 40 moves a minute, repeating, 256 MB, one thread, five-piece tables, level
   openings, against Stockfish at full strength and against $NEWEST, the same engine with its own network.
One game to a core and both engines of a game on that core, so that a busy machine is fair to both. Pairs
are played in turns, one opening with both colours, so the table is balanced whenever it is read."""
import glob, itertools, os, re, subprocess, sys, threading, time

STAGES = os.environ.get("STAGES", "/workspace/stages")
WORK = os.environ.get("WORK", "/workspace/v6")
START = float(os.environ.get("START", "1798393020"))  # when the training began, seconds since 1970
ENGINE = os.environ.get("ENGINE", os.path.abspath("target/release/stardust"))
NEWEST = os.environ.get("NEWEST", ENGINE)  # plays the clock games: the latest search, clock and speed
STOCKFISH = os.environ.get("STOCKFISH", "/workspace/sf/src/stockfish")
TABLES = os.environ.get("TABLES", "/workspace/tb")
CORES = [int(c) for c in os.environ.get("CORES", "12 13 14 15 16 17 18 19").split()]
CLOCK = os.environ.get("CLOCK", "40/60")
NETS = ["compact", "compact32", "compact704"]


def score(pairs):
    """Elo and its 95% margin from the scores of pairs (0 to 2 points each)."""
    import math
    n = len(pairs)
    mean = sum(pairs) / n / 2
    spread = math.sqrt(sum((p / 2 - mean) ** 2 for p in pairs) / max(n - 1, 1) / n)
    elo = lambda p: -400 * math.log10(1 / min(max(p, 1e-3), 1 - 1e-3) - 1)
    return elo(mean), (elo(mean + 1.96 * spread) - elo(mean - 1.96 * spread)) / 2


def read(text):
    """Wins, draws, losses and pair scores from the program's last lines."""
    w = re.findall(r"^wins (\d+) draws (\d+) losses (\d+)", text, re.M)
    p = re.findall(r"^pairs scoring [^:]*: ([\d ]+)", text, re.M)
    if not w or not p:
        return None
    pairs = [s / 2 for s, n in enumerate(map(int, p[-1].split())) for _ in range(n)]
    return list(map(int, w[-1])), pairs


def report(folder):
    lines = []
    for kind, label in (("equal", "equal positions"), ("clock", CLOCK)):
        for foe in ("search", "stockfish"):
            for net in NETS:
                found = [read(open(f).read()) for f in glob.glob(f"{folder}/{kind}/{net}-{foe}-*.txt")]
                found = [f for f in found if f]
                if not found:
                    continue
                wdl = [sum(f[0][i] for f in found) for i in range(3)]
                elo, margin = score([p for f in found for p in f[1]])
                pgns = "".join(open(f).read() for f in glob.glob(f"{folder}/{kind}/{net}-{foe}-*.pgn"))
                lost = len(re.findall("time forfeit", pgns))
                lines.append(f"{label:16} {net:11} against {foe:10} +{wdl[0]} ={wdl[1]} -{wdl[2]}  {elo:+.0f} +/- {margin:.0f}"
                             + (f"  {lost} lost on time" if lost else ""))
    return "\n".join(lines)


def versus(core, net, foe, name, extra, tables, engine=ENGINE):
    shared = "Threads=1,Hash=" + ("256,SyzygyPath=" + TABLES if tables else "16")
    b = [STOCKFISH, shared] if foe == "stockfish" else [engine, shared]
    cmd = ["taskset", "-c", str(core), ENGINE, "versus", "--a", engine, "--a-options", f"EvalFile={net},{shared}",
           "--b", b[0], "--b-options", b[1], "--threads", "1", "--elo0", "0", "--elo1", "0.01", "--pgn", name + ".pgn", *extra]
    # Clock games also keep each move's depth, nodes and time, in the order played.
    env = dict(os.environ, STARDUST_SEARCH_LOG=name + ".log") if tables else None
    with open(name + ".part", "w") as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    os.replace(name + ".part", name + ".txt")


def play(jobs, until):
    """Every core takes the next job until none is left or the time is up."""
    jobs, lock = iter(jobs), threading.Lock()

    def worker(core):
        while time.time() < until:
            with lock:
                job = next(jobs, None)
            if job is None:
                return
            versus(core, *job)
    threads = [threading.Thread(target=worker, args=(c,)) for c in CORES]
    [t.start() for t in threads]
    [t.join() for t in threads]


def main(stage):
    folder = f"{STAGES}/h{stage}"
    say = lambda text: print(time.strftime("%H:%M", time.gmtime()), text, flush=True)
    if stage == "end":
        while not re.search(r"all done|STOPPED", open(f"{WORK}/result.txt").read()):
            time.sleep(10)
        minutes, equal = float(os.environ.get("MINUTES", 34)), 200
    else:
        while time.time() < START + float(stage) * 3600:
            time.sleep(10)
        minutes, equal = float(os.environ.get("MINUTES", 270)), 400
    until = time.time() + minutes * 60
    for d in ("equal", "clock"):
        os.makedirs(f"{folder}/{d}", exist_ok=True)
    for net in NETS:
        if os.path.exists(f"{folder}/ready"):
            break  # continued after a stop: the networks stay as they were
        for ending in ("nnue", "nnue.pt", "nnue.log"):
            subprocess.run(["cp", f"{WORK}/out/{net}.{ending}", f"{folder}/{net}.{ending}"], check=True)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1")
        out = subprocess.run([sys.executable, "scripts/resave.py", f"{folder}/{net}.nnue", f"{folder}/{net}-whole.nnue"],
                             env=env, capture_output=True, text=True, check=True).stdout
        say(out.strip())
        # An engine that cannot read the network goes on with its own: never test that.
        got = subprocess.run([ENGINE], input=f"setoption name EvalFile value {folder}/{net}-whole.nnue\nisready\nquit\n",
                             capture_output=True, text=True).stdout
        assert "error" not in got and "readyok" in got, got
    open(f"{folder}/ready", "w").close()  # the networks may be copied now
    whole = lambda net: f"{folder}/{net}-whole.nnue"
    equal = int(os.environ.get("EQUAL", equal))
    cut = 25  # pairs in a job
    play([(whole(n), "search", f"{folder}/equal/{n}-search-{i:03}",
           ["--nodes", "30000", "--pairs", str(cut), "--seed", str(1 + i * cut), "--book", "books/varied.txt"], False)
          for i in range(equal // cut) for n in NETS if not os.path.exists(f"{folder}/equal/{n}-search-{i:03}.txt")], until)
    say("equal positions done\n" + report(folder))
    # One pair to a job; the same openings for all six matches.
    play(((whole(n), foe, f"{folder}/clock/{n}-{foe}-{i:03}",
           ["--tc", CLOCK, "--pairs", "1", "--seed", str(101 + i), "--book", "books/natural.txt"], True, NEWEST)
          for i in itertools.count() for foe in os.environ.get("FOES", "search stockfish").split() for n in NETS), until)
    say("finished\n" + report(folder))
    open(f"{folder}/done", "w").close()


if __name__ == "__main__":
    print(report(sys.argv[2])) if sys.argv[1] == "report" else main(sys.argv[1])
