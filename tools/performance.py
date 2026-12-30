"""The rating at which v5's results against rated engines are the most likely ones, with a 95% range from resampling pairs.

    python3 tools/performance.py DIR [KIND]"""
import glob, os, random, re, sys
sys.argv.insert(1, "report") if sys.argv[1] != "report" else None
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v5_games import read
# CCRL Blitz and 40/15, one processor, lists of 25 and 24 December 2026
RATED = {"stockfish": (3793, 3628), "Reckless_0.9": (3770, 3620), "Berserk_13": (3725, 3585), "Viridithas_15": (3679, 3567), "Berserk_9": (3632, 3510),
         "Velvet_7.3": (3614, 3503), "Stockfish_11": (3564, 3491), "Koivisto_6": (3488, 3403), "Marvin_6.3": (3459, 3403), "Rice_7": (3483, 3399)}
# CCRL 40/2 FRC, list of 25 December 2026
FRC = {"stockfish": 4115, "Reckless_0.9": 4103, "Berserk_13": 4019, "Viridithas_15": 3963, "Berserk_9": 3829, "Velvet_7.3": 3799, "Marvin_6.3": 3643}
folder, kind = sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "blitz"
if kind == "two":
    RATED = {f: (r, r) for f, r in FRC.items()}
pairs = [(foe, p) for foe in RATED for f in sorted(glob.glob(f"{folder}/{kind}-{foe}-*.txt")) if (r := read(f)) for p in r[1]]


def rating(pairs, column):
    """The rating whose expected points equal the points made."""
    low, high, made = 2000, 4500, sum(p for _, p in pairs)
    for _ in range(40):
        mid = (low + high) / 2
        want = sum(2 / (1 + 10 ** ((RATED[f][column] - mid) / 400)) for f, _ in pairs)
        low, high = (mid, high) if want < made else (low, mid)
    return low


rng = random.Random(1)
for column, name in enumerate(("CCRL 40/2 FRC",) if kind == "two" else ("CCRL Blitz", "CCRL 40/15")):
    tries = sorted(rating(rng.choices(pairs, k=len(pairs)), column) for _ in range(2000))
    print(f"{name}: {rating(pairs, column):.0f}, 95% range {tries[50]:.0f} to {tries[1949]:.0f} ({2 * len(pairs)} games)")
for label, foes in (("top", ("stockfish", "Reckless_0.9", "Berserk_13", "Viridithas_15")), ("about 3500", ("Berserk_9", "Velvet_7.3", "Stockfish_11")), ("about 3400", ("Koivisto_6", "Marvin_6.3", "Rice_7"))):
    some = [x for x in pairs if x[0] in foes]
    if some:
        print(f"  {label}: {sum(p for _, p in some):g} of {2 * len(some)} points, by these alone {rating(some, 0):.0f} blitz")
