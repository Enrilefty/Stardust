"""Depth, positions and time on every move of the clock games, from the logs stages.py and progress.py keep.

    python3 scripts/move_log.py DIR [OUT.tsv]     DIR holds *-FOE-*.log beside *.pgn

OUT gets one line a move: game, side, move number, engine, depth, seldepth, nodes, milliseconds, score."""
import collections, glob, os, re, statistics as st, sys


def games(pgn):
    for g in re.split(r"\n(?=\[Event )", open(pgn).read()):
        t = dict(re.findall(r'\[(\w+) "([^"]*)"\]', g))
        if "White" in t:
            yield t, re.findall(r"(?:^|\s)([KQRBNa-hO][^\s{]*)\s*\{([^}]*)\}", g.split("]\n\n", 1)[1])


def number(info, key):
    m = re.search(rf"\b{key} (-?\d+)", info)
    return int(m[1]) if m else None


def main(folder, out=None):
    rows = []
    for log in sorted(glob.glob(f"{folder}/*.log")):
        name = os.path.basename(log)[:-4]
        if not os.path.exists(log[:-4] + ".pgn"):
            continue
        lines = [l.rstrip("\n").split("\t", 1) for l in open(log)]
        at = 0
        for n, (t, moves) in enumerate(games(log[:-4] + ".pgn")):
            side, first = t["FEN"].split()[1], int(t["FEN"].split()[5])
            for i, (san, _) in enumerate(moves):
                white = (side == "w") == (i % 2 == 0)
                foe = "stockfish" in t["White" if white else "Black"].lower()
                # A move without a report (from the tables, say) has no line: keep the two in step by the engine's name.
                if at >= len(lines) or ("stockfish" in lines[at][0].lower()) != foe:
                    continue
                info = lines[at][1]
                at += 1
                ply = i + (side == "b")
                rows.append((f"{name}.{n}", "white" if white else "black", first + ply // 2, i // 2 + 1, "stockfish" if foe else name.split("-")[0],
                             number(info, "depth"), number(info, "seldepth"), number(info, "nodes"), number(info, "time"), number(info, "cp"), san))
    if out:
        with open(out, "w") as f:
            f.write("game\tside\tmove\tof_game\tengine\tdepth\tseldepth\tnodes\tms\tcp\tsan\n")
            f.writelines("\t".join(map(str, r)) + "\n" for r in rows)
    by = collections.defaultdict(list)
    for r in rows:
        by[r[4]].append(r)
    print(f"{len({r[0] for r in rows})} games, {len(rows)} moves")
    print(f"{'engine':11} {'moves':>6} {'depth':>6} {'sel':>5} {'ms':>6} {'most ms':>8} {'positions':>10} {'a second':>9}")
    for e, r in sorted(by.items()):
        r = [x for x in r if x[5] and x[7] and x[8] is not None]
        ms = sum(x[8] for x in r)
        print(f"{e:11} {len(r):6} {st.mean(x[5] for x in r):6.1f} {st.mean(x[6] or 0 for x in r):5.1f} {ms / len(r):6.0f} {max(x[8] for x in r):8} "
              f"{sum(x[7] for x in r) / len(r):10,.0f} {sum(x[7] for x in r) / max(ms, 1) * 1000:9,.0f}")
    print("milliseconds (and depth) by move of the time control, 5 moves together")
    for e, r in sorted(by.items()):
        part = collections.defaultdict(list)
        for x in r:
            if x[8] is not None and x[5]:
                part[(x[3] - 1) % 40 // 5].append(x)
        print(f"{e:11}", "  ".join(f"{st.mean(y[8] for y in part[k]):5.0f} ({st.mean(y[5] for y in part[k]):.0f})" for k in sorted(part)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
