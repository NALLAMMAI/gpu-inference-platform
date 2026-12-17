"""Stage 6 Part 2: score edits to the repositories' functions with their own tests.

`prepare` (on the runner; needs the network, runs no project code) downloads the pinned
repositories and, for each fix-and-feature task, the repository at its commit and the
function's file before the commit. It writes prepared/tasks.jsonl: each task with
"original", the function the model is given (for a history task, the version before the
commit), and where it sits in the file.

`score` (in the offline test container) puts each edited function in place of the
original and runs the repository's tests:

- tidy-up task: passes if the whole suite passes and `pick_tidy.done()` finds the change;
- fix-and-feature task: passes if every test in the commit's changed test files passes,
  including those that failed before the commit.

`--mode reference` checks the harness without a model: every original goes through the
reply parser and back into its file unchanged; a tidy-up original fails the change check
(the suite itself is checked once per repository); a fix-and-feature task passes with the
commit's own function and fails with the original. It runs only the projects' own code.
Model replies run only with --sandboxed, inside the no-network container
(repos.Dockerfile).

    python repo_score.py prepare --tasks repo_tasks --out work/prepared
    python repo_score.py score --prepared work/prepared --mode reference --out work/reference
    python repo_score.py score --prepared /prepared --replies replies.jsonl --out /out --sandboxed
"""

import argparse
import ast
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import find_history  # noqa: E402
import pick_tidy  # noqa: E402
import repos as repo_list  # noqa: E402

# Fences start a line, so a docstring with ``` in it (as in more-itertools) doesn't end the block.
CODE_BLOCK = re.compile(r"^```[A-Za-z0-9_+-]*[ \t]*\n(.*?)^```[ \t]*$", re.DOTALL | re.MULTILINE)
BLANK_WITH_SPACES = re.compile(r"^[ \t]+$", re.MULTILINE)
SUITE_TIMEOUT_S = 900
TESTS_TIMEOUT_S = 300


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def tree_name(repo: repo_list.Repo, commit: str) -> str:
    return f"{repo.name}-{commit}"


def indent_of(line: str) -> str:
    return line[: len(line) - len(line.lstrip())]


def reindent(code: str, indent: str) -> str:
    """The code moved so its first line starts with `indent`; the other lines move as much.

    Unlike textwrap, lines are otherwise left as they are (a whitespace-only line keeps its spaces).
    """
    lines = code.splitlines(keepends=True)
    margin = indent_of(lines[0])
    out = []
    for line in lines:
        if line.startswith(margin):
            line = line[len(margin) :]
        out.append(indent + line if line.strip() or line.strip("\n") else line)
    return "".join(out)


def same_code(a: str, b: str) -> bool:
    """Equal, except for spaces on otherwise blank lines."""
    return BLANK_WITH_SPACES.sub("", a) == BLANK_WITH_SPACES.sub("", b)


def read_reply(reply: str | None, name: str, indent: str) -> tuple[str | None, list[str]]:
    """(the function named `name`, indented by `indent`; the import statements next to it).

    Takes the last code block that defines it (the whole reply if it has no block). A method
    may come inside its class (`class Box:` around `def size`). Of the rest of the block only
    top-level imports (not `from __future__`, which must start a file) and type variables
    (`T = TypeVar("T")`) are kept, in their order, for `put_back` to add to the file;
    anything else in the reply is dropped. (None, []) if no block defines it.
    """
    if not reply:
        return None, []
    parts = name.split(".")
    short, owner = parts[-1], parts[-2] if len(parts) > 1 else None
    funcs = ast.FunctionDef | ast.AsyncFunctionDef
    for block in reversed(CODE_BLOCK.findall(reply) or [reply]):
        code = textwrap.dedent(block)
        try:
            tree = ast.parse(code)
        except SyntaxError:
            continue
        defs = [n for n in tree.body if isinstance(n, funcs) and n.name == short]
        if not defs and owner:
            for c in tree.body:
                if isinstance(c, ast.ClassDef) and c.name == owner:
                    defs += [n for n in c.body if isinstance(n, funcs) and n.name == short]
        if len(defs) != 1:
            continue
        node = defs[0]
        start = min([d.lineno for d in node.decorator_list] + [node.lineno])
        lines = block.splitlines(keepends=True)[start - 1 : node.end_lineno]
        code_lines = code.splitlines()
        imports = [
            "\n".join(code_lines[n.lineno - 1 : n.end_lineno])
            for n in tree.body
            if isinstance(n, ast.Import)
            or (isinstance(n, ast.ImportFrom) and n.module != "__future__")
            or type_variable(n)
        ]
        return reindent("".join(lines).rstrip("\n") + "\n", indent), imports
    return None, []


TYPE_VARIABLES = {"TypeVar", "ParamSpec", "TypeVarTuple"}


def type_variable(node: ast.stmt) -> str | None:
    """The name `node` defines if it is `T = TypeVar(...)` (or ParamSpec, TypeVarTuple)."""
    if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
        return None
    target, call = node.targets[0], node.value
    if not (isinstance(target, ast.Name) and isinstance(call, ast.Call)):
        return None
    func = call.func
    called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
    return target.id if called in TYPE_VARIABLES else None


def defined_names(tree: ast.Module) -> set[str]:
    """Names the module's top-level statements bind (assignments, imports, defs, classes)."""
    names = set()
    for n in tree.body:
        if isinstance(n, ast.Import | ast.ImportFrom):
            names |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.add(n.name)
        elif isinstance(n, ast.Assign | ast.AnnAssign):
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                names |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
    return names


def edited_function(reply: str | None, name: str, indent: str) -> str | None:
    """The function named `name` from a reply, indented by `indent`, or None (see read_reply)."""
    return read_reply(reply, name, indent)[0]


def add_imports(text: str, imports: list[str], before_line: int) -> tuple[str, int]:
    """(the file with the imports it doesn't already have, how many were added).

    `imports` may also hold type variables (see read_reply); one is added only if the file
    doesn't already define its name. They go after the file's last top-level import above
    `before_line` (the edited function), or after its docstring if it has none there.
    """
    tree = ast.parse(text)
    stmts = (ast.Import, ast.ImportFrom)
    have = {ast.unparse(n) for n in tree.body if isinstance(n, stmts)}
    names = defined_names(tree)
    new = []
    for imp in imports:
        node = ast.parse(imp).body[0]
        key = ast.unparse(node)
        var = type_variable(node)
        if (var in names) if var else (key in have):
            continue
        have.add(key)
        if var:
            names.add(var)
        new.append(imp.rstrip("\n") + "\n")
    if not new:
        return text, 0
    above = [n for n in tree.body if n.end_lineno < before_line]
    at = max((n.end_lineno for n in above if isinstance(n, stmts)), default=0)
    if not at and above and isinstance(above[0], ast.Expr) and isinstance(above[0].value, ast.Constant):
        at = above[0].end_lineno  # the module docstring
    lines = text.splitlines(keepends=True)
    return "".join(lines[:at] + new + lines[at:]), len(new)


def function_node(code: str) -> ast.FunctionDef | ast.AsyncFunctionDef:
    return ast.parse(textwrap.dedent(code)).body[0]


# ---- prepare (network) ----


def fetch_text(url: str) -> str:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read().decode("utf-8")


def prepare(task_dir: Path, out: Path) -> list[dict]:
    trees = out / "trees"
    prepared = []
    for repo in repo_list.REPOS.values():
        repo_list.fetch(repo, trees)
    for task in read_jsonl(task_dir / "tidy_tasks.jsonl"):
        repo = repo_list.REPOS[task["repo"]]
        tree = tree_name(repo, repo.commit)
        lines = (trees / tree / task["file"]).read_text(encoding="utf-8").splitlines(keepends=True)
        original = "".join(lines[task["start"] - 1 : task["end"]])
        prepared.append(task | {"kind": "tidy", "tree": tree, "original": original})
    for task in read_jsonl(task_dir / "history_tasks.jsonl"):
        repo = repo_list.REPOS[task["repo"]]
        repo_list.fetch(repo, trees, task["commit"])
        url = f"https://raw.githubusercontent.com/{repo.owner}/{repo.name}/{task['parent']}/{task['file']}"
        before_file = fetch_text(url)
        found, _ = find_history.functions_in(before_file)
        original = "".join(find_history.lines_of(before_file, found[task["function"]]))
        prepared.append(
            task | {"kind": "history", "tree": tree_name(repo, task["commit"]), "original": original}
        )
    (out / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in prepared))
    return prepared


# ---- score (offline container) ----


def base_file(task: dict, trees: Path) -> tuple[str, tuple[int, int]]:
    """(the file the model's function goes into, the original's line span in it).

    For a history task that's the file at the commit with the function as it was before.
    """
    text = (trees / task["tree"] / task["file"]).read_text(encoding="utf-8")
    span = (task["start"], task["end"])
    if task["kind"] == "history":
        original = task["original"].splitlines(keepends=True)
        text = find_history.splice(text, span, original)
        span = (task["start"], task["start"] + len(original) - 1)
    return text, span


def put_back(task: dict, trees: Path, function: str, imports: list[str] = ()) -> tuple[str, int]:
    """(the file with the edited function, and the reply's new imports; how many were added).

    Raises SyntaxError if the result doesn't parse.
    """
    text, span = base_file(task, trees)
    if not task["original"].endswith("\n"):
        function = function.rstrip("\n")  # the function ends the file, which has no final newline
    text = find_history.splice(text, span, function.splitlines(keepends=True))
    if not imports:
        return text, 0
    return add_imports(text, list(imports), span[0])


def run_task(task: dict, trees: Path, function: str | None, imports: list[str] = ()) -> dict:
    """Score one edited function (None when the reply has none) and the reply's imports."""
    row = {"task_id": task["task_id"], "kind": task["kind"], "repo": task["repo"]}
    if function is None:
        return row | {"status": "no function in reply", "passed": False}
    try:
        new_file, added = put_back(task, trees, function, imports)
        ast.parse(new_file)
    except SyntaxError:
        return row | {"status": "file doesn't parse", "passed": False}
    row["imports_added"] = added
    repo = repo_list.REPOS[task["repo"]]
    start = time.perf_counter()
    if task["kind"] == "tidy":
        made = pick_tidy.done(task["edit"], function_node(function), task["params"])
        result = repo_list.run_suite(
            repo, trees / task["tree"], SUITE_TIMEOUT_S, files={task["file"]: new_file}
        )
        if result.get("exit_code") is None:
            status = "timed out"
        elif not result["passed"]:
            status = "tests fail"
        elif not made:
            status = "change not made"
        else:
            status = "pass"
        row |= {"change_made": made, "failed": result.get("failures", 0) + result.get("errors", 0)}
    else:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / repo.name
            shutil.copytree(trees / task["tree"], work)
            (work / task["file"]).write_text(new_file, encoding="utf-8")
            repo_list.write_metadata(repo, work / repo.source)
            try:
                code, failed = find_history.run_tests(repo, work, task["test_files"], TESTS_TIMEOUT_S)
                status = "pass" if code == 0 else "tests fail"
            except subprocess.TimeoutExpired:
                status, failed = "timed out", []
        row |= {"failed": len(failed), "fixed": sum(t not in failed for t in task["fail_to_pass"])}
    return row | {
        "status": status,
        "passed": status == "pass",
        "seconds": round(time.perf_counter() - start, 1),
    }


def reference(tasks: list[dict], trees: Path, workers: int) -> tuple[list[dict], list[str]]:
    """Run the harness's own checks; (rows, problems)."""
    problems, rows = [], []
    for task in tasks:
        text, span = base_file(task, trees)
        lines = text.splitlines(keepends=True)[span[0] - 1 : span[1]]
        if "".join(lines) != task["original"]:
            problems.append(f"{task['task_id']}: the original isn't at its lines")
        indent = indent_of(task["original"].splitlines()[0])
        reply = "```python\n" + textwrap.dedent(task["original"]).rstrip("\n") + "\n```"
        if not same_code(
            put_back(task, trees, edited_function(reply, task["function"], indent) or "")[0], text
        ):
            problems.append(f"{task['task_id']}: the original doesn't go back unchanged")
        if task["kind"] == "tidy" and pick_tidy.done(
            task["edit"], function_node(task["original"]), task["params"]
        ):
            problems.append(f"{task['task_id']}: the original already passes the change check")
    for key, repo in repo_list.REPOS.items():
        if any(t["kind"] == "tidy" and t["repo"] == key for t in tasks):
            suite = repo_list.run_suite(repo, trees / tree_name(repo, repo.commit), SUITE_TIMEOUT_S)
            rows.append(
                {"task_id": f"{key}/suite", "kind": "tidy", "repo": key, "check": "suite passes"}
                | {"passed": suite["passed"]}
            )
            if not suite["passed"]:
                problems.append(f"{key}: the suite fails at the pinned release")
    history = [t for t in tasks if t["kind"] == "history"]

    def both(task):
        trees_text = (trees / task["tree"] / task["file"]).read_text(encoding="utf-8")
        after = "".join(find_history.lines_of(trees_text, (task["start"], task["end"])))
        return run_task(task, trees, after), run_task(task, trees, task["original"])

    with ThreadPoolExecutor(workers) as pool:
        for task, (after, before) in zip(history, pool.map(both, history), strict=True):
            rows.append(after | {"check": "commit's function passes"})
            rows.append(before | {"check": "original fails", "passed": not before["passed"]})
            if not after["passed"]:
                problems.append(
                    f"{task['task_id']}: fails with the commit's own function ({after['status']})"
                )
            if before["passed"]:
                problems.append(f"{task['task_id']}: passes with the original function")
    return rows, problems


def summarize(rows: list[dict]) -> dict:
    out = {}
    for kind in ("tidy", "history"):
        mine = [r for r in rows if r["kind"] == kind]
        if mine:
            out[kind] = {
                "tasks": len(mine),
                "passed": sum(r["passed"] for r in mine),
                "by_repo": {
                    repo: sum(r["passed"] for r in mine if r["repo"] == repo)
                    for repo in sorted({r["repo"] for r in mine})
                },
                "status": dict(Counter(r["status"] for r in mine)),
            }
    return out


def write_rows(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("prepare", "score"))
    parser.add_argument("--tasks", type=Path, default=Path(__file__).resolve().parent / "repo_tasks")
    parser.add_argument("--prepared", type=Path, help="prepare's --out (score)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("replies", "reference"), default="replies")
    parser.add_argument("--replies", type=Path, help="jsonl with task_id and output (the model's reply)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--sandboxed", action="store_true", help="confirm this runs in the no-network test container"
    )
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    if args.step == "prepare":
        prepared = prepare(args.tasks, args.out)
        print(f"{len(prepared)} tasks prepared in {args.out}")
        return 0
    if not args.prepared:
        parser.error("score needs --prepared")
    tasks = read_jsonl(args.prepared / "tasks.jsonl")
    trees = args.prepared / "trees"

    if args.mode == "reference":
        rows, problems = reference(tasks, trees, args.workers)
        write_rows(args.out / "reference.csv", rows)
        report = {"tasks": len(tasks), "checks": len(rows), "problems": problems}
        (args.out / "reference.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        return 1 if problems else 0

    if not args.replies:
        parser.error("--mode replies needs --replies")
    if not args.sandboxed:
        parser.error("model replies are only run inside the test container: pass --sandboxed there")
    replies = {r["task_id"]: r.get("output") for r in read_jsonl(args.replies)}
    tasks = [t for t in tasks if t["task_id"] in replies]

    def score(task):
        indent = indent_of(task["original"].splitlines()[0])
        function, imports = read_reply(replies[task["task_id"]], task["function"], indent)
        return run_task(task, trees, function, imports)

    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(score, tasks))
    write_rows(args.out / "scores.csv", rows)
    summary = summarize(rows)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
