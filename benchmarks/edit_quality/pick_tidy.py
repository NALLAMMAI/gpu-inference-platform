"""Stage 6 Part 2: pick the tidy-up edit tasks (kind 1) by rule, not by hand.

For each repository it lists every function and method in the library code, keeps those
the test suite runs (coverage from `repos.py check --coverage`) that are at least MIN_LINES
long and small enough for the context, matches each to the edits it needs, and draws up to
PER_EDIT per edit at random with a fixed seed. Rerunning it on the same repositories gives the same tasks.

It only reads source code with `ast`; it runs nothing. `done()` is the check that an edit
was made, applied later to the model's edited function.

    python pick_tidy.py --cache-dir work/repos --coverage work/check --out work/tidy
"""

import argparse
import ast
import json
import random
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repos as repo_list  # noqa: E402

SEED = 20261217
PER_EDIT = 15
MIN_COVERAGE = 0.8
# About 1,700 tokens: the function in and the edited function out, plus the file's imports
# and the instruction, stay well inside the 8,192-token context.
MAX_CHARS = 6000
# Shorter functions (such as a 2-line __exit__) make trivial tasks.
MIN_LINES = 5
EDITS = ("type_hints", "docstring", "fstrings", "rename_local", "early_return")
KEEP = " Don't change what it does."
INSTRUCTIONS = {
    "type_hints": "Add type hints to every argument and the return value of `{name}`." + KEEP,
    "docstring": (
        "Add a docstring to `{name}` that says what it does, what its arguments are and what it returns."
        + KEEP
    ),
    "fstrings": "Replace the `%` formatting and `.format()` calls in `{name}` with f-strings." + KEEP,
    "rename_local": (
        "Rename the local variable `{var}` in `{name}` to a descriptive name of at least 3 letters." + KEEP
    ),
    "early_return": (
        "Rewrite `{name}` to return early instead of wrapping its whole body in an `if`." + KEEP
    ),
}


@dataclass
class Function:
    repo: str
    file: str  # relative to the repository root
    name: str  # qualified, such as `Class.method`
    start: int  # first line, including decorators
    end: int
    node: ast.FunctionDef | ast.AsyncFunctionDef


def functions(repo: str, root: Path, package: str) -> list[Function]:
    """Every top-level function and method (of classes at any depth) in the library code."""
    found = []
    for path in sorted((root / package).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(root).as_posix()

        def visit(body, prefix, rel=rel):
            for node in body:
                if isinstance(node, ast.ClassDef):
                    visit(node.body, f"{prefix}{node.name}.", rel)
                elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    start = min([d.lineno for d in node.decorator_list] + [node.lineno])
                    found.append(Function(repo, rel, prefix + node.name, start, node.end_lineno, node))

        visit(tree.body, "")
    return found


def coverage_share(fn: Function, coverage: dict) -> float | None:
    """The share of the function's statements the test suite ran (None if none are measured)."""
    lines = coverage.get(fn.file)
    if not lines:
        return None
    # From the first statement: the `def` line runs on import, whether or not a test calls it.
    inside = range(fn.node.body[0].lineno, fn.end + 1)
    ran = sum(line in inside for line in lines["executed"])
    missed = sum(line in inside for line in lines["missing"])
    return ran / (ran + missed) if ran + missed else None


def _arguments(node) -> list[ast.arg]:
    a = node.args
    args = [*a.posonlyargs, *a.args, *a.kwonlyargs, *(x for x in (a.vararg, a.kwarg) if x)]
    # self and cls need no hint.
    if args and args[0].arg in ("self", "cls") and (a.posonlyargs or a.args):
        args = args[1:]
    return args


def _own_nodes(node):
    """The function's nodes, without those of functions and classes defined inside it."""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        child = stack.pop()
        yield child
        if not isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda):
            stack.extend(ast.iter_child_nodes(child))


def _old_formatting(node) -> int:
    count = 0
    for n in _own_nodes(node):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant):
            count += isinstance(n.left.value, str)
        elif (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "format"
            and isinstance(n.func.value, ast.Constant)
            and isinstance(n.func.value.value, str)
        ):
            count += 1
    return count


def _locals(node) -> tuple[set[str], set[str]]:
    """(names the function assigns, names used as loop or comprehension variables)."""
    assigned, loops = set(), set()
    params = {a.arg for a in _arguments(node)} | {"self", "cls"}
    declared = set()
    for n in _own_nodes(node):
        if isinstance(n, ast.Global | ast.Nonlocal):
            declared.update(n.names)
        elif isinstance(n, ast.For | ast.AsyncFor | ast.comprehension):
            loops.update(t.id for t in ast.walk(n.target) if isinstance(t, ast.Name))
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            assigned.add(n.id)
    return assigned - params - declared, loops


def _short_local(node) -> str | None:
    assigned, loops = _locals(node)
    short = sorted(v for v in assigned - loops if len(v) <= 2 and v != "_")
    return short[0] if short else None


def _body(node) -> list[ast.stmt]:
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        if isinstance(body[0].value.value, str):
            body = body[1:]  # the docstring
    return body


def _whole_body_if(node) -> bool:
    body = _body(node)
    return len(body) == 1 and isinstance(body[0], ast.If) and not body[0].orelse


def needs(fn: Function) -> dict[str, dict]:
    """The edits this function needs, each with what its instruction names."""
    node, out = fn.node, {}
    if any(a.annotation is None for a in _arguments(node)) or node.returns is None:
        out["type_hints"] = {}
    if ast.get_docstring(node) is None:
        out["docstring"] = {}
    if _old_formatting(node):
        out["fstrings"] = {}
    if var := _short_local(node):
        out["rename_local"] = {"var": var}
    if _whole_body_if(node):
        out["early_return"] = {}
    return out


def done(edit: str, node, params: dict) -> bool:
    """Whether the edited function (its ast node) has the change. Checks only that it exists."""
    if edit == "type_hints":
        return all(a.annotation is not None for a in _arguments(node)) and node.returns is not None
    if edit == "docstring":
        return ast.get_docstring(node) is not None
    if edit == "fstrings":
        return _old_formatting(node) == 0
    if edit == "rename_local":
        names = {n.id for n in _own_nodes(node) if isinstance(n, ast.Name)}
        assigned, _ = _locals(node)
        return params["var"] not in names and any(
            len(v) >= 3 for v in assigned - set(params.get("old_locals", []))
        )
    if edit == "early_return":
        return not _whole_body_if(node)
    raise ValueError(edit)


def candidates(fns: list[Function], coverage: dict, source: dict[str, list[str]]) -> list[dict]:
    out = []
    for fn in fns:
        share = coverage_share(fn, coverage)
        size = sum(len(line) + 1 for line in source[fn.file][fn.start - 1 : fn.end])
        lines = fn.end - fn.start + 1
        if share is None or share < MIN_COVERAGE or size > MAX_CHARS or lines < MIN_LINES:
            continue
        for edit, params in needs(fn).items():
            if edit == "rename_local":
                params = params | {"old_locals": sorted(_locals(fn.node)[0])}
            out.append(
                {
                    "repo": fn.repo,
                    "file": fn.file,
                    "function": fn.name,
                    "start": fn.start,
                    "end": fn.end,
                    "edit": edit,
                    "params": params,
                    "chars": size,
                    "coverage": round(share, 3),
                }
            )
    return out


def draw(pool: list[dict], seed: int = SEED, per_edit: int = PER_EDIT) -> list[dict]:
    """Up to per_edit tasks per (repository, edit), at random; a function is used only once."""
    rng = random.Random(seed)
    used, picked = set(), []
    for repo in sorted({c["repo"] for c in pool}):
        for edit in EDITS:
            options = sorted(
                (c for c in pool if c["repo"] == repo and c["edit"] == edit),
                key=lambda c: (c["file"], c["function"]),
            )
            options = [c for c in options if (c["repo"], c["file"], c["function"]) not in used]
            for c in rng.sample(options, min(per_edit, len(options))):
                used.add((c["repo"], c["file"], c["function"]))
                short = c["function"].rsplit(".", 1)[-1]
                instruction = INSTRUCTIONS[edit].format(name=short, **c["params"])
                picked.append(
                    {"task_id": f"{repo}/{edit}/{c['function']}"} | c | {"instruction": instruction}
                )
    return picked


def summary(pool: list[dict], picked: list[dict], all_functions: Counter) -> str:
    lines = ["| Repository | Functions | Covered and small enough | " + " | ".join(EDITS) + " | Picked |"]
    lines.append("| --- | ---: | ---: | " + " | ".join("---:" for _ in EDITS) + " | ---: |")
    for repo in sorted(all_functions):
        mine = [c for c in pool if c["repo"] == repo]
        eligible = len({(c["file"], c["function"]) for c in mine})
        cells = []
        for edit in EDITS:
            have = sum(c["edit"] == edit for c in mine)
            got = sum(p["repo"] == repo and p["edit"] == edit for p in picked)
            cells.append(f"{got} of {have}")
        got = sum(p["repo"] == repo for p in picked)
        lines.append(f"| {repo} | {all_functions[repo]} | {eligible} | " + " | ".join(cells) + f" | {got} |")
    lines.append("")
    lines.append(f"{len(picked)} tasks. Each cell: picked of the functions that need that edit.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cache-dir", type=Path, default=repo_list.DEFAULT_CACHE)
    parser.add_argument("--coverage", type=Path, required=True, help="folder with coverage-<repo>.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    pool, all_functions = [], Counter()
    for key, repo in repo_list.REPOS.items():
        root = args.cache_dir / f"{repo.name}-{repo.commit}"
        coverage = json.loads((args.coverage / f"coverage-{key}.json").read_text())
        fns = functions(key, root, repo.package)
        all_functions[key] = len(fns)
        source = {f: (root / f).read_text(encoding="utf-8").splitlines() for f in {fn.file for fn in fns}}
        pool += candidates(fns, coverage, source)
    picked = draw(pool)

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "tidy_tasks.jsonl").open("w") as f:
        for task in picked:
            f.write(json.dumps(task) + "\n")
    text = summary(pool, picked, all_functions)
    (args.out / "tidy_summary.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
