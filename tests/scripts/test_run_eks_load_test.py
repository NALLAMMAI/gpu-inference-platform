"""Tests for .github/scripts/run-eks-load-test.sh, with a fake kubectl that runs commands locally."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / ".github/scripts/run-eks-load-test.sh"

# Runs what comes after "--", with the pod's /work folder replaced by a local one. Every call
# is counted, and the calls listed in FAIL_CALLS fail as if the connection had dropped.
KUBECTL = """#!/usr/bin/env bash
n=$(( $(cat "$STATE" 2> /dev/null || echo 0) + 1 )); echo "$n" > "$STATE"
case " $FAIL_CALLS " in *" $n "*) echo "connection lost" >&2; exit 1 ;; esac
while [ "$1" != "--" ]; do shift; done; shift
args=(); for a in "$@"; do args+=("${a//\\/work/$WORK}"); done
exec "${args[@]}"
"""

# Stands in for load_test.py: prints, writes a result, and exits with the code it's told to.
LOAD_TEST = """
import pathlib, sys, time
args = sys.argv[1:]
print("args:", args, flush=True)
time.sleep(0.3)
out = pathlib.Path(args[args.index("--out") + 1])
out.mkdir()
(out / "summary.csv").write_text("rate\\n")
print("last line", flush=True)
sys.exit(int(args[args.index("--code") + 1]))
"""


@pytest.fixture
def run(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/kubectl").write_text(KUBECTL)
    (tmp_path / "bin/kubectl").chmod(0o755)
    (tmp_path / "work").mkdir()
    (tmp_path / "benchmarks/instructcoder").mkdir(parents=True)
    (tmp_path / "benchmarks/instructcoder/load_test.py").write_text(LOAD_TEST)

    def go(*args, fail_calls="", max_misses="3"):
        env = os.environ | {
            "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
            "STATE": str(tmp_path / "calls"),
            "WORK": str(tmp_path / "work"),
            "FAIL_CALLS": fail_calls,
            "POLL_S": "0.2",
            "MAX_MISSES": max_misses,
        }
        return subprocess.run(
            [SCRIPT, "out/vllm", *args], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30
        )

    go.results = tmp_path / "out/vllm"
    return go


def test_copies_results_and_prints_the_log_once(run):
    done = run("--rate", "7.5,10", "--code", "0")
    assert done.returncode == 0, done.stderr
    assert (run.results / "summary.csv").read_text() == "rate\n"
    assert "'--rate', '7.5,10'" in done.stdout
    assert done.stdout.count("args:") == done.stdout.count("last line") == 1


def test_failed_load_test_still_copies_results(run):
    done = run("--code", "1")
    assert done.returncode == 1
    assert (run.results / "summary.csv").exists()


def test_survives_a_dropped_connection(run):
    # Calls 1 and 2 copy the script and start it; 3 and 4 are the first checks.
    done = run("--code", "0", fail_calls="3 4")
    assert done.returncode == 0, done.stderr
    assert "Could not reach the load pod (2 of 3)" in done.stdout
    assert "last line" in done.stdout


def test_gives_up_when_the_pod_is_gone(run):
    done = run("--code", "0", fail_calls=" ".join(map(str, range(3, 40))))
    assert done.returncode == 1
    assert "Lost the load pod" in done.stdout
