#!/usr/bin/env bash
export PYTHONPATH=/app

trap stop SIGTERM

stop() {
  echo "Caught SIGTERM signal!"
  # stop child process (while loop), other python child processes are stopped by scheduler itself
  kill -SIGTERM $childPid
  sleep 60 # wait for python script to gracefully terminate
}
mkdir -p management/health && python -m http.server 8080 &>/dev/null &

python3 -m baku.scheduler --environment=$1 --region=$2 2>&1 &

childPid=$!
wait "$childPid"
