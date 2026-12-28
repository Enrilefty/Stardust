#!/usr/bin/env bash
# scripts/train-v5.sh from start to end on a free machine, small: stopped in the middle and started again. Then which batch
# and step size learn most from the same 250 million positions. Every run has a folder of its own.
cd "$(dirname "$0")/.." || exit 1
export PRICE=0.34 MAX_DOLLARS=100 GRACE=0 KEEP=6 WINDOW=6 FIRST=2 WORKERS=3 CUDA_VISIBLE_DEVICES=0
nvidia-smi --query-gpu=name --format=csv,noheader; nproc; free -g | head -2; df -h /tmp | tail -1

echo "=== the whole script, stopped after ${FIRST_PART:-900} seconds"
export WORK=/tmp/v5-whole POSITIONS=60e6 KEEP_AT=20e6,40e6 EPOCH=15000000 BATCH=16384 LR=0.001
timeout "${FIRST_PART:-900}" bash scripts/train-v5.sh
pkill -f scripts/feed.py; pkill -f kaggle/train_gpu.py; sleep 10
tail -n 4 $WORK/out/*.log
echo "=== started again"
timeout 4000 bash scripts/train-v5.sh
cat $WORK/result.txt; tail -n 14 $WORK/out/*.log; tail -n 3 $WORK/logs/feed.txt; ls -la $WORK/out $WORK/shards

export RUNS=full POSITIONS=${COMPARE:-250e6} KEEP_AT= EPOCH=50000000
for setting in "16384 0.001" "65536 0.001" "65536 0.002" "65536 0.004"; do
  set -- $setting
  export BATCH=$1 LR=$2 WORK=/tmp/v5-$1-$2
  timeout 5400 bash scripts/train-v5.sh > /tmp/out-$1-$2.txt 2>&1
  pkill -f scripts/feed.py
  echo "=== batch $1, step $2"; grep "^epoch\|score alone" $WORK/out/full.nnue.log | tail -n 6
done
