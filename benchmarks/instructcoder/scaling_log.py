"""Record when each step of an autoscaling test happens on EKS. Read-only.

    python3 scaling_log.py watch --out scaling-events.csv
        Runs until stopped (Ctrl-C or kill), checking the cluster every few seconds. Writes one
        row per step: the Deployment's replica count changes; a pod is created, scheduled, its
        container starts (the image is there), it's ready (the model is loaded), it's told to
        stop, it's gone; and the same for the GPU nodes Karpenter adds and removes.

    python3 scaling_log.py per-pod --prometheus URL --start S --end S --out per-pod.csv
        After the test: each vLLM pod's requests running, waiting and finished, every 30
        seconds (how often Prometheus reads them). S is Unix seconds.

Most times come from Kubernetes itself, to the second. Steps marked "seen" in the source
column happened up to one check (--every) before the time given.
"""

from __future__ import annotations

import argparse
import csv
import json
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEPLOYMENT = "learning-vllm"
COLUMNS = ("time_utc", "kind", "name", "step", "source")
# Kubernetes condition -> the step it marks.
POD_CONDITIONS = {"PodScheduled": "scheduled", "Ready": "ready"}
NODE_CONDITIONS = {"Launched": "machine launched", "Registered": "joined", "Initialized": "ready"}
STEP_S = 30
PER_POD = {
    "running": "vllm:num_requests_running",
    "waiting": "vllm:num_requests_waiting",
    "finished": "vllm:request_success_total",
}


def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def steps_of(kind: str, item: dict) -> dict[str, str]:
    """The steps one pod or node claim has reached: {step: time}, from its own record."""
    meta, status = item["metadata"], item.get("status", {})
    steps = {"created": meta["creationTimestamp"]}
    conditions = POD_CONDITIONS if kind == "pod" else NODE_CONDITIONS
    for c in status.get("conditions", []):
        if c["type"] in conditions and c["status"] == "True":
            steps[conditions[c["type"]]] = c["lastTransitionTime"]
    for c in status.get("containerStatuses", []):
        if c["name"] == "vllm" and "running" in c.get("state", {}):
            steps["container started"] = c["state"]["running"]["startedAt"]
    if "deletionTimestamp" in meta:
        # Kubernetes records when a pod's time to stop runs out, not when it was told to stop.
        grace = timedelta(seconds=meta.get("deletionGracePeriodSeconds") or 0)
        steps["told to stop"] = iso(datetime.fromisoformat(meta["deletionTimestamp"]) - grace)
    return steps


class Log:
    """Turns repeated looks at the cluster into one row per step, each recorded once."""

    def __init__(self, since: datetime):
        self.since = iso(since)
        self.rows: list[dict] = []
        self.known: set[tuple[str, str, str]] = set()
        self.present: dict[str, set[str]] = {}
        self.replicas: int | None = None

    def add(self, when: str, kind: str, name: str, step: str, source: str) -> None:
        self.rows.append(dict(zip(COLUMNS, (when, kind, name, step, source), strict=True)))

    def see_replicas(self, wanted: int, now: datetime) -> None:
        if self.replicas is not None and wanted != self.replicas:
            self.add(iso(now), "deployment", DEPLOYMENT, f"replicas {self.replicas} -> {wanted}", "seen")
        self.replicas = wanted

    def see(self, kind: str, items: list[dict], now: datetime) -> None:
        names = set()
        for item in items:
            name = item["metadata"]["name"]
            names.add(name)
            for step, when in steps_of(kind, item).items():
                # Only the first time: a pod that stops being ready and recovers isn't a new start.
                if (kind, name, step) not in self.known:
                    self.known.add((kind, name, step))
                    if when >= self.since:
                        self.add(when, kind, name, step, "kubernetes")
        for name in sorted(self.present.get(kind, set()) - names):
            self.add(iso(now), kind, name, "gone", "seen")
        self.present[kind] = names

    def write(self, out: Path) -> None:
        with out.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(sorted(self.rows, key=lambda r: r["time_utc"]))


def kubectl_get(*what: str) -> dict:
    command = ["kubectl", "get", *what, "-o", "json", "--request-timeout=10s"]
    return json.loads(subprocess.run(command, check=True, capture_output=True, text=True, timeout=20).stdout)


def watch(out: Path, every: float, stop: threading.Event) -> None:
    log = Log(datetime.now(UTC))
    log.write(out)
    while True:
        before = len(log.rows)
        try:
            deployment = kubectl_get("deployment", DEPLOYMENT)
            pods = kubectl_get("pods", "-l", f"app={DEPLOYMENT}")
            nodes = kubectl_get("nodeclaims.karpenter.sh")
        except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
            # A missed look isn't a change in the cluster: keep what we know and look again.
            print(f"warning: could not read the cluster: {type(exc).__name__}", file=sys.stderr)
        else:
            now = datetime.now(UTC)
            log.see_replicas(deployment["spec"]["replicas"], now)
            log.see("pod", pods["items"], now)
            log.see("gpu node", nodes["items"], now)
        if len(log.rows) != before:
            # Written at every change, so a killed job still leaves what it saw.
            log.write(out)
            for row in log.rows[before:]:
                print(" ".join(row[c] for c in COLUMNS[:4]), flush=True)
        if stop.wait(every):
            return


def per_pod(prometheus: str, start: float, end: float, out: Path) -> int:
    rows: dict[tuple[float, str], dict] = {}
    for column, metric in PER_POD.items():
        query = urllib.parse.urlencode(
            {
                "query": f'sum by (pod) ({metric}{{job="{DEPLOYMENT}"}})',
                "start": start,
                "end": end,
                "step": STEP_S,
            }
        )
        with urllib.request.urlopen(f"{prometheus.rstrip('/')}/api/v1/query_range?{query}", timeout=30) as r:
            series = json.load(r)["data"]["result"]
        for s in series:
            for t, value in s["values"]:
                rows.setdefault((t, s["metric"]["pod"]), {})[column] = round(float(value))
    with out.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time_utc", "pod", *PER_POD])
        for (t, pod), values in sorted(rows.items()):
            when = iso(datetime.fromtimestamp(t, UTC))
            writer.writerow([when, pod, *(values.get(c, "") for c in PER_POD)])
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    w = commands.add_parser("watch")
    w.add_argument("--out", type=Path, required=True)
    w.add_argument("--every", type=float, default=5, help="seconds between checks")
    p = commands.add_parser("per-pod")
    p.add_argument("--prometheus", required=True)
    p.add_argument("--start", type=float, default=time.time() - 3600)
    p.add_argument("--end", type=float, default=time.time())
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "watch":
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        watch(args.out, args.every, stop)
        return 0
    n = per_pod(args.prometheus, args.start, args.end, args.out)
    print(f"{n} rows written to {args.out}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
