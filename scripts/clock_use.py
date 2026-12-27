"""Thinking time of two engines over the same games: python3 scripts/clock_use.py OLD NEW [GAMES]

Both get the same openings and play both sides, with the clock of 40 moves in 20 seconds; the mean and the spread of the time taken show whether a new rule spends the same in all."""
import statistics, subprocess, sys, time
book = [l.split(": ")[1].split() for l in open("books/natural.txt") if ": " in l and l[0] != "#"]
games = book[7::97][: int(sys.argv[3]) if len(sys.argv) > 3 else 6]
def play(engine, game):
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def ask(text, end):
        p.stdin.write(text + "\n"); p.stdin.flush()
        for line in p.stdout:
            if line.startswith(end): return line.split()
    ask("uci", "uciok"); ask("setoption name Hash value 64\nucinewgame\nisready", "readyok")
    line, clock, used = list(game), 20000, []
    for n in range(80):  # the engine plays both sides, its clock counting every other move
        to_go = 40 - (n // 2) % 40
        t = time.time()
        best = ask(f"position startpos moves {' '.join(line)}\ngo wtime {clock} btime {clock} movestogo {to_go}", "bestmove")[1]
        ms = (time.time() - t) * 1000
        if best in ("(none)", "0000"): break
        used.append(ms); clock = int(max(clock - ms / 2, 50))
        line.append(best)
    p.stdin.write("quit\n"); p.stdin.flush(); p.wait()
    return used, clock
for e in sys.argv[1:3]:
    all_, left = [], []
    for g in games:
        u, c = play(e, g); all_ += u; left.append(c)
    print(f"{e[-30:]}: mean {statistics.mean(all_):.0f} ms, median {statistics.median(all_):.0f}, 10% {statistics.quantiles(all_, n=10)[0]:.0f}, 90% {statistics.quantiles(all_, n=10)[-1]:.0f}, clock left {statistics.mean(left):.0f}", flush=True)
