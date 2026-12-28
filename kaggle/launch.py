"""Runs Stardust's training on Kaggle from your own machine, with the Kaggle CLI.

    python3 kaggle/launch.py data   FILE...      # upload positions as a private dataset
    python3 kaggle/launch.py gen    SEED...      # start one self-play notebook per seed (CPU)
    python3 kaggle/launch.py games  SEED...      # score a month of Lichess games with Stardust (CPU)
    python3 kaggle/launch.py leela N REPO FILE   # convert one Leela-scored binpack from Hugging Face (CPU)
    python3 kaggle/launch.py nova [HOURS] [ROUND] # train Nova on Leela months; round 2+ continues the last round (GPU)
    python3 kaggle/launch.py shapes N [SHAPE...]  # which network shape learns most from the same positions? (GPU)
    python3 kaggle/launch.py shapes-cpu N SHAPE... # the same, small, on free processors
    python3 kaggle/launch.py rehearse-v4 [gpu]    # the paid v4 training from start to end, tiny, for free
    python3 kaggle/launch.py visited SEED...     # training positions from inside the search (CPU)
    python3 kaggle/launch.py v3 [HOURS] [ROUND]   # the fast 1024 net on Leela data, 5-10 hour checked rounds (GPU)
    python3 kaggle/launch.py tune                # retune the 41 search settings (CPU)
    python3 kaggle/launch.py worth  [SEED...]    # move-pruner labels: every legal move judged by a depth-16 search (CPU)
    python3 kaggle/launch.py harvest [SEED...]   # the same, named stardust-harvest-SEED: only these feed rounds
    python3 kaggle/launch.py worth-round N       # label, train, screen and play round N against round N-1 (CPU)
    python3 kaggle/launch.py worth-data FILE...  # upload search-worthiness labels made elsewhere
    python3 kaggle/launch.py worth-train         # train on every label so far, then screen thresholds
                                                 # and play the best at 60+0.6 (CPU)
    python3 kaggle/launch.py train  [HOURS]      # train on the dataset and every finished
                                                 # self-play notebook (GPU)
    python3 kaggle/launch.py match TEST [BASE] [TC] [SEED]  # a search change by games: TEST vs BASE (its parent) under CCRL-like conditions, 40/60 (TC 40/900 is CCRL's own), SPRT (CPU)
                                                 # net=KERNEL:FILE plays TEST with a trained network, basenet= the same for BASE,
                                                 # data=DATASET net=:FILE takes the network from a dataset, elo=0,0.01 plays to the time limit, hours=N sets it,
                                                 # test=Name=Value,... and base=... set UCI options
    python3 kaggle/launch.py stockfish REF [REF...] [vs sf_18@40/60 sf_19:3190@40/60]  # 50 games against each Stockfish (CPU); SETS=2212:10 before it for 20
    python3 kaggle/launch.py gauntlet REF      # its rating on CCRL's scale, from games against engines CCRL has rated (CPU)
    python3 kaggle/launch.py speed NAME [net=KERNEL] [depth=N,N] REF[=FILE]...  # how fast versions search on Kaggle's processor (CPU)
    python3 kaggle/launch.py moves NAME SPEC   # versions compared by the moves they pick, judged by a deep search (CPU; kaggle/moves.py)
    python3 kaggle/launch.py movetune NAME PARAMS [REF COUNT NODES JUDGE SEED]  # tune settings by picked moves (CPU; kaggle/movetune.py)
    python3 kaggle/launch.py spsa NAME REF DATASET FILE SEED...  # tune the settings of src/knobs.rs together by games (CPU; kaggle/spsa.py)
    python3 kaggle/launch.py losses REF KERNEL [KERNEL...]  # why games against Stockfish were lost, move by move (CPU)
    python3 kaggle/launch.py status              # what is running

Needs the Kaggle CLI signed in (kaggle auth login, or a token in ~/.kaggle) and a phone-verified account
(for internet and GPUs). Everything it makes is private.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
def kaggle(*args):
    print("kaggle", *args, flush=True)
    return subprocess.run(["kaggle", *args], check=True, text=True, capture_output=True).stdout


def username():
    legacy = os.path.expanduser("~/.kaggle/kaggle.json")
    if os.path.exists(legacy):
        return json.load(open(legacy))["username"]
    for line in kaggle("config", "view").splitlines():
        if "username" in line:
            return line.split(":", 1)[1].strip()
    sys.exit("not signed in: run  kaggle auth login")


USER = username()
DATASET = f"{USER}/stardust-positions"
WORTH_DATA = f"{USER}/stardust-worth-labels"


def notebook(name, settings):
    """The repository's notebook with the first cell's settings replaced."""
    nb = json.load(open(os.path.join(HERE, name)))
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        lines = "".join(cell["source"]).split("\n")
        if not any(l.split("=")[0].strip() in settings for l in lines if "=" in l):
            continue
        for i, l in enumerate(lines):
            key = l.split("=")[0].strip()
            if "=" in l and key in settings:
                lines[i] = f"{key} = {settings[key]!r}"
        cell["source"] = "\n".join(lines)
        break
    return nb


def push(slug, title, nb, gpu, sources=(), kernels=()):
    folder = tempfile.mkdtemp()
    json.dump(nb, open(os.path.join(folder, "run.ipynb"), "w"))
    json.dump({"id": f"{USER}/{slug}", "title": title, "code_file": "run.ipynb",
               "language": "python", "kernel_type": "notebook", "is_private": True,
               "enable_gpu": gpu, "enable_internet": True,
               "dataset_sources": list(sources), "kernel_sources": list(kernels),
               "competition_sources": []},
              open(os.path.join(folder, "kernel-metadata.json"), "w"))
    print(kaggle("kernels", "push", "-p", folder))
    shutil.rmtree(folder)


def mine(prefix):
    out = kaggle("kernels", "list", "--mine", "--csv", "--page-size", "100")
    return [l.split(",")[0] for l in out.splitlines()[1:] if l.split(",")[0].split("/")[-1].startswith(prefix)]


def check_quota(hours):
    """Stops a GPU run that this week's quota would cut off before it finishes."""
    left = next((float(l.split()[2].rstrip("h")) for l in kaggle("quota").splitlines() if l.startswith("GPU")), None)
    # Building, downloading and the final check take about half an hour more.
    if left is not None and hours + 0.5 > left:
        sys.exit(f"only {left} GPU hours left this week: a {hours} h run would be cut off")


what = sys.argv[1] if len(sys.argv) > 1 else "status"
def upload(dataset, files):
    folder = tempfile.mkdtemp()
    for f in files:
        shutil.copy(f, os.path.join(folder, os.path.basename(f)))
    json.dump({"title": dataset.split("/")[1], "id": dataset, "licenses": [{"name": "CC0-1.0"}]},
              open(os.path.join(folder, "dataset-metadata.json"), "w"))
    try:
        kaggle("datasets", "status", dataset)
        print(kaggle("datasets", "version", "-p", folder, "-m", "More data", "-r", "skip"))
    except subprocess.CalledProcessError:
        print(kaggle("datasets", "create", "-p", folder, "-r", "skip"))
    shutil.rmtree(folder)


def exists(dataset):
    try:
        kaggle("datasets", "status", dataset)
        return True
    except subprocess.CalledProcessError:
        return False


if what == "data":
    upload(DATASET, sys.argv[2:])
elif what == "worth-data":
    # Every file must be named worth-*.bin; a new version replaces the old files.
    upload(WORTH_DATA, sys.argv[2:])
elif what == "gen":
    for seed in sys.argv[2:]:
        push(f"stardust-gen-{seed}", f"stardust-gen-{seed}",
             notebook("generate.ipynb", {"SEED": int(seed)}), gpu=False)
elif what == "games":
    for seed in sys.argv[2:] or ["1"]:
        push(f"stardust-games-{seed}", f"stardust-games-{seed}",
             notebook("games.ipynb", {"SEED": int(seed)}), gpu=False)
elif what == "leela":
    n, repo, file = int(sys.argv[2]), sys.argv[3], sys.argv[4]
    push(f"stardust-leela-{n}", f"stardust-leela-{n}",
         notebook("leela.ipynb", {"N": n, "REPO": repo, "FILE": file}), gpu=False)
elif what == "nova":
    # nova HOURS ROUND [FROM]: round r continues round FROM's network (default r-1).
    # Keep runs to 2-3 hours and check each before the next.
    hours = float(sys.argv[2]) if len(sys.argv) > 2 else 3
    r = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    src = int(sys.argv[4]) if len(sys.argv) > 4 else r - 1
    slug = lambda r: "stardust-nova-train" + ("" if r == 1 else f"-{r}")
    settings = {"HOURS": hours}
    if r > 1:
        settings.update(MONTHS="apr jun feb mar may jan", KEEP=4, LR=0.0004, CONVERTERS=3)
    check_quota(hours)
    push(slug(r), slug(r), notebook("nova.ipynb", settings), gpu=True,
         kernels=[f"{USER}/{slug(src)}"] if r > 1 else [])
elif what == "shapes":
    # shapes N [SHAPE...]: train network shapes on the same positions and compare their loss (GPU).
    r = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    check_quota(1 + 0.6 * (len(sys.argv[3:]) or 6))  # two at a time, 1.2 h each at most, after the data
    push(f"stardust-shapes-{r}", f"stardust-shapes-{r}",
         notebook("shapes.ipynb", {"SHAPES": sys.argv[3:]} if len(sys.argv) > 3 else {}), gpu=True,
         # NAME+visited trains NAME with a tenth of its positions from inside the search.
         kernels=[k for k in mine("stardust-visited-") if "COMPLETE" in kaggle("kernels", "status", k)] if any(x.endswith("+visited") for x in sys.argv[3:]) else ())
elif what == "visited":
    for seed in sys.argv[2:]:
        push(f"stardust-visited-{seed}", f"stardust-visited-{seed}",
             notebook("visited.ipynb", {"SEED": int(seed)}), gpu=False)
elif what == "rehearse-v4":
    # rehearse-v4 [gpu]: scripts/rehearse-v4.sh, before paying for a GPU
    gpu = "gpu" in sys.argv
    run = "!curl -sSfL https://raw.githubusercontent.com/farilyaz/Stardust/v4/scripts/rehearse-v4.sh -o /tmp/r.sh; "
    run += "KEEP=16 BATCH=16384 EPOCH=50000000 CHECK_EPOCH=20000000 bash /tmp/r.sh" if gpu else "bash /tmp/r.sh"
    if "10k" in sys.argv:  # the $5 test: a deep 10,240-neuron network, then two more on the same positions
        run = run.replace("bash /tmp/r.sh", "HIDDEN=10240 LEVELS=3 PANELS=2 POOL=4 BLOCKS=8 KEEP=64 BATCH=4096 EPOCHS=2 EPOCH=1000000 CHECK_EPOCH=1500000 "
              "ALSO='four --arch nova --kings flat --clash 2 --hidden 4096 --l2 32 --blocks 8 --levels 3 --panels 2 --pool 4; today --arch v3 --hidden 1024' bash /tmp/r.sh")
        run += ("\n!mkdir -p /tmp/sf && curl -sSfL https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz | tar xz -C /tmp/sf"
                "\n!cd /tmp/v4/Stardust && python3 scripts/speed-cpu.py target/release/stardust $(find /tmp/sf -type f -name 'stockfish*' -perm -u+x | head -1) /tmp/v4/out/v4.nnue /tmp/v4/out/four.nnue")
    slug = "stardust-rehearse-v4" + ("-gpu" if gpu else "") + ("-10k" if "10k" in sys.argv else "")
    push(slug, slug, {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": run}],
                      "metadata": notebook("visited.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4}, gpu=gpu)
elif what == "shapes-cpu":
    # shapes-cpu N SHAPE...: the same with 256 neurons and 100 million positions, on free processors.
    push(f"stardust-shapes-cpu-{sys.argv[2]}", f"stardust-shapes-cpu-{sys.argv[2]}",
         notebook("shapes.ipynb", {"SHAPES": sys.argv[3:], "HIDDEN": 256, "EPOCHS": 5, "EPOCH": 20_000_000, "SHARDS": 4}), gpu=False)
elif what == "v3":
    # v3 HOURS ROUND [FROM]: the fast 1024 network (SDNNUE03) on Leela data, in checked chunks.
    # Round 1 continues the installed network; round r continues round FROM's (default r-1).
    # Add "threats" to train the same round with threat inputs (branch `threats`), from
    # the plain round FROM's network: the two runs differ only in the threat table.
    threats = "threats" in sys.argv
    hard = "hard" in sys.argv  # hard-example weighting; its own line of kernels, stardust-v3h-train-N
    argv = [a for a in sys.argv if a not in ("threats", "hard")]
    hours = float(argv[2]) if len(argv) > 2 else 3
    r = int(argv[3]) if len(argv) > 3 else 1
    src = int(argv[4]) if len(argv) > 4 else r - 1
    slug = lambda r, t=False, hd=False: f"stardust-v3{'t' if t else ''}{'h' if hd else ''}-train-{r}"
    settings = {"HOURS": hours, "ARCH": "v3", "LR": 0.0003}
    if threats:
        settings.update(BRANCH="threats", THREATS=True)
    if hard:
        settings.update(HARD=1.0)
    if r > 1:
        settings.update(MONTHS=["apr jun", "feb mar", "may jan"][r % 3], KEEP=4)
    if hours > 4:
        # Long rounds see more data: four months, converted three at a time.
        settings.update(MONTHS=["apr jun feb mar", "feb mar may jan", "may jan apr jun"][r % 3], CONVERTERS=3)
    # A threats round after round 2 continues the threats line, so its table keeps training.
    src_slug = slug(src, threats and src >= 2)
    check_quota(hours)
    push(slug(r, threats, hard), slug(r, threats, hard), notebook("nova.ipynb", settings), gpu=True,
         kernels=[f"{USER}/{src_slug}"] if r > 1 else [])
elif what == "slopes":
    # slopes SEED [HOURS] [NODES] [REF]: which way each search setting should go (`pruning-slopes`, CPU).
    # Runs with different seeds add up: tools/pruning_step.py.
    seed, hours, nodes, ref = (sys.argv[2:] + ["11.3", "50000", "main"][len(sys.argv) - 3:])[:4]
    run = ("!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n!git clone -q https://github.com/farilyaz/Stardust /tmp/sd\n"
           f"!cd /tmp/sd && git checkout -q {ref} && RUSTFLAGS='-C target-cpu=native' ~/.cargo/bin/cargo build --release -q --bin stardust"
           f" && ./target/release/stardust pruning-slopes --out /kaggle/working/slopes{seed}.txt --seed {seed} --hours {hours} --nodes {nodes} --threads 4"
           f" && cut -c1-200 /kaggle/working/slopes{seed}.txt")
    book = notebook("tune.ipynb", {})
    push(f"stardust-slopes-{seed}", f"stardust-slopes-{seed}",
         {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": run}],
          "metadata": book["metadata"], "nbformat": 4, "nbformat_minor": 4}, gpu=False)
elif what == "speed":
    # speed NAME [net=KERNEL] [depth=N,N] REF[=FILE]...: how fast versions search on Kaggle's processor (kaggle/speed.py).
    # The files are networks in KERNEL's output; without one a version uses its own.
    name, rest = sys.argv[2], sys.argv[3:]
    kernel = next((a[4:] for a in rest if a.startswith("net=")), "")
    sides = [a if a.startswith("depth=") else a.replace("=", f"=/kaggle/input/{kernel}/") for a in rest if not a.startswith("net=")]
    code = open(os.path.join(HERE, "speed.py")).read()
    run = [f"open('/kaggle/working/speed.py', 'w').write({code!r})\n",
           "!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n",
           f"!PATH=$HOME/.cargo/bin:$PATH python3 -u /kaggle/working/speed.py {' '.join(sides)} 2>&1 | tee /kaggle/working/speed.txt"]
    push(f"stardust-speed-{name}", f"stardust-speed-{name}",
         {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": "".join(run)}],
          "metadata": notebook("tune.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4},
         gpu=False, kernels=[f"{USER}/{kernel}"] if kernel else [])
elif what == "gauntlet":
    # A version's rating on CCRL's scale, from games against engines CCRL has rated (kaggle/gauntlet.py).
    ref = subprocess.run(["git", "rev-parse", "--short=8", f"{sys.argv[2]}^{{commit}}"], cwd=HERE, check=True, capture_output=True, text=True).stdout.strip()
    code = open(os.path.join(HERE, "gauntlet.py")).read()
    run = [f"open('/tmp/gauntlet.py', 'w').write({code!r})\n",
           "!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n",
           f"!cd /tmp && PATH=$HOME/.cargo/bin:$PATH python3 -u gauntlet.py {ref} 11 2>&1\n"]
    push(f"stardust-gauntlet-{ref}", f"stardust-gauntlet-{ref}",
         {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": "".join(run)}],
          "metadata": notebook("tune.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4}, gpu=False)
elif what == "moves":
    name, spec = sys.argv[2], open(sys.argv[3]).read()
    code = open(os.path.join(HERE, "moves.py")).read()
    run = [f"open('/tmp/moves.py', 'w').write({code!r})\n", f"open('/tmp/spec.txt', 'w').write({spec!r})\n",
           "!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n",
           "!cd /tmp && PATH=$HOME/.cargo/bin:$PATH python3 -u moves.py spec.txt 11 2>&1\n"]
    push(f"stardust-moves-{name}", f"stardust-moves-{name}",
         {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": "".join(run)}],
          "metadata": notebook("tune.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4}, gpu=False)
elif what == "movetune":
    name, spec = sys.argv[2], open(sys.argv[3]).read()
    given = sys.argv[4:]
    rest = " ".join(given + ["search-lab", "20000", "50000", "600000", "2"][len(given):])
    code = open(os.path.join(HERE, "movetune.py")).read()
    run = [f"open('/tmp/movetune.py', 'w').write({code!r})\n", f"open('/tmp/params.txt', 'w').write({spec!r})\n",
           "!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n",
           f"!cd /tmp && PATH=$HOME/.cargo/bin:$PATH python3 -u movetune.py params.txt {rest} 11 2>&1\n"]
    push(f"stardust-movetune-{name}", f"stardust-movetune-{name}",
         {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": "".join(run)}],
          "metadata": notebook("tune.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4}, gpu=False)
elif what == "spsa":
    # spsa NAME REF DATASET FILE SEED... : the settings of src/knobs.rs tuned together by games at equal positions (kaggle/spsa.py).
    # The network is FILE of our private DATASET; the parameters are kaggle/v5.params. One notebook a seed; average them.
    name, ref, dataset, file = sys.argv[2:6]
    code, params = (open(os.path.join(HERE, f)).read() for f in ("spsa.py", "v5.params"))
    for seed in sys.argv[6:]:
        run = [f"open('/tmp/spsa.py', 'w').write({code!r})\n", f"open('/tmp/params.txt', 'w').write({params!r})\n",
               "!curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q\n",
               f"!git clone -q https://github.com/farilyaz/Stardust /tmp/sd && cd /tmp/sd && git checkout -q {ref}"
               " && RUSTFLAGS='-C target-cpu=native' ~/.cargo/bin/cargo build --release -q --bin stardust\n",
               f"!cp $(find /kaggle/input -name {file} | head -1) /tmp/net.nnue && ls -la /tmp/net.nnue && nproc\n",
               f"!cd /tmp/sd && python3 -u /tmp/spsa.py target/release/stardust /tmp/net.nnue /tmp/params.txt 11 {seed} /kaggle/working/tuned-{seed}.txt 2>&1\n"]
        push(f"stardust-spsa-{name}-{seed}", f"stardust-spsa-{name}-{seed}",
             {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": "".join(run)}],
              "metadata": notebook("tune.ipynb", {})["metadata"], "nbformat": 4, "nbformat_minor": 4},
             gpu=False, sources=[f"{USER}/{dataset}"])
elif what == "tune":
    # tune [KERNEL]: tune for the network in that notebook's output (nova-1024.nnue or v3-1024.nnue,
    # e.g. stardust-v3-train-2)
    src = sys.argv[2] if len(sys.argv) > 2 else ""
    push("stardust-tune" + ("-nova" if src else ""), "stardust-tune" + ("-nova" if src else ""),
         notebook("tune.ipynb", {}), gpu=False, kernels=[f"{USER}/{src}"] if src else [])
elif what == "worth":
    for seed in sys.argv[2:] or ["1"]:
        push(f"stardust-worth-{seed}", f"stardust-worth-{seed}",
             notebook("worth.ipynb", {"SEED": int(seed)}), gpu=False)
elif what == "harvest":
    # The newest finished round is attached, so its champion pruner plays the games.
    done = lambda k: "COMPLETE" in kaggle("kernels", "status", k)
    rounds = sorted((k for k in mine("stardust-worth-round-") if done(k)), key=lambda k: int(k.rsplit("-", 1)[1]))
    for seed in sys.argv[2:] or ["1"]:
        push(f"stardust-harvest-{seed}", f"stardust-harvest-{seed}",
             notebook("worth.ipynb", {"SEED": int(seed), "DECIDE": 4}), gpu=False, kernels=rounds[-1:])
elif what == "worth-round":
    # Round N: the last round (its champion and labels) and every finished harvest.
    n = int(sys.argv[2])
    done = lambda k: "COMPLETE" in kaggle("kernels", "status", k)
    kernels = [k for k in mine("stardust-harvest-") if done(k)]
    rounds = [k for k in mine("stardust-worth-round-") if int(k.rsplit("-", 1)[1]) < n and done(k)]
    push(f"stardust-worth-round-{n}", f"stardust-worth-round-{n}",
         notebook("worth-round.ipynb", {"ROUND": n}), gpu=False, kernels=kernels + rounds)
elif what == "match":
    # One search change judged by games: TEST against BASE (default TEST's parent) at TC.
    named = {k: v for k, v in (a.split("=", 1) for a in sys.argv[2:] if a.startswith(("net=", "basenet=", "test=", "base=", "data=", "elo=", "hours=")))}
    argv = [a for a in sys.argv if not a.startswith(("net=", "basenet=", "test=", "base=", "data=", "elo=", "hours="))]
    test = argv[2]
    base = argv[3] if len(argv) > 3 else f"{test}~1"
    tc = argv[4] if len(argv) > 4 else "40/60"
    # Where in the book to start: a repeat of a match needs other openings.
    seed = int(argv[5]) if len(argv) > 5 else 1
    sha = lambda ref: subprocess.run(["git", "rev-parse", "--short=8", ref], cwd=HERE, check=True,
                                     capture_output=True, text=True).stdout.strip()
    t, b = sha(test), sha(base)
    slug = f"stardust-match-{t}-{b}-{tc.replace('+', 'p').replace('.', '').replace('/', 'in')}"
    if seed != 1:
        slug += f"-s{seed}"
    # Matches named -v used the lopsided book, 64 MB and a clock with increment.
    slug += "-ccrl"
    settings = {"TEST": t, "BASE": b, "TC": tc, "SEED": seed}
    kernels = []
    if named:
        kernel, _, file = named.get("net", "").partition(":")
        settings.update(TEST_NET=file, TEST_OPTIONS=named.get("test", ""), BASE_OPTIONS=named.get("base", ""))
        kernels = [f"{USER}/{kernel}"] if kernel else []
        kernel, _, file = named.get("basenet", "").partition(":")
        settings.update(BASE_NET=file)
        kernels = sorted({*kernels, *([f"{USER}/{kernel}"] if kernel else [])})
        if "elo" in named:  # elo=0,0.01 plays on to the time limit instead of stopping at a verdict
            settings["ELO0"], settings["ELO1"] = map(float, named["elo"].split(","))
        if "hours" in named:
            settings["HOURS"] = float(named["hours"])
        # The same commits with other networks or options are another match.
        slug += "-" + hashlib.sha1(repr(sorted(named.items())).encode()).hexdigest()[:5]
    push(slug, slug, notebook("match.ipynb", settings), gpu=False, kernels=kernels,
         sources=[f"{USER}/{named['data']}"] if "data" in named else [])
elif what == "stockfish":
    args = sys.argv[2:]
    cut = args.index("vs") if "vs" in args else len(args)
    opponents = args[cut + 1:] or ["sf_19@40/60"]
    refs = [subprocess.run(["git", "rev-parse", "--short=8", r], cwd=HERE, check=True, capture_output=True,
                           text=True).stdout.strip() for r in args[:cut] or ["origin/main"]]
    names = [o.split("@")[0].replace("_", "").replace(":", "-") for o in opponents] + ["ccrl"]
    slug = "-".join(["stardust", "stockfish", *refs, *names])
    settings = {"REFS": " ".join(refs), "OPPONENTS": " ".join(opponents)}
    if "SETS" in os.environ:  # e.g. SETS=2212:10 for 20 games, 10 openings with both colours
        settings["SETS"] = os.environ["SETS"]
    if "OPTIONS" in os.environ:  # one big game at a time: OPTIONS=Threads=4,Hash=8192 SPLIT=1 SETS=2217:1
        settings.update(OPTIONS=os.environ["OPTIONS"])
        slug += "-big"
    if "SPLIT" in os.environ:  # a log in game order for every set, and a name of its own
        settings["SPLIT"] = int(os.environ["SPLIT"])
        slug += "-logs"
    push(slug, slug, notebook("stockfish.ipynb", settings), gpu=False)
elif what == "losses":
    # Why games were lost: the finished Stockfish matches named, move by move. GAMES=2 for a trial.
    ref = subprocess.run(["git", "rev-parse", "--short=8", sys.argv[2]], cwd=HERE, check=True, capture_output=True, text=True).stdout.strip()
    trial = int(os.environ.get("GAMES", 0))
    slug = f"stardust-losses-{ref}" + ("-trial" if trial else "")
    push(slug, slug, notebook("losses.ipynb", {"REF": ref, "GAMES": trial}), gpu=False, kernels=[f"{USER}/{k}" for k in sys.argv[3:]])
elif what == "worth-train":
    # One model from the labels of every finished worth notebook.
    done = [k for k in mine("stardust-worth-") if not k.endswith("-train") and "COMPLETE" in kaggle("kernels", "status", k)]
    push("stardust-worth-train", "stardust-worth-train", notebook("worth-train.ipynb", {}), gpu=False,
         sources=[WORTH_DATA] if exists(WORTH_DATA) else [], kernels=done)
elif what == "train":
    # Continues the installed network on all the data so far.
    hours = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    check_quota(hours)
    push("stardust-train", "stardust-train", notebook("train.ipynb", {"HOURS": hours}), gpu=True,
         sources=[DATASET], kernels=[k for k in mine("stardust-gen-") + mine("stardust-games-") + mine("stardust-leela-") if "COMPLETE" in kaggle("kernels", "status", k)])
else:
    for k in mine("stardust-"):
        print(k, kaggle("kernels", "status", k).strip().split(" has status ")[-1])
