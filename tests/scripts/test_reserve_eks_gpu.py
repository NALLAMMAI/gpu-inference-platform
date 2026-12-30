"""Tests for .github/scripts/reserve-eks-gpu.sh with a fake aws on PATH.

For create-capacity-reservation the fake answers per zone from FAKE_AWS_<zone with - as _>:
a reservation state ("active", "pending") succeeds, anything else is printed to stderr and
the call fails. FAKE_AWS_HELD is the zone of a reservation that already exists, and
FAKE_AWS_STATE is what a pending one turns into. FAKE_AWS_FREE_ON=N makes the Nth request
succeed. Every call is appended to FAKE_AWS_LOG.
"""

import os
import re
import stat
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "scripts" / "reserve-eks-gpu.sh"

FAKE_AWS = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_AWS_LOG"
case "$*" in
  *cancel-capacity-reservation*) exit 0 ;;
  *--capacity-reservation-ids*) echo "$FAKE_AWS_STATE"; exit 0 ;;
  *describe-capacity-reservations*) echo "${FAKE_AWS_HELD:-None}"; exit 0 ;;
esac
while [ "$#" -gt 0 ]; do
  if [ "$1" = "--availability-zone" ]; then zone=$2; fi
  shift
done
var="FAKE_AWS_${zone//-/_}"
answer="${!var:-InsufficientInstanceCapacity}"
if [ "$(grep -c create-capacity-reservation "$FAKE_AWS_LOG")" = "${FAKE_AWS_FREE_ON:-}" ]; then
  answer=active
fi
case "$answer" in
  active | pending) printf 'cr-0123\\t%s\\n' "$answer" ;;
  *) echo "An error occurred ($answer) when calling CreateCapacityReservation" >&2; exit 254 ;;
esac
"""

ZONES = ["us-east-2a", "us-east-2b", "us-east-2c"]


@pytest.fixture
def run(tmp_path):
    fake = tmp_path / "bin" / "aws"
    fake.parent.mkdir()
    fake.write_text(FAKE_AWS)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "calls.log"
    log.touch()

    def _run(answers=None, **extra):
        env = {
            **os.environ,
            "PATH": f"{fake.parent}:{os.environ['PATH']}",
            "FAKE_AWS_LOG": str(log),
            "SEARCH_MINUTES": "0",
            "RETRY_WAIT_S": "1",
            "PENDING_WAIT_S": "0",
            **{"FAKE_AWS_" + z.replace("-", "_"): a for z, a in (answers or {}).items()},
            **extra,
        }
        result = subprocess.run(
            ["bash", str(SCRIPT), *ZONES], env=env, capture_output=True, text=True, check=False
        )
        return result, log.read_text().splitlines()

    return _run


def creates(calls):
    return [c for c in calls if "create-capacity-reservation" in c]


def test_moves_on_to_the_next_zone_and_holds_one_gpu(run):
    result, calls = run({"us-east-2b": "active"})
    assert result.returncode == 0
    assert result.stdout == "us-east-2b\n"
    assert len(creates(calls)) == 2
    call = creates(calls)[-1]
    assert "--instance-type g6.xlarge" in call
    assert "--instance-count 1" in call
    assert "--instance-match-criteria targeted" in call
    # The tag karpenter/gpu-nodes.yaml looks for.
    assert "{Key=karpenter.sh/discovery,Value=gpu-inference-eks}" in call


def test_the_hold_ends_by_itself_after_two_hours(run):
    _, calls = run({"us-east-2a": "active"})
    assert "--end-date-type limited" in creates(calls)[0]
    end = re.search(r"--end-date (\S+Z)", creates(calls)[0]).group(1)
    left = datetime.strptime(end, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC) - datetime.now(UTC)
    assert timedelta(minutes=118) < left <= timedelta(hours=2)


def test_no_gpu_anywhere_is_exit_2(run):
    result, calls = run()
    assert result.returncode == 2
    assert result.stdout == ""
    assert len(creates(calls)) == 3


def test_tries_the_zones_again_after_a_wait(run):
    result, calls = run(SEARCH_MINUTES="1", FAKE_AWS_FREE_ON="4")
    assert result.returncode == 0
    assert result.stdout == "us-east-2a\n"
    assert len(creates(calls)) == 4


@pytest.mark.parametrize("error", ["UnauthorizedOperation", "VcpuLimitExceeded", "ExpiredToken"])
def test_a_real_error_stops_the_search(run, error):
    result, calls = run({"us-east-2a": error})
    assert result.returncode == 1
    assert error in result.stderr
    assert len(creates(calls)) == 1


def test_throttling_does_not_stop_the_search(run):
    result, _ = run({"us-east-2a": "RequestLimitExceeded", "us-east-2b": "active"})
    assert result.returncode == 0
    assert result.stdout == "us-east-2b\n"


def test_waits_for_a_pending_reservation(run):
    result, _ = run({"us-east-2a": "pending"}, FAKE_AWS_STATE="active")
    assert result.returncode == 0
    assert result.stdout == "us-east-2a\n"


def test_a_failed_reservation_is_cancelled_and_the_next_zone_tried(run):
    result, calls = run({"us-east-2a": "pending", "us-east-2b": "active"}, FAKE_AWS_STATE="failed")
    assert result.stdout == "us-east-2b\n"
    assert any("cancel-capacity-reservation --capacity-reservation-id cr-0123" in c for c in calls)


def test_reuses_a_gpu_that_is_already_held(run):
    result, calls = run({"us-east-2a": "active"}, FAKE_AWS_HELD="us-east-2c")
    assert result.returncode == 0
    assert result.stdout == "us-east-2c\n"
    assert creates(calls) == []
