"""Tests for .github/scripts/delete-karpenter-nodes.sh with fake aws, helm and kubectl on PATH."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "scripts" / "delete-karpenter-nodes.sh"

FAKE = """#!/usr/bin/env bash
name=$(basename "$0")
echo "$name $*" >> "$FAKE_LOG"
case "$name $*" in
  "aws eks describe-cluster"*) exit "$FAKE_CLUSTER_EXIT" ;;
  "aws ec2 describe-instances"*) echo -n "$FAKE_INSTANCES"; exit "$FAKE_EC2_EXIT" ;;
  "aws ec2 describe-network-interfaces"*) echo -n "$FAKE_CARDS"; exit "$FAKE_CARDS_EXIT" ;;
  "aws ec2 delete-network-interface"*) exit "$FAKE_CARDS_EXIT" ;;
  "aws "*) exit 0 ;;
  *) exit "$FAKE_KUBE_EXIT" ;;
esac
"""


@pytest.fixture
def run(tmp_path):
    for name in ("aws", "helm", "kubectl"):
        (tmp_path / name).write_text(FAKE)
        (tmp_path / name).chmod(0o755)
    log = tmp_path / "calls.log"
    log.touch()

    def _run(cluster=True, instances="", kube_ok=True, ec2_ok=True, cards="", cards_ok=True):
        env = {
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "FAKE_LOG": str(log),
            "FAKE_CLUSTER_EXIT": "0" if cluster else "254",
            "FAKE_INSTANCES": instances,
            "FAKE_KUBE_EXIT": "0" if kube_ok else "1",
            "FAKE_EC2_EXIT": "0" if ec2_ok else "254",
            "FAKE_CARDS": cards,
            "FAKE_CARDS_EXIT": "0" if cards_ok else "254",
        }
        result = subprocess.run(
            ["bash", str(SCRIPT), "test-cluster"], env=env, capture_output=True, text=True, check=False
        )
        return result, log.read_text().splitlines()

    return _run


def position(calls, start):
    return next(i for i, call in enumerate(calls) if call.startswith(start))


def test_vllm_goes_before_the_node_pool_and_nothing_is_terminated_if_karpenter_cleans_up(run):
    result, calls = run()
    assert result.returncode == 0
    assert position(calls, "helm uninstall learning") < position(calls, "kubectl delete nodepools")
    assert not any("terminate-instances" in call for call in calls)


def test_nodes_left_behind_are_terminated_even_if_kubernetes_commands_fail(run):
    result, calls = run(instances="i-1\ti-2", kube_ok=False)
    assert result.returncode == 0
    assert "aws ec2 terminate-instances --instance-ids i-1 i-2" in calls


def test_without_a_cluster_only_ec2_is_checked(run):
    result, calls = run(cluster=False, instances="i-1")
    assert result.returncode == 0
    assert not any(call.startswith(("helm", "kubectl")) for call in calls)
    assert "aws ec2 terminate-instances --instance-ids i-1" in calls


def test_only_this_clusters_karpenter_nodes_are_looked_up(run):
    _, calls = run()
    lookup = next(call for call in calls if "describe-instances" in call)
    assert "tag:kubernetes.io/cluster/test-cluster,Values=owned" in lookup
    assert "tag-key,Values=karpenter.sh/nodepool" in lookup


def test_fails_if_ec2_cannot_be_checked(run):
    result, _ = run(ec2_ok=False)
    assert result.returncode != 0


@pytest.mark.parametrize("instances", ["", "i-1"])
def test_leftover_network_cards_are_deleted_after_the_nodes(run, instances):
    result, calls = run(instances=instances, cards="eni-1\teni-2")
    assert result.returncode == 0
    deletes = [call for call in calls if "delete-network-interface" in call]
    assert [call.split()[-1] for call in deletes] == ["eni-1", "eni-2"]
    if instances:
        assert position(calls, "aws ec2 wait") < position(calls, "aws ec2 describe-network-interfaces")


def test_only_this_clusters_unused_cards_are_looked_up(run):
    _, calls = run()
    lookup = next(call for call in calls if "describe-network-interfaces" in call)
    assert "tag:cluster.k8s.amazonaws.com/name,Values=test-cluster" in lookup
    assert "tag:eks:eni:owner,Values=amazon-vpc-cni" in lookup
    assert "Name=status,Values=available" in lookup
    assert not any("delete-network-interface" in call for call in calls)


def test_a_card_that_cannot_be_deleted_does_not_stop_the_destroy(run):
    result, calls = run(cards="eni-1\teni-2", cards_ok=False)
    assert result.returncode == 0
    assert "Could not delete network card eni-1" in result.stdout
    assert "aws ec2 delete-network-interface --network-interface-id eni-2" in calls
