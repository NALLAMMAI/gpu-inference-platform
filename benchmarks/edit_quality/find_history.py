"""Stage 6 Part 2: find the fix-and-feature tasks (kind 2) in each repository's history.

`search` (on the runner; reads git history, runs no project code) goes through each
repository's commits before its pinned release and keeps those that change exactly one
existing function in the library code, and nothing else in that file, and also change a
test file. It saves each candidate's code at that commit (a snapshot) for `verify`.

`verify` (in the offline test container; runs the projects' own tests) runs each
candidate's changed test files twice: at the commit, where they must pass, and with the
function swapped back to its version before the commit, where at least one must fail.
Those failing tests are the task's tests. It keeps up to PER_REPO per repository, newest
first. The instruction is drafted from the commit message and reviewed before use.

    python find_history.py search --clones work/clones --out work/history   # needs the network
    python find_history.py verify --out work/history                          # runs offline
"""

import argparse
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pick_tidy  # noqa: E402
import repos as repo_list  # noqa: E402

PER_REPO = 20
# Candidates checked per repository at most (newest first), to bound the run time.
MAX_VERIFY = 60
UNITTEST_FAILED = re.compile(r"^(?:FAIL|ERROR): (\S+) \((\S+)\)", re.MULTILINE)
PR_REF = re.compile(r"\s*\((?:#|GH-)\d+\)\s*$")
# Trailers ("Signed-off-by: ...") and issue links ("Fix #3700", "Closes: #12").
TRAILER = re.compile(
    r"^(?:[A-Za-z-]+-by:|(?:Fix(?:es)?|Close[sd]?|Resolve[sd]?|Refs?)\b:?\s*#\d+)", re.IGNORECASE
)
REVERTS = re.compile(r"This reverts commit ([0-9a-f]{40})")


def git(clone: Path, *args: str, text: bool = True):
    return subprocess.run(["git", "-C", str(clone), *args], capture_output=True, check=True, text=text).stdout


def is_test_file(path: str) -> bool:
    parts = path.split("/")
    return path.endswith(".py") and ("tests" in parts[:-1] or parts[-1].startswith("test_"))


def functions_in(text: str) -> tuple[dict[str, tuple[int, int]], set[str]]:
    """{qualified name: (first line with decorators, last line)} and the names seen twice."""
    found, twice = {}, set()

    def visit(body, prefix):
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.")
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                name = prefix + node.name
                start = min([d.lineno for d in node.decorator_list] + [node.lineno])
                if name in found:
                    twice.add(name)
                found[name] = (start, node.end_lineno)

    visit(ast.parse(text).body, "")
    return found, twice


def lines_of(text: str, span: tuple[int, int]) -> list[str]:
    return text.splitlines(keepends=True)[span[0] - 1 : span[1]]


def splice(text: str, span: tuple[int, int], new_lines: list[str]) -> str:
    lines = text.splitlines(keepends=True)
    return "".join(lines[: span[0] - 1] + new_lines + lines[span[1] :])


def one_function_change(old: str, new: str) -> tuple[str, tuple[int, int], tuple[int, int]] | None:
    """(name, span before, span after) if the only change in the file is inside one function."""
    try:
        before, twice_before = functions_in(old)
        after, twice_after = functions_in(new)
    except SyntaxError:
        return None
    if set(before) != set(after):
        return None  # a function was added, removed or renamed
    changed = [n for n in after if lines_of(old, before[n]) != lines_of(new, after[n])]
    if len(changed) != 1 or changed[0] in twice_before | twice_after:
        return None
    name = changed[0]
    # Nothing else in the file changed: putting the new function into the old file gives the new file.
    if splice(old, before[name], lines_of(new, after[name])) != new:
        return None
    return name, before[name], after[name]


def instruction_from(subject: str, body: str) -> str:
    """The commit message, without pull-request numbers and trailers."""
    lines = [PR_REF.sub("", subject).strip()]
    for line in body.splitlines():
        if not TRAILER.match(line.strip()):
            lines.append(line.rstrip())
    return "\n".join(lines).strip()


def search(key: str, clone: Path, out: Path, max_candidates: int = MAX_VERIFY) -> tuple[list[dict], Counter]:
    repo = repo_list.REPOS[key]
    log = git(clone, "log", "--no-merges", "--format=%H%x00%P%x00%s%x00%b%x1e", repo.commit)
    entries = [e.strip("\n").split("\x00") for e in log.split("\x1e") if e.strip()]
    # A revert and the commit it undoes aren't tasks: the pair cancels out.
    reverted = {m.group(1) for *_, body in entries for m in REVERTS.finditer(body)}
    found, counts, seen = [], Counter(), set()
    for sha, parents, subject, body in entries:
        counts["commits"] += 1
        if len(parents.split()) != 1 or sha in reverted or REVERTS.search(body):
            continue
        parent = parents.strip()
        status = git(clone, "diff", "--no-renames", "--name-status", parent, sha)
        changed = [line.split("\t") for line in status.splitlines() if line]
        lib = [p for s, p in changed if p.startswith(repo.package + "/") and p.endswith(".py")]
        tests = [p for s, p in changed if is_test_file(p) and s != "D"]
        if len(lib) != 1 or not tests or dict((p, s) for s, p in changed)[lib[0]] != "M":
            continue
        counts["one library file and a test"] += 1
        old = git(clone, "show", f"{parent}:{lib[0]}")
        new = git(clone, "show", f"{sha}:{lib[0]}")
        change = one_function_change(old, new)
        if change is None:
            continue
        counts["one function"] += 1
        name, span_before, span_after = change
        old_src, new_src = "".join(lines_of(old, span_before)), "".join(lines_of(new, span_after))
        if (lib[0], name, old_src, new_src) in seen:
            continue  # the same change again (re-applied after a revert): keep the newest
        seen.add((lib[0], name, old_src, new_src))
        if max(len(old_src), len(new_src)) > pick_tidy.MAX_CHARS:
            continue
        counts["candidates"] += 1
        found.append(
            {
                "task_id": f"{key}/history/{sha[:12]}",
                "repo": key,
                "commit": sha,
                "parent": parent,
                "file": lib[0],
                "function": name,
                "start": span_after[0],
                "end": span_after[1],
                "before": old_src,
                "test_files": tests,
                "message": (subject + "\n\n" + body).strip(),
                "instruction": instruction_from(subject, body),
            }
        )
        snapshot = out / "snapshots" / key / sha
        if not snapshot.is_dir():
            snapshot.mkdir(parents=True)
            archive = git(clone, "archive", "--format=tar", sha, text=False)
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                tar.extractall(snapshot, filter="data")
        if len(found) >= max_candidates:
            break
    return found, counts


def test_command(repo: repo_list.Repo, test_files: list[str], junit: Path) -> list[str]:
    if repo.command[:2] == ("-m", "unittest"):
        return ["-m", "unittest", *(f.removesuffix(".py").replace("/", ".") for f in test_files)]
    return ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml", str(junit), *test_files]


def failed_tests(junit: Path, output: str) -> list[str]:
    if junit.exists():
        failed = []
        for case in ET.parse(junit).getroot().iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                failed.append(f"{case.get('classname')}::{case.get('name')}")
        return list(dict.fromkeys(failed))
    # unittest prints "FAIL: test_x (tests.test_more.SomeTest.test_x)" (Python 3.11+).
    failed = [f"{cls.removesuffix('.' + name)}::{name}" for name, cls in UNITTEST_FAILED.findall(output)]
    return list(dict.fromkeys(failed))


def run_tests(
    repo: repo_list.Repo, work: Path, test_files: list[str], timeout_s: float
) -> tuple[int, list[str]]:
    junit = work.parent / "junit.xml"
    junit.unlink(missing_ok=True)
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(work.parent),
        "PYTHONPATH": str(work / repo.source),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    proc = subprocess.run(
        [sys.executable, *test_command(repo, test_files, junit)],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_s,
    )
    return proc.returncode, failed_tests(junit, proc.stdout + proc.stderr)


def verify(candidate: dict, snapshot: Path, timeout_s: float) -> dict:
    """The candidate with "status" and, if it's a task, "fail_to_pass" (the tests it fixes)."""
    repo = repo_list.REPOS[candidate["repo"]]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / repo.name
        shutil.copytree(snapshot, work)
        repo_list.write_metadata(repo, work / repo.source)
        try:
            code, _ = run_tests(repo, work, candidate["test_files"], timeout_s)
            if code != 0:
                return candidate | {"status": "tests fail at the commit"}
            path = work / candidate["file"]
            before = candidate["before"].splitlines(keepends=True)
            path.write_text(splice(path.read_text(), (candidate["start"], candidate["end"]), before))
            code, failed = run_tests(repo, work, candidate["test_files"], timeout_s)
        except subprocess.TimeoutExpired:
            return candidate | {"status": "timed out"}
    if code == 0 or not failed:
        return candidate | {"status": "tests pass before the commit"}
    return candidate | {"status": "task", "fail_to_pass": failed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("search", "verify"))
    parser.add_argument("--clones", type=Path, help="folder for the git clones (search)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout-s", type=float, default=300)
    args = parser.parse_args(argv)

    if args.step == "search":
        if not args.clones:
            parser.error("search needs --clones")
        all_found, summary = [], {}
        for key, repo in repo_list.REPOS.items():
            clone = args.clones / repo.name
            if not clone.is_dir():
                url = f"https://github.com/{repo.owner}/{repo.name}.git"
                subprocess.run(["git", "clone", "--quiet", "--no-checkout", url, str(clone)], check=True)
            found, counts = search(key, clone, args.out)
            all_found += found
            summary[key] = dict(counts)
            print(f"{key}: {dict(counts)}")
        (args.out / "candidates.jsonl").write_text("".join(json.dumps(c) + "\n" for c in all_found))
        (args.out / "search.json").write_text(json.dumps(summary, indent=2) + "\n")
        return 0

    candidates = [json.loads(line) for line in (args.out / "candidates.jsonl").read_text().splitlines()]
    results = []
    for key in repo_list.REPOS:
        kept = 0
        for c in (c for c in candidates if c["repo"] == key):
            if kept >= PER_REPO:
                break
            result = verify(c, args.out / "snapshots" / key / c["commit"], args.timeout_s)
            kept += result["status"] == "task"
            results.append(result)
            print(f"{result['task_id']} {result['function']}: {result['status']}")
    with (args.out / "verified.jsonl").open("w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    with (args.out / "history_tasks.jsonl").open("w") as f:
        for r in results:
            if r["status"] == "task":
                f.write(json.dumps(r) + "\n")
    search_counts = json.loads((args.out / "search.json").read_text())
    lines = [
        "| Repository | Commits | One library file and a test | One function | Candidates "
        "| Checked | Tests fail at the commit | Tests pass before | Timed out | Tasks |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key in repo_list.REPOS:
        s = search_counts.get(key, {})
        mine = Counter(r["status"] for r in results if r["repo"] == key)
        lines.append(
            f"| {key} | {s.get('commits', 0)} | {s.get('one library file and a test', 0)} "
            f"| {s.get('one function', 0)} | {s.get('candidates', 0)} | {sum(mine.values())} "
            f"| {mine['tests fail at the commit']} | {mine['tests pass before the commit']} "
            f"| {mine['timed out']} | {mine['task']} |"
        )
    text = "\n".join(lines) + "\n"
    (args.out / "history_summary.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
