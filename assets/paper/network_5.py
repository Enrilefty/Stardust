"""Figure: the inputs and layers of the v5 network. Every highlight is computed from the position.

    python3 assets/paper/network_5.py   (needs matplotlib)"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import attack_pairs as ap
import inputs as ip

plt.rcParams.update({"font.family": ["STIX Two Text", "DejaVu Sans"], "font.size": 9.5, "svg.fonttype": "path"})
INK, SOFT, LINE, DARK, OURS, WARM = "#1a1a1a", "#5f5f5f", "#b8b8b8", "#e9e9e6", "#1f5fa8", "#c2541b"
FEN = "3r2k1/5ppp/4pn2/1P1bP3/2BP4/1P3N2/5PPP/4R1K1 w - - 0 1"
BOARD = {}
for r, row in enumerate(FEN.split()[0].split("/")):
    f = 0
    for c in row:
        if c.isdigit():
            f += int(c)
        else:
            BOARD[(7 - r) * 8 + f] = c
            f += 1
GLYPH = dict(zip("pnbrqk", "♟♞♝♜♛♚"))
SIDE = {s: int(c.islower()) for s, c in BOARD.items()}
KIND = {s: "pnbrqk".index(c.lower()) for s, c in BOARD.items()}


def reach(s):
    if KIND[s] == 0:
        up = -1 if SIDE[s] else 1
        return ap.walk([(-1, up), (1, up)], s, False)
    if KIND[s] == 5:
        return ap.walk(ip.KING, s, False)
    return ap.walk(ap.STEPS[KIND[s] + 1], s, KIND[s] > 1, BOARD)


PAIRS = [(a, b) for a in BOARD if KIND[a] < 5 for b in reach(a) if b in BOARD and KIND[b] < 5]
# The same facts as rows, seen by White, whose king is on g1: files are mirrored back.
rows = ip.inputs(FEN, False)
unflip = lambda s: s ^ 7
VERDICT = {}
for x in rows:
    if ip.VERDICTS <= x < ip.PAWNS:
        x -= ip.VERDICTS
        VERDICT[unflip(x % 64)] = x // 640
PASSED = [unflip(x - ip.PASSED + 8) if x - ip.PASSED < 48 else unflip(x - ip.PASSED - 40) for x in rows if ip.PASSED <= x < ip.MATERIAL]
NUMBER = {v: k for k, v in ip.PAWN_PAIR.items()}
square = lambda p: unflip(p % 48 + 8)
PAWNS = [tuple(map(square, NUMBER[x - ip.PAWNS])) for x in rows if ip.PAWNS <= x < ip.PASSED]

fig = plt.figure(figsize=(13.2, 10.4), facecolor="white")
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 132)
ax.set_ylim(0, 104)
ax.axis("off")


def text(x, y, s, size=9.5, color=INK, **k):
    return ax.text(x, y, s, fontsize=size, color=color, **{"va": "center", "ha": "left", **k})


def board(x, y, w, strong=()):
    q = w / 8
    for s in range(64):
        f, r = s % 8, s // 8
        ax.add_patch(Rectangle((x + f * q, y + r * q), q, q, fc="white" if (f + r) % 2 else DARK, ec="none", zorder=1))
    ax.add_patch(Rectangle((x, y), w, w, fc="none", ec=SOFT, lw=0.7, zorder=2))
    at = lambda s: (x + (s % 8 + 0.5) * q, y + (s // 8 + 0.5) * q)
    for s, c in BOARD.items():
        alpha = 1 if s in strong else 0.28
        px, py = at(s)
        g = GLYPH[c.lower()]
        ax.text(px, py - 0.03, g, fontsize=q * 6.1, family="DejaVu Sans", ha="center", va="center", color=INK, alpha=alpha, zorder=5)
        if not SIDE[s]:
            ax.text(px, py - 0.03, g, fontsize=q * 4.4, family="DejaVu Sans", ha="center", va="center", color="white", alpha=alpha, zorder=6)
    return at


def arrow(a, b, color=SOFT, lw=0.9, z=4, **k):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=6.5, color=color, lw=lw, zorder=z, shrinkA=k.pop("shrinkA", 0), shrinkB=k.pop("shrinkB", 0), **k))


text(4, 100.4, "The v5 network: what it sees and how it decides", 17, weight="bold")
text(4, 97.1, "A design, not yet trained. All six boards show the same position; highlights are computed by the engine's own input rules.", 10, SOFT)

W, X0, X1, TOP = 13.2, 4, 31.5, 78.5
GAPY = 20.2
items = [
    ("Pieces", 90112, "each piece, by the\nking's square and the\nmaterial faced"),
    ("Attack pairs", 54236, "who attacks or\nprotects whom, from\nwhere to where"),
    ("Exchange results", 1280, "lost (filled) or even\n(ring) if captures\nbegan now"),
    ("Pawn pairs", 1488, "pawns on the same or\nneighbouring files"),
    ("Passed pawns", 96, "no enemy pawn can\nstop them any more"),
    ("Material", 2998, "everything left on\nthe board, as a whole"),
]
text(4, 94, "a", 12, weight="bold")
text(5.8, 94, "Inputs", 11.5, weight="bold")
for i, (name, n, what) in enumerate(items):
    x, y = (X0, X1)[i % 2], TOP - (i // 2) * GAPY - 1.6
    ours = name == "Exchange results"
    if ours:
        ax.add_patch(FancyBboxPatch((x - 1.2, y - 1.3), 26.4, W + 2.6, boxstyle="round,pad=0,rounding_size=0.8", fc="#f1f6fc", ec=OURS, lw=1.1, zorder=0))
    if name in ("Pieces", "Material"):
        strong = set(BOARD)
    elif name == "Attack pairs":
        strong = {s for p in PAIRS for s in p}
    elif ours:
        strong = set(VERDICT)
    elif name == "Pawn pairs":
        strong = {s for p in PAWNS for s in p}
    else:
        strong = set(PASSED)
    at = board(x, y, W, strong)
    if name == "Pieces":
        king = next(s for s, c in BOARD.items() if c == "K")
        ax.add_patch(Rectangle((at(king)[0] - W / 16, at(king)[1] - W / 16), W / 8, W / 8, fc="none", ec=INK, lw=1.4, zorder=7))
    if name == "Attack pairs":
        for a, b in PAIRS:
            arrow(at(a), at(b), WARM if SIDE[a] != SIDE[b] else SOFT, 0.9 if SIDE[a] != SIDE[b] else 0.6, 7, shrinkA=3, shrinkB=3)
    if ours:
        for s, v in VERDICT.items():
            ax.add_patch(Circle(at(s), W / 17, fc="#9cc0e8" if v == 0 else "none", ec=OURS, lw=1.5, zorder=3))
    if name == "Pawn pairs":
        for a, b in PAWNS:
            (xa, ya), (xb, yb) = at(a), at(b)
            ax.plot([xa, xb], [ya, yb], color=WARM if SIDE[a] != SIDE[b] else SOFT, lw=0.9, zorder=3)
    if name == "Passed pawns":
        for s in PASSED:
            end = at(s % 8 + (0 if SIDE[s] else 56))
            arrow(at(s), end, WARM, 1.2, 7, shrinkA=4)
    tx = x + W + 1.1
    text(tx, y + W - 1.0, name, 10.2, OURS if ours else INK, weight="bold")
    text(tx, y + W - 3.3, f"{n:,} rows", 9.5, INK)
    text(tx, y + W - 5.1, what, 7.7, SOFT, va="top", linespacing=1.25)
text(X0, 34.4, "Orange: between opponents.  Grey: within one side.", 8.3, SOFT)

# Layers
text(62, 94, "b", 12, weight="bold")
text(63.8, 94, "Layers", 11.5, weight="bold")


def layer(x, y, w, h, title, sub, color=INK, fc="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc=fc, ec=color, lw=1.1, zorder=3))
    text(x + w / 2, y + h / 2 + (0.95 if sub else 0), title, 11, color, ha="center", weight="bold", zorder=4)
    if sub:
        text(x + w / 2, y + h / 2 - 1.15, sub, 8, SOFT, ha="center", zorder=4)


layer(66, 80, 24, 7.4, "1,024 neurons", "seen by the side to move")
layer(66, 48, 24, 7.4, "1,024 neurons", "seen by the opponent")
text(78, 89.4, "150,210 rows, about 64 in use", 8.6, SOFT, ha="center")
text(78, 46.0, "the same rows, board turned round", 8.6, SOFT, ha="center")
arrow((59.2, 83.7), (65.6, 83.7), INK, 1.1)
arrow((59.2, 51.7), (65.6, 51.7), INK, 1.1)
ax.plot([58.2, 59.2, 59.2, 58.2], [92.5, 92.5, 36.8, 36.8], color=INK, lw=1.1)
layer(73.5, 63.6, 16.5, 8.2, "Multiply pairs", "of neurons")
arrow((80, 80), (80, 72.1), INK, 1.1)
arrow((80, 55.4), (80, 63.3), INK, 1.1)
layer(95, 63.6, 9.5, 8.2, "32", "neurons")
layer(108.5, 63.6, 9.5, 8.2, "32", "neurons")
arrow((90, 67.7), (94.7, 67.7), INK, 1.1)
arrow((104.5, 67.7), (108.2, 67.7), INK, 1.1)
text(106.5, 60.9, "32 versions of these layers, chosen by\nthe number of pieces and who has a queen", 8.3, SOFT, ha="center", va="top", linespacing=1.3)
layer(104.5, 80, 12, 7.4, "Score", "who is better")
layer(118.3, 80, 11.4, 7.4, "Doubt", "expected error", OURS, "#f1f6fc")
arrow((112.2, 71.8), (110.5, 79.7), INK, 1.1)
arrow((115.2, 71.8), (123.4, 79.7), OURS, 1.1)
layer(104.5, 48, 25.2, 6.6, "Search", "a sure score cuts branches sooner", OURS, "#f1f6fc")
ax.add_patch(FancyArrowPatch((126.8, 80), (126.8, 54.9), arrowstyle="-|>", mutation_scale=9, color=OURS, lw=1.3, zorder=3))
text(125.9, 74.6, "steers", 8.5, OURS, ha="right", style="italic")

# Charts
AX = {"spines": ("top", "right", "left")}
text(4, 29.6, "c", 12, weight="bold")
text(5.8, 29.6, "Cost depends on what changes, not on size", 11.5, weight="bold")
text(5.8, 27.4, "Rows changed by a legal move, per side (1,000 positions from games)", 8.8, SOFT)
c = fig.add_axes([0.145, 0.045, 0.30, 0.20])
names = [n for n, _, _ in items]
changed = [2.07, 6.03, 0.96, 1.45, 0.03, 0.14]
c.barh(range(6), changed, height=0.58, color=[SOFT, SOFT, OURS, SOFT, SOFT, SOFT])
for i, v in enumerate(changed):
    c.text(v + 0.09, i, f"{v:.2f}", va="center", fontsize=9, color=INK)
c.set_yticks(range(6), names, fontsize=9.5)
c.invert_yaxis()
c.set_xlim(0, 7)
c.set_xticks([])
text(62, 29.6, "d", 12, weight="bold")
text(63.8, 29.6, "What the attack pairs cost in play", 11.5, weight="bold")
text(63.8, 27.4, "Time for the same search, 1.00 = without them (rows of zeros, first version of the code)", 8.8, SOFT)
d = fig.add_axes([0.635, 0.045, 0.30, 0.20])
bars = [("1,024 \N{RIGHTWARDS ARROW} 16 \N{RIGHTWARDS ARROW} 32, PC", 1.39), ("v3 network, PC", 1.43), ("1,024 \N{RIGHTWARDS ARROW} 16 \N{RIGHTWARDS ARROW} 32, Mac", 1.46), ("v3 network, Mac", 1.62)]
d.barh(range(4), [v for _, v in bars], height=0.5, color=SOFT)
for i, (_, v) in enumerate(bars):
    d.text(v + 0.02, i, f"\N{MULTIPLICATION SIGN}{v:.2f}", va="center", fontsize=9, color=INK)
d.axvline(1, color=INK, lw=0.9, ls=(0, (3, 2)))
d.set_yticks(range(4), [n for n, _ in bars], fontsize=9.5)
d.invert_yaxis()
d.set_xlim(0, 1.8)
d.set_xticks([])
for a in (c, d):
    a.spines[["top", "right", "bottom"]].set_visible(False)
    a.spines["left"].set_color(LINE)
    a.tick_params(length=0)
text(4, 1.6, "Blue: our own form of an input (earlier relatives: Giraffe, Monty) and our use of the expected error to steer pruning. The other inputs build on published work, credited in the text.", 8.4, SOFT)
for ext in ("png", "svg"):
    fig.savefig(os.path.join(HERE, "network-5." + ext), dpi=170, facecolor="white")
print("verdicts", VERDICT, "passed", PASSED, "pairs", len(PAIRS), "rows on", len(rows))
