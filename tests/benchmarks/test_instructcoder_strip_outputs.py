"""Tests for benchmarks/instructcoder/strip_outputs.py."""

import gzip
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder" / "strip_outputs.py"
spec = importlib.util.spec_from_file_location("strip_outputs", SCRIPT)
strip_outputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(strip_outputs)


def _read_gz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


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
    (src / "validation-scores.csv").write_text("target,level\nvllm,rate=4\n")
    out = tmp_path / "repo" / "run"

    assert strip_outputs.main([str(src), str(out)]) == 0

    # Per-request files are written compressed, and only the compressed copy.
    assert not (out / "vllm" / "rate-4.json").exists()
    assert not (out / "validation-scores.csv").exists()
    assert gzip.decompress((out / "validation-scores.csv.gz").read_bytes()) == b"target,level\nvllm,rate=4\n"
    level = _read_gz(out / "vllm" / "rate-4.json.gz")
    assert [r["output"] for r in level["results"]] == [None, None]
    assert [r["ttft_s"] for r in level["results"]] == [0.2, 0.2]  # measurements kept
    assert level["summary"] == {"rate": 4.0, "succeeded": 2}
    assert level["run"]["outputs"] == strip_outputs.NOTE
    assert _read_gz(out / "vllm" / "concurrency-16.json.gz")["results"][0]["output"] is None
    assert (out / "vllm" / "summary.csv").read_text() == "rate,succeeded\n4.0,2\n"
    assert (out / "validation.md").read_text() == "## Validation\n"
    # The source is untouched.
    assert json.loads((src / "vllm" / "rate-4.json").read_text())["results"][0]["output"].startswith("```")


def test_counts_removed_outputs(tmp_path):
    src = tmp_path / "run"
    src.mkdir()
    (src / "rate-3.json").write_text(json.dumps(_level(["a", "b", None])))
    assert strip_outputs.strip(src, tmp_path / "out") == 2


def test_compressed_input_and_repeat_runs_give_identical_bytes(tmp_path):
    src = tmp_path / "run"
    src.mkdir()
    (src / "rate-3.json.gz").write_bytes(gzip.compress(json.dumps(_level(["a"])).encode()))
    strip_outputs.strip(src, tmp_path / "a")
    strip_outputs.strip(src, tmp_path / "b")
    first = (tmp_path / "a" / "rate-3.json.gz").read_bytes()
    assert first == (tmp_path / "b" / "rate-3.json.gz").read_bytes()
    assert _read_gz(tmp_path / "a" / "rate-3.json.gz")["results"][0]["output"] is None


def test_refuses_to_write_into_the_results_folder(tmp_path):
    src = tmp_path / "run"
    src.mkdir()
    assert strip_outputs.main([str(src), str(src / "copy")]) == 2
    assert strip_outputs.main([str(src), str(src)]) == 2
    assert strip_outputs.main([str(tmp_path / "missing"), str(tmp_path / "out")]) == 2
