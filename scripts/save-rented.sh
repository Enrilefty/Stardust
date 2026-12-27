#!/usr/bin/env bash
# Run on your own computer while a rented machine trains: every EVERY seconds it copies the networks,
# checkpoints and logs into FOLDER and prints one line of progress. It ends once the training is over
# and the last copy matches the machine's files byte for byte. It only reads from the machine: it
# never stops, extends or deletes it.
#
#   scripts/save-rented.sh HOST PORT FOLDER [KEY]
set -u
HOST=$1 PORT=$2 TO=$3 KEY=${4:-$HOME/.ssh/runpod_key}
FROM=${FROM:-/root/v4} EVERY=${EVERY:-600}
mkdir -p "$TO/out"
opts=(-i "$KEY" -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$TO/known_hosts" -o ConnectTimeout=20 -o ServerAliveInterval=15 -o BatchMode=yes)
on() { ssh "${opts[@]}" -p "$PORT" "root@$HOST" "$@" < /dev/null; }
misses=0
while :; do
  # The state is read before the copy, so a finished run is copied after it finished.
  if state=$(on "cat $FROM/result.txt; echo ==; grep '^epoch' $FROM/out/v4.nnue.log 2>/dev/null | tail -1; cat $FROM/minutes 2>/dev/null"); then
    misses=0
    echo "$state" > "$TO/state.txt"
    sums=$(on "cd $FROM/out && sha256sum * 2>/dev/null")
    if [ -n "$sums" ]; then
      rm -rf "$TO/new" && mkdir "$TO/new"
      # A half-copied file must never replace a good one.
      if scp -q "${opts[@]}" -P "$PORT" "root@$HOST:$FROM/out/*" "$TO/new/"; then
        same=1
        while read -r sum name; do
          if [ "$(shasum -a 256 "$TO/new/$name" 2>/dev/null | cut -d' ' -f1)" = "$sum" ]; then mv "$TO/new/$name" "$TO/out/$name"; else same=0; fi
        done <<< "$sums"
      else same=0; fi
    else same=0; fi
    scp -q "${opts[@]}" -P "$PORT" "root@$HOST:$FROM/logs/*.txt" "$TO/" 2>/dev/null
    echo "$(date +%H:%M) $(tail -1 <<< "$state") min | $(grep '^epoch' <<< "$state" | tail -1 | cut -c1-150) | $(sed '/^==$/,$d' <<< "$state" | tail -1 | cut -c1-120)"
    if grep -qE 'all done|STOPPED' <<< "$state" && [ $same = 1 ]; then echo "finished, and every file is saved in $TO/out"; exit 0; fi
  else
    misses=$((misses + 1)); echo "$(date +%H:%M) no answer from the machine ($misses)"
    [ $misses -ge 6 ] && { echo "gave up: look at the machine on RunPod"; exit 1; }
  fi
  sleep "$EVERY"
done
