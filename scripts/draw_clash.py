"""Draws the v4 network with products across the two sides: assets/paper/clash.png."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
INK, SOFT, YOU, THEM, NEW, LINE = "#1d1d1f", "#6b6b70", "#2f6fb3", "#b5543a", "#6a4fb0", "#b9b9be"
fig, ax = plt.subplots(figsize=(15, 9.2), dpi=150)
ax.set_xlim(0, 150); ax.set_ylim(0, 92); ax.axis("off")
fig.patch.set_facecolor("white")
plt.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
def box(x, y, w, h, title, sub="", c=INK, fill="#ffffff", size=13):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fill, ec=c, lw=1.6))
    ax.text(x + w / 2, y + h / 2 + (1.7 if sub else 0), title, ha="center", va="center", color=c, fontsize=size, weight="bold")
    if sub: ax.text(x + w / 2, y + h / 2 - 2.1, sub, ha="center", va="center", color=SOFT, fontsize=10.5)
def arrow(a, b, c=LINE, w=1.8):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=c, lw=w, shrinkA=0, shrinkB=0, mutation_scale=14))
ax.text(4, 87, "Stardust v4: the clash network", fontsize=22, weight="bold", color=INK)
ax.text(4, 82.6, "Each side's neurons are multiplied by the other side's, not only by its own", fontsize=13, color=SOFT)
for x, t in ((13, "Board"), (41.5, "First layer"), (77, "Products"), (108, "Hidden layers"), (136.5, "Output")):
    ax.text(x, 75.5, t, ha="center", fontsize=12, color=SOFT)
# the board, once from each side
pieces = {(4, 0): "♔", (3, 0): "♕", (0, 0): "♖", (5, 2): "♘", (4, 3): "♙", (3, 1): "♙", (6, 1): "♙", (7, 1): "♙", (4, 7): "♚", (0, 7): "♜", (2, 5): "♞", (4, 4): "♟", (5, 6): "♟", (6, 6): "♟", (3, 6): "♛"}
def board(x0, y0, flip, c, label):
    s = 2.1
    for f in range(8):
        for r in range(8):
            ax.add_patch(plt.Rectangle((x0 + f * s, y0 + r * s), s, s, fc="#ececef" if (f + r) % 2 else "#cfcfd4", lw=0))
    for (f, r), p in pieces.items():
        ax.text(x0 + (f + .5) * s, y0 + ((7 - r if flip else r) + .45) * s, p, fontsize=13, ha="center", va="center", family="DejaVu Sans", color=INK)
    ax.add_patch(plt.Rectangle((x0, y0), 8 * s, 8 * s, fill=False, ec=c, lw=1.6))
    ax.text(x0 + 4 * s, y0 - 2.6, label, ha="center", fontsize=11, color=c, weight="bold")
board(4.6, 50, False, YOU, "seen by the side to move")
board(4.6, 17, True, THEM, "seen by the other side")
box(32, 60, 19, 9, "low half", "384 neurons", YOU, "#eef4fb"); box(32, 48.5, 19, 9, "high half", "384 neurons", YOU, "#eef4fb")
box(32, 27, 19, 9, "low half", "384 neurons", THEM, "#fbf0ec"); box(32, 15.5, 19, 9, "high half", "384 neurons", THEM, "#fbf0ec")
arrow((22, 58.5), (31, 58.5), YOU); arrow((22, 25.5), (31, 25.5), THEM)
ax.text(41.5, 41.8, "768 neurons a side", ha="center", fontsize=11, color=SOFT)
P = {"mine": 61.5, "ab": 47.2, "ba": 32.8, "theirs": 18.5}
box(66, P["mine"] - 1.5, 22, 9, "mine × mine", "192 products", YOU, "#eef4fb")
box(66, P["ab"] - 1.5, 22, 9, "mine × theirs", "192 products", NEW, "#f2eefb")
box(66, P["ba"] - 1.5, 22, 9, "theirs × mine", "192 products", NEW, "#f2eefb")
box(66, P["theirs"] - 1.5, 22, 9, "theirs × theirs", "192 products", THEM, "#fbf0ec")
L = {"ul": 64.5, "uh": 53, "tl": 31.5, "th": 20}
for a, b, c in (("ul", "mine", YOU), ("uh", "mine", YOU), ("ul", "ab", NEW), ("th", "ab", NEW), ("tl", "ba", NEW), ("uh", "ba", NEW), ("tl", "theirs", THEM), ("th", "theirs", THEM)):
    arrow((51, L[a]), (65.4, P[b] + 3), c, 2.0 if c == NEW else 1.3)
ax.add_patch(FancyBboxPatch((63.4, 28.8), 27.2, 28.4, boxstyle="round,pad=0,rounding_size=1.5", fill=False, ec=NEW, lw=1.3, ls=(0, (5, 4))))
ax.text(77, 43.1, "new: the two sides meet", ha="center", va="center", fontsize=11.5, color=NEW, weight="bold")
box(98, 49, 20, 10, "16 neurons", "value and square"); box(98, 29, 20, 10, "32 neurons", "")
for y in P.values(): arrow((88, y + 3), (97.2, 54), LINE, 1.2)
arrow((108, 49), (108, 39.8), INK)
box(127, 49, 19, 10, "Score", "who stands better")
box(127, 29, 19, 10, "Expected error", "how far off it may be")
arrow((118, 54), (126.3, 54), INK, 1.4); arrow((118, 34), (126.3, 34), INK, 1.4)
arrow((118, 37), (126.3, 50.5), INK, 1.4); arrow((118, 51), (126.3, 37.5), INK, 1.4)
ax.text(108, 24.6, "16 sets, chosen by the number\nof pieces and whether queens\nare on the board", ha="center", va="top", fontsize=10.5, color=SOFT, linespacing=1.4)
ax.text(4, 6.4, "The first layer is worked out once and used by both kinds of product. Half of the neurons are paired within their side, half across,", fontsize=11, color=SOFT)
ax.text(4, 3.2, "so there are 768 products, as many as in an ordinary network of this size. A normal move changes two inputs a side: the first layer is updated, not redone.", fontsize=11, color=SOFT)
fig.savefig("assets/paper/clash.png", facecolor="white", bbox_inches="tight", pad_inches=0.35)
