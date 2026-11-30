"""Tests for .github/scripts/reserve-l4.sh with a fake gcloud on PATH.

The fake gcloud answers per zone from FAKE_GCLOUD_<zone with - as _>:
"ok" succeeds, anything else is printed to stderr and the call fails.
Every call is appended to FAKE_GCLOUD_LOG.
"""

import os
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "scripts" / "reserve-l4.sh"

FAKE_GCLOUD = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_GCLOUD_LOG"
zone=""
while [ "$#" -gt 0 ]; do
  if [ "$1" = "--zone" ]; then zone=$2; fi
  shift
done
var="FAKE_GCLOUD_${zone//-/_}"
answer="${!var:-ZONE_RESOURCE_POOL_EXHAUSTED}"
if [ "$answer" = "ok" ]; then exit 0; fi
echo "$answer" >&2
exit 1
"""

STOCKOUT = (
    "ERROR: (gcloud.beta.compute.reservations.create) Could not fetch resource:\n"
    " - The zone does not have enough resources available to fulfill the request. "
    "ZONE_RESOURCE_POOL_EXHAUSTED"
)


@pytest.fixture
def run(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "gcloud"
    fake.write_text(FAKE_GCLOUD)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "calls.log"
    log.touch()

    def _run(zones, answers, env_extra=None):
        env = {
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "PROJECT_ID": "test-project",
            "FAKE_GCLOUD_LOG": str(log),
        }
        for zone, answer in answers.items():
            env["FAKE_GCLOUD_" + zone.replace("-", "_")] = answer
        env.update(env_extra or {})
        result = subprocess.run(
            ["bash", str(SCRIPT), "l4-probe-1", *zones],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return result, log.read_text().splitlines()

    return _run


def test_first_zone_with_stock_wins(run):
    result, calls = run(
        ["us-central1-a", "us-central1-b", "us-east4-a"],
        {"us-central1-a": STOCKOUT, "us-central1-b": "ok", "us-east4-a": "ok"},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "us-central1-b"
    assert len(calls) == 2  # stops at the first success
    assert "--machine-type g2-standard-4" in calls[1]
    assert "--vm-count 1" in calls[1]
    assert "--delete-after-duration 2h" in calls[1]
    assert "--project test-project" in calls[1]


def test_no_stock_anywhere_exits_2(run):
    result, calls = run(["us-central1-a", "us-west1-b"], {})
    assert result.returncode == 2
    assert result.stdout == ""
    assert len(calls) == 2
    assert "No L4 available" in result.stderr


def test_permission_error_stops_the_search(run):
    denied = "ERROR: Required 'compute.reservations.create' permission for 'projects/x'"
    result, calls = run(
        ["us-central1-a", "us-central1-b"],
        {"us-central1-a": denied, "us-central1-b": "ok"},
    )
    assert result.returncode == 1
    assert len(calls) == 1
    assert "compute.reservations.create" in result.stderr


def test_quota_error_stops_the_search(run):
    quota = "ERROR: Quota 'NVIDIA_L4_GPUS' exceeded. Limit: 1.0 in region us-central1."
    result, calls = run(["us-central1-a", "us-east4-a"], {"us-central1-a": quota})
    assert result.returncode == 1
    assert len(calls) == 1


def test_unknown_error_moves_on(run):
    result, calls = run(
        ["us-central1-a", "us-east4-a"],
        {"us-central1-a": "ERROR: something odd happened", "us-east4-a": "ok"},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "us-east4-a"
    assert "something odd happened" in result.stderr


def test_ttl_can_be_changed(run):
    result, calls = run(["us-central1-a"], {"us-central1-a": "ok"}, {"RESERVATION_TTL": "30m"})
    assert result.returncode == 0
    assert "--delete-after-duration 30m" in calls[0]


def test_needs_a_zone(run):
    result, calls = run([], {})
    assert result.returncode == 1
    assert calls == []
