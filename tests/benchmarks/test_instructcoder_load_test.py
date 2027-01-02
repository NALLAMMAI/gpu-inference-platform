"""Tests for benchmarks/instructcoder/load_test.py against the fake vLLM server.

They check that the script runs end to end, keeps levels apart in vLLM's prefix
cache, and pushes per-level summaries in a format a Pushgateway accepts. They say
nothing about real latency or throughput.
"""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, Request

SCRIPT = Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder" / "load_test.py"
EXAMPLES = [
    {"instruction": f"Rename variable x to y ({i}).", "input": f"x = {i}\nprint(x)", "output": ""}
    for i in range(3)
]


def _load_script():
    spec = importlib.util.spec_from_file_location("instructcoder_load_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up while it loads
    spec.loader.exec_module(module)
    return module


def _fake_pushgateway(received: list):
    app = FastAPI()

    @app.put("/metrics/{path:path}")
    async def put(path: str, request: Request):
        received.append((path, (await request.body()).decode()))
        return {}

    return app


def _args(load_test, tmp_path, *extra):
    data = tmp_path / "valid.json"
    data.write_text(json.dumps(EXAMPLES))
    return load_test.parse_args(
        ["--data-cache", str(data), "--out", str(tmp_path / "out"), "--warmup", "1", *extra]
    )


def test_every_level_gets_its_own_cache_salt(tmp_path):
    load_test = _load_script()
    args = _args(load_test, tmp_path)
    body = load_test.build_body("m", EXAMPLES[0], args, "run-vllm-ab12-c4")
    assert body["cache_salt"] == "run-vllm-ab12-c4"
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}
    assert "cache_salt" not in load_test.build_body("m", EXAMPLES[0], args, None)


def test_run_writes_results_and_pushes_each_level(tmp_path, fake_vllm_server, fast_vllm, serve):
    load_test = _load_script()
    received = []
    pushgateway = serve(_fake_pushgateway(received))
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--concurrency", "1,2",
        "--num-requests", "3",
        "--max-tokens", "8",
        "--target", "vllm",
        "--run-id", "test-run",
        "--pushgateway", pushgateway.url,
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0

    out = tmp_path / "out"
    levels = [json.loads((out / f"concurrency-{c}.json").read_text()) for c in (1, 2)]
    assert [r["summary"]["succeeded"] for r in levels] == [3, 3]
    salts = {r["run"]["cache_salt"] for r in levels}
    assert len(salts) == 2 and all(s.startswith("test-run-vllm-") for s in salts)
    assert (out / "summary.csv").read_text().startswith("concurrency,")
    assert all(r["run"]["vllm_settings"] is None for r in levels)

    # One push per finished level; each replaces the group with every level so far.
    assert [path for path, _ in received] == ["job/instructcoder_benchmark/run_id/test-run/target/vllm"] * 2
    last = received[-1][1]
    assert "# TYPE instructcoder_output_tokens_per_s gauge" in last
    assert 'instructcoder_succeeded{concurrency="1"} 3' in last
    assert 'instructcoder_succeeded{concurrency="2"} 3' in last
    assert "finish_reasons" not in last


def test_metrics_text_keeps_a_field_missing_at_one_level(tmp_path):
    load_test = _load_script()
    text = load_test.metrics_text(
        [
            {"concurrency": 1, "tpot_ms_mean": None, "finish_reasons": {}},
            {"concurrency": 2, "tpot_ms_mean": 51.5, "finish_reasons": {}},
        ]
    )
    assert (
        text == '# TYPE instructcoder_tpot_ms_mean gauge\ninstructcoder_tpot_ms_mean{concurrency="2"} 51.5\n'
    )


def test_failed_push_does_not_fail_the_run(tmp_path, fake_vllm_server, fast_vllm, unused_url, capsys):
    load_test = _load_script()
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--concurrency", "1",
        "--num-requests", "1",
        "--max-tokens", "4",
        "--pushgateway", unused_url,
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0
    assert "warning: push to" in capsys.readouterr().err


def _result(load_test, sent_s, latency_s, ttft_s=0.1, tokens=11, ok=True):
    return load_test.Result(
        0, ok, 200 if ok else 500, None, ttft_s, latency_s, 10, tokens, "stop", sent_s=sent_s
    )


def test_steady_leaves_out_the_opening_burst_and_the_drain(tmp_path):
    load_test = _load_script()
    # Closed loop, concurrency 2: two requests start together, then one starts as each finishes.
    results = [
        _result(load_test, 0.0, 1.0),  # opening burst
        _result(load_test, 0.0, 2.0),  # opening burst
        _result(load_test, 1.0, 1.5),  # steady: sent after the burst, done (2.5) before the last send (3.0)
        _result(load_test, 2.0, 1.0),  # steady: done at 3.0, exactly at the last send
        _result(load_test, 2.5, 2.0),  # drain: still running after the last send
        _result(load_test, 3.0, 1.0),  # drain: the last request sent
    ]
    ramp = load_test.closed_loop_ramp(results, 2)
    assert ramp == 1.0
    assert [r.sent_s for r in load_test.steady(results, ramp)] == [1.0, 2.0]

    summary = load_test.summarize(("concurrency", 2), results, wall_s=4.0, ramp_s=ramp)
    assert summary["concurrency"] == 2
    assert summary["steady_requests"] == 2
    assert summary["steady_latency_s_p95"] == 1.5
    # (latency - ttft) / (tokens - 1) = (1.5 - 0.1) / 10 s and (1.0 - 0.1) / 10 s
    assert summary["steady_tpot_ms_p95"] == 140.0
    assert summary["max_in_flight"] == 2


def test_steady_is_empty_when_the_level_is_too_short(tmp_path):
    load_test = _load_script()
    results = [_result(load_test, 0.0, 1.0), _result(load_test, 0.0, 1.0)]
    ramp = load_test.closed_loop_ramp(results, 2)
    summary = load_test.summarize(("concurrency", 2), results, wall_s=1.0, ramp_s=ramp)
    assert summary["steady_requests"] == 0
    assert summary["steady_ttft_ms_p95"] is None


def test_arrival_times_are_poisson_and_repeatable():
    load_test = _load_script()
    times = load_test.arrival_times(4000, 4.0, seed=0)
    assert times == load_test.arrival_times(4000, 4.0, seed=0)
    assert times != load_test.arrival_times(4000, 4.0, seed=1)
    assert times[0] == 0.0 and times == sorted(times)
    gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
    assert abs(sum(gaps) / len(gaps) - 0.25) < 0.02  # mean gap is 1 / rate
    assert len(set(round(g, 6) for g in gaps)) > 3000  # random, not evenly spaced


def test_rate_mode_writes_rate_files_and_pushes_rate_labels(tmp_path, fake_vllm_server, fast_vllm, serve):
    load_test = _load_script()
    received = []
    pushgateway = serve(_fake_pushgateway(received))
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--rate", "50,100",
        "--num-requests", "6",
        "--max-tokens", "8",
        "--ramp-s", "0",
        "--target", "vllm",
        "--run-id", "test-run",
        "--pushgateway", pushgateway.url,
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0

    out = tmp_path / "out"
    levels = [json.loads((out / f"rate-{r}.json").read_text()) for r in ("50", "100")]
    assert [r["summary"]["rate"] for r in levels] == [50.0, 100.0]
    assert all(r["summary"]["succeeded"] == 6 for r in levels)
    sent = [res["sent_s"] for res in levels[0]["results"]]
    assert sent == sorted(sent) and sent[-1] > 0
    assert (out / "summary.csv").read_text().startswith("rate,")
    last = received[-1][1]
    assert 'instructcoder_succeeded{rate="50"} 6' in last
    assert 'instructcoder_succeeded{rate="100"} 6' in last
    assert "concurrency=" not in last


def test_settings_name_is_recorded_and_pushed_as_a_label(tmp_path, fake_vllm_server, fast_vllm, serve):
    load_test = _load_script()
    received = []
    pushgateway = serve(_fake_pushgateway(received))
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--concurrency", "1",
        "--num-requests", "2",
        "--max-tokens", "8",
        "--target", "vllm",
        "--run-id", "test-run",
        "--settings", "spec-ngram-k3",
        "--pushgateway", pushgateway.url,
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0

    record = json.loads((tmp_path / "out" / "concurrency-1.json").read_text())
    assert record["run"]["vllm_settings"] == "spec-ngram-k3"
    assert [path for path, _ in received] == [
        "job/instructcoder_benchmark/run_id/test-run/target/vllm/settings/spec-ngram-k3"
    ]


def test_settings_name_must_be_a_label(tmp_path):
    load_test = _load_script()
    for bad in ("", "k3/../x", "a b"):
        with pytest.raises(SystemExit):
            _args(load_test, tmp_path, "--settings", bad)


def test_rate_must_be_positive_numbers(tmp_path, capsys):
    load_test = _load_script()
    for bad in ("0", "fast", "2,-1"):
        with pytest.raises(SystemExit):
            _args(load_test, tmp_path, "--rate", bad)


def test_sample_covers_every_request_in_a_long_level(tmp_path, fake_vllm_server, fast_vllm):
    load_test = _load_script()
    data = tmp_path / "valid.json"
    data.write_text(json.dumps([{**EXAMPLES[0], "instruction": f"Edit {i}."} for i in range(20)]))
    args = load_test.parse_args(
        [
            "--data-cache", str(data),
            "--out", str(tmp_path / "out"),
            "--warmup", "0",
            "--url", fake_vllm_server.url,
            "--concurrency", "4",
            "--num-requests", "12",
            "--sample-size", "5",
            "--max-tokens", "4",
        ]
    )  # fmt: skip
    assert asyncio.run(load_test.main_async(args)) == 0
    results = json.loads((tmp_path / "out" / "concurrency-4.json").read_text())["results"]
    assert len({r["example_index"] for r in results}) == 12


def test_duration_sets_requests_per_rate_level(tmp_path, fake_vllm_server, fast_vllm):
    load_test = _load_script()
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--rate", "20,40",
        "--duration-s", "0.2",
        "--max-tokens", "4",
    )  # fmt: skip
    assert asyncio.run(load_test.main_async(args)) == 0
    out = tmp_path / "out"
    assert [json.loads((out / f"rate-{r}.json").read_text())["summary"]["requests"] for r in (20, 40)] == [
        4,
        8,
    ]


def test_steady_in_flight_mean_follows_littles_law():
    load_test = _load_script()
    # One request sent every 0.5 s, each taking 2 s: 2 req/s x 2 s = 4 in flight on average.
    results = [_result(load_test, k * 0.5, 2.0) for k in range(100)]
    summary = load_test.summarize(("rate", 2.0), results, wall_s=51.5, ramp_s=5.0)
    assert summary["steady_in_flight_mean"] == 4.0
    assert summary["max_in_flight"] == 4


SSE = (
    'data: {"choices": [{"delta": {"content": "y = 1"}, "finish_reason": null}]}\n\n'
    'data: {"choices": [{"delta": {}, "finish_reason": "stop"}], '
    '"usage": {"prompt_tokens": 5, "completion_tokens": 3}}\n\n'
    "data: [DONE]\n\n"
)


def _send_with_failures(load_test, tmp_path, failures: list[Exception]):
    """Run one_request against a transport that raises each failure in turn, then answers."""
    calls = []

    def handler(request):
        calls.append(request)
        if failures:
            raise failures.pop(0)
        return httpx.Response(200, text=SSE, headers={"content-type": "text/event-stream"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await load_test.one_request(
                client, "http://vllm", "m", 0, EXAMPLES[0], _args(load_test, tmp_path), None
            )

    return asyncio.run(go()), calls


def test_request_is_sent_again_once_after_a_connection_drops_before_any_response(tmp_path):
    load_test = _load_script()
    result, calls = _send_with_failures(load_test, tmp_path, [httpx.ReadError("closed")])
    assert result.ok and result.retries == 1 and result.completion_tokens == 3
    assert len(calls) == 2


def test_a_second_drop_fails_the_request_and_records_the_retry(tmp_path):
    load_test = _load_script()
    result, calls = _send_with_failures(
        load_test, tmp_path, [httpx.ReadError("closed"), httpx.RemoteProtocolError("closed")]
    )
    assert not result.ok and result.retries == 1
    assert result.error.startswith("RemoteProtocolError")
    assert len(calls) == 2


def test_a_timeout_is_not_sent_again(tmp_path):
    load_test = _load_script()
    result, calls = _send_with_failures(load_test, tmp_path, [httpx.ReadTimeout("slow")])
    assert not result.ok and result.retries == 0 and len(calls) == 1


def test_summary_counts_retried_requests(tmp_path):
    load_test = _load_script()
    results = [
        load_test.Result(i, True, 200, None, 0.1, 1.0, 5, 3, "stop", retries=r, sent_s=i * 0.1)
        for i, r in enumerate([0, 1, 0, 1])
    ]
    assert load_test.summarize(("rate", 4.0), results, 2.0, 0)["retried"] == 2


def test_breaks_slo_on_a_slow_p95_a_failure_or_no_steady_requests():
    load_test = _load_script()
    ok = {"failed": 0, "steady_ttft_ms_p95": 300.0, "steady_tpot_ms_p95": 60.0}
    assert not load_test.breaks_slo(ok, 1000, 100)
    assert load_test.breaks_slo({**ok, "steady_tpot_ms_p95": 100.1}, 1000, 100)
    assert load_test.breaks_slo({**ok, "steady_ttft_ms_p95": 1000.1}, 1000, 100)
    assert load_test.breaks_slo({**ok, "failed": 1}, 1000, 100)
    assert load_test.breaks_slo({**ok, "steady_tpot_ms_p95": None}, 1000, 100)


def test_stops_after_the_given_number_of_broken_levels(tmp_path, fake_vllm_server, fast_vllm, capsys):
    load_test = _load_script()
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--rate", "50,100,150,200",
        "--num-requests", "4",
        "--max-tokens", "8",
        "--ramp-s", "0",
        "--slo-tpot-ms", "0",
        "--stop-after-breaks", "2",
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0

    out = tmp_path / "out"
    assert sorted(p.name for p in out.glob("rate-*.json")) == ["rate-100.json", "rate-50.json"]
    assert len((out / "summary.csv").read_text().splitlines()) == 3  # header + 2 levels
    assert json.loads((out / "rate-50.json").read_text())["run"]["stop_after_breaks"] == 2
    assert "skipped [150.0, 200.0]" in capsys.readouterr().out


def test_every_level_runs_without_stop_after_breaks(tmp_path, fake_vllm_server, fast_vllm):
    load_test = _load_script()
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--rate", "50,100,150",
        "--num-requests", "4",
        "--max-tokens", "8",
        "--ramp-s", "0",
        "--slo-tpot-ms", "0",
    )  # fmt: skip

    assert asyncio.run(load_test.main_async(args)) == 0
    assert len(list((tmp_path / "out").glob("rate-*.json"))) == 3


CODE = "def f(x):\n    y = x  \n    return y\n\nprint(f(1))\n"


def _block(search, replace):
    return f"<<<<<<< SEARCH\n{search}=======\n{replace}>>>>>>> REPLACE\n"


def test_search_replace_blocks_are_applied_in_order():
    load_test = _load_script()
    reply = "Here are the changes:\n" + _block("    y = x\n", "    y = x * 2\n") + _block("print(f(1))\n", "")
    # Trailing whitespace in the code ("y = x  ") doesn't stop a match; an empty REPLACE deletes.
    assert load_test.apply_search_replace(CODE, reply) == "def f(x):\n    y = x * 2\n    return y\n\n"


def test_search_replace_inside_a_code_fence_and_adding_lines():
    load_test = _load_script()
    reply = "```\n" + _block("    return y\n", "    y += 1\n    return y\n") + "```"
    assert load_test.apply_search_replace(CODE, reply) == (
        "def f(x):\n    y = x  \n    y += 1\n    return y\n\nprint(f(1))\n"
    )


def test_search_replace_fails_when_search_is_missing_repeated_empty_or_absent():
    load_test = _load_script()
    assert load_test.apply_search_replace(CODE, _block("    z = 1\n", "")) is None  # not in the code
    assert load_test.apply_search_replace("a\nb\na\n", _block("a\n", "c\n")) is None  # matches twice
    assert load_test.apply_search_replace(CODE, _block("\n", "x = 1\n")) is None  # only blank lines
    assert load_test.apply_search_replace(CODE, "```python\nprint(2)\n```") is None  # no block
    assert load_test.parse_search_replace(None) == []


def test_search_replace_accepts_search_with_the_indentation_dropped():
    load_test = _load_script()
    code = "class A:\n    def f(self):\n        x = 1\n\n        return x\n"
    # The model wrote the method's body from column 0; the same 8 spaces go on REPLACE.
    reply = _block("x = 1\n\nreturn x\n", "x = 2\n\nreturn x + 1\n")
    assert load_test.apply_search_replace(code, reply) == (
        "class A:\n    def f(self):\n        x = 2\n\n        return x + 1\n"
    )
    # An exact match is still preferred, and REPLACE keeps its own indentation then.
    exact = load_test.apply_search_replace(code, _block("        x = 1\n", "        x = 3\n"))
    assert exact == "class A:\n    def f(self):\n        x = 3\n\n        return x\n"


def test_search_replace_indentation_fallback_needs_one_uniform_match():
    load_test = _load_script()
    two = "def f():\n    y = 1\ndef g():\n    y = 1\n"
    assert load_test.apply_search_replace(two, _block("y = 1\n", "y = 2\n")) is None  # two places
    code = "def f():\n    a = 1\n        b = 2\n"
    # Lines shifted by different amounts are not one uniform offset.
    assert load_test.apply_search_replace(code, _block("a = 1\nb = 2\n", "c = 3\n")) is None
    assert load_test.apply_search_replace(code, _block("= 1\n", "= 2\n")) is None  # not a whole line


def test_output_format_picks_the_prompt_and_is_recorded(tmp_path, fake_vllm_server, fast_vllm):
    load_test = _load_script()
    whole = load_test.build_messages(EXAMPLES[0])
    diff = load_test.build_messages(EXAMPLES[0], "search-replace")
    assert "complete edited code" in whole[0]["content"]
    assert "SEARCH/REPLACE" in diff[0]["content"]
    # A worked example as an earlier turn, then the request with a reminder at the end.
    assert [m["role"] for m in diff] == ["system", "user", "assistant", "user"]
    assert diff[3]["content"].startswith(whole[1]["content"])
    assert diff[3]["content"].endswith("not the whole code.")
    shown, reply = load_test.SEARCH_REPLACE_EXAMPLE
    assert load_test.apply_search_replace(shown["input"], reply) == (
        'def area(width, height):\n    """Return the area of a width x height rectangle."""\n'
        "    return width * height\n\nprint(area(2, 3))\n"
    )
    args = _args(
        load_test,
        tmp_path,
        "--url", fake_vllm_server.url,
        "--concurrency", "1",
        "--num-requests", "2",
        "--max-tokens", "4",
        "--output-format", "search-replace",
    )  # fmt: skip
    assert asyncio.run(load_test.main_async(args)) == 0
    record = json.loads((tmp_path / "out" / "concurrency-1.json").read_text())
    assert record["run"]["output_format"] == "search-replace"


# --- --profile: a rate that changes over time ---


def test_profile_arrivals_follow_the_rate_line():
    load_test = _load_script()
    points = load_test.parse_profile("0:5,50:15,60:15")
    assert points == [(0, 5), (3000, 15), (3600, 15)]
    times = load_test.profile_arrival_times(points, seed=0)
    assert times == sorted(times) == load_test.profile_arrival_times(points, seed=0)
    assert times[-1] < 3600

    def per_s(start, end):
        return sum(start <= t < end for t in times) / (end - start)

    # 10 minutes each; the planned averages are 6, 14 and 15 requests/s.
    assert per_s(0, 600) == pytest.approx(6, rel=0.05)
    assert per_s(2400, 3000) == pytest.approx(14, rel=0.05)
    assert per_s(3000, 3600) == pytest.approx(15, rel=0.05)


def test_profile_with_sudden_changes():
    load_test = _load_script()
    points = load_test.parse_profile("0:5,10:5,10:15,20:15,20:5,30:5")
    times = load_test.profile_arrival_times(points, seed=1)
    counts = [sum(a <= t < a + 600 for t in times) for a in (0, 600, 1200)]
    assert counts == [pytest.approx(n, rel=0.07) for n in (3000, 9000, 3000)]
    assert [load_test.profile_rate(points, t) for t in (0, 599, 600, 1199, 1200, 1800)] == [
        5,
        5,
        15,
        15,
        5,
        5,
    ]


@pytest.mark.parametrize(
    "bad", ["5", "1:5,2:6", "0:5", "0:5,10:0", "0:5,20:6,10:7", "0:5,ten:6", "0:5,nan:6"]
)
def test_bad_profiles_are_rejected(tmp_path, capsys, bad):
    load_test = _load_script()
    with pytest.raises(SystemExit):
        _args(load_test, tmp_path, "--profile", bad)
    assert "--profile must be" in capsys.readouterr().err


def test_timeline_reports_each_minute_by_when_requests_were_sent():
    load_test = _load_script()
    points = [(0.0, 1.0), (120.0, 1.0)]
    # The first minute is fast. One request of the second minute waits 5 s for its first token.
    results = [_result(load_test, t, 1.0) for t in range(0, 60, 10)]
    results += [_result(load_test, 70, 6.0, ttft_s=5.0), _result(load_test, 110, 20.0, ok=False)]
    rows = load_test.timeline(results, points, 0.0, 1000, 1000)
    assert [(r["minute"], r["requests"], r["failed"], r["meets_slo"]) for r in rows] == [
        (0.0, 6, 0, True),
        (1.0, 2, 1, False),
    ]
    assert rows[1]["time_utc"] == "1970-01-01T00:01:00Z"
    assert rows[1]["ttft_ms_p95"] == 5000
    # 6 s of one request and 10 s of the other fall inside the second minute.
    assert rows[1]["in_flight_mean"] == round(16 / 60, 1)


def test_profile_run_writes_results_the_validator_and_stripper_read(tmp_path, fake_vllm_server, fast_vllm):
    load_test = _load_script()
    args = _args(
        load_test,
        tmp_path,
        "--url",
        fake_vllm_server.url,
        "--profile",
        "0:20,0.05:60",
        "--ramp-s",
        "0",
        "--save-outputs",
    )
    assert asyncio.run(load_test.main_async(args)) == 0
    record = json.loads((tmp_path / "out" / "profile.json").read_text())
    assert record["summary"]["profile"] == "0:20,0.05:60"
    assert record["run"]["cache_salt"].endswith("-profile")
    assert record["summary"]["requests"] == len(record["results"]) > 60
    assert (tmp_path / "out" / "timeline.csv").read_text().count("\n") == 2

    sys.path.insert(0, str(SCRIPT.parent))
    import strip_outputs
    import validate

    assert strip_outputs.strip(tmp_path / "out", tmp_path / "repo") == len(record["results"])
    (level,) = validate.load_levels(tmp_path / "repo")
    assert level.label == "profile=0:20,0.05:60"
    checks = {c.name: c.status for c in validate.measurement_checks(level)}
    assert checks["requests succeeded"] == checks["client sent on time"] == "PASS"
    assert "requests did not pile up" not in checks
