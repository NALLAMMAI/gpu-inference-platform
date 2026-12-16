"""Tests for benchmarks/instructcoder/compare_outputs.py on hand-built results folders."""

import csv
import gzip
import importlib.util
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


load_test = _load("load_test")
compare_outputs = _load("compare_outputs")

ADD = "```python\ndef add(a, b):\n    return a + b\n```"
ADD_TYPED = "```python\ndef add(a: int, b: int) -> int:\n    return a + b\n```"
BROKEN = "```python\ndef add(a, b)\n    return a +\n```"


def _write_run(folder: Path, outputs: list, tokens: list[int], compress=False, output_format=None):
    """A one-target run with a concurrency-1 level; example k answered with outputs[k]."""
    results = [
        load_test.Result(
            example_index=k,
            ok=True,
            status=200,
            error=None,
            ttft_s=0.1,
            latency_s=1.0,
            prompt_tokens=100,
            completion_tokens=tokens[k],
            finish_reason="stop",
            output=out,
            sent_s=float(k),
            planned_s=float(k),
        )
        for k, out in enumerate(outputs)
    ]
    summary = load_test.summarize(("concurrency", 1), results, len(results) + 1.0, 0.0)
    record = json.dumps(
        {
            "run": {"target": "vllm", "output_format": output_format},
            "summary": summary,
            "results": [asdict(r) for r in results],
        }
    )
    level_dir = folder / "vllm"
    level_dir.mkdir(parents=True)
    if compress:
        (level_dir / "concurrency-1.json.gz").write_bytes(gzip.compress(record.encode()))
    else:
        (level_dir / "concurrency-1.json").write_text(record)
    return folder


def test_pairs_by_example_and_reports_identical_and_changed_edits(tmp_path):
    base = _write_run(tmp_path / "bf16", [ADD, ADD, ADD, ADD], [10, 10, 10, 10])
    cand = _write_run(tmp_path / "fp8", [ADD, ADD, ADD_TYPED, BROKEN], [10, 10, 14, 8], compress=True)
    out, rows_csv = tmp_path / "comparison.md", tmp_path / "rows.csv"

    assert compare_outputs.main([str(base), str(cand), "--out", str(out), "--save-rows", str(rows_csv)]) == 0

    text = out.read_text()
    assert "| vllm | concurrency=1 | 4 | 50.0% |" in text
    assert "| 100.0% / 75.0% | 10 / 10 |" in text
    rows = list(csv.DictReader(rows_csv.open()))
    assert [r["identical"] for r in rows] == ["True", "True", "False", "False"]
    assert 0 < float(rows[2]["similarity"]) < 1
    assert rows[3]["candidate_parses"] == "False"
    assert all("output" not in key for key in rows[0])  # no generated text in the rows


def test_runs_without_a_shared_level_or_outputs_give_no_pairs(tmp_path):
    base = _write_run(tmp_path / "a", [None, None], [5, 5])
    cand = _write_run(tmp_path / "b", [ADD, ADD], [5, 5])
    out = tmp_path / "comparison.md"
    assert compare_outputs.main([str(base), str(cand), "--out", str(out)]) == 1
    assert "no level with outputs in both runs" in out.read_text()
    assert compare_outputs.main([str(tmp_path / "missing"), str(cand)]) == 2


def test_search_replace_run_is_compared_on_its_applied_code(tmp_path):
    data = tmp_path / "valid.json"
    data.write_text(
        json.dumps([{"instruction": "fix", "input": "def add(a, b):\n    return a - b", "output": ""}] * 2)
    )
    fix = "<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE"
    base = _write_run(tmp_path / "whole", [ADD, ADD], [10, 10])
    cand = _write_run(tmp_path / "diff", [fix, "no blocks"], [4, 2], output_format="search-replace")
    rows = compare_outputs.compare(base, cand, data)
    assert [r["identical"] for r in rows] == [True, None]
    assert [r["candidate_parses"] for r in rows] == [True, False]
