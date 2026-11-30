#!/usr/bin/env bash
# Delete every L4 probe reservation (named l4-probe-*) in the project.
#
# Safe to run at any time: a GKE node that already uses a reservation keeps its
# GPU when the reservation is deleted. Only reservations this repo's workflows
# create match the name, so nothing else is touched. Needs PROJECT_ID.
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID must be set}"

gcloud compute reservations list --project "$PROJECT_ID" \
  --filter="name~^l4-probe-" --format="value(name,zone.basename())" |
  while read -r name zone; do
    [ -n "$name" ] || continue
    echo "Deleting reservation $name in $zone"
    gcloud compute reservations delete "$name" --project "$PROJECT_ID" \
      --zone "$zone" --quiet
  done
