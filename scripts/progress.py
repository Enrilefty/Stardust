"""How much the networks gained since an earlier checkpoint, in under an hour, beside the training.

    python3 scripts/progress.py NAME EARLIER_DIR MINUTES

Takes the networks as they are now to $STAGES/hNAME and plays, on the test cores: each against its own
earlier self and against the newest search with its own network (30,000 positions a move, 200 games each),
then 40 moves a minute against Stockfish at full strength until the time is up."""
import itertools, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stages import *

NEWEST = os.environ.get("NEWEST", ENGINE)  # the engine for the games on the clock: the latest search and clock
name, earlier, minutes = sys.argv[1], sys.argv[2], float(sys.argv[3])
until, folder = time.time() + minutes * 60, f"{STAGES}/h{name}"
say = lambda text: print(time.strftime("%H:%M", time.gmtime()), text, flush=True)
for d in ("equal", "clock"):
    os.makedirs(f"{folder}/{d}", exist_ok=True)
for net in NETS:
    if os.path.exists(f"{folder}/{net}-whole.nnue"):
        continue
    for ending in ("nnue", "nnue.pt", "nnue.log"):
        subprocess.run(["cp", f"{WORK}/out/{net}.{ending}", f"{folder}/{net}.{ending}"], check=True)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1")
    subprocess.run([sys.executable, "scripts/resave.py", f"{folder}/{net}.nnue", f"{folder}/{net}-whole.nnue"], env=env, check=True)
    for f in (f"{folder}/{net}-whole.nnue", f"{earlier}/{net}.nnue"):
        got = subprocess.run([NEWEST], input=f"setoption name EvalFile value {f}\nisready\nquit\n", capture_output=True, text=True).stdout
        assert "error" not in got and "readyok" in got, got


def against_earlier(core, net, i):
    out = f"{folder}/equal/{net}-earlier-{i:03}"
    with open(out + ".part", "w") as f:
        subprocess.run(["taskset", "-c", str(core), ENGINE, "versus", "--a", ENGINE, "--a-options", f"EvalFile={folder}/{net}-whole.nnue,Threads=1,Hash=16",
                        "--b", ENGINE, "--b-options", f"EvalFile={earlier}/{net}.nnue,Threads=1,Hash=16", "--threads", "1", "--elo0", "0", "--elo1", "0.01",
                        "--nodes", "30000", "--pairs", "25", "--seed", str(1 + i * 25), "--book", "books/varied.txt"], stdout=f, stderr=subprocess.STDOUT)
    os.replace(out + ".part", out + ".txt")


def table():
    lines = []
    for net in NETS:
        found = [f for f in (read(open(p).read()) for p in glob.glob(f"{folder}/equal/{net}-earlier-*.txt")) if f]
        if found:
            wdl = [sum(f[0][i] for f in found) for i in range(3)]
            elo, margin = score([p for f in found for p in f[1]])
            lines.append(f"{'equal positions':16} {net:11} against its earlier self +{wdl[0]} ={wdl[1]} -{wdl[2]}  {elo:+.0f} +/- {margin:.0f}")
    return "\n".join(lines) + "\n" + report(folder)


jobs, lock = iter([(kind, net, i) for i in range(4) for kind in ("earlier", "search") for net in NETS
                   if not os.path.exists(f"{folder}/equal/{net}-{kind}-{i:03}.txt")]), threading.Lock()  # finished jobs are kept
clock = ((n, "stockfish", f"{folder}/clock/{n}-stockfish-{i:03}", ["--tc", CLOCK, "--pairs", "1", "--seed", str(101 + i), "--book", "books/natural.txt"], True)
         for i in itertools.count() for n in NETS)


def worker(core):
    while time.time() < until:
        with lock:
            job = next(jobs, None)
            game = next(clock) if job is None else None
        if game:
            # Stage 12 needs the cores next: leave them when the time is up.
            if until - time.time() > 420:
                versus(core, f"{folder}/{game[0]}-whole.nnue", *game[1:], NEWEST)
            else:
                return
        elif job[0] == "earlier":
            against_earlier(core, *job[1:])
        else:
            _, net, i = job
            versus(core, f"{folder}/{net}-whole.nnue", "search", f"{folder}/equal/{net}-search-{i:03}",
                   ["--nodes", "30000", "--pairs", "25", "--seed", str(1 + i * 25), "--book", "books/varied.txt"], False)


threads = [threading.Thread(target=worker, args=(c,)) for c in CORES]
[t.start() for t in threads]
while any(t.is_alive() for t in threads):
    time.sleep(300)
    say("\n" + table())
say("finished\n" + table())
open(f"{folder}/done", "w").close()
