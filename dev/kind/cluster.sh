#!/usr/bin/env bash
# Local cluster for Stage 5 Part 1: cluster.sh up | apply | down  (see the Makefile).
#
# Everything here acts only on the kind cluster "gpu-inference" in Docker on this
# machine. It uses its own kubeconfig file, never ~/.kube/config, and names the
# context in every command, so it can't reach GKE or EKS.
set -euo pipefail
cd "$(dirname "$0")/../.."

CLUSTER=gpu-inference
CONTEXT="kind-$CLUSTER"
export KUBECONFIG="$HOME/.kube/kind-$CLUSTER"
# kindest/node for kind v0.33.0
NODE_IMAGE=kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed
ROUTER_IMAGE=llm-router:0.1.14
ROUTING="${ROUTING:-session}"
PREFIX_MIN="${PREFIX_MIN:-256}"
MIN_REPLICAS="${MIN_REPLICAS:-1}"

# Docker Desktop doesn't always put its commands on the PATH.
command -v docker > /dev/null || export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"

helm_apply() { helm --kube-context "$CONTEXT" upgrade --install "$@" --wait --timeout 10m; }

apply() {
  # The tag follows the image's contents, so pods restart only when they change.
  local tag
  tag="$(cat dev/fake_vllm.py dev/Dockerfile | shasum -a 256 | cut -c1-12)"
  docker build -q -t "fake-vllm:$tag" dev
  docker build -q -t "$ROUTER_IMAGE" router
  kind load docker-image --name "$CLUSTER" "fake-vllm:$tag" "$ROUTER_IMAGE"

  helm_apply learning helm/vllm -f dev/kind/vllm-values.yaml \
    --set image.tag="$tag" --set autoscaling.minReplicas="$MIN_REPLICAS"
  helm_apply learning-router helm/router \
    --set routingLogic="$ROUTING" --set prefixMinMatchLength="$PREFIX_MIN"
  echo "Router: $ROUTING. Replicas: $MIN_REPLICAS to 8."
}

up() {
  if ! kind get clusters | grep -qx "$CLUSTER"; then
    kind create cluster --name "$CLUSTER" --image "$NODE_IMAGE" --config dev/kind/cluster.yaml --wait 2m
  fi
  # Same Prometheus chart and settings as on GKE, without Grafana.
  helm_apply monitoring kube-prometheus-stack --version 94.3.0 \
    --repo https://prometheus-community.github.io/helm-charts \
    --namespace monitoring --create-namespace -f monitoring/stack-values.yaml --set grafana.enabled=false
  helm_apply keda keda --version 2.21.2 --repo https://kedacore.github.io/charts \
    --namespace keda --create-namespace --set nodeSelector."cloud\.google\.com/gke-nodepool"=cpu-pool
  kubectl --context "$CONTEXT" apply -f monitoring/vllm-servicemonitor.yaml
  apply
  kubectl --context "$CONTEXT" get pods -A
}

case "${1:-}" in
  up) up ;;
  apply) apply ;;
  down) kind delete cluster --name "$CLUSTER" ;;
  *) echo "usage: $0 up | apply | down" >&2; exit 2 ;;
esac
