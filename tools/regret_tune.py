"""Tunes search settings by the moves they pick (tools/regret.py): SPSA with paired positions.

    regret_tune.py ENGINE JUDGE pos.txt params.txt --dir lab --hours 11 --nodes 50000

params.txt: a line a setting, `name start step [low high]`. Every round draws a random direction,
picks moves on a batch of positions with the settings nudged both ways along it, and moves the
settings by how much better the one side's differing moves are, by the deep search. Moves are
judged once and kept in DIR/judged.txt. The last fifth of the positions is never used here.
"""
import argparse, collections, math, os, queue, random, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regret import Engine, cache, expected, read

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
for x in ("engine", "judge", "positions", "params"):
    p.add_argument(x)
p.add_argument("--dir", default="lab")
p.add_argument("--nodes", type=int, default=50000)
p.add_argument("--judge-nodes", type=int, default=1000000)
p.add_argument("--batch", type=int, default=400)
p.add_argument("--hours", type=float, default=11)
p.add_argument("--rate", type=float, default=0.07, help="steps moved for a gain of one standard error")
p.add_argument("--threads", type=int, default=1)
p.add_argument("--seed", type=int, default=1)
p.add_argument("--out", default="tuned.txt")
a = p.parse_args()

T0 = time.time()
rng = random.Random(a.seed)
pos = read(a.positions)
train = len(pos) * 4 // 5
os.makedirs(a.dir, exist_ok=True)
known = cache(a.dir)
params = []
for l in open(a.params):
    f = l.split("#")[0].split()
    if f:
        lo, hi = (float(f[3]), float(f[4])) if len(f) > 4 else (-1e9, 1e9)
        params.append((f[0], float(f[1]), float(f[2]), lo, hi))
now = [s for _, s, *_ in params]


def text(v):
    return ";".join(f"{q[0]}:{x:.4f}" for q, x in zip(params, v))


todo, done, asked = queue.PriorityQueue(), queue.SimpleQueue(), {}
count = iter(range(1 << 60))


def worker():
    picker, judge, settings = Engine(a.engine), Engine(a.judge, 64), None
    while True:
        _, _, job = todo.get()
        try:
            if job[0] == "judge":
                _, i, m = job
                _, s, _ = judge.search(pos[i] + ("" if pos[i].endswith("|") else " ") + m, a.judge_nodes)
                done.put((job, 3000 if s is None else -s))
            else:
                _, r, side, i, v = job
                if v != settings:
                    picker.send(f"setoption name Knobs value {v}")
                    settings = v
                done.put((job, picker.search(pos[i], a.nodes)[0]))
        except Exception as e:
            done.put((None, e))


for _ in range(a.threads):
    threading.Thread(target=worker, daemon=True).start()


def put(first, job):
    todo.put((first, next(count), job))


log = open(f"{a.dir}/judged.txt", "a")
trail, r, square = [], 0, 1e-3
while time.time() - T0 < a.hours * 3600:
    r += 1
    way = [rng.choice((-1, 1)) for _ in params]
    size = 1 / (1 + r / 200) ** 0.101
    sides = []
    for sign in (1, -1):
        sides.append([min(hi, max(lo, x + sign * w * step * size)) for x, w, (_, _, step, lo, hi) in zip(now, way, params)])
    batch = rng.sample(range(train), min(a.batch, train))
    for side in (0, 1):
        for i in batch:
            put(1, ("pick", r, side, i, text(sides[side])))
    moves, waiting, left = collections.defaultdict(dict), set(), 2 * len(batch)
    while left or waiting:
        job, result = done.get()
        if job is None:
            raise result
        if job[0] == "judge":
            _, i, m = job
            known[i, m] = result
            log.write(f"{i} {m} {result}\n")
            waiting.discard((i, m))
            continue
        left -= 1
        _, _, side, i, _ = job
        moves[i][side] = result
        if len(moves[i]) == 2 and moves[i][0] != moves[i][1]:
            for m in moves[i].values():
                if (i, m) not in known and (i, m) not in waiting:
                    waiting.add((i, m))
                    put(0, ("judge", i, m))
    log.flush()
    gains = [0.0 if m[0] == m[1] else expected(known[i, m[0]]) - expected(known[i, m[1]]) for i, m in moves.items()]
    gain = sum(gains) / len(gains)
    square = max(square * 0.98 + 0.02 * gain * gain, 1e-9) if r > 1 else gain * gain + 1e-9
    push = a.rate * max(-3, min(3, gain / math.sqrt(square))) / (1 + r / 50) ** 0.602
    now = [min(hi, max(lo, x + push * w * step)) for x, w, (_, _, step, lo, hi) in zip(now, way, params)]
    trail.append(now)
    if r % 10 == 0:
        half = trail[len(trail) // 2:]
        mean = [sum(c) / len(half) for c in zip(*half)]
        open(a.out, "w").write(text(mean) + "\n")
        differ = sum(m[0] != m[1] for m in moves.values()) / len(moves)
        print(f"{time.time() - T0:6.0f}s round {r} gain {1000 * gain:+.2f} differ {differ:.0%} judged {len(known)} | {text(mean)}", flush=True)
