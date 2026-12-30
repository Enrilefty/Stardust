"""Draws the paper's two result figures: python3 assets/paper/results.py
Numbers are from docs/EXPERIMENTS.md, docs/HISTORY.md and docs/SEARCH.md."""
from pathlib import Path

HERE = Path(__file__).parent
INK, TEXT, MUTED, GRID, BLUE, GRAY = "#191919", "#191919", "#5f5f5f", "#e3e3e3", "#1f5fa8", "#8a8a8a"


def text(x, y, s, size=14, color=TEXT, anchor="start", weight=400):
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def line(x1, y1, x2, y2, color=GRID, width=1.0, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{d}/>'


def dot(x, y, filled, color=BLUE):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{color if filled else "#ffffff"}" stroke="{color}" stroke-width="2"/>'


def save(name, w, h, title, body):
    (HERE / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'font-family="Helvetica, Arial, sans-serif" role="img" aria-label="{title}">\n<title>{title}</title>\n'
        f'<rect width="{w}" height="{h}" fill="#ffffff"/>\n' + "\n".join(body) + "\n</svg>\n")


def strength():
    w, h, left, right, top, bottom = 860, 480, 70, 650, 70, 420
    x = lambda b: left + (right - left) * b / 106
    y = lambda e: bottom - (bottom - top) * (e - 3520) / 290
    s = [text(left, 28, "v5's estimated rating as it trains", 18, weight=700),
         text(left, 50, "Our own estimate at 2 min + 1 s, on CCRL Blitz's scale. Bars: 95%, chance only.", 13.5, MUTED)]
    for e in range(3550, 3801, 50):
        s += [line(left, y(e), right, y(e)), text(left - 10, y(e) + 5, f"{e:,}", 13, MUTED, "end")]
    for b in (0, 20, 40, 60, 80, 100):
        s.append(text(x(b), bottom + 24, str(b), 13, MUTED, "middle"))
    s.append(text((left + right) / 2, bottom + 46, "Training positions (billions)", 13.5, MUTED, "middle"))
    for e, name in ((3793, "Stockfish 19"), (3770, "Reckless 0.9.0"), (3725, "Berserk 13"), (3679, "Viridithas 15.0.0"), (3632, "Berserk 9"), (3564, "Stockfish 11")):
        s += [line(right, y(e), right + 12, y(e), GRAY, 2), text(right + 18, y(e) + 5, f"{name}, {e:,}", 13, MUTED)]
    pts = [(2.5, 3570, 3533, 3607, 1), (5, 3598, 3570, 3624, 1), (10, 3624, 3598, 3648, 1), (15.5, 3612, 3591, 3634, 0), (20, 3637, 3616, 3656, 1),
           (25, 3619, 3597, 3638, 0), (30, 3621, 3593, 3648, 0), (40, 3633, 3617, 3650, 0), (50, 3639, 3624, 3655, 1), (60, 3642, 3629, 3655, 0),
           (75, 3640, 3618, 3664, 0), (90, 3638, 3622, 3654, 0), (100, 3655, 3624, 3689, 1)]
    named = {2.5, 5, 10, 20, 50, 100}
    done = [p for p in pts if p[4]]
    s.append('<polyline fill="none" stroke="%s" stroke-width="2" points="%s"/>' % (BLUE, " ".join(f"{x(p[0]):.1f},{y(p[1]):.1f}" for p in done)))
    for b, e, lo, hi, full in pts:
        s += [line(x(b), y(lo), x(b), y(hi), BLUE, 2), dot(x(b), y(e), full)]
        if b in named:
            s.append(text(x(b) + 8, y(e) + (18 if b < 10 else -10), f"{e:,}", 14, weight=700))
    s.append(text(x(62), y(3590), "hollow: copies caught in mid-training", 12.5, MUTED, "middle"))
    save("v5-strength.svg", w, h, "Estimated rating of v5 against positions trained", s)


ROWS = [
    ("Training and data", None),
    ("Leela's data, round 1", 106.9, 28.0, 1), ("Round 2", 19.3, 10.5, 1), ("Round 3", 17.3, 9.8, 1), ("Round 4", 5.8, 10.1, 0),
    ("Positions from inside searches *", 44, 26, 1), ("Weights saved without cutting *", 22.4, 10.1, 1), ("v5: 20 against 10 billion *", 23, 12, 1),
    ("Network shapes", None),
    ("Threatened pieces as inputs, first try", -11.6, 9.5, 0), ("Doubletake", -20.0, 12.1, 0), ("Mentor", -45.5, 17.8, 0),
    ("Two hidden layers, short training *", -43.7, 27.0, 0), ("10,240 neurons, three-bit weights *", -71, 39, 0),
    ("Search and speed", None),
    ("26 settings learned from games †", 43, 20, 1), ("12 more settings †", 91, 20, 1), ("Speed work, together", 54.0, 18.7, 1), ("Better use of the clock", 16.3, 9.4, 1),
    ("A leaner tree", -17.6, 11.4, 0), ("Learned: ranker of moves †", -149, 22, 0), ("Learned: verdicts on nodes †", -45, 23, 0), ("Learned: move pruner, round 5", -70, 53, 0),
]


def forest():
    w, left, right, top, step = 860, 330, 760, 104, 25
    h = top + step * len(ROWS) + 62
    x = lambda e: left + (right - left) * (e + 180) / 320
    end = top + step * len(ROWS) - 8
    s = [text(24, 28, "What was tried, and what it was worth", 18, weight=700),
         text(24, 50, "Elo against the version of that day, with 95% margins.", 13.5, MUTED),
         dot(30, 72, True), text(42, 77, "kept", 13.5), dot(100, 72, False, GRAY), text(112, 77, "dropped", 13.5)]
    for e in range(-150, 101, 50):
        s += [line(x(e), top - 12, x(e), end, INK if e == 0 else GRID, 1.2 if e == 0 else 1),
              text(x(e), end + 18, f"{e:+d}".replace("-", "−") if e else "0", 13, MUTED, "middle")]
    for i, r in enumerate(ROWS):
        y = top + i * step + 4
        if r[1] is None:
            s.append(text(24, y + 5, r[0], 14, weight=700))
            continue
        name, e, m, kept = r
        c = BLUE if kept else GRAY
        s += [text(36, y + 5, name, 13.5), line(x(e - m), y, x(e + m), y, c, 2), dot(x(e), y, kept, c),
              text(w - 14, y + 5, f"{e:+g} ± {m:g}".replace("-", "−"), 13, TEXT, "end")]
    s.append(text(24, h - 14, "Games at 60 s + 0.6 s, except: * a fixed number of positions a move, † fast games. Different versions, so the bars do not add up.", 12.5, MUTED))
    save("all-results.svg", w, h, "Elo of every main experiment with its margin", s)


strength()
forest()
