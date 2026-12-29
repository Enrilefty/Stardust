#!/usr/bin/env bash
# The v5 network (NETWORK-5.md) on one GPU, for POSITIONS positions, twice side by side: `full` with every input and
# `plain` without the exchange verdicts. Both learn from the same Leela positions; scripts/feed.py brings new ones as they go.
# scripts/spend-guard.sh ends the work at MAX_DOLLARS; the machine then waits GRACE minutes and stops itself.
# Started again after a stop, it goes on where it was.
#
#   PRICE=0.34 MAX_DOLLARS=6 WORK=/workspace/v7 [INSIDE='...*.bin'] nohup bash scripts/train-v5.sh &
main() {
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
SHARDS=${SHARDS:-$WORK/shards}
mkdir -p "$WORK/out" "$SHARDS" "$WORK/checks" "$WORK/logs"
cd "$HERE" || exit 1
say() { echo "$(date -u +%H:%M) $*" | tee -a "$WORK/result.txt"; }
exec 9> "$WORK/lock"
flock -n 9 || { echo "already running"; exit 1; }
. scripts/spend-guard.sh
feeder=
stop() { [ -n "$feeder" ] && kill "$feeder" 2>/dev/null; finish "STOPPED: $*"; }
guard 9>&- & guard=$!
trap 'kill $guard $feeder 2>/dev/null' EXIT
python3 -c "import torch; torch.zeros(1).cuda()" || stop "PyTorch cannot use the card"
export PATH="$HOME/.cargo/bin:$PATH" RUSTFLAGS="-C target-cpu=native"
{ cargo build --release -q && (cd tools/binpack-text && cargo build --release -q); } || stop "Stardust did not build"
POSITIONS=${POSITIONS:-10000000000} KEEP_AT=${KEEP_AT-2.5e9,5e9} BATCH=${BATCH:-65536} LR=${LR:-0.002} EPOCH=${EPOCH:-250000000}
RUNS=${RUNS:-full plain}

python3 -u scripts/feed.py "$SHARDS" --tools "$HERE" --held-out "$WORK/checks/test.bin" --keep "${KEEP:-3}" \
  --local "${LOCAL:-}" --follow "$WORK/out/*.learned" --window "${WINDOW:-60}" --workers "${WORKERS:-6}" >> "$WORK/logs/feed.txt" 2>&1 9>&- & feeder=$!
until [ "$(ls "$SHARDS"/*.bin 2>/dev/null | wc -l)" -ge "${FIRST:-20}" ]; do
  kill -0 $feeder 2>/dev/null || stop "no data: $(tail -1 "$WORK/logs/feed.txt")"
  over; sleep 5
done
python3 kaggle/pairs.py "$WORK/checks/test.bin" 2000 > "$WORK/checks/inputs.txt" 2>&1 || stop "wrong inputs: $(tail -1 "$WORK/checks/inputs.txt")"
say "$(tail -1 "$WORK/checks/inputs.txt")"
say "about \$$(spent) spent so far; training $RUNS on ${HOURS:+$HOURS hours, not }$POSITIONS positions each"
# A tenth from inside searches: INSIDE names the first files (a twentieth of them is held out), INSIDE_MORE all others.
extra=(); [ -n "${INSIDE:-}" ] && extra=(--extra "$(ls $INSIDE | paste -sd,)" --extra-watch "${INSIDE_MORE:-}" --extra-share 0.1)
length=(--positions "$POSITIONS"); [ -n "${HOURS:-}" ] && length=(--hours "$HOURS")  # by the clock
pids=()
for n in $RUNS; do
  less=(); [ "$n" = plain ] && less=(--no-verdicts)
  OMP_NUM_THREADS=2 python3 -u kaggle/train_gpu.py --arch nova --kings squares --hidden "${HIDDEN:-1024}" --l2 "${L2:-32}" --l3 32 ${MORE:-} --lr "$LR" --batch "$BATCH" \
    --watch "$SHARDS/*.bin" --test "$WORK/checks/test.bin" "${length[@]}" --keep-at "$KEEP_AT" --epoch-positions "$EPOCH" \
    --patience 100000 --warmup "${WARMUP:-0}" "${extra[@]}" "${less[@]}" --out "$WORK/out/$n.nnue" >> "$WORK/out/$n.nnue.log" 2>&1 9>&- & pids+=($!)
done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=1; done
kill $feeder 2>/dev/null
over
for n in $RUNS; do say "$n: $(grep '^epoch.*held-out' "$WORK/out/$n.nnue.log" | tail -1)"; done
[ $bad = 0 ] || stop "a training ended early: $(tail -qn1 "$WORK"/out/*.log | paste -sd' ')"
finish "all done"
}
main < /dev/null
