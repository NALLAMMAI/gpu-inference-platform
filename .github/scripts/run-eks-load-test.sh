#!/usr/bin/env bash
# Runs benchmarks/instructcoder/load_test.py in the load pod and copies its results out.
#
#   run-eks-load-test.sh RESULTS_DIR [load_test.py arguments except --out and --data-cache]
#
# The test runs in the background inside the pod and this script checks on it, so a dropped
# connection to the cluster doesn't end a long run. Needs the pod from
# benchmarks/instructcoder/load-pod.yaml to be ready. Exits with the load test's exit code.
set -euo pipefail

RESULTS="$1"
shift
POLL_S="${POLL_S:-15}"
MAX_MISSES="${MAX_MISSES:-20}"

in_pod() { kubectl exec -n default instructcoder-load -- "$@"; }

kubectl exec -i -n default instructcoder-load -- sh -c 'cat > /work/load_test.py' \
  < benchmarks/instructcoder/load_test.py
# shellcheck disable=SC2016  # expanded inside the pod
in_pod sh -c '
  cd /work && rm -rf results exit-code log.txt
  (python3 load_test.py "$@" --out results --data-cache data.json; echo $? > exit-code) \
    > log.txt 2>&1 < /dev/null &
' sh "$@"

# Print new log lines until the exit code appears. Tolerate a few failed checks in a row.
shown=0
misses=0
code=""
while [ -z "$code" ]; do
  sleep "$POLL_S"
  # Read the exit code first: once it exists, the log is complete.
  if code=$(in_pod sh -c 'cat /work/exit-code 2> /dev/null || true' 2> /dev/null) &&
    log=$(in_pod cat /work/log.txt 2> /dev/null); then
    misses=0
    total=$(printf '%s\n' "$log" | wc -l)
    if [ "$total" -gt "$shown" ]; then
      printf '%s\n' "$log" | tail -n "+$((shown + 1))"
      shown=$total
    fi
  else
    code=""
    misses=$((misses + 1))
    echo "Could not reach the load pod ($misses of $MAX_MISSES)"
    if [ "$misses" -ge "$MAX_MISSES" ]; then
      echo "::error::Lost the load pod."
      exit 1
    fi
  fi
done

mkdir -p "$RESULTS"
in_pod tar -C /work/results -cf - . | tar -xf - -C "$RESULTS"
exit "$code"
