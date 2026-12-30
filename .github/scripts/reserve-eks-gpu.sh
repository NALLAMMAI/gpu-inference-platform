#!/usr/bin/env bash
# Find a zone with a free g6.xlarge (1 x L4) and hold it with an EC2 Capacity Reservation,
# before the EKS cluster is built. The AWS version of reserve-l4.sh.
#
# Usage: reserve-eks-gpu.sh ZONE [ZONE ...]
#
# Tries the zones in order, waits, and tries again until SEARCH_MINUTES (default 90) have
# passed. A reservation bills like a running machine from the moment it's created, and
# nothing extra once a node runs in it. It ends by itself HOLD_HOURS (default 2) later, or
# up to an hour after that; a node already in it keeps running.
# Karpenter finds the reservation by its tag (karpenter/gpu-nodes.yaml).
#
# Prints the zone on stdout. Exit codes: 0 held, 1 a real error (permissions, quota:
# trying again won't help), 2 no free GPU in the time given.
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 ZONE [ZONE ...]" >&2
  exit 1
fi
TYPE=g6.xlarge
TAG=gpu-inference-eks
# The CLI repeats "no capacity" errors by itself, which only slows the search down.
export AWS_MAX_ATTEMPTS=1

stockout='InsufficientInstanceCapacity|InsufficientCapacity'
fatal='UnauthorizedOperation|AuthFailure|ExpiredToken|RequestExpired|VcpuLimitExceeded|InstanceLimitExceeded|ReservationLimitExceeded|InvalidParameter|MissingParameter|Unable to locate credentials|Unknown options'

# Reuse one from an earlier run, so running this twice never holds two GPUs.
held=$(aws ec2 describe-capacity-reservations --output text \
  --filters "Name=tag:karpenter.sh/discovery,Values=$TAG" "Name=state,Values=active,pending" \
  --query 'CapacityReservations[0].AvailabilityZone')
if [ -n "$held" ] && [ "$held" != None ]; then
  echo "Already holding a $TYPE in $held." >&2
  echo "$held"
  exit 0
fi

stop=$(($(date +%s) + ${SEARCH_MINUTES:-90} * 60))
while :; do
  for zone in "$@"; do
    end=$(($(date +%s) + ${HOLD_HOURS:-2} * 3600))
    # GNU date, then the macOS one.
    end=$(date -u -d "@$end" +%Y-%m-%dT%H:%M:%SZ 2> /dev/null || date -u -r "$end" +%Y-%m-%dT%H:%M:%SZ)
    if out=$(aws ec2 create-capacity-reservation --output text \
      --instance-type "$TYPE" --instance-platform Linux/UNIX --instance-count 1 \
      --availability-zone "$zone" --instance-match-criteria targeted \
      --end-date-type limited --end-date "$end" \
      --tag-specifications "ResourceType=capacity-reservation,Tags=[{Key=karpenter.sh/discovery,Value=$TAG},{Key=project,Value=gpu-inference-platform}]" \
      --query 'CapacityReservation.[CapacityReservationId,State]' 2>&1); then
      read -r id state <<< "$out"
      # Usually active at once. pending means AWS is still finding the machine.
      for _ in $(seq "${PENDING_CHECKS:-12}"); do
        [ "$state" = pending ] || break
        sleep "${PENDING_WAIT_S:-5}"
        state=$(aws ec2 describe-capacity-reservations --output text --capacity-reservation-ids "$id" \
          --query 'CapacityReservations[0].State') || state=pending
      done
      if [ "$state" = active ]; then
        echo "Holding a $TYPE in $zone until about $end ($id)." >&2
        echo "$zone"
        exit 0
      fi
      echo "  $zone: reservation is $state, not active; cancelling it" >&2
      aws ec2 cancel-capacity-reservation --capacity-reservation-id "$id" > /dev/null 2>&1 || true
    elif grep -q -E "$stockout" <<< "$out"; then
      echo "$(date -u +%H:%M) no free $TYPE in $zone" >&2
    elif grep -q -E "$fatal" <<< "$out"; then
      echo "$out" >&2
      echo "::error::Reserving a $TYPE in $zone failed for a reason other than stock. Stopping." >&2
      exit 1
    else
      # Unknown error: print it and go on, so one odd answer doesn't end the search.
      echo "  could not reserve in $zone: $(tr '\n' ' ' <<< "$out" | cut -c1-300)" >&2
    fi
  done
  if [ $(($(date +%s) + ${RETRY_WAIT_S:-120})) -ge "$stop" ]; then break; fi
  sleep "${RETRY_WAIT_S:-120}"
done

echo "No free $TYPE in: $*" >&2
exit 2
