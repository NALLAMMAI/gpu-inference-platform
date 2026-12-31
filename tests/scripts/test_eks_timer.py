"""Tests for .github/scripts/eks-timer.sh, with a fake gh.

The fake ends the Nth Destroy EKS run as the Nth word of FAKE_ENDS says ("refused" means
the run can't even be started). FAKE_DONE is what `gh run list --status success` answers.
"""

import os
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / ".github/scripts/eks-timer.sh"

GH = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
n=$(grep -c "^workflow run" "$FAKE_LOG")
end=$(echo "$FAKE_ENDS" | cut -d' ' -f"$((n > 0 ? n : 1))")
case "$*" in
  "workflow run"*) [ "$end" != refused ] ;;
  *"--status success"*) if [ "$FAKE_DONE" = error ]; then exit 1; fi; echo "$FAKE_DONE" ;;
  "run list"*) echo "10$n" ;;
  "run view"*) echo "completed $end" ;;
esac
"""


@pytest.fixture
def run(tmp_path):
    fake = tmp_path / "bin" / "gh"
    fake.parent.mkdir()
    fake.write_text(GH)
    fake.chmod(0o755)
    log = tmp_path / "calls.log"
    log.touch()

    def _run(*args, ends="success", done="0"):
        env = os.environ | {
            "PATH": f"{fake.parent}:{os.environ['PATH']}",
            "FAKE_LOG": str(log),
            "FAKE_ENDS": ends,
            "FAKE_DONE": done,
            "CHECK_S": "1",
            "POLL_S": "0",
            "RETRY_S": "0",
        }
        result = subprocess.run(
            [SCRIPT, *map(str, args)], env=env, capture_output=True, text=True, timeout=30, check=False
        )
        starts = [c for c in log.read_text().splitlines() if c.startswith("workflow run")]
        return result, starts

    return _run


SINCE = "2026-12-31T00:00:00Z"


def test_waits_until_the_deadline(run):
    deadline = int(time.time()) + 2
    result, starts = run("wait", deadline, SINCE)
    assert result.stdout == "deadline\n"
    assert time.time() >= deadline
    assert starts == []  # waiting never destroys anything


def test_a_long_wait_is_handed_to_the_next_job(run):
    result, _ = run("wait", int(time.time()) + 3600, SINCE, 1)
    assert result.stdout == "more\n"


def test_ends_early_once_the_cluster_has_been_destroyed(run):
    result, _ = run("wait", int(time.time()) + 3600, SINCE, done="1")
    assert result.stdout == "destroyed\n"


def test_a_failed_check_does_not_end_the_wait(run):
    result, _ = run("wait", int(time.time()) + 2, SINCE, done="error")
    assert result.returncode == 0
    assert result.stdout == "deadline\n"


def test_destroys_with_the_confirmation_on_main(run):
    result, starts = run("destroy")
    assert result.returncode == 0, result.stdout
    assert starts == ["workflow run eks-destroy.yml --ref main -f confirmation=DESTROY_EKS"]


@pytest.mark.parametrize("first", ["cancelled", "failure", "refused"])
def test_tries_again_when_a_destroy_does_not_succeed(run, first):
    result, starts = run("destroy", ends=f"{first} success")
    assert result.returncode == 0, result.stdout
    assert len(starts) == 2


def test_gives_up_loudly_after_five_tries(run):
    result, starts = run("destroy", ends="failure failure failure failure failure")
    assert result.returncode == 1
    assert len(starts) == 5
    assert "::error::" in result.stdout
