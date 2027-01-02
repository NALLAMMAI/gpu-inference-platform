"""Check that an InstructCoder load-test run measured what it claims, and that the outputs hold up.

    uv run python benchmarks/instructcoder/validate.py benchmarks/instructcoder/results/<run> \\
        [--prometheus http://127.0.0.1:9090] [--out <run>/validation.md]

RESULTS is a folder written by load_test.py (concurrency-N.json / rate-R.json / profile.json files, or the
.json.gz copies strip_outputs.py makes), or a folder of such folders (one per target, as
the benchmark workflow writes them).

Measurement checks, per level:
- every request succeeded;
- answers cut off at max_tokens: none passes, a few (up to 0.5% of the level) is a NOTE
  listing the examples (often one prompt the model loops on, the same at every level),
  more fails (the cap is too low and truncates answers);
- the steady window holds enough requests for a p95;
- with --rate or --profile: the client sent requests on time (it shares CPUs with vLLM, and a late
  sender makes the server look better than it is);
- with --rate: whether requests piled up during the level (a note, not a failure: it
  means the rate is above what the server can sustain).

With --prometheus, over each level's steady window (--save-prometheus keeps the queries and
answers, so they can be checked after the cluster and its Prometheus are gone):
- vLLM's own mean TTFT and time per output token agree with the client's. The client
  should see slightly more (network, the gateway, streaming), never less;
- the average number of requests in flight agrees with vLLM's running + waiting;
- with speculative decoding on, a NOTE with its share of guessed tokens accepted, tokens
  accepted per guess, and share of output tokens that came from guesses.

Output checks, when the run saved the generated text (load_test.py --save-outputs):
- share of replies with a python code block, and share whose code parses. With
  load_test.py --output-format search-replace, the reply's SEARCH/REPLACE blocks are first
  applied to the example's input code (this needs the dataset), and the report also gives
  the share of replies whose blocks applied;
- similarity to InstructCoder's reference edit (a rough signal, not correctness);
- the same request gives (nearly) the same edit at every load level. The levels send
  the same requests at temperature 0, so a change means load affects the output.
--save-scores writes these per request (no generated text), to find the worst edits or
compare runs edit by edit.

The report starts with the vLLM settings the run used, from vllm-settings.json in RESULTS
(the benchmark workflow writes it from the running vLLM pod), or says they weren't recorded.

Prints a Markdown report and exits 1 if any check FAILs.
"""

from __future__ import annotations

import argparse
import ast
import csv
import difflib
import gzip
import json
import re
import statistics
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_test  # noqa: E402

# Thresholds. Loose enough for one noisy run, tight enough to catch a broken one.
MIN_STEADY_REQUESTS = 100
MAX_SEND_LAG_P95_MS = 100.0
PILE_UP_RATIO = 1.5  # second half of the window vs first half, average requests in flight
MAX_CLIENT_OVER_SERVER_TTFT_MS = 150.0
CLIENT_UNDER_SERVER_TOLERANCE = 0.9  # client may read at most 10% below the server
TPOT_TOLERANCE = 0.15
IN_FLIGHT_TOLERANCE = 0.15
MIN_PROMETHEUS_WINDOW_S = 120.0  # Prometheus scrapes every 15 s; shorter windows are too coarse
MAX_PARSE_RATE_DROP = 0.02
MIN_CONSISTENCY = 0.9
MAX_CUT_OFF_SHARE = 0.005
SETTINGS_FILE = "vllm-settings.json"  # written by run-instructcoder-benchmark.yml

CODE_BLOCK = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL)


@dataclass
class Check:
    target: str
    level: str
    name: str
    status: str  # PASS, FAIL, NOTE or SKIP
    detail: str


@dataclass
class Level:
    target: str
    label: str  # e.g. concurrency=16 or rate=3.5
    load: float  # the concurrency or rate, for ordering
    run: dict
    summary: dict
    results: list[load_test.Result]


# Level files are JSON, or gzip-compressed JSON in committed results (strip_outputs.py).
LEVEL_GLOBS = (
    "concurrency-*.json",
    "concurrency-*.json.gz",
    "rate-*.json",
    "rate-*.json.gz",
    "profile.json",
    "profile.json.gz",
)


def level_files(folder: Path) -> list[Path]:
    return [f for pattern in LEVEL_GLOBS for f in sorted(folder.glob(pattern))]


def read_json(path: Path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as f:
            return json.load(f)
    return json.loads(path.read_text())


def load_levels(folder: Path) -> list[Level]:
    levels = []
    for f in level_files(folder):
        record = read_json(f)
        name, value = load_test.level_label(record["summary"])
        results = [load_test.Result(**r) for r in record["results"]]
        levels.append(
            Level(
                record["run"].get("target", folder.name),
                f"{name}={value}",
                # A profile has no single load, and is always the only level of its run.
                0.0 if name == "profile" else float(value),
                record["run"],
                record["summary"],
                results,
            )
        )
    return sorted(levels, key=lambda lv: lv.load)


def find_targets(results_dir: Path) -> list[list[Level]]:
    # Level files here: one target. Otherwise one subfolder per target; other files at the
    # top (vllm-settings.json, validation-prometheus.json) don't count.
    if level_files(results_dir):
        return [load_levels(results_dir)]
    return [lv for d in sorted(p for p in results_dir.iterdir() if p.is_dir()) if (lv := load_levels(d))]


def measurement_checks(lv: Level) -> list[Check]:
    s, out = lv.summary, []

    def add(name: str, status: str, detail: str) -> None:
        out.append(Check(lv.target, lv.label, name, status, detail))

    add(
        "requests succeeded",
        "PASS" if s["failed"] == 0 else "FAIL",
        f"{s['succeeded']}/{s['requests']}",
    )
    if s.get("retried"):
        # load_test.py sends a request once more if its connection failed before any response.
        add("requests sent again", "NOTE", f"{s['retried']} after a connection failed before any response")
    cut = sorted({r.example_index for r in lv.results if r.ok and r.finish_reason == "length"})
    n_cut = sum(1 for r in lv.results if r.ok and r.finish_reason == "length")
    share = n_cut / s["requests"] if s["requests"] else 0.0
    detail = f"{n_cut} cut off ({share:.2%})"
    if cut:
        shown = ", ".join(map(str, cut[:10])) + (", ..." if len(cut) > 10 else "")
        detail += f": example{'s' if len(cut) > 1 else ''} {shown}"
    add(
        "answers cut off at max_tokens",
        "PASS" if n_cut == 0 else "NOTE" if share <= MAX_CUT_OFF_SHARE else "FAIL",
        detail,
    )
    steady_n = s.get("steady_requests")
    if steady_n is None:
        add("steady sample size", "SKIP", "run predates steady_* statistics")
    else:
        # A rate level's SLO verdict rests on its p95, so too few requests fail it. A concurrency
        # level is often kept short on purpose (64 requests at concurrency 1), so it's only a note.
        short = "NOTE" if lv.label.startswith("concurrency=") else "FAIL"
        add(
            "steady sample size",
            "PASS" if steady_n >= MIN_STEADY_REQUESTS else short,
            f"{steady_n} requests (need {MIN_STEADY_REQUESTS} for a usable p95)",
        )
    if not lv.label.startswith("concurrency="):
        lag = s.get("send_lag_ms_p95")
        if lag is None:
            add("client sent on time", "SKIP", "no planned send times recorded")
        else:
            add(
                "client sent on time",
                "PASS" if lag <= MAX_SEND_LAG_P95_MS else "FAIL",
                f"send lag p95 {lag:.1f} ms, max {s['send_lag_ms_max']:.1f} ms",
            )
        start, end = s.get("steady_from_s"), s.get("steady_to_s")
        # With a profile the rate changes on purpose; timeline.csv shows what happened when.
        if start is not None and end is not None and lv.label.startswith("rate="):
            mid = (start + end) / 2
            first = load_test.time_avg_in_flight(lv.results, start, mid)
            second = load_test.time_avg_in_flight(lv.results, mid, end)
            piling = first > 0 and second / first > PILE_UP_RATIO
            add(
                "requests did not pile up",
                "NOTE" if piling else "PASS",
                f"average in flight {first:.1f} in the first half, {second:.1f} in the second"
                + ("; the rate is above what the server sustains" if piling else ""),
            )
    return out


def prometheus_scalar(client: httpx.Client, base: str, query: str, at: float) -> float | None:
    response = client.get(f"{base.rstrip('/')}/api/v1/query", params={"query": query, "time": at})
    response.raise_for_status()
    result = response.json()["data"]["result"]
    if not result:
        return None
    value = float(result[0]["value"][1])
    return None if value != value else value  # NaN when nothing was counted


def server_checks(
    lv: Level, client: httpx.Client, base: str, record: list[dict] | None = None
) -> list[Check]:
    """Compare the client with vLLM's own metrics; append every Prometheus answer to record."""
    s = lv.summary

    def check(name: str, status: str, detail: str) -> Check:
        return Check(lv.target, lv.label, name, status, detail)

    start, end, started_at = s.get("steady_from_s"), s.get("steady_to_s"), lv.run.get("started_at")
    if start is None or end is None or started_at is None:
        return [check("client vs vLLM", "SKIP", "no steady window or start time recorded")]
    window = end - start
    if window < MIN_PROMETHEUS_WINDOW_S:
        return [check("client vs vLLM", "SKIP", f"steady window {window:.0f} s is too short")]
    at, w = started_at + end, f"{round(window)}s"
    job = '{job="learning-vllm"}'

    def ask(name: str, query: str) -> float | None:
        value = prometheus_scalar(client, base, query, at)
        if record is not None:
            record.append(
                {
                    "target": lv.target,
                    "level": lv.label,
                    "metric": name,
                    "window_start": round(started_at + start, 3),
                    "window_end": round(at, 3),
                    "query": query,
                    "value": value,
                }
            )
        return value

    def mean_of(histogram: str) -> float | None:
        return ask(
            f"{histogram} mean (s)",
            f"sum(increase({histogram}_sum{job}[{w}])) / sum(increase({histogram}_count{job}[{w}]))",
        )

    steady = load_test.steady(lv.results, start)
    steady_ok = [r for r in steady if r.ok]
    client_ttft = [r.ttft_s for r in steady_ok if r.ttft_s is not None]
    client_tpot = [t / 1000 for t in map(load_test.tpot_ms, steady_ok) if t is not None]
    out = []

    server_ttft = mean_of("vllm:time_to_first_token_seconds")
    if server_ttft is None or not client_ttft:
        out.append(check("TTFT: client vs vLLM", "SKIP", "no data in the window"))
    else:
        c = statistics.mean(client_ttft)
        ok = c >= server_ttft * CLIENT_UNDER_SERVER_TOLERANCE and (c - server_ttft) * 1000 <= (
            MAX_CLIENT_OVER_SERVER_TTFT_MS
        )
        out.append(
            check(
                "TTFT: client vs vLLM",
                "PASS" if ok else "FAIL",
                f"mean {c * 1000:.0f} ms client, {server_ttft * 1000:.0f} ms vLLM",
            )
        )

    server_tpot = mean_of("vllm:request_time_per_output_token_seconds")
    if server_tpot is None or not client_tpot:
        out.append(check("time per token: client vs vLLM", "SKIP", "no data in the window"))
    else:
        c = statistics.mean(client_tpot)
        ok = abs(c - server_tpot) <= TPOT_TOLERANCE * server_tpot
        out.append(
            check(
                "time per token: client vs vLLM",
                "PASS" if ok else "FAIL",
                f"mean {c * 1000:.1f} ms client, {server_tpot * 1000:.1f} ms vLLM",
            )
        )

    server_in_flight = ask(
        "requests running + waiting, average",
        f"avg_over_time((sum(vllm:num_requests_running{job})"
        f" + sum(vllm:num_requests_waiting{job}))[{w}:15s])",
    )
    if server_in_flight is None:
        out.append(check("requests in flight: client vs vLLM", "SKIP", "no data in the window"))
    else:
        c = load_test.time_avg_in_flight(lv.results, start, end)
        ok = abs(c - server_in_flight) <= IN_FLIGHT_TOLERANCE * max(server_in_flight, 1.0)
        out.append(
            check(
                "requests in flight: client vs vLLM",
                "PASS" if ok else "FAIL",
                f"average {c:.1f} client, {server_in_flight:.1f} vLLM (running + waiting)",
            )
        )

    out += speculative_decoding(ask, check, job, w)
    return out


def speculative_decoding(ask, check, job: str, w: str) -> list[Check]:
    """How well speculative decoding's guesses did, as a NOTE. Nothing when it is off.

    vLLM exports these counters only when speculative decoding is on, so no data means off.
    """

    def total(name: str, metric: str) -> float | None:
        return ask(name, f"sum(increase({metric}{job}[{w}]))")

    guessed = total("speculative tokens guessed", "vllm:spec_decode_num_draft_tokens_total")
    if guessed is None:
        return []
    if guessed == 0:
        return [check("speculative decoding", "NOTE", "on, but no tokens were guessed")]
    accepted = total("speculative tokens accepted", "vllm:spec_decode_num_accepted_tokens_total")
    guesses = total("speculative guesses", "vllm:spec_decode_num_drafts_total")
    output = total("output tokens", "vllm:generation_tokens_total")
    if accepted is None:
        return [check("speculative decoding", "NOTE", "no accepted-token data in the window")]
    parts = [f"{accepted / guessed:.0%} of guessed tokens accepted"]
    if guesses:
        parts.append(f"{accepted / guesses:.2f} tokens accepted per guess")
    if output:
        parts.append(f"{accepted / output:.0%} of output tokens came from guesses")
    return [check("speculative decoding", "NOTE", "; ".join(parts))]


def extract_code(text: str | None) -> str | None:
    if not text:
        return None
    match = CODE_BLOCK.search(text)
    return match.group(1) if match else None


def parses(code: str | None) -> bool:
    if code is None:
        return False
    try:
        # Model code may contain things like "\w" in strings; Python warns about those
        # while parsing. They are not errors, so keep them out of the report's log.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return True


def is_search_replace(lv: Level) -> bool:
    return lv.run.get("output_format") == "search-replace"


def edited_code(lv: Level, r: load_test.Result, examples: list[dict] | None) -> str | None:
    """The edited code a reply gives: its code block, or its SEARCH/REPLACE blocks applied
    to the example's input code. None if there is none, or the blocks don't apply."""
    if not is_search_replace(lv):
        return extract_code(r.output)
    if examples is None:
        return None
    code = load_test.apply_search_replace(examples[r.example_index]["input"], r.output)
    # A code block's text always ends with one newline (the line before the closing ```);
    # end applied code the same way, so the two formats compare equal for the same edit.
    return None if code is None else code.rstrip("\n") + "\n"


def similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def output_scores(levels: list[Level], examples: list[dict] | None, use_reference: bool = True) -> list[dict]:
    """One row per answered request: what the output checks look at, without the generated text.

    Columns: target, level, example_index, finish_reason, completion_tokens, has_code_block
    (with search-replace: has at least one block), applies (search-replace only), parses,
    similarity_to_reference (empty without the dataset), identical_to_lowest_load and
    similarity_to_lowest_load (empty at the lowest load itself, or without a code block in either).
    """
    with_text = [lv for lv in levels if any(r.output for r in lv.results)]
    if not with_text:
        return []
    base = with_text[0]
    base_code = {r.example_index: edited_code(base, r, examples) for r in base.results if r.ok}
    rows = []
    for lv in with_text:
        for r in lv.results:
            if not r.ok:
                continue
            code = edited_code(lv, r, examples)
            if is_search_replace(lv):
                has_block = bool(load_test.parse_search_replace(r.output))
                applies = code is not None
            else:
                has_block, applies = code is not None, None
            ref = examples[r.example_index]["output"] if examples is not None and use_reference else None
            other = base_code.get(r.example_index) if lv is not base else None
            paired = code is not None and other is not None
            rows.append(
                {
                    "target": lv.target,
                    "level": lv.label,
                    "example_index": r.example_index,
                    "finish_reason": r.finish_reason,
                    "completion_tokens": r.completion_tokens,
                    "has_code_block": has_block,
                    "applies": applies,
                    "parses": parses(code),
                    "similarity_to_reference": (
                        round(similarity(code, ref), 4) if code is not None and ref is not None else None
                    ),
                    "identical_to_lowest_load": code == other if paired else None,
                    "similarity_to_lowest_load": round(similarity(code, other), 4) if paired else None,
                }
            )
    return rows


def output_checks(levels: list[Level], rows: list[dict]) -> list[Check]:
    """Per level: code block and parse rates, similarity to the reference, and to the lowest load."""
    with_text = [lv for lv in levels if any(r.output for r in lv.results)]
    if not with_text:
        return [Check(levels[0].target, "all", "outputs", "SKIP", "run did not save outputs")]
    base = with_text[0]

    def of(lv: Level) -> list[dict]:
        return [row for row in rows if row["target"] == lv.target and row["level"] == lv.label]

    base_rows = of(base)
    base_parse = statistics.mean(row["parses"] for row in base_rows) if base_rows else 0.0
    out = []
    for lv in with_text:
        level_rows = of(lv)
        has_block = statistics.mean(row["has_code_block"] for row in level_rows) if level_rows else 0.0
        parse_rate = statistics.mean(row["parses"] for row in level_rows) if level_rows else 0.0
        if is_search_replace(lv):
            applied = statistics.mean(bool(row["applies"]) for row in level_rows) if level_rows else 0.0
            detail = f"blocks {has_block:.0%}, applies {applied:.0%}, parses {parse_rate:.0%}"
        else:
            detail = f"code block {has_block:.0%}, parses {parse_rate:.0%}"
        sims = [
            row["similarity_to_reference"] for row in level_rows if row["similarity_to_reference"] is not None
        ]
        if sims:
            detail += f", similarity to reference {statistics.mean(sims):.2f}"
        status = "PASS" if parse_rate >= base_parse - MAX_PARSE_RATE_DROP else "FAIL"
        out.append(Check(lv.target, lv.label, f"outputs vs {base.label}", status, detail))
        if lv is base:
            continue
        pairs = [row for row in level_rows if row["similarity_to_lowest_load"] is not None]
        if not pairs:
            out.append(Check(lv.target, lv.label, "same edit as lowest load", "SKIP", "no pairs"))
            continue
        same = statistics.mean(row["identical_to_lowest_load"] for row in pairs)
        mean_sim = statistics.mean(row["similarity_to_lowest_load"] for row in pairs)
        out.append(
            Check(
                lv.target,
                lv.label,
                f"same edit as {base.label}",
                "PASS" if mean_sim >= MIN_CONSISTENCY else "FAIL",
                f"identical {same:.0%}, mean similarity {mean_sim:.3f} over {len(pairs)} requests",
            )
        )
    return out


def settings_lines(results_dir: Path) -> list[str]:
    """What vLLM ran with, from the vllm-settings.json the benchmark workflow writes."""
    path = results_dir / SETTINGS_FILE
    if not path.is_file():
        return [f"vLLM settings: not recorded (no {SETTINGS_FILE}; runs before Stage 2 didn't save it).", ""]
    s = json.loads(path.read_text())
    node = s.get("node") or "?"
    hardware = ", ".join(x for x in (s.get("machine_type"), s.get("accelerator")) if x)
    return [
        f"vLLM settings: **{s.get('name', '?')}**, image `{s.get('image', '?')}`, "
        f"node `{node}`" + (f" ({hardware})" if hardware else "") + ".",
        "",
        f"vLLM arguments: `{' '.join(s.get('args') or [])}`",
        "",
    ]


def report(checks: list[Check], results_dir: Path) -> str:
    count = {s: sum(c.status == s for c in checks) for s in ("FAIL", "NOTE", "SKIP", "PASS")}
    failed = count["FAIL"]
    lines = [
        f"## Validation of `{results_dir.name}`",
        "",
        *settings_lines(results_dir),
        f"**{'FAILED' if failed else 'PASSED'}**: {failed} failed, "
        f"{count['NOTE']} notes, {count['SKIP']} skipped, {count['PASS']} passed.",
        "",
        "| Target | Level | Check | Result | Detail |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [f"| {c.target} | {c.level} | {c.name} | {c.status} | {c.detail} |" for c in checks]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("results", type=Path, help="results folder of one run")
    parser.add_argument("--prometheus", help="Prometheus base URL, e.g. http://127.0.0.1:9090")
    parser.add_argument("--data-cache", type=Path, default=load_test.DEFAULT_CACHE)
    parser.add_argument("--no-reference", action="store_true", help="skip similarity to reference edits")
    parser.add_argument("--out", type=Path, help="also write the report to this file")
    parser.add_argument(
        "--save-scores",
        type=Path,
        help="write one CSV row per request with the output-check scores (no generated text)",
    )
    parser.add_argument(
        "--save-prometheus",
        type=Path,
        help="with --prometheus: write every Prometheus query and answer to this JSON file, "
        "so vLLM's side of the comparison can be checked after the cluster is gone",
    )
    args = parser.parse_args(argv)

    targets = find_targets(args.results)
    if not targets:
        raise SystemExit(
            f"No concurrency-*.json, rate-*.json or profile.json files (or .json.gz) under {args.results}"
        )
    examples = None
    has_outputs = any(r.output for lvs in targets for lv in lvs for r in lv.results)
    # Search/replace replies are applied to the example's input, so they need the dataset.
    needs_inputs = any(is_search_replace(lv) for lvs in targets for lv in lvs)
    if has_outputs and (not args.no_reference or needs_inputs):
        examples = load_test.load_examples(args.data_cache)

    checks: list[Check] = []
    answers: list[dict] = []
    scores: list[dict] = []
    client = httpx.Client(timeout=30) if args.prometheus else None
    try:
        for levels in targets:
            for lv in levels:
                checks += measurement_checks(lv)
                if client is not None:
                    try:
                        checks += server_checks(lv, client, args.prometheus, answers)
                    except httpx.HTTPError as exc:
                        checks.append(
                            Check(lv.target, lv.label, "client vs vLLM", "SKIP", f"Prometheus: {exc}")
                        )
            level_scores = output_scores(levels, examples, use_reference=not args.no_reference)
            scores += level_scores
            checks += output_checks(levels, level_scores)
    finally:
        if client is not None:
            client.close()

    text = report(checks, args.results)
    print(text)
    if args.out:
        args.out.write_text(text)
    if args.save_scores and scores:
        with args.save_scores.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(scores[0]))
            writer.writeheader()
            writer.writerows(scores)
    if args.save_prometheus and args.prometheus:
        args.save_prometheus.write_text(
            json.dumps({"prometheus": args.prometheus, "answers": answers}, indent=2)
        )
    return 1 if any(c.status == "FAIL" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
