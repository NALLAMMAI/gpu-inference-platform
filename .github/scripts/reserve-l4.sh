#!/usr/bin/env bash
# Find a zone with a free NVIDIA L4 and hold it with a Compute Engine reservation.
#
# Usage: reserve-l4.sh RESERVATION_NAME ZONE [ZONE ...]
#
# Tries the zones in order. A reservation request answers in seconds and, if it
# succeeds, keeps one g2-standard-4 (1 x L4) for this project, so the GPU can't
# be taken by someone else while the cluster is created. GKE nodes of the same
# machine type use a matching reservation automatically.
#
# Prints the zone that worked on stdout. Exit codes: 0 reserved, 1 a real error
# (permissions, quota, bad arguments: retrying other zones won't help),
# 2 no zone had an L4.
#
# Needs PROJECT_ID. RESERVATION_TTL (default 2h) makes the reservation delete
# itself even if the workflow dies; a node already using it keeps its GPU.
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "usage: $0 RESERVATION_NAME ZONE [ZONE ...]" >&2
  exit 1
fi
: "${PROJECT_ID:?PROJECT_ID must be set}"
name=$1
shift

# Out of stock in this zone: try the next one.
stockout='ZONE_RESOURCE_POOL_EXHAUSTED|STOCKOUT|does not have enough resources|[Ii]nsufficient capacity'
# Errors that will be the same in every zone: stop instead of trying the rest.
fatal='PERMISSION_DENIED|[Pp]ermission|QUOTA_EXCEEDED|[Qq]uota .*exceeded|[Ii]nvalid value|unrecognized arguments|already exists|not authorized|UNAUTHENTICATED'

for zone in "$@"; do
  echo "Trying $zone ..." >&2
  if out=$(gcloud beta compute reservations create "$name" \
    --project "$PROJECT_ID" --zone "$zone" \
    --vm-count 1 --machine-type g2-standard-4 \
    --delete-after-duration "${RESERVATION_TTL:-2h}" 2>&1); then
    echo "Reserved one L4 in $zone (reservation $name)." >&2
    echo "$zone"
    exit 0
  fi
  if grep -q -E "$stockout" <<<"$out"; then
    echo "  no L4 in $zone right now" >&2
    continue
  fi
  if grep -q -E "$fatal" <<<"$out"; then
    echo "$out" >&2
    echo "::error::Reserving an L4 in $zone failed for a reason other than stock. Stopping." >&2
    exit 1
  fi
  # Unknown error: print it and move on, so one odd zone doesn't end the search.
  echo "  could not reserve in $zone: $(tr '\n' ' ' <<<"$out" | cut -c1-300)" >&2
done

echo "::error::No L4 available in any of: $*" >&2
exit 2
