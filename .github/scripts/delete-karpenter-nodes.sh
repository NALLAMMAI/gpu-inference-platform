#!/usr/bin/env bash
# Remove the GPU nodes Karpenter created, before Terraform destroys the EKS cluster.
#
# Terraform doesn't know about these nodes. If the cluster goes first, nothing is left to
# remove them and they keep billing. So: ask Karpenter to remove them, then check EC2 and
# terminate any that remain. Safe to run again, or when the cluster is already gone.
# Usage: delete-karpenter-nodes.sh CLUSTER_NAME
set -euo pipefail
CLUSTER="${1:?cluster name}"

if aws eks describe-cluster --name "$CLUSTER" > /dev/null 2>&1; then
  aws eks update-kubeconfig --name "$CLUSTER" > /dev/null
  # vLLM first: otherwise its waiting pods make Karpenter create nodes again.
  helm uninstall learning --ignore-not-found --wait --timeout 6m ||
    echo "::warning::Could not uninstall vLLM; continuing."
  # Without a node pool Karpenter creates nothing new.
  kubectl delete nodepools.karpenter.sh --all --timeout=10m ||
    echo "::warning::Could not delete the Karpenter node pool; checking EC2 next."
  # Waits until Karpenter has terminated each machine.
  kubectl delete nodeclaims.karpenter.sh --all --timeout=10m ||
    echo "::warning::Karpenter did not remove every node in time; checking EC2 next."
  kubectl delete ec2nodeclasses.karpenter.k8s.aws --all --timeout=3m ||
    echo "::warning::Could not delete the Karpenter node class."
else
  echo "Cluster $CLUSTER not found; checking EC2 for nodes it left behind."
fi

IDS=$(aws ec2 describe-instances --output text \
  --filters "Name=tag:kubernetes.io/cluster/$CLUSTER,Values=owned" \
    "Name=tag-key,Values=karpenter.sh/nodepool" \
    "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[].Instances[].InstanceId')
if [ -z "$IDS" ]; then
  echo "No Karpenter nodes left."
  exit 0
fi
echo "Terminating nodes Karpenter left behind: $IDS"
# shellcheck disable=SC2086 # one argument per ID
aws ec2 terminate-instances --instance-ids $IDS > /dev/null
# shellcheck disable=SC2086
aws ec2 wait instance-terminated --instance-ids $IDS
echo "Terminated."
