"""Run each Stage 6 task's tests against an edit and score it: pass, fail, timeout, no code.

An edit passes when the task's program (edited code + its tests, see tasks.program) exits
with 0 within the time limit. Each program runs in its own temporary folder, in a new
Python process (python -I). Tasks the test image can't run (missing_library) or whose own
reference fails (broken_task) are left out of the pass rate. Tasks whose tests assert a
speed-up (tasks.TIMED_TASKS) run after the others, one at a time, and a failed one is tried
again, up to tasks.TIMED_ATTEMPTS times in all: it passes if any try passes.

Model-written code can do anything, so replies are only run with --sandboxed, inside the
test container with no network (see Dockerfile and the workflow). --mode reference runs
the benchmarks' own correct edits (should all pass) and --mode unchanged runs the input
code as if nothing were edited (should mostly fail); both only run benchmark code, and are
how the harness is checked. Standard library only.

    python run_tests.py --tasks tasks.jsonl --replies results/replies.jsonl --out results/ --sandboxed
    python run_tests.py --tasks tasks.jsonl --mode reference --out /tmp/reference
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasks as task_list  # noqa: E402

# The same code-block rule as the InstructCoder checks (validate.py): the first python block.
CODE_BLOCK = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL)
MISSING_MODULE = re.compile(r"ModuleNotFoundError: No module named '([^']+)'")


def extract_code(text: str | None) -> str | None:
    if not text:
        return None
    match = CODE_BLOCK.search(text)
    return match.group(1) if match else None


def run_program(source: str, timeout_s: float) -> tuple[str, float, str]:
    """(status, seconds, last error line) for one program."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "program.py"
        path.write_text(source)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "MPLBACKEND": "Agg"}
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(path)],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return "timeout", round(time.perf_counter() - start, 2), ""
        seconds = round(time.perf_counter() - start, 2)
    if proc.returncode == 0:
        return "pass", seconds, ""
    lines = [line for line in proc.stderr.strip().splitlines() if line.strip()]
    last = lines[-1][:200] if lines else f"exit code {proc.returncode}"
    missing = MISSING_MODULE.search(proc.stderr)
    # A library the test image doesn't have is the harness's problem, not the edit's.
    return ("missing_library" if missing else "fail"), seconds, last


def score(task: dict, code: str | None, timeout_s: float) -> dict:
    row = {"task_id": task["task_id"], "benchmark": task["benchmark"]}
    if task["task_id"] in task_list.BROKEN_TASKS:
        return row | {
            "status": "broken_task",
            "seconds": 0.0,
            "error": task_list.BROKEN_TASKS[task["task_id"]],
            "attempts": 0,
        }
    if code is None:
        return row | {
            "status": "no_code",
            "seconds": 0.0,
            "error": "no python code block in the reply",
            "attempts": 0,
        }
    source = task_list.program(task, code)
    # Speed-up tests are noisy on a shared machine: try a failed one again. A timeout isn't
    # retried (60 s is far beyond any of these tests), nor is any other task.
    tries = task_list.TIMED_ATTEMPTS if task["task_id"] in task_list.TIMED_TASKS else 1
    attempt = 0
    while attempt < tries:
        attempt += 1
        status, seconds, error = run_program(source, timeout_s)
        if status != "fail":
            break
    return row | {"status": status, "seconds": seconds, "error": error, "attempts": attempt}


def summarize(rows: list[dict]) -> dict:
    summary = {}
    for bench in sorted({r["benchmark"] for r in rows}):
        mine = [r for r in rows if r["benchmark"] == bench]
        counts = {s: sum(r["status"] == s for r in mine) for s in sorted({r["status"] for r in mine})}
        scored = [r for r in mine if r["status"] not in ("missing_library", "broken_task")]
        passed = counts.get("pass", 0)
        summary[bench] = {
            "tasks": len(mine),
            "counts": counts,
            # pass@1 over the tasks the test image can run.
            "pass_rate": round(passed / len(scored), 4) if scored else None,
            # Speed-up tests that failed at first and passed on a later try.
            "passed_on_retry": sum(r["status"] == "pass" and r["attempts"] > 1 for r in mine),
        }
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--replies", type=Path, help="replies.jsonl from generate.py")
    parser.add_argument("--mode", choices=("replies", "reference", "unchanged"), default="replies")
    parser.add_argument("--out", type=Path, required=True, help="folder for scores.csv and summary.json")
    parser.add_argument("--timeout-s", type=float, default=60)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    parser.add_argument(
        "--sandboxed", action="store_true", help="confirm this runs in the no-network test container"
    )
    args = parser.parse_args(argv)

    tasks = task_list.read_tasks(args.tasks)
    if args.mode == "replies":
        if not args.replies:
            parser.error("--replies is required with --mode replies")
        if not args.sandboxed:
            parser.error("model replies are only run inside the test container: pass --sandboxed there")
        replies = {r["task_id"]: r for r in task_list.read_tasks(args.replies)}
        # Only the tasks that were asked (generate.py --limit asks the first N).
        tasks = [t for t in tasks if t["task_id"] in replies]
        codes = [extract_code(replies[t["task_id"]].get("output")) for t in tasks]
    elif args.mode == "reference":
        codes = [t["reference"] for t in tasks]
    else:
        codes = [t["input"] for t in tasks]

    pairs = list(zip(tasks, codes, strict=True))
    timed = [p for p in pairs if p[0]["task_id"] in task_list.TIMED_TASKS]
    others = [p for p in pairs if p[0]["task_id"] not in task_list.TIMED_TASKS]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda tc: score(tc[0], tc[1], args.timeout_s), others))
    # Then the speed-up tests, one at a time, so no other test competes for the CPU.
    rows += [score(task, code, args.timeout_s) for task, code in timed]
    order = {t["task_id"]: i for i, t in enumerate(tasks)}
    rows.sort(key=lambda r: order[r["task_id"]])

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "scores.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["task_id", "benchmark", "status", "seconds", "error", "attempts"]
        )
        writer.writeheader()
        writer.writerows(rows)
    summary = {"mode": args.mode, "benchmarks": summarize(rows)}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    for bench, s in summary["benchmarks"].items():
        print(f"{bench}: pass rate {s['pass_rate']}  {s['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
