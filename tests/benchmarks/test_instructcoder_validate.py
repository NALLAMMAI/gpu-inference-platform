"""Tests for benchmarks/instructcoder/validate.py on hand-built results, a fake Prometheus
and a real (tiny) load-test run against the fake vLLM."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

from fastapi import FastAPI, Request

ROOT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


load_test = _load("load_test")
validate = _load("validate")

GOOD = "```python\ndef add(a, b):\n    return a + b\n```"
BROKEN = "```python\ndef add(a, b)\n    return a +\n```"


def _results(n=200, rate=4.0, lag=0.0, latency=1.0, ttft=0.2, outputs=None):
    """n requests sent every 1/rate s (plus lag), each taking `latency` s with 11 tokens."""
    out = []
    for k in range(n):
        planned = k / rate
        out.append(
            load_test.Result(
                example_index=k,
                ok=True,
                status=200,
                error=None,
                ttft_s=ttft,
                latency_s=latency,
                prompt_tokens=100,
                completion_tokens=11,
                finish_reason="stop",
                output=outputs[k] if outputs else None,
                sent_s=planned + lag,
                planned_s=planned,
            )
        )
    return out


def _level(results, rate=4.0, started_at=1_000_000.0, ramp_s=5.0, target="vllm"):
    wall = max(r.sent_s + r.latency_s for r in results)
    summary = load_test.summarize(("rate", rate), results, wall, ramp_s)
    run = {"target": target, "started_at": started_at}
    return validate.Level(target, f"rate={rate:g}", rate, run, summary, results)


def _by_name(checks):
    return {c.name: c for c in checks}


def test_measurement_checks_pass_for_an_on_time_steady_run():
    checks = _by_name(validate.measurement_checks(_level(_results())))
    assert {name: c.status for name, c in checks.items()} == {
        "requests succeeded": "PASS",
        "answers cut off at max_tokens": "PASS",
        "steady sample size": "PASS",
        "client sent on time": "PASS",
        "requests did not pile up": "PASS",
    }


def test_late_sender_fails():
    checks = _by_name(validate.measurement_checks(_level(_results(lag=0.3))))
    assert checks["client sent on time"].status == "FAIL"
    assert "300.0 ms" in checks["client sent on time"].detail


def test_growing_latency_is_noted_as_pile_up():
    results = _results()
    for k, r in enumerate(results):
        r.latency_s = 0.5 + k * 0.05  # each request waits longer than the last: a queue
    checks = _by_name(validate.measurement_checks(_level(results)))
    assert checks["requests did not pile up"].status == "NOTE"


def test_short_level_fails_the_sample_size_check():
    checks = _by_name(validate.measurement_checks(_level(_results(n=40))))
    assert checks["steady sample size"].status == "FAIL"


def test_short_concurrency_level_is_only_a_note():
    lv = _level(_results(n=40))
    lv = validate.Level(lv.target, "concurrency=1", 1, lv.run, lv.summary, lv.results)
    checks = _by_name(validate.measurement_checks(lv))
    assert checks["steady sample size"].status == "NOTE"


def _fake_prometheus(values: dict, seen: list):
    """Answers each query with the value of the first key it contains, or no data."""
    app = FastAPI()

    @app.get("/api/v1/query")
    async def query(request: Request):
        q = request.query_params["query"]
        seen.append((q, float(request.query_params["time"])))
        value = next((v for k, v in values.items() if k in q), None)
        result = [] if value is None else [{"value": [0, str(value)]}]
        return {"status": "success", "data": {"resultType": "vector", "result": result}}

    return app


def test_server_checks_agree_and_disagree(serve):
    import httpx

    # 600 requests at 4 req/s: a 145 s steady window, long enough for Prometheus.
    # Client: TTFT 200 ms, 80 ms per token, 4 req/s x 1 s = 4 in flight.
    level = _level(_results(n=600))
    seen, answers = [], []
    good = serve(_fake_prometheus({"time_to_first": 0.19, "per_output": 0.081, "num_requests": 4.1}, seen))
    with httpx.Client() as client:
        checks = _by_name(validate.server_checks(level, client, good.url, answers))
    assert {c.status for c in checks.values()} == {"PASS"}
    # Every answer is kept, with its query and window, for checking later.
    # The last query finds no speculative-decoding data: it was off, so no check for it.
    assert [a["value"] for a in answers] == [0.19, 0.081, 4.1, None]
    assert {a["level"] for a in answers} == {"rate=4"}
    assert answers[0]["window_end"] == level.run["started_at"] + level.summary["steady_to_s"]
    assert "time_to_first_token" in answers[0]["query"]
    # Queried at the end of the steady window, over its length.
    s = level.summary
    assert seen[0][1] == level.run["started_at"] + s["steady_to_s"]
    assert f"[{round(s['steady_to_s'] - s['steady_from_s'])}s]" in seen[0][0]

    bad = serve(_fake_prometheus({"time_to_first": 0.5, "per_output": 0.05, "num_requests": 9.0}, []))
    with httpx.Client() as client:
        checks = _by_name(validate.server_checks(level, client, bad.url))
    # Client TTFT below the server's, TPOT 60% off, and half the requests in flight: all wrong.
    assert {c.status for c in checks.values()} == {"FAIL"}


SERVER_AGREES = {"time_to_first": 0.19, "per_output": 0.081, "num_requests": 4.1}


def test_speculative_decoding_is_a_note_with_acceptance(serve):
    import httpx

    level = _level(_results(n=600))
    # 10,000 tokens guessed in 4,000 guesses, 6,000 accepted, 15,000 output tokens.
    spec = {"draft_tokens": 10000, "accepted_tokens": 6000, "num_drafts": 4000, "generation_tokens": 15000}
    prom = serve(_fake_prometheus({**SERVER_AGREES, **spec}, []))
    with httpx.Client() as client:
        checks = _by_name(validate.server_checks(level, client, prom.url))
    note = checks["speculative decoding"]
    assert note.status == "NOTE"
    assert note.detail == (
        "60% of guessed tokens accepted; 1.50 tokens accepted per guess; "
        "40% of output tokens came from guesses"
    )


def test_speculative_decoding_on_with_no_guesses(serve):
    import httpx

    level = _level(_results(n=600))
    prom = serve(_fake_prometheus({**SERVER_AGREES, "draft_tokens": 0}, []))
    with httpx.Client() as client:
        checks = _by_name(validate.server_checks(level, client, prom.url))
    assert checks["speculative decoding"].detail == "on, but no tokens were guessed"


def test_server_checks_skip_a_run_without_a_start_time():
    level = _level(_results())
    level.run.pop("started_at")
    assert [c.status for c in validate.server_checks(level, None, "http://unused")] == ["SKIP"]


def test_output_checks_catch_broken_code_under_load():
    n = 10
    low = _level(_results(n=n, rate=2.0, outputs=[GOOD] * n), rate=2.0)
    high = _level(_results(n=n, rate=5.0, outputs=[BROKEN] * 5 + [GOOD] * 5), rate=5.0)
    examples = [{"output": "def add(a, b):\n    return a + b\n"}] * n
    checks = validate.output_checks([low, high], validate.output_scores([low, high], examples))
    by = {(c.level, c.name): c for c in checks}
    assert by[("rate=2", "outputs vs rate=2")].status == "PASS"
    assert "parses 100%" in by[("rate=2", "outputs vs rate=2")].detail
    assert by[("rate=5", "outputs vs rate=2")].status == "FAIL"  # parse rate fell from 100% to 50%
    same = by[("rate=5", "same edit as rate=2")]
    assert same.status == "PASS" and "identical 50%" in same.detail  # broken edits are still similar


def test_output_checks_skip_without_outputs():
    level = _level(_results())
    assert [c.status for c in validate.output_checks([level], validate.output_scores([level], None))] == [
        "SKIP"
    ]


def test_end_to_end_on_a_tiny_rate_run(tmp_path, fake_vllm_server, fast_vllm):
    data = tmp_path / "valid.json"
    data.write_text(
        json.dumps([{"instruction": "Edit.", "input": f"x = {i}", "output": ""} for i in range(8)])
    )
    args = load_test.parse_args(
        [
            "--data-cache", str(data),
            "--out", str(tmp_path / "run" / "vllm"),
            "--url", fake_vllm_server.url,
            "--rate", "40",
            "--num-requests", "8",
            "--max-tokens", "4",
            "--ramp-s", "0",
            "--save-outputs",
            "--target", "vllm",
        ]
    )  # fmt: skip
    assert asyncio.run(load_test.main_async(args)) == 0
    record = json.loads((tmp_path / "run" / "vllm" / "rate-40.json").read_text())
    assert all(r["planned_s"] is not None for r in record["results"])
    assert record["run"]["started_at"] > 0

    report = tmp_path / "validation.md"
    # 8 requests are too few for a p95, so the run is reported as failed.
    scores = tmp_path / "validation-scores.csv"
    args = [
        str(tmp_path / "run"),
        "--data-cache",
        str(data),
        "--out",
        str(report),
        "--save-scores",
        str(scores),
    ]
    assert validate.main(args) == 1
    lines = scores.read_text().splitlines()
    assert lines[0].startswith("target,level,example_index,")
    assert len(lines) == 1 + 8  # header + one row per request
    text = report.read_text()
    assert "| vllm | rate=40 | client sent on time |" in text
    assert "| vllm | rate=40 | steady sample size | FAIL |" in text


def test_a_few_cut_off_answers_are_a_note_and_many_fail():
    def checks(n, cut):
        results = _results(n=n)
        for r in results[:cut]:
            r.finish_reason = "length"
        return _by_name(validate.measurement_checks(_level(results)))["answers cut off at max_tokens"]

    one_in_2000 = checks(2000, 1)
    assert one_in_2000.status == "NOTE"
    assert one_in_2000.detail == "1 cut off (0.05%): example 0"
    assert checks(200, 2).status == "FAIL"  # 1%
    assert checks(2000, 10).status == "NOTE"  # exactly 0.5%
    assert checks(2000, 11).status == "FAIL"


def test_main_saves_the_prometheus_answers(tmp_path, serve):
    from dataclasses import asdict

    level = _level(_results(n=600))
    folder = tmp_path / "run" / "vllm"
    folder.mkdir(parents=True)
    record = {"run": level.run, "summary": level.summary, "results": [asdict(r) for r in level.results]}
    (folder / "rate-4.json").write_text(json.dumps(record))
    prom = serve(_fake_prometheus({"time_to_first": 0.19, "per_output": 0.081, "num_requests": 4.1}, []))
    saved = tmp_path / "validation-prometheus.json"

    validate.main([str(tmp_path / "run"), "--prometheus", prom.url, "--save-prometheus", str(saved)])

    data = json.loads(saved.read_text())
    assert data["prometheus"] == prom.url
    assert [a["value"] for a in data["answers"]] == [0.19, 0.081, 4.1, None]


def test_scores_have_one_row_per_request_and_no_text():
    n = 4
    low = _level(_results(n=n, rate=2.0, outputs=[GOOD] * n), rate=2.0)
    high = _level(_results(n=n, rate=5.0, outputs=[BROKEN, GOOD, GOOD, "no code here"]), rate=5.0)
    rows = validate.output_scores([low, high], [{"output": "def add(a, b):\n    return a + b\n"}] * n)
    assert len(rows) == 2 * n
    assert all("output" not in row for row in rows)
    first_low, first_high, last_high = rows[0], rows[n], rows[-1]
    assert first_low["level"] == "rate=2" and first_low["identical_to_lowest_load"] is None
    assert first_low["parses"] is True and first_low["similarity_to_reference"] == 1.0
    assert first_high["parses"] is False and first_high["identical_to_lowest_load"] is False
    assert 0 < first_high["similarity_to_lowest_load"] < 1
    assert rows[n + 1]["identical_to_lowest_load"] is True
    assert last_high["has_code_block"] is False and last_high["similarity_to_lowest_load"] is None


def test_retried_requests_are_a_note():
    results = _results()
    results[10].retries = 1
    check = _by_name(validate.measurement_checks(_level(results)))["requests sent again"]
    assert check.status == "NOTE" and check.detail.startswith("1 after")


def _write_run(tmp_path):
    """A results folder as the workflow writes it: one subfolder per target."""
    from dataclasses import asdict

    level = _level(_results(n=200))
    folder = tmp_path / "run" / "vllm"
    folder.mkdir(parents=True)
    record = {"run": level.run, "summary": level.summary, "results": [asdict(r) for r in level.results]}
    (folder / "rate-4.json").write_text(json.dumps(record))
    return tmp_path / "run"


def test_report_names_the_vllm_settings_and_other_top_files_are_ignored(tmp_path):
    run = _write_run(tmp_path)
    settings = {
        "name": "spec-ngram-k3",
        "image": "vllm/vllm-openai:v0.11.0",
        "args": ["--model", "m", "--speculative-config", '{"method": "ngram"}'],
        "node": "gke-node-1",
        "machine_type": "g2-standard-4",
        "accelerator": "nvidia-l4",
    }
    (run / "vllm-settings.json").write_text(json.dumps(settings))
    (run / "validation-prometheus.json").write_text("{}")
    out = tmp_path / "validation.md"

    validate.main([str(run), "--no-reference", "--out", str(out)])

    text = out.read_text()
    assert "vLLM settings: **spec-ngram-k3**, image `vllm/vllm-openai:v0.11.0`" in text
    assert "node `gke-node-1` (g2-standard-4, nvidia-l4)" in text
    assert 'vLLM arguments: `--model m --speculative-config {"method": "ngram"}`' in text
    assert "| vllm | rate=4 |" in text  # the level under vllm/ was still found


def test_compressed_level_files_are_read(tmp_path):
    import gzip

    run = _write_run(tmp_path)
    plain = run / "vllm" / "rate-4.json"
    (run / "vllm" / "rate-4.json.gz").write_bytes(gzip.compress(plain.read_bytes()))
    plain.unlink()
    out = tmp_path / "validation.md"

    validate.main([str(run), "--no-reference", "--out", str(out)])

    assert "| vllm | rate=4 | requests succeeded | PASS |" in out.read_text()


def test_report_says_when_settings_were_not_recorded(tmp_path):
    run = _write_run(tmp_path)
    out = tmp_path / "validation.md"

    validate.main([str(run), "--no-reference", "--out", str(out)])

    assert "vLLM settings: not recorded" in out.read_text()


def test_search_replace_replies_are_applied_before_the_output_checks():
    n = 4
    examples = [
        {"input": "def add(a, b):\n    return a - b\n", "output": "def add(a, b):\n    return a + b\n"}
    ] * n
    fix = "<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE"
    miss = "<<<<<<< SEARCH\n    return a * b\n=======\n    return a + b\n>>>>>>> REPLACE"
    low = _level(_results(n=n, outputs=[fix] * n), rate=1.0)
    high = _level(_results(n=n, outputs=[fix, fix, miss, "no blocks"]), rate=2.0)
    for lv in (low, high):
        lv.run["output_format"] = "search-replace"
    rows = validate.output_scores([low, high], examples)
    assert [r["applies"] for r in rows if r["level"] == "rate=2"] == [True, True, False, False]
    assert [r["has_code_block"] for r in rows if r["level"] == "rate=2"] == [True, True, True, False]
    assert rows[0]["similarity_to_reference"] == 1.0 and rows[0]["parses"]
    checks = validate.output_checks([low, high], rows)
    assert "blocks 75%, applies 50%, parses 50%" in checks[1].detail


def test_whole_file_replies_have_no_applies_score():
    n = 2
    level = _level(_results(n=n, outputs=[GOOD] * n))
    rows = validate.output_scores([level], None)
    assert [r["applies"] for r in rows] == [None, None]
