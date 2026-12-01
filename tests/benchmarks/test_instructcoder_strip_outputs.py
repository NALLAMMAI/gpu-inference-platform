"""Tests for benchmarks/instructcoder/strip_outputs.py."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder" / "strip_outputs.py"
spec = importlib.util.spec_from_file_location("strip_outputs", SCRIPT)
strip_outputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(strip_outputs)


def _level(outputs):
    return {
        "run": {"run_id": "r", "target": "vllm"},
        "summary": {"rate": 4.0, "succeeded": len(outputs)},
        "results": [{"example_index": i, "ttft_s": 0.2, "output": o} for i, o in enumerate(outputs)],
    }


def test_copies_everything_and_drops_only_the_generated_text(tmp_path):
    src = tmp_path / "run"
    (src / "vllm").mkdir(parents=True)
    (src / "vllm" / "rate-4.json").write_text(json.dumps(_level(["```python\nx = 1\n```", None])))
    (src / "vllm" / "concurrency-16.json").write_text(json.dumps(_level(["y = 2"])))
    (src / "vllm" / "summary.csv").write_text("rate,succeeded\n4.0,2\n")
    (src / "validation.md").write_text("## Validation\n")
    out = tmp_path / "repo" / "run"

    assert strip_outputs.main([str(src), str(out)]) == 0

    level = json.loads((out / "vllm" / "rate-4.json").read_text())
    assert [r["output"] for r in level["results"]] == [None, None]
    assert [r["ttft_s"] for r in level["results"]] == [0.2, 0.2]  # measurements kept
    assert level["summary"] == {"rate": 4.0, "succeeded": 2}
    assert level["run"]["outputs"] == strip_outputs.NOTE
    assert json.loads((out / "vllm" / "concurrency-16.json").read_text())["results"][0]["output"] is None
    assert (out / "vllm" / "summary.csv").read_text() == "rate,succeeded\n4.0,2\n"
    assert (out / "validation.md").read_text() == "## Validation\n"
    # The source is untouched.
    assert json.loads((src / "vllm" / "rate-4.json").read_text())["results"][0]["output"].startswith("```")


def test_counts_removed_outputs(tmp_path):
    src = tmp_path / "run"
    src.mkdir()
    (src / "rate-3.json").write_text(json.dumps(_level(["a", "b", None])))
    assert strip_outputs.strip(src, tmp_path / "out") == 2


def test_refuses_to_write_into_the_results_folder(tmp_path):
    src = tmp_path / "run"
    src.mkdir()
    assert strip_outputs.main([str(src), str(src / "copy")]) == 2
    assert strip_outputs.main([str(src), str(src)]) == 2
    assert strip_outputs.main([str(tmp_path / "missing"), str(tmp_path / "out")]) == 2
