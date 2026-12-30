"""Writes everything version 5 and the small network played and learned into docs/records/v5: results per network, format and opponent
with depth and speed, ratings, every game as PGN, and the training curves.

    python3 tools/record_v5.py GAMES OUT NAME=TRAINING-LOG [NAME=TRAINING-LOG ...]"""
import collections, csv, glob, gzip, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v5_games import KINDS, read

games, out, logs = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out, exist_ok=True)
rows, ratings = [], []
for folder in sorted(glob.glob(f"{games}/*/")):
    name = os.path.basename(folder[:-1])
    for kind in KINDS:
        if not (files := [f for f in sorted(glob.glob(f"{folder}{kind}-*.txt")) if read(f)]):
            continue
        for foe in sorted({re.match(rf"{kind}-(.+)-\d+\.txt", os.path.basename(f))[1] for f in files}):
            mine = [f for f in files if re.fullmatch(rf"{kind}-{re.escape(foe)}-\d+\.txt", os.path.basename(f))]
            if not mine:
                continue
            wdl = [sum(read(f)[0][i] for f in mine) for i in range(3)]
            seen = collections.defaultdict(lambda: [0, 0, 0, 0])  # moves, depths, positions, milliseconds
            for f in mine:
                for l in open(f[:-4] + ".log", errors="replace") if os.path.exists(f[:-4] + ".log") else ():
                    who, _, info = l.partition("\t")
                    got = [re.search(rf"\b{k} (\d+)", info) for k in ("depth", "nodes", "time")]
                    if all(got):
                        for i, x in enumerate([1] + [int(m[1]) for m in got]):
                            seen[who][i] += x
            pgn = "".join(open(f[:-4] + ".pgn").read() for f in mine if os.path.exists(f[:-4] + ".pgn"))
            numbers = lambda s: (s[0], round(s[1] / s[0], 1), round(s[3] / s[0]), round(s[2] / max(s[3], 1))) if s[0] else ("",) * 4
            rows.append([name, kind, foe, sum(wdl), *wdl, *numbers(seen["v5"]), *numbers(seen[foe])[1:], pgn.count("time forfeit")])
        if any(f.endswith(".pgn") for f in glob.glob(f"{folder}{kind}-*")):
            with gzip.GzipFile(f"{out}/{name}-{kind}.pgn.gz", "wb", mtime=0) as z:
                for f in sorted(glob.glob(f"{folder}{kind}-*.pgn")):
                    z.write(open(f, "rb").read())
        if kind in ("blitz", "long", "two"):
            said = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "performance.py"), folder, kind],
                                  capture_output=True, text=True).stdout
            want = {"blitz": "CCRL Blitz", "long": "CCRL 40/15", "two": "CCRL 40/2"}[kind]
            if m := re.search(rf"{want}[^:]*: (\d+), 95% range (\d+) to (\d+) \((\d+) games\)", said):
                ratings.append([name, kind, *m.groups()])


def write(name, head, rows):
    with open(f"{out}/{name}.csv", "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([head] + rows)


write("results", "folder,format,opponent,games,wins,draws,losses,v5_moves,v5_depth,v5_ms_a_move,v5_thousand_positions_a_second,"
      "opponent_depth,opponent_ms_a_move,opponent_thousand_positions_a_second,lost_on_time".split(","), rows)
write("ratings", "folder,format,rating,low,high,games".split(","), ratings)
curve = []
for log in logs:
    name, path = log.split("=", 1)
    for l in open(path, errors="replace"):
        if m := re.match(r"epoch (\d+): held-out loss ([\d.]+), lr ([\d.]+),.*?([\d.]+)(?: of [\d.]+)? billion positions", l):
            curve.append([name, m[1], m[4], m[2], m[3]])
write("training", "network,epoch,billion_positions,error_on_unseen_positions,learning_rate".split(","), curve)
print(f"{len(rows)} matches, {sum(r[3] for r in rows)} games, {len(ratings)} ratings, {len(curve)} epochs")
