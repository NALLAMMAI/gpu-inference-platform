"""Build the Stage 6 task list from two code-editing benchmarks that come with tests.

Downloads pinned revisions and writes one JSON line per task:

- CanItEdit (nuprl/CanItEdit, MIT): 105 problems, each asked twice, with its detailed
  and its short ("lazy") instruction. Program = edited code + the problem's tests.
- EditEval (qishenghu/InstructCoder edit_eval/edit_eval.jsonl, MIT): 194 tasks. Program =
  edited code (inserted into `context` where it has a {{Code}} marker) + `test` + check().
  Same authors and style as InstructCoder, so its score is "in-distribution".

The data is not committed; it is cached locally. Needs pyarrow (CanItEdit is a parquet file).

    uv run python benchmarks/edit_quality/tasks.py --out tasks.jsonl
"""

import argparse
import io
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

CANITEDIT_REVISION = "3c07f38b1f9385f3214fcea94d4664c79df0d36a"
CANITEDIT_URL = (
    f"https://huggingface.co/datasets/nuprl/CanItEdit/resolve/{CANITEDIT_REVISION}"
    "/data/test-00000-of-00001.parquet"
)
EDITEVAL_COMMIT = "1e7befb4700405e74c2cf1a21b761dd36dcc8735"
EDITEVAL_URL = (
    f"https://raw.githubusercontent.com/qishenghu/InstructCoder/{EDITEVAL_COMMIT}/edit_eval/edit_eval.jsonl"
)
DEFAULT_CACHE = Path.home() / ".cache" / "gpu-inference-platform" / "edit-quality"
CODE_MARKER = "{{Code}}"
# 20 tasks' tests draw random inputs; seed them so a run's result doesn't depend on chance.
SEED_PREFIX = """import random as _seed_random
_seed_random.seed(0)
try:
    import numpy as _seed_numpy
    _seed_numpy.random.seed(0)
except ImportError:
    pass

"""
# Tasks whose own reference edit fails its tests; they can't score anything, so they are
# reported as broken_task and left out of the pass rate.
BROKEN_TASKS = {"editeval/188": "the reference uses urllib.parse without importing it"}
# Tasks whose tests time the code and assert a speed-up (for example "optimized * 3 <
# original"). On a busy runner even the reference edit fails them now and then, so
# run_tests.py runs them alone and up to TIMED_ATTEMPTS times.
TIMED_TASKS = frozenset(
    {
        "canitedit/47/descriptive",
        "canitedit/47/lazy",
        "canitedit/55/descriptive",
        "canitedit/55/lazy",
        "canitedit/60/descriptive",
        "canitedit/60/lazy",
        "editeval/31",
        "editeval/103",
        "editeval/131",
        "editeval/141",
        "editeval/156",
        "editeval/159",
        "editeval/161",
        "editeval/167",
    }
)
TIMED_ATTEMPTS = 3


@dataclass
class Task:
    task_id: str  # e.g. "canitedit/3/lazy", "editeval/12"
    benchmark: str  # "canitedit" or "editeval"
    instruction: str
    input: str  # the code before the edit; this and the instruction are all the model sees
    reference: str  # the benchmark's correct edit, used only to check the harness
    tests: str
    context: str = ""  # EditEval: code around the edited part, with a {{Code}} marker
    check_call: bool = False  # EditEval: call check() after the tests
    libraries: list[str] | None = None  # CanItEdit: third-party libraries the problem uses


def download(url: str, cache: Path) -> bytes:
    if not cache.exists():
        import httpx  # only needed to download; the test runner imports this module without it

        print(f"Downloading {url}", file=sys.stderr)
        cache.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(follow_redirects=True, timeout=120) as client:
            response = client.get(url)
            response.raise_for_status()
        tmp = cache.with_suffix(".tmp")
        tmp.write_bytes(response.content)
        tmp.replace(cache)
    return cache.read_bytes()


def canitedit_tasks(raw: bytes) -> list[Task]:
    import pyarrow.parquet as pq

    tasks = []
    for row in pq.read_table(io.BytesIO(raw)).to_pylist():
        for variant in ("descriptive", "lazy"):
            tasks.append(
                Task(
                    task_id=f"canitedit/{row['id']}/{variant}",
                    benchmark="canitedit",
                    instruction=row[f"instruction_{variant}"],
                    input=row["before"],
                    reference=row["after"],
                    tests=row["tests"],
                    libraries=list(row["taxonomy"]["libraries"] or []),
                )
            )
    return tasks


def editeval_tasks(raw: bytes) -> list[Task]:
    tasks = []
    for line in raw.decode().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        tasks.append(
            Task(
                task_id=row["task_id"].replace("EditEval/", "editeval/"),
                benchmark="editeval",
                instruction=row["instruction"],
                input=row["input"],
                reference=row["output"],
                tests=row["test"],
                context=row.get("context") or "",
                check_call=True,
            )
        )
    return tasks


def load_tasks(cache_dir: Path = DEFAULT_CACHE) -> list[Task]:
    tasks = canitedit_tasks(
        download(CANITEDIT_URL, cache_dir / f"canitedit-{CANITEDIT_REVISION[:12]}.parquet")
    )
    tasks += editeval_tasks(download(EDITEVAL_URL, cache_dir / f"editeval-{EDITEVAL_COMMIT[:12]}.jsonl"))
    return tasks


def program(task: dict, code: str) -> str:
    """The script that runs a task's tests against edited code; it passes if it exits with 0."""
    if CODE_MARKER in task.get("context", ""):
        code = task["context"].replace(CODE_MARKER, code)
    parts = [code, task["tests"]] + (["check()"] if task.get("check_call") else [])
    return SEED_PREFIX + "\n\n".join(parts).strip() + "\n"


def read_tasks(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="tasks.jsonl to write")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    args = parser.parse_args(argv)
    tasks = load_tasks(args.cache_dir)
    args.out.write_text("".join(json.dumps(asdict(t)) + "\n" for t in tasks))
    counts = {b: sum(t.benchmark == b for t in tasks) for b in ("canitedit", "editeval")}
    print(f"Wrote {len(tasks)} tasks to {args.out}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
