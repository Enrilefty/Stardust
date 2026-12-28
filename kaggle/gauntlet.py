"""Estimates a version's CCRL rating: games against engines whose CCRL 40/15 rating is known.

    gauntlet.py REF HOURS        (python3 kaggle/launch.py gauntlet REF)

CCRL-like conditions: 40 moves a minute, repeating, level openings, 256 MB, endgame tables, AVX2
builds, one core left free. The rating is the one that best explains all results at once, with the
rivals held at their CCRL ratings (1 CPU, list of 24 December 2026). It is an estimate: another
processor, a faster clock and few rivals; CCRL's own number can differ by more than the margin.
"""
import collections, math, os, re, subprocess, sys, time, urllib.request

REF, HOURS, T0 = sys.argv[1], float(sys.argv[2]), time.time()
GH = "https://github.com/{}/releases/download/{}"
RIVALS = {  # name: (rating, file)
    "Halogen-12": (3451, GH.format("KierenP/Halogen", "v12/Halogen12-ubuntu-avx2")),
    "Carp-3.0.1": (3452, GH.format("dede1751/carp", "v3.0.1/carp-v3.0.1-linux-x86_64-V3")),
    "BlackMarlin-9.0": (3485, GH.format("jnlt3/blackmarlin", "9.0/blackmarlin-linux-x86-64-v3")),
    "Stormphrax-5.0.0": (3502, GH.format("Ciekce/Stormphrax", "v5.0.0/stormphrax-5.0.0-avx2")),
    "Halogen-13": (3512, GH.format("KierenP/Halogen", "v13/Halogen-13-ubuntu-avx2")),
    "Velvet-8.1.1": (3530, GH.format("mhonert/velvet-chess", "v8.1.1/velvet-v8.1.1-x86_64-avx2")),
}
sh = lambda c: subprocess.run(c, shell=True, check=True)
out = open("/kaggle/working/results.txt", "w")


def say(text):
    print(text, flush=True)
    out.write(text + "\n"); out.flush()


sh("git clone -q https://github.com/farilyaz/Stardust sd")
for ref, name in ((REF, "test"), ("origin/main", "driver")):
    sh(f"cd sd && git worktree add -q --detach ../{name} {ref} && cd ../{name} && "
       'RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release -q --bin stardust')
tb, base = "/tmp/syzygy", "https://tablebase.lichess.ovh/tables/standard/3-4-5-"
os.makedirs(tb, exist_ok=True)
for kind, ending in (("wdl", "rtbw"), ("dtz", "rtbz")):
    page = urllib.request.urlopen(f"{base}{kind}/").read().decode()
    names = sorted(set(re.findall(rf'href="([^"]+[.]{ending})"', page)))
    subprocess.run(["xargs", "-P", "8", "-I", "F", "curl", "-sfL", "--retry", "3", "-o", f"{tb}/F", f"{base}{kind}/F"],
                   input="\n".join(names), text=True)
say(f"{REF}: {len(os.listdir(tb))} table files (290 is all), {os.cpu_count()} cores")
engines = {}
for name, (rating, url) in RIVALS.items():
    try:
        sh(f"curl -sSfL {url} -o {name} && chmod +x {name}")
        hello = subprocess.run([f"./{name}"], input="uci\nisready\nquit\n", capture_output=True, text=True, timeout=60).stdout
        assert "uciok" in hello
        # Only the options an engine really has: an unknown one may stop it.
        engines[name] = [o for o in ("Threads=1", "Hash=256", f"SyzygyPath={tb}") if f"option name {o.split('=')[0]} type" in hello]
        say(f"{name} ({rating}): {' '.join(engines[name])}")
    except Exception as e:
        say(f"{name} left out: {e}")

score = collections.defaultdict(collections.Counter)


def estimate():
    """The rating that makes the expected total equal the real one, and its 95% margin."""
    games = [(RIVALS[n][0], sum(c.values()), c["w"] + c["d"] / 2, c) for n, c in score.items() if c]
    p = lambda x, r: 1 / (1 + 10 ** ((r - x) / 400))
    low, high = 2500.0, 4500.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if sum(k * p(mid, r) for r, k, _, _ in games) < sum(s for _, _, s, _ in games) else (low, mid)
    slope = sum(k * p(low, r) * (1 - p(low, r)) for r, k, _, _ in games) * math.log(10) / 400
    var = sum(c["w"] * (1 - s / k) ** 2 + c["d"] * (0.5 - s / k) ** 2 + c["l"] * (s / k) ** 2 for _, k, s, c in games)
    return low, 1.96 * math.sqrt(var) / slope


ends, seed, took = collections.Counter(), 1, 0
PAIRS = 6  # against each rival before the next: every hour is spread over all of them
while time.time() - T0 + took * 1.2 < HOURS * 3600:
    start = time.time()
    for name, options in engines.items():
        pgn = f"/kaggle/working/{name}.pgn"
        try:
            text = subprocess.run(["driver/target/release/stardust", "versus", "--a", "test/target/release/stardust", "--b", f"./{name}",
                                   "--a-options", f"Threads=1,Hash=256,SyzygyPath={tb}", "--b-options", ",".join(options),
                                   "--tc", "40/60", "--pairs", str(PAIRS), "--threads", str(max(1, os.cpu_count() - 1)),
                                   "--elo0", "0", "--elo1", "0", "--seed", str(seed), "--book", "driver/books/natural.txt", "--pgn", pgn],
                                  capture_output=True, text=True, check=True).stdout
            w, d, l = map(int, re.search(r"wins (\d+) draws (\d+) losses (\d+)", text).groups())
            score[name].update(w=w, d=d, l=l)
        except Exception as e:
            say(f"{name}, openings from {seed}: {e} {getattr(e, 'stderr', '')[-300:]}")
        seed += PAIRS
    took = max(took, time.time() - start)
    if not score:
        sys.exit("no games")
    r, m = estimate()
    n = sum(sum(c.values()) for c in score.values())
    say(f"{(time.time() - T0) / 3600:.1f} h, {n} games: about {r:.0f} +/- {m:.0f} on CCRL's scale  "
        + "  ".join(f"{k} +{c['w']} ={c['d']} -{c['l']}" for k, c in score.items()))
for name in engines:
    if os.path.exists(f"/kaggle/working/{name}.pgn"):
        ends.update(re.findall(r'Termination "([^"]+)"', open(f"/kaggle/working/{name}.pgn").read()))
say(f"how the games ended: {dict(ends)}")
