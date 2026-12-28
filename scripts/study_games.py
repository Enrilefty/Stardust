"""Where games against other engines were won and lost: python3 study_games.py DIR [KIND] (needs python-chess)."""
import collections, glob, os, re, statistics as st, sys
import chess, chess.pgn
folder, kind = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "blitz"
num = lambda k, s: (int(m[1]) if (m := re.search(rf"\b{k} (-?\d+)", s)) else None)
games, unmatched = [], 0
for path in sorted(glob.glob(f"{folder}/{kind}-*.pgn")):
    if not os.path.exists(path[:-4] + ".txt"): continue
    foe = os.path.basename(path)[len(kind) + 1:-8]
    logs = [l.rstrip("\n").split("\t", 1) for l in open(path[:-4] + ".log")]
    by = {n: [i for w, i in logs if w == n] for n in ("v5", foe)}
    used = {"v5": 0, foe: 0}
    f, parsed = open(path), []
    while (g := chess.pgn.read_game(f)): parsed.append(g)
    count = lambda g, name: sum(1 for n in g.mainline() if (n.parent.board().turn == chess.WHITE) == (g.headers["White"].split(" ")[0] == name))
    fits = {n: sum(count(g, n) for g in parsed) == len(by[n]) for n in by}
    for g in parsed:
        white = g.headers["White"].split(" ")[0] == "v5"
        moves = []
        for n in g.mainline():
            b = n.parent.board(); mine = (b.turn == chess.WHITE) == white; who = "v5" if mine else foe
            info = None
            if fits[who]: info = by[who][used[who]]; used[who] += 1
            c = re.search(r"([+-]?\d+\.\d+|[+-]?M\d+|#-?\d+)", " ".join(n.comments))
            s = None
            if c: s = float(c[1]) if "." in c[1] else (99.0 if "-" not in c[1] else -99.0)
            moves.append(dict(mine=mine, eval=None if s is None else s * (1 if white else -1), men=len(b.piece_map()), n=len(moves), info=info,
                              check=b.is_check(), capture=b.is_capture(n.move), fen=b.fen(), move=b.san(n.move)))
        r = g.headers["Result"]; score = 0.5 if r == "1/2-1/2" else float((r == "1-0") == white)
        games.append(dict(foe=foe, white=white, score=score, moves=moves, end=g.headers.get("Termination"), fits=fits, file=os.path.basename(path)))
print(len(games), "games; logs line up move for move:", sum(g["fits"]["v5"] for g in games), "for v5,", sum(g["fits"][g["foe"]] for g in games), "for the others")
wdl = lambda gs: "+%d =%d -%d" % tuple(sum(g["score"] == s for g in gs) for s in (1, .5, 0))
print("white", wdl([g for g in games if g["white"]]), " black", wdl([g for g in games if not g["white"]]))
print("endings:", collections.Counter((g["end"], g["score"]) for g in games).most_common())
print("\nfoe, record, white, black, average length in moves")
for foe in dict.fromkeys(g["foe"] for g in games):
    gs = [g for g in games if g["foe"] == foe]
    print(f"{foe:14} {wdl(gs):12} white {wdl([g for g in gs if g['white']]):10} black {wdl([g for g in gs if not g['white']]):10} {st.mean(len(g['moves']) for g in gs)/2:.0f}")


def first(g, mine, test, hold=2):
    """The first ply from which this side's own score passes the test `hold` times in a row."""
    m = [x for x in g["moves"] if x["mine"] == mine and x["eval"] is not None]
    return next((m[i] for i in range(len(m) - hold + 1) if all(test(x["eval"]) for x in m[i:i + hold])), None)


print("\nLOSSES: when each side first scored it 1.0 or more against v5, men on the board then")
late, men = [], []
for g in games:
    if g["score"] == 0:
        a, b = first(g, False, lambda e: e <= -1), first(g, True, lambda e: e <= -1)
        if a and b: late.append((b["n"] - a["n"]) / 2); men.append(b["men"])
        top = max((x["eval"] for x in g["moves"] if x["mine"] and x["eval"] is not None), default=0)
        print(f"  {g['foe']:14} {'white' if g['white'] else 'black'} {len(g['moves'])//2:3} moves; foe saw it at {a and a['n']//2+1}, v5 at {b and b['n']//2+1} ({b and b['men']} men); best v5 score before {top:+.2f} [{g['file']}]")
if late: print(f"  v5 noticed {st.mean(late):+.1f} moves later on average (median {st.median(late):+.1f}); later in {sum(x > 0 for x in late)} of {len(late)}; men {st.median(men)}")
print("WINS: the same for v5's side")
early = []
for g in games:
    if g["score"] == 1:
        a, b = first(g, True, lambda e: e >= 1), first(g, False, lambda e: e >= 1)
        if a and b: early.append((b["n"] - a["n"]) / 2)
if early: print(f"  v5 saw it {st.mean(early):+.1f} moves before the other (median {st.median(early):+.1f}), {len(early)} games")
d = [g for g in games if g["score"] == .5]
for lim in (1, 1.5, 2):
    print(f"DRAWS where v5 scored itself {lim}+ twice in a row: {sum(bool(first(g, True, lambda e: e >= lim)) for g in d)} of {len(d)}; both sides agreed: {sum(bool(first(g, True, lambda e: e >= lim)) and bool(first(g, False, lambda e: e >= lim)) for g in d)}; other side had it: {sum(bool(first(g, False, lambda e: e <= -lim)) for g in d)}")

print("\nSEARCH by stage (median depth, positions in thousands, seconds), games whose logs line up for both")
both = [g for g in games if all(g["fits"].values())]
for foe in [None] + list(dict.fromkeys(g["foe"] for g in both)):
    for lo, hi in ((0, 40), (40, 80), (80, 400)):
        row = []
        for mine in (True, False):
            x = [m["info"] for g in both if foe in (None, g["foe"]) for m in g["moves"] if m["mine"] == mine and lo <= m["n"] < hi and m["info"]]
            x = [i for i in x if num("nodes", i) and num("time", i) is not None and num("depth", i)]
            if x: row.append(f"depth {st.median(num('depth', i) for i in x):4.0f} nodes {st.median(num('nodes', i) for i in x)/1000:7,.0f}k time {st.mean(num('time', i) for i in x)/1000:4.1f}s")
        if len(row) == 2: print(f"  {foe or 'ALL':14} moves {lo//2+1:3}-{hi//2:3}: v5 {row[0]} | other {row[1]}")
print("\nTIME: clock left for v5 at the end (120 s + 1 s a move), by result")
for s in (1, .5, 0):
    left = []
    for g in games:
        if g["score"] == s and g["fits"]["v5"]:
            t = [num("time", m["info"]) or 0 for m in g["moves"] if m["mine"]]; left.append(120 + len(t) - sum(t) / 1000)
    if left: print(f"  score {s}: median {st.median(left):.0f} s, least {min(left):.0f} s ({len(left)} games)")
drops = collections.Counter(); total = collections.Counter()
for g in games:
    m = [x for x in g["moves"] if x["mine"] and x["eval"] is not None]
    for a, b in zip(m, m[1:]):
        k = "31-32" if a["men"] > 30 else "21-30" if a["men"] > 20 else "11-20" if a["men"] > 10 else "6-10" if a["men"] > 5 else "3-5"
        total[k] += 1; drops[k] += a["eval"] - b["eval"] >= .5 and abs(a["eval"]) < 3
print("\nv5's own score falls by 0.5 or more in one move, by men on the board:", {k: f"{drops[k]}/{total[k]} = {100*drops[k]/total[k]:.1f}%" for k in total})
