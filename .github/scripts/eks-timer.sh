#!/usr/bin/env bash
# The two halves of eks-timer.yml, which destroys the EKS cluster at a set time.
#
#   eks-timer.sh wait DEADLINE SINCE [MAX_S]   DEADLINE in Unix seconds, SINCE as an ISO time.
#     Returns at the deadline, after MAX_S seconds (a GitHub job lasts six hours at most), or
#     once Destroy EKS has succeeded since SINCE. Prints "destroyed", "deadline" or "more".
#   eks-timer.sh destroy
#     Runs Destroy EKS and waits for it. Tries again if it fails, or if GitHub cancels it:
#     a workflow waiting its turn is cancelled when a newer one starts waiting.
#
# Needs gh with permission to start workflows.
set -euo pipefail
CHECK_S="${CHECK_S:-300}"

case "${1:-}" in
  wait)
    deadline="$2" since="$3"
    stop=$(($(date +%s) + ${4:-19800}))
    while :; do
      # A failed check doesn't matter: the next one, or the deadline, will do.
      done_runs=$(gh run list --workflow eks-destroy.yml --status success --created ">=$since" \
        --json databaseId --jq length 2> /dev/null || echo 0)
      now=$(date +%s)
      if [ "$done_runs" != 0 ]; then echo destroyed; exit 0; fi
      if [ "$now" -ge "$deadline" ]; then echo deadline; exit 0; fi
      if [ "$now" -ge "$stop" ]; then echo more; exit 0; fi
      left=$((deadline < stop ? deadline - now : stop - now))
      sleep "$((left < CHECK_S ? left : CHECK_S))"
    done
    ;;
  destroy)
    for attempt in 1 2 3 4 5; do
      echo "Starting Destroy EKS (try $attempt of 5)"
      since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
      if gh workflow run eks-destroy.yml --ref main -f confirmation=DESTROY_EKS; then
        id=""
        for _ in 1 2 3 4 5 6; do
          sleep "${POLL_S:-10}"
          id=$(gh run list --workflow eks-destroy.yml --created ">=$since" --limit 1 \
            --json databaseId --jq '.[0].databaseId // empty' || true)
          if [ -n "$id" ]; then break; fi
        done
        while [ -n "$id" ]; do
          # "completed success", "completed failure", "completed cancelled", "queued ", ...
          state=$(gh run view "$id" --json status,conclusion --jq '.status + " " + .conclusion' || true)
          case "$state" in
            "completed success") echo "EKS is destroyed (run $id)."; exit 0 ;;
            completed*) echo "::warning::Destroy EKS run $id ended as: $state"; break ;;
          esac
          sleep "${POLL_S:-10}"
        done
      fi
      sleep "${RETRY_S:-60}"
    done
    echo "::error::Destroy EKS did not succeed. The cluster may still exist and bill: run Destroy EKS by hand."
    exit 1
    ;;
  *)
    echo "usage: $0 wait DEADLINE SINCE [MAX_S] | destroy" >&2
    exit 1
    ;;
esac
