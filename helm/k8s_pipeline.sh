#!/usr/bin/env bash
export PYTHONPATH=/app

trap stop SIGTERM

stop() {
  echo "Caught SIGTERM signal!"
  # stop child process (while loop) and the python3 process started by it
  kill -SIGTERM $childPid
  kill -SIGTERM $(ps aux | grep 'python3 -m baku' | awk '{print $2}' | head -n 1 | tr -s ' ')
  sleep 60 # prevent next job run from starting, wait for python script to gracefully terminate
}

mkdir -p management/health && python -m http.server 8080 &>/dev/null &

while true; do python3 -m baku -p $1 --environment=$2 --region=$3 2>&1; sleep 3; done &

childPid=$!
wait "$childPid"
