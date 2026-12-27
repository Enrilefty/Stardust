#!/usr/bin/env bash
# Train the v4 network (HIDDEN neurons a side and the head below) on one rented GPU, on about
# five billion Leela positions that are downloaded and converted while it trains. On a fresh Ubuntu
# machine with an NVIDIA card, a PyTorch image and 240 GB of disk:
#
#   curl -sSfL https://raw.githubusercontent.com/farilyaz/Stardust/v4/scripts/train-v4.sh -o t.sh
#   PRICE=0.34 MAX_DOLLARS=9.6 nohup bash t.sh > t.log 2>&1 &
#
# It trains for as long as MAX_DOLLARS pays for (scripts/spend-guard.sh). Before the long training, a
# short one on the first positions must learn, keep its neurons working and agree with the engine
# (scripts/verify_net.py), or the machine stops. When the work ends, for any reason, a RunPod machine
# waits GRACE minutes for the results to be copied and stops itself. A stopped machine still costs its
# disk: DELETE it once everything is copied. Safe to start again: finished parts are skipped and the
# training resumes. Results are in $WORK/out, the summary in $WORK/result.txt. No keys are used.
main() {
set -u
PRICE=${PRICE:?dollars per hour, for example PRICE=0.34}
WORK=${WORK:-$HOME/v4}
MONTHS=${MONTHS:-"02-feb 03-mar 04-apr 05-may 06-jun"}
KEEP=${KEEP:-2}                    # one position in this many: about 5 billion from five months
HIDDEN=${HIDDEN:-768}
KINGS=${KINGS:-flat}               # flat, or buckets
CLASH=${CLASH:-2}                  # products across the two sides: 0 none, 1 added, 2 half
L2=${L2:-32}                       # neurons in the first hidden layer: 16 or 32
BLOCKS=${BLOCKS:-4}                # gated residual blocks, two layers each
LEVELS=${LEVELS:-0}                # first-layer weights: 0 ordinary, 3 three bits, 1 three values
PANELS=${PANELS:-1}                # slices of the first layer, each read by its own hidden neurons
POOL=${POOL:-1}                    # neighbouring products added up: 1, or 4 with LEVELS 1 or 3
MID=${MID:--1}                      # a stage of 64 neurons with this many blocks before the last 32 (-1: none)
LR=${LR:-0.001}
BATCH=${BATCH:-16384}
EPOCH=${EPOCH:-250000000}          # between two measurements
HOURS=${HOURS:-100}                # at most; the money decides
BRANCH=${BRANCH:-v4}
EPOCHS=${EPOCHS:-0}                # this many epochs of EPOCH positions instead of as long as the money lasts
ALSO=${ALSO:-}                     # with EPOCHS, more networks afterwards on the same positions: "NAME OPTIONS; NAME OPTIONS"
mkdir -p "$WORK/out" "$WORK/shards" "$WORK/raw" "$WORK/logs" "$WORK/checks" && cd "$WORK" || exit 1
say() { echo "$(date -u +%H:%M) $*" | tee -a "$WORK/result.txt"; }
exec 9> "$WORK/lock"
flock -n 9 || { echo "already running"; exit 1; }
[ -d Stardust ] || command -v git >/dev/null || { apt-get update -qq && apt-get install -y -qq git; } >/dev/null 2>&1
[ -d Stardust ] || git clone -q --depth 1 -b "$BRANCH" https://github.com/farilyaz/Stardust || exit 1
. Stardust/scripts/spend-guard.sh
stop() { finish "STOPPED: $*"; }

# A rented machine may show 144 processors and allow 15. More threads than allowed only get paused.
cores=$(awk '$1 != "max" {n = int($1 / $2); print (n > 1 ? n : 1)}' /sys/fs/cgroup/cpu.max 2>/dev/null)
cores=${cores:-$(nproc)}
say "$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo 'no NVIDIA card'), $cores processors allowed, $(df -Ph "$WORK" | awk 'NR==2 {print $4}') free; at most \$$MAX_DOLLARS at \$$PRICE an hour plus \$$DISK_PRICE for the disk"
guard 9>&- & guard=$!
trap 'kill $guard 2>/dev/null' EXIT
machine_ok
[ -n "${ALLOW_CPU:-}" ] || python3 -c "import torch; torch.zeros(1).cuda()" || stop "PyTorch cannot use the card"
python3 -c "import torch, numpy" 2>/dev/null || pip install -q torch numpy || stop "PyTorch did not install"
command -v cc >/dev/null && command -v curl >/dev/null || { apt-get update -qq && apt-get install -y -qq curl build-essential; } >/dev/null 2>&1
command -v cargo >/dev/null || [ -x "$HOME/.cargo/bin/cargo" ] || curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal -q >/dev/null 2>&1
export PATH="$HOME/.cargo/bin:$PATH"
cd Stardust || exit 1
export RUSTFLAGS="-C target-cpu=native"
export VERIFY_THREADS=$((cores > 8 ? 8 : cores))
{ cargo build --release -q && (cd tools/binpack-text && cargo build --release -q); } || stop "Stardust did not build"

# Data arrives in the background. The converters leave processors for the training.
if [ ! -e "$WORK/data-ready" ]; then
  python3 scripts/fetch-fast.py "$WORK/raw" $MONTHS >> "$WORK/logs/fetch.txt" 2>&1 9>&- &
  workers=${WORKERS:-$((cores > 5 ? cores - 4 : 1))}
  KEEP=$KEEP SCALE=${SCALE:-1000} LEAST=${LEAST:-3500000000} \
    python3 scripts/convert-fast.py "$WORK" "$workers" $MONTHS >> "$WORK/logs/convert.txt" 2>&1 9>&- &
  convert=$!
  say "data: $MONTHS, one position in $KEEP, $workers converters"
fi
for ((i = 0; i < ${WAIT:-240}; i++)); do
  over
  [ "$(ls "$WORK"/shards/*.bin 2>/dev/null | wc -l)" -ge "${FIRST_SHARDS:-20}" ] && break
  [ -e "$WORK/data-ready" ] && break
  kill -0 "${convert:-$$}" 2>/dev/null || stop "the conversion ended early: $(tail -1 "$WORK/logs/convert.txt")"
  sleep 15
done
shards=("$WORK"/shards/*.bin)
[ -e "${shards[0]}" ] || stop "no data after an hour; see $WORK/logs"
say "${#shards[@]} shards ready"

trainer() { # out file, trainer options
  local out=$1; shift
  OMP_NUM_THREADS=4 python3 kaggle/train_gpu.py --lr "$LR" --batch "$BATCH" --watch "$WORK/shards/*.bin" --patience 100000 --out "$out" "$@" >> "$out.log" 2>&1
}
train() { # the same, for the network of the settings above
  local out=$1; shift
  trainer "$out" --arch nova --hidden "$HIDDEN" --kings "$KINGS" --clash "$CLASH" --l2 "$L2" --blocks "$BLOCKS" --levels "$LEVELS" --panels "$PANELS" --pool "$POOL" --mid "$MID" "$@"
}
if [ ! -e "$WORK/checks/passed" ]; then
  c=$WORK/checks/try.nnue
  rm -f "$c"*
  train "$c" --epochs 1 --epoch-positions "${CHECK_EPOCH:-50000000}" --ema 0 || stop "the check did not train: $(tail -1 "$c.log")"
  tail -c 1600000 "${shards[${#shards[@]} - 1]}" > "$WORK/checks/test.bin"
  python3 scripts/verify_net.py target/release/stardust "$c" scripts/visited-sample.txt "$WORK/checks/test.bin" "$c.pt" \
    > "$WORK/checks/verify.txt" 2>&1 || stop "the check failed: $(tail -1 "$WORK/checks/verify.txt")"
  touch "$WORK/checks/passed"
  say "check passed: $(grep '^epoch 1:' "$c.log" | cut -d, -f1,4-)"
fi

HOURS=$(fair_hours v4)
say "about \$$(spent) spent so far; training for $HOURS h"
( while sleep $((${SNAPSHOT_HOURS:-3} * 3600)); do  # to play games with while it still trains
    cp "$WORK/out/v4.nnue" "$WORK/out/v4-after-$(( $(minutes) / 60 ))h.nnue"
  done ) 2>/dev/null 9>&- & snaps=$!
( wait_for=${convert:-}; while [ -n "$wait_for" ] && kill -0 "$wait_for" 2>/dev/null; do sleep 30; done
  say "data: $(tail -1 "$WORK/logs/convert.txt" 2>/dev/null)"
  # Too little data is not what was paid for: end the training, and with it the machine.
  [ -e "$WORK/data-ready" ] || { touch "$WORK/data-failed"; pkill -f kaggle/train_gpu.py; } ) 9>&- &
if [ "$EPOCHS" -gt 0 ]; then length=(--epochs "$EPOCHS"); else length=(--hours "$HOURS"); fi
train "$WORK/out/v4.nnue" "${length[@]}" --epoch-positions "$EPOCH"; code=$?
kill $snaps 2>/dev/null
over
[ -e "$WORK/data-failed" ] && stop "too little data: $(tail -1 "$WORK/logs/convert.txt")"
[ $code = 0 ] || stop "the training failed: $(tail -1 "$WORK/out/v4.nnue.log")"
python3 scripts/verify_net.py target/release/stardust "$WORK/out/v4.nnue" scripts/visited-sample.txt "$WORK/checks/test.bin" \
  > "$WORK/out/verify.txt" 2>&1
say "v4: $(grep '^epoch.*best so far' "$WORK/out/v4.nnue.log" | tail -1); $(tail -1 "$WORK/out/verify.txt")"
if [ "$EPOCHS" -gt 0 ]; then
  while read -r name options; do
    [ -n "$name" ] || continue
    over
    trainer "$WORK/out/$name.nnue" $options "${length[@]}" --epoch-positions "$EPOCH" < /dev/null \
      || say "$name failed: $(tail -1 "$WORK/out/$name.nnue.log")"
    over
    say "$name: $(grep '^epoch.*best so far' "$WORK/out/$name.nnue.log" | tail -1)"
  done < <(tr ';' '\n' <<< "$ALSO")
fi
finish "all done"
}
main < /dev/null
