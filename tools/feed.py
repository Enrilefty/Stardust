#!/usr/bin/env python3
"""Feeds a running training with positions it has not seen, using little disk: random pieces of the
Leela-scored files are downloaded, converted to a shard each, and the oldest shards deleted.

    feed.py SHARDS --tools DIR [--window 60] [--workers 4] [--keep 6] [--seed 1] [--stop-after N]

The trainer follows SHARDS with --watch and lets go of deleted files. Every piece of every file is
taken once, in random order, before any is taken again (then with other positions of it: --keep 6
takes one in six). SHARDS/taken.txt remembers the pieces, so a restart goes on where it was.

Data: Leela Chess Zero games, scored again by Leela's BT6 and BT4 networks; xushawn on Hugging Face, ODbL.
"""
import argparse, concurrent.futures as cf, glob, json, os, random, re, shutil, struct, subprocess, threading, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("shards")
ap.add_argument("--tools", required=True, help="a built checkout of Stardust")
ap.add_argument("--window", type=int, default=60, help="shards kept on disk, about half a gigabyte each")
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--keep", type=int, default=6)
ap.add_argument("--scale", type=int, default=1000)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--piece", type=int, default=250 << 20, help="bytes")
ap.add_argument("--held-out", default="", help="write a million positions of one piece here first, and never feed that piece")
ap.add_argument("--local", default="", help="shards already on this machine: linked among the new ones, once each, and never deleted")
ap.add_argument("--follow", default="", help="files where trainers write how many positions they have learned: stay one window ahead")
ap.add_argument("--stop-after", type=int, default=0, help="shards, for a test")
ap.add_argument("--wide", type=int, default=1, help="also take the files of WIDE, among the others (0: do not)")
a = ap.parse_args()
HF, LEAST = "https://huggingface.co", 100_000  # fewer positions than this in a shard is a failure
SD, BT = f"{a.tools}/target/release/stardust", f"{a.tools}/tools/binpack-text/target/release/binpack-text"
say = lambda *x: print(time.strftime("%T"), *x, flush=True)
os.makedirs(a.shards, exist_ok=True)


def listing(repo):
    """The files of a dataset. A network that is away for a moment must not end a training."""
    for wait in (5, 15, 30, 60, 120, 240, 300, 300, 0):
        try:
            return json.load(urllib.request.urlopen(f"{HF}/api/datasets/{repo}/tree/main?recursive=true", timeout=60))
        except OSError as e:
            if not wait:
                raise
            say("again:", type(e).__name__, str(e)[:80])
            time.sleep(wait)


def files():
    """Every month once: scored by BT6 where there is such a file, by BT4 with the games' history otherwise."""
    months = {}
    for repo, wanted in (("xushawn/test80-bt4-relabel", "histfix.binpack"), ("xushawn/train-binpacks-bt6", ".binpack")):
        found = {}
        for f in listing(repo):
            m = re.match(r"test80-(\d{4}-\d{2})-", f["path"])
            if m and f["path"].endswith(wanted) and ".q." not in f["path"]:
                found.setdefault(m[1], []).append((f"{HF}/datasets/{repo}/resolve/main/{f['path']}", f["size"]))
        months.update(found)
    return [f for m in sorted(months) for f in sorted(months[m])]


# More Leela positions with Leela's scores, for --wide: training runs of 2021/22 and 2025/26.
WIDE = (("xushawn/SerendipityBlends", r"t77-2021-12_t78.*relabel-BT4.*\.binpack$"),
        ("xushawn/t91-lgs", r"/v6-bt4/test91-.*v6\.relabel-BT4.*histfix\.binpack$"))


def wide_files():
    found = []
    for repo, wanted in WIDE:
        some = [(f"{HF}/datasets/{repo}/resolve/main/{f['path']}", f["size"])
                for f in listing(repo)
                if f["type"] == "file" and re.search(wanted, f["path"])]
        if not some:
            raise SystemExit(f"nothing found in {repo}")
        found += sorted(some)
    return found


def blocks(b, first, last):
    """The whole blocks inside a piece cut anywhere. A header is right when the next one follows it."""
    start = 0 if first else b.find(b"BINP")
    while start >= 0:
        at = start
        while at + 8 <= len(b) and b[at : at + 4] == b"BINP":
            size = 8 + struct.unpack_from("<I", b, at + 4)[0]
            if at + size > len(b):
                break
            at += size
        if at > start and (b[at : at + 4] in (b"BINP", b"BIN", b"BI", b"B") or last and at == len(b)):
            return b[start:at]
        start = b.find(b"BINP", start + 1)
    raise ValueError("no whole block")


def get(url, start, end):
    b = bytearray()
    for wait in (0, 5, 15, 30, 60, 120, 240):
        time.sleep(wait)
        try:
            q = urllib.request.Request(url, headers={"Range": f"bytes={start + len(b)}-{end - 1}"})
            with urllib.request.urlopen(q, timeout=30) as r:
                if r.status != 206:
                    raise OSError(f"status {r.status}")
                while part := r.read(1 << 20):
                    b += part
            if len(b) == end - start:
                return bytes(b)
        except Exception as e:
            say("again:", type(e).__name__, str(e)[:80])
    raise OSError("download failed")


lock, made = threading.Lock(), [0, 0]


def done(key, count):
    with lock:
        with open(f"{a.shards}/taken.txt", "a") as f:
            f.write(key + "\n")
        made[0] += 1
        made[1] += count
        for old in sorted(glob.glob(f"{a.shards}/[0-9]*.bin"))[: -a.window]:
            os.remove(old)  # of a linked shard, only the link
    return True


def ahead():
    """Whether the trainers have enough that they have not seen: the window is full and they learned less than was made since."""
    if not a.follow or len(glob.glob(f"{a.shards}/[0-9]*.bin")) < a.window:
        return False
    learned = max([int(open(p).read() or 0) for p in glob.glob(a.follow)], default=0)
    if not base:
        base.extend((learned, made[1]))
    return made[1] - base[1] > learned - base[0]


base = []


def shard(number, key, url, size, start, seed):
    out = f"{a.shards}/{number:06d}"
    if url.startswith("/"):
        os.symlink(url, out + ".bin")
        return done(key, size // 32)
    piece = f"{'/dev/shm' if os.path.isdir('/dev/shm') else a.shards}/feed-{os.getpid()}-{number}.binpack"
    try:
        end = min(size, start + a.piece)
        data = blocks(get(url, start, end), start == 0, end == size)
        with open(piece, "wb") as f:  # in memory: the converter wants a file
            f.write(data)
        del data
        read = subprocess.Popen([BT, piece, "--keep", str(a.keep), "--scale", str(a.scale), "--seed", str(seed)],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        write = subprocess.Popen([SD, "convert", "--data", "-", "--out", out + ".tmp"], stdin=read.stdout, stdout=subprocess.DEVNULL)
        read.stdout.close()
        if write.wait() or read.wait():
            raise OSError("conversion failed")
        count = os.path.getsize(out + ".tmp") // 32
        if count < LEAST:
            raise OSError(f"only {count} positions")
        os.replace(out + ".tmp", out + ".bin")
        return done(key, count)
    except Exception as e:
        say("FAILED", key, type(e).__name__, str(e)[:100])
        if os.path.exists(out + ".tmp"):
            os.remove(out + ".tmp")
        return False
    finally:
        if os.path.exists(piece):
            os.remove(piece)


def pieces():
    """(key, url, size, start, seed) for ever, round after round."""
    all_files, turn = files(), 0
    say(f"{len(all_files)} files, {sum(s for _, s in all_files) / 1e9:.0f} GB")
    spare = {all_files[0][0].rsplit("/", 1)[1] + ":0"} if a.held_out else set()  # the start of the first file
    path = f"{a.shards}/taken.txt"
    taken = set(open(path).read().split()) if os.path.exists(path) else set()
    more = wide_files() if a.wide else []
    if more:
        say(f"and {len(more)} more files, {sum(s for _, s in more) / 1e9:.0f} GB")
    now = max([int(k.split(":")[0]) for k in taken if k.split(":")[0].isdigit()], default=0)  # the round under way
    while True:
        todo = [(f"{turn}:{url.rsplit('/', 1)[1]}:{at}", url, size, at) for url, size in all_files for at in range(0, size, a.piece)]
        if turn >= now and more:
            # In the round under way only as large a share of them as is left of the others: else the next billions would be mostly these.
            left = sum(t[0] not in taken for t in todo) / len(todo)
            extra = [(f"{turn}:{url.rsplit('/', 1)[1]}:{at}", url, size, at) for url, size in more for at in range(0, size, a.piece)]
            random.Random(a.seed * 1000 + turn + 500).shuffle(extra)
            todo += extra[: round(len(extra) * left)] if turn == now else extra
        random.Random(a.seed * 1000 + turn).shuffle(todo)
        if not turn:
            here = [(f"0:{p}:0", p, os.path.getsize(p), 0) for p in sorted(glob.glob(a.local))] if a.local else []
            todo += here
            random.Random(a.seed).shuffle(todo)
            if here:
                say(f"{len(here)} shards of this machine among {len(todo)} pieces")
        for n, (key, url, size, at) in enumerate(todo):
            if key not in taken and key.split(":", 1)[1] not in spare:
                yield key, url, size, at, (a.seed * 1000 + turn) * 100_000 + n + 1
        turn += 1


if a.held_out and not os.path.exists(a.held_out):
    url, size = files()[0]
    if not shard(0, "held-out", url, size, 0, 1):
        raise SystemExit("no test positions")
    shutil.move(f"{a.shards}/000000.bin", a.held_out)  # may be on another disk
    with open(a.held_out, "r+b") as f:  # from all over the piece: its games follow each other
        b = f.read()
        step = max(1, len(b) // 32 // 1_000_000)
        f.seek(0); f.truncate(); f.write(b"".join(b[i : i + 32] for i in range(0, len(b) // 32 * 32, 32 * step))[:32_000_000])
    made[:] = [0, 0]
begun, failures, source = time.time(), 0, pieces()
number = max([int(os.path.basename(p)[:6]) for p in glob.glob(f"{a.shards}/[0-9]*.bin")], default=0)
with cf.ThreadPoolExecutor(a.workers) as pool:
    running = set()
    while not (a.stop_after and made[0] >= a.stop_after):
        while ahead():
            time.sleep(1)
        while len(running) < a.workers:
            number += 1
            running.add(pool.submit(shard, number, *next(source)))
        ended, running = cf.wait(running, return_when=cf.FIRST_COMPLETED)
        for job in ended:
            failures = 0 if job.result() else failures + 1
        if failures > 20:
            raise SystemExit("too many failures in a row")
        say(f"{made[0]} shards, {made[1]:,} positions, {made[1] / (time.time() - begun):,.0f} a second")
