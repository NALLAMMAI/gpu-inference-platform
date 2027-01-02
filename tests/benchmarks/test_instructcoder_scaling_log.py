"""Tests for benchmarks/instructcoder/scaling_log.py with made-up Kubernetes records and a fake Prometheus."""

import csv
import importlib.util
import json
import sys
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI

SCRIPT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder" / "scaling_log.py"
START = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)


@pytest.fixture
def scaling_log():
    spec = importlib.util.spec_from_file_location("instructcoder_scaling_log", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def at(minutes: float) -> str:
    return (START + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def pod(name, created, scheduled=None, started=None, ready=None, deletion=None, grace=150):
    conditions = [
        {"type": "PodScheduled", "status": "True" if scheduled else "False", "lastTransitionTime": scheduled},
        {"type": "Ready", "status": "True" if ready else "False", "lastTransitionTime": ready},
    ]
    state = {"running": {"startedAt": started}} if started else {"waiting": {"reason": "ContainerCreating"}}
    meta = {"name": name, "creationTimestamp": created}
    if deletion:
        meta |= {"deletionTimestamp": deletion, "deletionGracePeriodSeconds": grace}
    return {
        "metadata": meta,
        "status": {"conditions": conditions, "containerStatuses": [{"name": "vllm", "state": state}]},
    }


def test_each_step_of_a_new_pod_is_recorded_once_with_kubernetes_own_times(scaling_log):
    log = scaling_log.Log(START)
    old = pod("old", at(-60), at(-60), at(-55), at(-50))
    log.see("pod", [old], START)
    log.see("pod", [old, pod("new", at(10))], START + timedelta(minutes=10, seconds=3))
    full = pod("new", at(10), at(11), at(17), at(25))
    for minute in (25, 26):
        log.see("pod", [old, full], START + timedelta(minutes=minute))
    assert [(r["time_utc"], r["name"], r["step"]) for r in log.rows] == [
        (at(10), "new", "created"),
        (at(11), "new", "scheduled"),
        (at(25), "new", "ready"),
        (at(17), "new", "container started"),
    ]


def test_a_pod_told_to_stop_and_gone(scaling_log):
    log = scaling_log.Log(START)
    # Told to stop at minute 30, with 150 s to do it, so Kubernetes records minute 32.5.
    log.see(
        "pod", [pod("p", at(-9), at(-9), at(-8), at(-7), deletion=at(32.5))], START + timedelta(minutes=30)
    )
    log.see("pod", [], START + timedelta(minutes=32))
    assert [(r["time_utc"], r["step"], r["source"]) for r in log.rows] == [
        (at(30), "told to stop", "kubernetes"),
        (at(32), "gone", "seen"),
    ]


def test_gpu_node_steps_and_replica_changes(scaling_log):
    log = scaling_log.Log(START)
    node = {
        "metadata": {"name": "gpu-1", "creationTimestamp": at(1)},
        "status": {
            "conditions": [
                {"type": "Launched", "status": "True", "lastTransitionTime": at(2)},
                {"type": "Registered", "status": "True", "lastTransitionTime": at(3)},
                {"type": "Initialized", "status": "Unknown", "lastTransitionTime": at(3)},
            ]
        },
    }
    log.see("gpu node", [node], START + timedelta(minutes=3))
    for wanted, minute in ((1, 0), (2, 1), (2, 2), (1, 40)):
        log.see_replicas(wanted, START + timedelta(minutes=minute))
    assert [r["step"] for r in log.rows] == [
        "created",
        "machine launched",
        "joined",
        "replicas 1 -> 2",
        "replicas 2 -> 1",
    ]


def test_watch_keeps_going_after_a_missed_look_and_does_not_call_pods_gone(
    scaling_log, tmp_path, monkeypatch
):
    stop = threading.Event()
    looks = []

    def fake_get(*what):
        if what[0] == "deployment":
            looks.append(1)
            if len(looks) == 2:
                raise scaling_log.subprocess.CalledProcessError(1, "kubectl")
            if len(looks) == 3:
                stop.set()
            return {"spec": {"replicas": 1 if len(looks) == 1 else 2}}
        return {"items": [pod("p", at(-9))] if what[0] == "pods" else []}

    monkeypatch.setattr(scaling_log, "kubectl_get", fake_get)
    out = tmp_path / "events.csv"
    scaling_log.watch(out, 0.01, stop)
    rows = list(csv.DictReader(out.open()))
    assert [r["step"] for r in rows] == ["replicas 1 -> 2"]


def test_per_pod_joins_the_three_metrics(scaling_log, tmp_path, serve):
    app = FastAPI()

    @app.get("/api/v1/query_range")
    def query_range(query: str, start: float, end: float, step: float):
        value = "7" if "running" in query else "0" if "waiting" in query else "120"
        values = [[start, value]]
        series = [{"metric": {"pod": "a"}, "values": values}]
        if "running" in query:
            series.append({"metric": {"pod": "b"}, "values": values})
        return {"data": {"result": series}}

    out = tmp_path / "per-pod.csv"
    args = ["per-pod", "--prometheus", serve(app).url, "--start", str(START.timestamp()), "--out", str(out)]
    assert scaling_log.main(args) == 0
    assert list(csv.reader(out.open())) == [
        ["time_utc", "pod", "running", "waiting", "finished"],
        [at(0), "a", "7", "0", "120"],
        [at(0), "b", "7", "", ""],
    ]


def test_the_log_is_a_valid_csv_before_anything_happens(scaling_log, tmp_path):
    out = tmp_path / "events.csv"
    scaling_log.Log(START).write(out)
    assert out.read_text().strip() == "time_utc,kind,name,step,source"
    assert json.dumps(list(csv.DictReader(out.open()))) == "[]"
