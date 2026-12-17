"""Ask vLLM for an edit of every Stage 6 task and save the replies.

Each request is the same whole-file prompt as the InstructCoder load test (system prompt
plus instruction and code), at temperature 0. Only the instruction and the input code are
sent; the reference edit and the tests never are. Writes replies.jsonl (one line per task,
with the generated text) and run.json. Needs httpx; runs inside the vLLM pod or anywhere
that can reach vLLM.

    python generate.py --tasks tasks.jsonl --url http://127.0.0.1:8000 --out results/
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
# load_test.py is copied next to this file in the pod; in the repo it is in ../instructcoder.
sys.path[:0] = [str(HERE), str(HERE.parent / "instructcoder")]
import load_test  # noqa: E402


async def one(client: httpx.AsyncClient, url: str, model: str, task: dict, args, sem) -> dict:
    body = {
        "model": model,
        # Part 2 tasks (repo_generate.py) carry their own prompt.
        "messages": task.get("messages") or load_test.build_messages(task, "whole"),
        "max_tokens": args.max_tokens,
        "temperature": 0.0,
    }
    async with sem:
        start = time.perf_counter()
        for attempt in range(2):
            try:
                response = await client.post(f"{url}/v1/chat/completions", json=body)
                response.raise_for_status()
                data = response.json()
                choice = data["choices"][0]
                usage = data.get("usage") or {}
                return {
                    "task_id": task["task_id"],
                    "ok": True,
                    "output": choice["message"]["content"],
                    "finish_reason": choice.get("finish_reason"),
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"),
                    "latency_s": round(time.perf_counter() - start, 3),
                    "error": None,
                }
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                if attempt == 1:
                    return {"task_id": task["task_id"], "ok": False, "output": None, "error": repr(exc)[:300]}
    raise AssertionError("unreachable")


async def run(args) -> int:
    tasks = [json.loads(line) for line in args.tasks.read_text().splitlines() if line.strip()]
    if args.limit:
        tasks = tasks[: args.limit]
    timeout = httpx.Timeout(connect=10, read=args.read_timeout_s, write=30, pool=None)
    async with httpx.AsyncClient(timeout=timeout) as client:
        model = args.model or await load_test.detect_model(client, args.url)
        sem = asyncio.Semaphore(args.concurrency)
        started = datetime.now(UTC).isoformat(timespec="seconds")
        replies = await asyncio.gather(*(one(client, args.url, model, t, args, sem) for t in tasks))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "replies.jsonl").write_text("".join(json.dumps(r) + "\n" for r in replies))
    failed = sum(not r["ok"] for r in replies)
    run_info = {
        "model": model,
        "settings": args.settings,
        "url": args.url,
        "tasks": len(tasks),
        "failed_requests": failed,
        "max_tokens": args.max_tokens,
        "temperature": 0.0,
        # Requests in flight at once; batch shapes can tip near-ties, so keep it equal across settings.
        "concurrency": args.concurrency,
        "output_format": "whole",
        "started_at": started,
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (args.out / "run.json").write_text(json.dumps(run_info, indent=2) + "\n")
    print(f"{len(tasks)} tasks, {failed} failed requests -> {args.out}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--model", help="served model name (default: ask /v1/models)")
    parser.add_argument("--settings", default="unknown", help="vLLM settings name, saved in run.json")
    parser.add_argument("--out", type=Path, required=True, help="folder for replies.jsonl and run.json")
    parser.add_argument("--concurrency", type=int, default=16)
    # CanItEdit's longest reference edit is about 2,300 tokens; maxModelLen is 8192.
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--read-timeout-s", type=float, default=600)
    parser.add_argument("--limit", type=int, default=0, help="only the first N tasks (for a quick check)")
    return asyncio.run(run(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
