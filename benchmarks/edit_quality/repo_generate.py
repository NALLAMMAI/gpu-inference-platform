"""Stage 6 Part 2: ask vLLM to edit each repository task's function, and save the replies.

`prompts` (on the runner, after `repo_score.py prepare`; runs no project code) writes
prompts.jsonl: for each task, the chat messages. The model gets the instruction, where the
function is (file and class), the file's import lines for context, and the function, and
is asked for the edited function only. Never the tests or, for a history task, the commit.
Tasks are interleaved across repositories and kinds, so --limit N gives a mix.

`ask` (inside the vLLM pod; needs httpx) sends them at temperature 0 with generate.py and
writes replies.jsonl and run.json.

    python repo_generate.py prompts --prepared work/prepared --out work/prompts.jsonl
    python repo_generate.py ask --prompts prompts.jsonl --url http://127.0.0.1:8000 --out results/
"""

import argparse
import ast
import asyncio
import json
import sys
import textwrap
from datetime import UTC, datetime
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "instructcoder")]

SYSTEM_PROMPT = (
    "You are a code editing assistant. Apply the instruction to the Python function. "
    "Reply with the complete edited function in one ```python code block and nothing else."
)
# The function is at most 6,000 characters (about 1,700 tokens); the prompt and the reply
# stay inside the 8,192-token context.
MAX_TOKENS = 3072


def import_lines(text: str) -> str:
    """The file's top-level import statements, as written."""
    tree = ast.parse(text)
    lines = text.splitlines()
    out = []
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            out.extend(lines[node.lineno - 1 : node.end_lineno])
    return "\n".join(out)


def user_message(task: dict, imports: str) -> str:
    where = f"`{task['file']}`"
    if "." in task["function"]:
        owner, _ = task["function"].rsplit(".", 1)
        where += f", a method of class `{owner}`"
    parts = [f"Instruction: {task['instruction']}", "", f"The function is in {where}."]
    if imports:
        parts += ["The file's imports:", f"```python\n{imports}\n```"]
    parts += ["", "Function:", f"```python\n{textwrap.dedent(task['original']).rstrip()}\n```"]
    return "\n".join(parts)


def interleave(tasks: list[dict]) -> list[dict]:
    """Round robin over (kind, repository), each group in file order."""
    groups = {}
    for t in tasks:
        groups.setdefault((t["kind"], t["repo"]), []).append(t)
    rows = zip_longest(*(groups[k] for k in sorted(groups)))
    return [t for row in rows for t in row if t is not None]


def prompts(prepared: Path) -> list[dict]:
    import repo_score

    tasks = repo_score.read_jsonl(prepared / "tasks.jsonl")
    out = []
    for task in interleave(tasks):
        text, _ = repo_score.base_file(task, prepared / "trees")
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message(task, import_lines(text))},
        ]
        out.append({"task_id": task["task_id"], "messages": messages})
    return out


async def ask(args) -> int:
    import generate
    import httpx
    import load_test

    tasks = [json.loads(line) for line in args.prompts.read_text().splitlines() if line.strip()]
    if args.limit:
        tasks = tasks[: args.limit]
    timeout = httpx.Timeout(connect=10, read=args.read_timeout_s, write=30, pool=None)
    async with httpx.AsyncClient(timeout=timeout) as client:
        model = args.model or await load_test.detect_model(client, args.url)
        sem = asyncio.Semaphore(args.concurrency)
        started = datetime.now(UTC).isoformat(timespec="seconds")
        replies = await asyncio.gather(*(generate.one(client, args.url, model, t, args, sem) for t in tasks))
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
        "concurrency": args.concurrency,
        "output_format": "function",
        "started_at": started,
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (args.out / "run.json").write_text(json.dumps(run_info, indent=2) + "\n")
    print(f"{len(tasks)} tasks, {failed} failed requests -> {args.out}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("prompts", "ask"))
    parser.add_argument("--prepared", type=Path, help="repo_score.py prepare's --out (prompts)")
    parser.add_argument("--prompts", type=Path, help="prompts.jsonl (ask)")
    parser.add_argument("--out", type=Path, required=True, help="prompts.jsonl (prompts) or a folder (ask)")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--model", help="served model name (default: ask /v1/models)")
    parser.add_argument("--settings", default="unknown", help="vLLM settings name, saved in run.json")
    parser.add_argument("--concurrency", type=int, default=16)
    parser.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    parser.add_argument("--read-timeout-s", type=float, default=600)
    parser.add_argument("--limit", type=int, default=0, help="only the first N prompts (a mix of kinds)")
    args = parser.parse_args(argv)

    if args.step == "prompts":
        if not args.prepared:
            parser.error("prompts needs --prepared")
        out = prompts(args.prepared)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(p) + "\n" for p in out))
        print(f"{len(out)} prompts -> {args.out}")
        return 0
    if not args.prompts:
        parser.error("ask needs --prompts")
    return asyncio.run(ask(args))


if __name__ == "__main__":
    sys.exit(main())
