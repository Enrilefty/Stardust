#!/usr/bin/env bash
# Train the three compact v4 networks side by side on one rented GPU, for equal time and on equal positions:
#
#   1024 -> 16 -> 32    1024 -> 32 -> 32 (products across the two sides)    704 -> 16 -> 32
#
# A tenth of the positions come from inside searches (RESEARCH-V4.md). VISITED holds the first of them, ROOTS a
# binpack file whose games the idle processors start more searches from. SHARDS holds converted Leela positions.
# scripts/spend-guard.sh ends the work at MAX_DOLLARS; the machine then waits GRACE minutes and stops itself.
#
#   PRICE=0.34 MAX_DOLLARS=9 WORK=/workspace/v6 SHARDS='...*.bin' VISITED=... ROOTS=... nohup bash train-compact.sh &
main() {
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$WORK/out" "$WORK/logs" "$WORK/checks" "$WORK/inside"
touch "$WORK/data-ready"
cd "$HERE" || exit 1
say() { echo "$(date -u +%H:%M) $*" | tee -a "$WORK/result.txt"; }
exec 9> "$WORK/lock"
flock -n 9 || { echo "already running"; exit 1; }
. scripts/spend-guard.sh
stop() { pkill -f 'stardust gen-visited'; finish "STOPPED: $*"; }
guard 9>&- & guard=$!
trap 'kill $guard 2>/dev/null' EXIT
machine_ok
python3 -c "import torch; torch.zeros(1).cuda()" || stop "PyTorch cannot use the card"
export PATH="$HOME/.cargo/bin:$PATH" RUSTFLAGS="-C target-cpu=native" VERIFY_THREADS=8
{ cargo build --release -q && (cd tools/binpack-text && cargo build --release -q); } || stop "Stardust did not build"
first=$(ls "$VISITED"/visited-*.bin | paste -sd,)

shape() { # what makes each network's shape
  case $1 in
    compact) echo "--hidden 1024 --l2 16" ;;
    compact32) echo "--hidden 1024 --l2 32 --clash 2" ;;
    compact704) echo "--hidden 704 --l2 16" ;;
  esac
}
names="compact compact32 compact704"
trainer() { # name, out file, more options
  local name=$1 out=$2; shift 2
  OMP_NUM_THREADS=2 python3 kaggle/train_gpu.py --arch nova --kings flat $(shape "$name") --lr 0.001 --batch 16384 --watch "$SHARDS" \
    --patience 100000 --extra "$first" --extra-watch "$WORK/inside/*.bin" --extra-share 0.1 --out "$out" "$@" >> "$out.log" 2>&1
}
if [ ! -e "$WORK/checks/passed" ]; then
  for f in $SHARDS; do tail -c 1600000 "$f" > "$WORK/checks/test.bin"; break; done
  for n in $names; do
    trainer "$n" "$WORK/checks/$n.nnue" --epochs 1 --epoch-positions 20000000 --ema 0 || stop "$n did not train: $(tail -1 "$WORK/checks/$n.nnue.log")"
    python3 scripts/verify_net.py target/release/stardust "$WORK/checks/$n.nnue" scripts/visited-sample.txt "$WORK/checks/test.bin" "$WORK/checks/$n.nnue.pt" \
      > "$WORK/checks/$n.txt" 2>&1 || stop "$n failed its check: $(tail -1 "$WORK/checks/$n.txt")"
    say "$n: check passed: $(grep '^epoch 1:' "$WORK/checks/$n.nnue.log" | cut -d, -f1,4-)"
  done
  touch "$WORK/checks/passed"
fi

# More positions from inside searches, scored by v3's network, a file about every half hour.
( seed=100
  while :; do
    seed=$((seed + 1)); f=$WORK/inside/visited-$seed
    [ -e "$f.bin" ] && continue
    nice -n 19 tools/binpack-text/target/release/binpack-text "$ROOTS" --keep 60 --scale 1000 --seed $seed --limit 4000000 2>/dev/null \
      | nice -n 19 timeout -s INT "${EVERY:-1800}" target/release/stardust gen-visited --out "$f.part" --walk 4000 --take 16 --nodes 2000 \
          --threads "${SEARCHERS:-10}" --seed $seed --net nets/stardust.nnue >> "$WORK/logs/inside.txt" 2>&1
    size=$(stat -c %s "$f.part" 2>/dev/null || echo 0)
    [ "$size" -gt 3200000 ] || { echo "seed $seed: too little" >> "$WORK/logs/inside.txt"; sleep 60; continue; }
    truncate -s $((size / 32 * 32)) "$f.part" && mv "$f.part" "$f.bin"
  done ) 9>&- & searchers=$!

HOURS=${HOURS:-100}
HOURS=$(fair_hours all)
say "about \$$(spent) spent so far; training three networks for $HOURS h"
pids=()
for n in $names; do trainer "$n" "$WORK/out/$n.nnue" --hours "$HOURS" --epoch-positions 250000000 9>&- & pids+=($!); done
for p in "${pids[@]}"; do wait "$p" || say "a training ended early"; done
kill $searchers 2>/dev/null; pkill -f 'stardust gen-visited'
for n in $names; do
  python3 scripts/verify_net.py target/release/stardust "$WORK/out/$n.nnue" scripts/visited-sample.txt "$WORK/checks/test.bin" > "$WORK/out/$n.verify.txt" 2>&1
  say "$n: $(grep '^epoch.*best so far' "$WORK/out/$n.nnue.log" | tail -1); $(tail -1 "$WORK/out/$n.verify.txt")"
done
over
finish "all done"
}
main < /dev/null
