"""Stage 6 harness: task programs, the test runner's statuses and guard, and generation."""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "benchmarks" / "edit_quality"


def _server_class():
    # The shared uvicorn helper in tests/conftest.py ("conftest" alone may resolve to another one).
    spec = importlib.util.spec_from_file_location("tests_root_conftest", REPO / "tests" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._Server


def _load(name):
    spec = importlib.util.spec_from_file_location(f"edit_quality_{name}", HARNESS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _task(task_id="t/1", tests="assert add(1, 2) == 3", **extra):
    return {
        "task_id": task_id,
        "benchmark": task_id.split("/")[0],
        "instruction": "Make add return the sum.",
        "input": "def add(a, b):\n    return a - b\n",
        "reference": "def add(a, b):\n    return a + b\n",
        "tests": tests,
        "context": "",
        "check_call": False,
    } | extra


def _write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_program_puts_code_in_context_and_calls_check():
    tasks = _load("tasks")
    task = _task(
        context="class A:\n{{Code}}\n", tests="def check():\n    assert A().f() == 1", check_call=True
    )
    assert tasks.program(task, "    def f(self):\n        return 1") == tasks.SEED_PREFIX + (
        "class A:\n    def f(self):\n        return 1\n\n\ndef check():\n    assert A().f() == 1\n\ncheck()\n"
    )
    assert tasks.program(_task(), "x = 1") == tasks.SEED_PREFIX + "x = 1\n\nassert add(1, 2) == 3\n"


def test_reference_passes_and_unchanged_fails(tmp_path):
    run_tests = _load("run_tests")
    tasks = _write_jsonl(tmp_path / "tasks.jsonl", [_task("canitedit/1"), _task("editeval/2")])
    for mode, want in (("reference", "pass"), ("unchanged", "fail")):
        assert run_tests.main(["--tasks", str(tasks), "--mode", mode, "--out", str(tmp_path / mode)]) == 0
        rows = list(csv.DictReader((tmp_path / mode / "scores.csv").open()))
        assert [r["status"] for r in rows] == [want, want]
        summary = json.loads((tmp_path / mode / "summary.json").read_text())
        assert summary["benchmarks"]["canitedit"]["pass_rate"] == (1.0 if want == "pass" else 0.0)


def test_replies_are_scored_only_when_sandboxed(tmp_path):
    run_tests = _load("run_tests")
    tasks = _write_jsonl(
        tmp_path / "tasks.jsonl",
        [
            _task("x/ok"),
            _task("x/none"),
            _task("x/slow"),
            _task("x/lib", tests="import not_a_module_xyz"),
            _task("x/not-asked"),
        ],
    )
    fence = "```python\n{}\n```"
    replies = _write_jsonl(
        tmp_path / "replies.jsonl",
        [
            {"task_id": "x/ok", "output": fence.format("def add(a, b):\n    return a + b")},
            {"task_id": "x/none", "output": "No changes needed."},
            {"task_id": "x/slow", "output": fence.format("while True:\n    pass")},
            {"task_id": "x/lib", "output": fence.format("x = 1")},
        ],
    )
    args = [
        "--tasks",
        str(tasks),
        "--replies",
        str(replies),
        "--out",
        str(tmp_path / "out"),
        "--timeout-s",
        "2",
    ]
    with pytest.raises(SystemExit):
        run_tests.main(args)  # refuses without --sandboxed
    assert run_tests.main(args + ["--sandboxed"]) == 0
    rows = {r["task_id"]: r for r in csv.DictReader((tmp_path / "out" / "scores.csv").open())}
    assert {k: v["status"] for k, v in rows.items()} == {
        "x/ok": "pass",
        "x/none": "no_code",
        "x/slow": "timeout",
        "x/lib": "missing_library",
    }
    # A missing library isn't counted against the edit: 1 pass out of 3 scored tasks.
    summary = json.loads((tmp_path / "out" / "summary.json").read_text())
    assert summary["benchmarks"]["x"]["pass_rate"] == round(1 / 3, 4)


def test_generate_sends_only_instruction_and_code(tmp_path):
    generate = _load("generate")
    seen = []
    app = FastAPI()

    @app.get("/v1/models")
    async def models():
        return {"data": [{"id": "test-model"}]}

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        seen.append(body)
        return {
            "choices": [{"message": {"content": "```python\nx = 1\n```"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }

    tasks = _write_jsonl(tmp_path / "tasks.jsonl", [_task("t/1"), _task("t/2")])
    with _server_class()(app) as server:
        code = generate.main(
            ["--tasks", str(tasks), "--url", server.url, "--out", str(tmp_path / "out"), "--settings", "fp8"]
        )
    assert code == 0
    assert len(seen) == 2 and all(b["temperature"] == 0.0 and b["model"] == "test-model" for b in seen)
    sent = json.dumps(seen[0]["messages"])
    assert "return a - b" in sent and "return a + b" not in sent and "assert add" not in sent
    replies = [json.loads(line) for line in (tmp_path / "out" / "replies.jsonl").read_text().splitlines()]
    assert [r["task_id"] for r in replies] == ["t/1", "t/2"] and all(r["ok"] for r in replies)
    run = json.loads((tmp_path / "out" / "run.json").read_text())
    assert run["settings"] == "fp8" and run["concurrency"] == 16


def test_only_timed_tasks_are_retried_and_only_after_a_fail(tmp_path, monkeypatch):
    run_tests = _load("run_tests")
    timed = sorted(run_tests.task_list.TIMED_TASKS)[0]
    outcomes = {"fail": ["fail", "pass"], "timeout": ["timeout", "pass"], "always": ["fail"] * 5}
    calls = []

    def fake_run(source, timeout_s):
        key = next(k for k in outcomes if f"# {k}" in source)
        calls.append(key)
        return outcomes[key][sum(c == key for c in calls) - 1], 0.1, ""

    monkeypatch.setattr(run_tests, "run_program", fake_run)
    rows = {
        name: run_tests.score(_task(task_id, tests=f"# {name}"), "x = 1", 60)
        for name, task_id in (("fail", timed), ("timeout", timed), ("always", timed))
    }
    assert {k: (r["status"], r["attempts"]) for k, r in rows.items()} == {
        "fail": ("pass", 2),  # failed once, passed on the second try
        "timeout": ("timeout", 1),  # a timeout isn't retried
        "always": ("fail", run_tests.task_list.TIMED_ATTEMPTS),
    }
    calls.clear()
    untimed = run_tests.score(_task("x/plain", tests="# always"), "x = 1", 60)
    assert (untimed["status"], untimed["attempts"], len(calls)) == ("fail", 1, 1)
    summary = run_tests.summarize(list(rows.values()))
    assert summary[timed.split("/")[0]]["passed_on_retry"] == 1


def test_repos_are_pinned_and_suite_counts_are_read(tmp_path):
    repos = _load("repos")
    for repo in repos.REPOS.values():
        assert len(repo.commit) == 40 and int(repo.commit, 16) >= 0  # a full commit hash
        assert repo.commit in repo.url
    assert repos.counts_from_unittest("....\nRan 12 tests in 0.5s\n\nFAILED (failures=2, skipped=1)\n") == {
        "tests": 12,
        "failures": 2,
        "errors": 0,
        "skipped": 1,
    }
    junit = tmp_path / "junit.xml"
    junit.write_text(
        '<testsuites><testsuite tests="5" failures="0" errors="1" skipped="2"/>'
        '<testsuite tests="3" failures="1" errors="0" skipped="0"/></testsuites>'
    )
    assert repos.counts_from_junit(junit) == {"tests": 8, "failures": 1, "errors": 1, "skipped": 2}


def test_metadata_record_is_found_by_importlib(tmp_path):
    import importlib.metadata

    repos = _load("repos")
    repos.write_metadata(repos.REPOS["click"], tmp_path)
    found = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions(path=[str(tmp_path)])}
    assert found == {"click": "8.5.1"}


def _fn(pick_tidy, code, name="f"):
    import ast

    node = next(n for n in ast.walk(ast.parse(code)) if getattr(n, "name", None) == name)
    return pick_tidy.Function("r", "m.py", name, node.lineno, node.end_lineno, node)


def test_tidy_needs_and_done_checks():
    import ast

    pick_tidy = _load("pick_tidy")
    messy = (
        "def f(a, b):\n"
        "    if a:\n"
        "        s = '%s-%s' % (a, b)\n"
        "        for i in range(3):\n"
        "            s += '{}'.format(i)\n"
        "        return s\n"
    )
    need = pick_tidy.needs(_fn(pick_tidy, messy))
    assert set(need) == {"type_hints", "docstring", "fstrings", "rename_local", "early_return"}
    assert need["rename_local"] == {"var": "s"}  # `i` is a loop counter, so it isn't asked
    tidy = (
        "def f(a: int, b: int) -> str | None:\n"
        "    '''Join a and b.'''\n"
        "    if not a:\n"
        "        return None\n"
        "    joined = f'{a}-{b}'\n"
        "    for i in range(3):\n"
        "        joined += f'{i}'\n"
        "    return joined\n"
    )
    assert pick_tidy.needs(_fn(pick_tidy, tidy)) == {}
    node = ast.parse(tidy).body[0]
    params = {"var": "s", "old_locals": ["i", "s"]}
    for edit in pick_tidy.EDITS:
        assert pick_tidy.done(edit, node, params), edit
        assert not pick_tidy.done(edit, ast.parse(messy).body[0], params), edit
    # Methods: self needs no hint.
    method = _fn(pick_tidy, "class A:\n    def m(self, x: int) -> int:\n        return x\n", "m")
    assert "type_hints" not in pick_tidy.needs(method)


def test_tidy_coverage_and_draw_are_repeatable():
    pick_tidy = _load("pick_tidy")
    fn = _fn(pick_tidy, "def f(a):\n    b = a\n    c = b\n    return c\n")
    # The def line (1) doesn't count; 2 of the 3 statements ran.
    assert pick_tidy.coverage_share(fn, {"m.py": {"executed": [1, 2, 3], "missing": [4]}}) == 2 / 3
    pool = [
        {"repo": "r", "file": "m.py", "function": f"f{n}", "edit": e, "params": {"var": "x"}}
        for n in range(30)
        for e in ("docstring", "type_hints")
    ]
    first, second = pick_tidy.draw(pool, per_edit=10), pick_tidy.draw(pool, per_edit=10)
    assert first == second and len(first) == 20
    assert len({t["function"] for t in first}) == 20  # a function is used only once


def test_history_search_and_verify_find_a_fail_to_pass_commit(tmp_path, monkeypatch):
    import subprocess

    find_history = _load("find_history")
    repos = find_history.repo_list
    clone = tmp_path / "toy"
    (clone / "pkg").mkdir(parents=True)
    (clone / "tests").mkdir()

    def commit(message, files):
        for name, text in files.items():
            (clone / name).write_text(text)
        subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
        subprocess.run(
            ["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message],
            check=True,
        )
        return subprocess.run(
            ["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()

    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    add = "def add(a, b):\n    return a - b\n\n\ndef other():\n    return 1\n"
    commit(
        "Start", {"pkg/__init__.py": "", "pkg/m.py": add, "tests/test_m.py": "def test_one():\n    pass\n"}
    )
    test = "from pkg.m import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    fixed = commit(
        "Fix add to return the sum (#12)\n\nSigned-off-by: t",
        {
            "pkg/m.py": add.replace("a - b", "a + b"),
            "tests/test_m.py": test,
        },
    )
    # A change that is later reverted: neither it nor its revert is a candidate.
    three = test + "\n\ndef test_other():\n    from pkg.m import other\n\n    assert other() == 3\n"
    undone = commit(
        "Make other return 3",
        {"pkg/m.py": add.replace("a - b", "a + b").replace("1", "3"), "tests/test_m.py": three},
    )
    commit(
        f"Revert it\n\nThis reverts commit {undone}.",
        {"pkg/m.py": add.replace("a - b", "a + b"), "tests/test_m.py": test},
    )
    # Two functions changed: not a candidate.
    head = commit("Change two functions", {"pkg/m.py": add.replace("a - b", "a + b").replace("1", "2")})
    toy = repos.Repo("o", "toy", "1.0", head, "MIT", ".", "pkg", (*repos.PYTEST, "tests"))
    monkeypatch.setitem(repos.REPOS, "toy", toy)

    found, counts = find_history.search("toy", clone, tmp_path / "out")
    assert [c["commit"] for c in found] == [fixed]
    assert found[0]["function"] == "add" and found[0]["instruction"] == "Fix add to return the sum"
    result = find_history.verify(found[0], tmp_path / "out" / "snapshots" / "toy" / fixed, 60)
    assert result["status"] == "task"
    assert result["fail_to_pass"] == ["tests.test_m::test_add"]


def test_history_test_names_and_instruction_cleanup(tmp_path):
    find_history = _load("find_history")
    output = (
        "FAIL: test_x (tests.test_more.SeekableTest.test_x)\n"
        "FAIL: test_x (tests.test_more.SeekableTest.test_x)\n"
        "ERROR: test_y (tests.test_recipes.TailTests.test_y)\n"
    )
    assert find_history.failed_tests(tmp_path / "none.xml", output) == [
        "tests.test_more.SeekableTest::test_x",
        "tests.test_recipes.TailTests::test_y",
    ]
    body = "Fix the handler so it works.\nFix #3700\nRefs #3501\nCloses: #12\nCo-authored-by: A <a@b>"
    assert (
        find_history.instruction_from("Deprecate it (#3211)", body)
        == "Deprecate it\nFix the handler so it works."
    )


def test_repo_score_reads_the_function_from_a_reply():
    repo_score = _load("repo_score")
    # Dedented in the reply, with extra code around it: only the method comes back, re-indented.
    reply = "Sure.\n```python\nimport os\n\ndef size(self) -> int:\n    return len(self.items)\n```\nDone."
    assert repo_score.edited_function(reply, "Box.size", "    ") == (
        "    def size(self) -> int:\n        return len(self.items)\n"
    )
    # A docstring with ``` in it doesn't end the code block.
    doc = 'def f():\n    """Like ``x```\n\n    More."""\n    return 1\n'
    assert repo_score.edited_function("```python\n" + doc + "```\n", "f", "") == doc
    # The last block that defines it wins; a reply without it gives None.
    two = "```python\ndef f():\n    return 1\n```\nBetter:\n```python\ndef f():\n    return 2\n```"
    assert repo_score.edited_function(two, "f", "").endswith("return 2\n")
    assert repo_score.edited_function("```python\ndef g():\n    pass\n```", "f", "") is None
    assert repo_score.edited_function(None, "f", "") is None
    # Spaces on blank lines are kept.
    assert repo_score.reindent("def f():\n    x = 1\n    \n    return x\n", "  ").splitlines()[2] == "      "


def test_repo_score_runs_a_history_task(tmp_path, monkeypatch):
    repo_score = _load("repo_score")
    repos = repo_score.repo_list
    tree = tmp_path / "trees" / "toy-abc"
    (tree / "pkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / "pkg" / "__init__.py").write_text("")
    (tree / "pkg" / "m.py").write_text("X = 1\n\n\ndef add(a, b):\n    return a + b\n")
    (tree / "tests" / "test_m.py").write_text(
        "from pkg.m import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    )
    monkeypatch.setitem(
        repos.REPOS, "toy", repos.Repo("o", "toy", "1.0", "abc", "MIT", ".", "pkg", (*repos.PYTEST, "tests"))
    )
    task = {
        "task_id": "toy/history/abc",
        "kind": "history",
        "repo": "toy",
        "tree": "toy-abc",
        "file": "pkg/m.py",
        "function": "add",
        "start": 4,
        "end": 5,
        "test_files": ["tests/test_m.py"],
        "fail_to_pass": ["tests.test_m::test_add"],
        # The version before the commit, one line longer.
        "original": "def add(a, b):\n    # wrong\n    return a - b\n",
    }
    trees = tmp_path / "trees"
    text, span = repo_score.base_file(task, trees)
    assert span == (4, 6) and "a - b" in text
    fixed = repo_score.edited_function("```python\ndef add(a, b):\n    return a + b\n```", "add", "")
    assert repo_score.run_task(task, trees, fixed)["status"] == "pass"
    assert repo_score.run_task(task, trees, task["original"])["status"] == "tests fail"
    assert repo_score.run_task(task, trees, None)["status"] == "no function in reply"
    rows, problems = repo_score.reference([task], trees, workers=1)
    assert problems == [] and [r["passed"] for r in rows] == [True, True]


def test_repo_generate_builds_prompts():
    repo_generate = _load("repo_generate")
    text = (
        "import os\nfrom typing import (\n    Any,\n)\n\nX = 1\n\n\n"
        "class Box:\n    def size(self):\n        import re\n"
    )
    assert repo_generate.import_lines(text) == "import os\nfrom typing import (\n    Any,\n)"
    task = {
        "instruction": "Add type hints.",
        "file": "pkg/m.py",
        "function": "Box.size",
        "original": "    def size(self):\n        return 1\n",
    }
    message = repo_generate.user_message(task, "import os")
    assert "a method of class `Box`" in message
    assert message.endswith("```python\ndef size(self):\n    return 1\n```")
    tasks = [
        {"kind": k, "repo": r, "task_id": f"{k}/{r}/{i}"}
        for k in ("tidy", "history")
        for r in "ab"
        for i in range(2)
    ]
    order = [t["task_id"] for t in repo_generate.interleave(tasks)]
    assert order[:4] == ["history/a/0", "history/b/0", "tidy/a/0", "tidy/b/0"] and len(order) == 8


def test_generate_sends_a_task_s_own_messages():
    import asyncio
    import types

    generate = _load("generate")
    sent = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "usage": {}}

    class Client:
        async def post(self, url, json):
            sent.update(json)
            return Response()

    messages = [{"role": "user", "content": "hi"}]
    args = types.SimpleNamespace(max_tokens=10)
    reply = asyncio.run(
        generate.one(Client(), "u", "m", {"task_id": "t", "messages": messages}, args, asyncio.Semaphore(1))
    )
    assert reply["output"] == "ok" and sent["messages"] == messages


def test_repo_score_takes_class_wrapped_methods_and_new_imports():
    repo_score = _load("repo_score")
    reply = (
        "```python\nfrom __future__ import annotations\nimport os\nfrom typing import (\n    Any,\n)\n\n"
        "X = 1\n\nclass Box:\n    def size(self) -> Any:\n        return 1\n```"
    )
    function, imports = repo_score.read_reply(reply, "Box.size", "    ")
    assert function == "    def size(self) -> Any:\n        return 1\n"
    # Only imports: not `from __future__` (it must start a file) and not other top-level code.
    assert imports == ["import os", "from typing import (\n    Any,\n)"]
    # A method of another class isn't taken.
    assert repo_score.read_reply(reply, "Other.size", "    ") == (None, [])

    text = '"""Doc."""\nimport os\n\n\ndef f(): ...\n\n\nimport json\n\n\ndef g(): ...\n'
    # After the last import above the function (line 5), skipping what the file has.
    new, added = repo_score.add_imports(text, ["import os", "from typing import Any"], 5)
    assert added == 1 and new.splitlines()[:3] == ['"""Doc."""', "import os", "from typing import Any"]
    # No import above the function: after the module docstring.
    new, added = repo_score.add_imports('"""Doc."""\n\n\ndef f(): ...\n', ["import re"], 4)
    assert new.startswith('"""Doc."""\nimport re\n') and added == 1


def test_repo_score_keeps_a_reply_s_type_variables():
    repo_score = _load("repo_score")
    reply = (
        "```python\nfrom typing import TypeVar\nimport typing\n\nT = TypeVar('T')\n"
        "P = typing.ParamSpec('P')\nN = 3\n\ndef f(x: T) -> T:\n    return x\n```"
    )
    _, kept = repo_score.read_reply(reply, "f", "")
    # Imports and type variables, in order; other top-level code is still dropped.
    assert kept == [
        "from typing import TypeVar",
        "import typing",
        "T = TypeVar('T')",
        "P = typing.ParamSpec('P')",
    ]

    text = "import os\nfrom typing import TypeVar\n\nT = TypeVar('T')\n\n\ndef f(): ...\n"
    # T is already defined in the file: only P (and the new import) are added, after the imports.
    new, added = repo_score.add_imports(text, kept, 7)
    assert added == 2
    assert new.splitlines()[:4] == [
        "import os",
        "from typing import TypeVar",
        "import typing",
        "P = typing.ParamSpec('P')",
    ]
    assert new.count("T = TypeVar") == 1
