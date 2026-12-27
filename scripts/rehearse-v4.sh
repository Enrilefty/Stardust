#!/usr/bin/env bash
# scripts/train-v4.sh from start to end with tiny settings on a free machine: one real month is
# downloaded and converted while a small training runs; then the spending limit on a pretend RunPod.
set -x
OUT=${1:-/kaggle/working}
nvidia-smi >/dev/null 2>&1 || export ALLOW_CPU=1
export PRICE=0.34 MONTHS=02-feb FIRST_SHARDS=1 MIN_DISK=10 LEAST=1000000 GRACE=0 WORKERS=3
curl -sSfL https://raw.githubusercontent.com/farilyaz/Stardust/v4/scripts/train-v4.sh -o /tmp/t.sh
cd /tmp
WORK=/tmp/v4 KEEP=${KEEP:-64} HOURS=${HOURS:-0.4} EPOCH=${EPOCH:-3000000} CHECK_EPOCH=${CHECK_EPOCH:-3000000} BATCH=${BATCH:-4096} bash /tmp/t.sh
for i in $(seq 1 180); do [ -e /tmp/v4/data-ready ] && break; sleep 30; done; ls /tmp/v4/raw
WORK=/tmp/v4 HOURS=${HOURS:-0.4} EPOCH=${EPOCH:-3000000} BATCH=${BATCH:-4096} bash /tmp/t.sh  # must find everything done
two=/tmp/v4-limit  # $1 a minute: a training of hours must end at the limit, and the machine must stop itself
mkdir -p $two/bin $two/checks; ln -s /tmp/v4/shards $two/shards; ln -s /tmp/v4/Stardust $two/Stardust
cp /tmp/v4/checks/test.bin $two/checks/; touch $two/data-ready $two/checks/passed; echo 2 > $two/hours
printf '#!/bin/sh\necho "STOP CALLED: $*" >> %s/result.txt\n' $two > $two/bin/runpodctl; chmod +x $two/bin/runpodctl
PATH=$two/bin:$PATH RUNPOD_POD_ID=pretend WORK=$two PRICE=60 DISK_PRICE=0 MAX_DOLLARS=3 EPOCH=1000000 BATCH=4096 timeout 1200 bash /tmp/t.sh
sed 's/^/limit test: /' $two/result.txt | tee -a /tmp/v4/result.txt
cat /tmp/v4/result.txt /tmp/v4/checks/verify.txt /tmp/v4/out/verify.txt /tmp/v4/logs/*.txt; tail -n 8 /tmp/v4/out/*.log; ls -la /tmp/v4/out
cp -r /tmp/v4/result.txt /tmp/v4/logs /tmp/v4/out/*.log /tmp/v4/out/*.nnue "$OUT"
