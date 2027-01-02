"""Load-test an OpenAI-compatible endpoint with real code-edit requests from InstructCoder.

Each request asks the model to apply one InstructCoder instruction to one piece of
Python code and return the whole edited file. Requests are streamed so the client
can measure time to first token (TTFT) as well as total latency.

    # Against the local gateway -> fake vLLM (no GPU, checks the script works):
    uv run python benchmarks/instructcoder/load_test.py --concurrency 1,4 --num-requests 8

    # Quick check against the cluster through a port-forwarded gateway (the
    # numbers then include the laptop-to-cluster tunnel, so don't report them):
    kubectl port-forward svc/learning-gateway-gateway 8080:8080
    uv run python benchmarks/instructcoder/load_test.py --concurrency 1 --num-requests 4

    # Open-loop load: requests arrive at random times, 2 and 4 per second on average:
    uv run python benchmarks/instructcoder/load_test.py --rate 2,4 --duration-s 60

    # Reportable numbers: run inside the cluster with the "Run InstructCoder
    # Benchmark" workflow, once against vLLM directly and once through the gateway.

Three ways to apply load, one per run:

- --concurrency (closed loop): keep exactly N requests in flight; a new one starts
  when one finishes. All N start together, so the first N wait for each other's
  prompts to be processed.
- --rate (open loop): requests arrive at random (Poisson) times at R per second on
  average, however many are already running, as independent users would. The
  arrival times come from --seed and the rate, so every target gets the same ones.
- --profile (open loop, rate changing over time): minute:rate points joined by straight
  lines, for autoscaling tests. 0:5,50:15 rises from 5 to 15 requests/s over 50 minutes;
  a minute given twice is a sudden change (0:5,10:5,10:15,40:15). Also writes
  timeline.csv: one row per minute, with whether that minute's requests met the SLO.

Steady state: every summary also has steady_* fields, computed only from requests
sent after the start-up phase and finished before the last request was sent, so the
opening burst and the final drain don't count. The start-up phase ends when the
first N requests have been sent and one has finished (concurrency) or after --ramp-s
seconds (rate). steady_requests says how many requests that left; with too few
requests per level it can be 0, and the steady_* fields are then empty.

Data: the validation split of likaixin/InstructCoder, pinned to one dataset revision
and downloaded on first use to a local cache (the dataset card states no license, so
the data is not committed to this repository). The validation split is used so the
training split stays unseen for the fine-tuning stage.

Output: one JSON file per level, concurrency-N.json, rate-R.json or profile.json (a summary plus
every request's measurements, including when it was sent), and a summary.csv, in --out.
Generated text is not saved unless --save-outputs is given.

Measured on the client: TTFT and latency include every hop between this script and
vLLM. Run it next to vLLM for the engine's numbers, through the gateway for the
platform's, and compare the two.

Prefix caching: vLLM reuses the KV cache of prompts it has seen. Every level sends the
same requests, so without care later levels would skip most of the prompt work. Each
level therefore sends its own vLLM `cache_salt`, which keeps its cache entries apart
from every other level's and run's (pass --no-cache-salt to turn this off).

Finding the limit: with --stop-after-breaks N, the run stops after the level at which
N levels have broken the SLO (steady p95 TTFT above --slo-ttft-ms, steady p95 time per
output token above --slo-tpot-ms, a failed request, or no steady requests to judge by).
Give a long list of rising rates and one run walks up them until the server breaks.

Output format: by default the model replies with the whole edited file. With
--output-format search-replace it replies with only the changes, as SEARCH/REPLACE
blocks; validate.py applies them to the input code before checking the result.

Grafana: with --pushgateway, the summary of every finished level is pushed to a
Prometheus Pushgateway, labelled with --run-id, --target and the concurrency (or rate).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import math
import random
import re
import statistics
import sys
import time
import uuid
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

DATASET = "likaixin/InstructCoder"
REVISION = "6a778a720284d6520b56bd03d5c3070930d41071"
SPLIT_FILE = "valid.json"
DATA_URL = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{SPLIT_FILE}"
PUSH_JOB = "instructcoder_benchmark"
DEFAULT_CACHE = (
    Path.home() / ".cache" / "gpu-inference-platform" / f"instructcoder-{REVISION[:12]}-valid.json"
)

SYSTEM_PROMPT = (
    "You are a code editing assistant. Apply the instruction to the Python code. "
    "Reply with the complete edited code in one ```python code block and nothing else."
)
SEARCH_REPLACE_PROMPT = """You are a code editing assistant. Apply the instruction to the Python code.
Reply only with the changes, as one or more SEARCH/REPLACE blocks, and nothing else:

<<<<<<< SEARCH
lines copied exactly from the code
=======
the lines that replace them
>>>>>>> REPLACE

Rules:
- SEARCH must match whole lines of the code exactly, including indentation, and must
  appear only once. Include a few unchanged lines around the change if needed to make it unique.
- To add code, SEARCH for the lines next to where it goes and repeat them in REPLACE
  together with the new code.
- To delete code, leave REPLACE empty.
- Use one block per change, in the order they appear in the code. Don't copy unchanged
  code beyond what SEARCH needs."""
# How the model is asked to reply: the whole edited file, or only the changes.
OUTPUT_FORMATS = {"whole": SYSTEM_PROMPT, "search-replace": SEARCH_REPLACE_PROMPT}

# With the rules alone, Qwen2.5-Coder-7B replied with the whole file every time (0 of 64
# replies had a block, run 49756247728). So a search-replace request also carries one
# worked example as an earlier turn, and the request itself ends with a reminder.
SEARCH_REPLACE_EXAMPLE = (
    {
        "instruction": "Add a docstring to the function.",
        "input": "def area(width, height):\n    return width * height\n\nprint(area(2, 3))\n",
    },
    "<<<<<<< SEARCH\n"
    "def area(width, height):\n"
    "    return width * height\n"
    "=======\n"
    "def area(width, height):\n"
    '    """Return the area of a width x height rectangle."""\n'
    "    return width * height\n"
    ">>>>>>> REPLACE",
)
SEARCH_REPLACE_REMINDER = "Reply only with SEARCH/REPLACE blocks, not the whole code."

BLOCK = re.compile(
    r"^<{5,9} ?SEARCH[^\n]*\n(.*?)^={5,9}[ \t]*\n(.*?)^>{5,9} ?REPLACE[^\n]*$", re.DOTALL | re.MULTILINE
)


def parse_search_replace(text: str | None) -> list[tuple[str, str]]:
    """The (search, replace) pairs in a reply, in order; empty if it has none."""
    if not text:
        return []
    return [(m.group(1), m.group(2)) for m in BLOCK.finditer(text)]


def _find_block(lines: list[str], find: list[str]) -> tuple[int, str] | None:
    """Where a SEARCH's lines are in the code: (first line, indentation to add), or None.

    First an exact match (trailing whitespace ignored). If there is none, a match where
    every SEARCH line is shifted right by the same indentation: models often drop the
    indentation of code inside a function or class. Either way it must be the only match.
    """
    want = [line.rstrip() for line in find]
    n = len(want)
    starts = [i for i in range(len(lines) - n + 1) if [x.rstrip() for x in lines[i : i + n]] == want]
    if starts:
        return (starts[0], "") if len(starts) == 1 else None
    first = next(k for k, w in enumerate(want) if w.strip())
    found = []
    for i in range(len(lines) - n + 1):
        line = lines[i + first].rstrip()
        if not line.endswith(want[first]) or len(line) == len(want[first]):
            continue
        indent = line[: len(line) - len(want[first])]
        if indent.strip():
            continue
        got = [x.rstrip() for x in lines[i : i + n]]
        if all(g == (indent + w if w.strip() else "") for g, w in zip(got, want, strict=True)):
            found.append((i, indent))
    return found[0] if len(found) == 1 else None


def apply_search_replace(code: str, text: str | None) -> str | None:
    """Apply a reply's SEARCH/REPLACE blocks to code, one after another.

    Lines are compared without trailing whitespace. A SEARCH that matches only after
    adding the same indentation to each of its lines is accepted, and that indentation
    is added to its REPLACE lines too. Returns None if the reply has no block, or a
    SEARCH is empty or doesn't match exactly one place in the code so far.
    """
    blocks = parse_search_replace(text)
    if not blocks:
        return None
    lines = code.split("\n")
    for search, replace in blocks:
        find = search.split("\n")[:-1] if search.endswith("\n") else search.split("\n")
        if not any(line.strip() for line in find):
            return None
        match = _find_block(lines, find)
        if match is None:
            return None
        start, indent = match
        new = replace.split("\n")[:-1] if replace.endswith("\n") else (replace.split("\n") if replace else [])
        lines[start : start + len(find)] = [indent + line if line.strip() else line for line in new]
    return "\n".join(lines)


@dataclass
class Result:
    example_index: int
    ok: bool
    status: int | None
    error: str | None
    ttft_s: float | None
    latency_s: float
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None
    output: str | None = None
    # Seconds from the start of the level until the request was sent.
    sent_s: float | None = None
    # With --rate: when it was due to be sent; sent_s - planned_s is how late the client was.
    planned_s: float | None = None
    # 1 if the request was sent again because its connection failed before any response.
    retries: int = 0


# A pooled keep-alive connection can be closed by the server just as the client reuses
# it; the request then fails within milliseconds, before any response. Drop idle
# connections sooner than uvicorn's 5 s keep-alive, and send such a request once more.
KEEPALIVE_EXPIRY_S = 2.0


def load_examples(cache: Path) -> list[dict]:
    if not cache.exists():
        print(f"Downloading {DATASET}@{REVISION[:12]} {SPLIT_FILE} to {cache}", file=sys.stderr)
        cache.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(follow_redirects=True, timeout=120) as client:
            response = client.get(DATA_URL)
            response.raise_for_status()
        tmp = cache.with_suffix(".tmp")
        tmp.write_bytes(response.content)
        tmp.replace(cache)
    examples = json.loads(cache.read_text())
    if not examples or not {"instruction", "input", "output"} <= examples[0].keys():
        raise SystemExit(f"Unexpected dataset format in {cache}")
    return examples


def user_message(example: dict) -> str:
    return f"Instruction: {example['instruction']}\n\nCode:\n```python\n{example['input']}\n```"


def build_messages(example: dict, output_format: str = "whole") -> list[dict]:
    messages = [{"role": "system", "content": OUTPUT_FORMATS[output_format]}]
    if output_format == "whole":
        return messages + [{"role": "user", "content": user_message(example)}]
    shown, reply = SEARCH_REPLACE_EXAMPLE
    return messages + [
        {"role": "user", "content": f"{user_message(shown)}\n\n{SEARCH_REPLACE_REMINDER}"},
        {"role": "assistant", "content": reply},
        {"role": "user", "content": f"{user_message(example)}\n\n{SEARCH_REPLACE_REMINDER}"},
    ]


async def detect_model(client: httpx.AsyncClient, url: str) -> str:
    response = await client.get(f"{url}/v1/models")
    response.raise_for_status()
    models = [m["id"] for m in response.json().get("data", [])]
    if len(models) != 1:
        raise SystemExit(f"Expected one served model, got {models}; pass --model")
    return models[0]


def build_body(model: str, example: dict, args: argparse.Namespace, cache_salt: str | None) -> dict:
    body = {
        "model": model,
        "messages": build_messages(example, args.output_format),
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if cache_salt:
        # vLLM only reuses cached prompt blocks between requests with the same salt.
        body["cache_salt"] = cache_salt
    return body


async def one_request(
    client: httpx.AsyncClient,
    url: str,
    model: str,
    index: int,
    example: dict,
    args: argparse.Namespace,
    cache_salt: str | None,
    level_start: float | None = None,
) -> Result:
    body = build_body(model, example, args, cache_salt)
    start = time.perf_counter()
    sent_s = start - level_start if level_start is not None else None
    ttft = None
    usage: dict = {}
    finish_reason = None
    pieces: list[str] = []
    retries = 0

    def failed(status: int | None, error: str) -> Result:
        return Result(
            index,
            False,
            status,
            error,
            ttft,
            time.perf_counter() - start,
            None,
            None,
            None,
            sent_s=sent_s,
            retries=retries,
        )

    request = client.build_request("POST", f"{url}/v1/chat/completions", json=body)
    while True:
        try:
            response = await client.send(request, stream=True)
            break
        except httpx.TimeoutException as exc:
            return failed(None, f"{type(exc).__name__}: {exc}")
        except httpx.TransportError as exc:
            # No response yet, so vLLM never started this request: sending again is safe.
            if retries == 0:
                retries = 1
                continue
            return failed(None, f"{type(exc).__name__}: {exc}")
    try:
        if response.status_code != 200:
            text = (await response.aread()).decode(errors="replace")[:300]
            return failed(response.status_code, text)
        async for line in response.aiter_lines():
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            chunk = json.loads(line[6:])
            if chunk.get("usage"):
                usage = chunk["usage"]
            for choice in chunk.get("choices") or []:
                content = choice.get("delta", {}).get("content")
                if content:
                    if ttft is None:
                        ttft = time.perf_counter() - start
                    if args.save_outputs:
                        pieces.append(content)
                if choice.get("finish_reason"):
                    finish_reason = choice["finish_reason"]
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        return failed(None, f"{type(exc).__name__}: {exc}")
    finally:
        await response.aclose()
    return Result(
        example_index=index,
        ok=True,
        status=200,
        error=None,
        ttft_s=ttft,
        latency_s=time.perf_counter() - start,
        prompt_tokens=usage.get("prompt_tokens"),
        completion_tokens=usage.get("completion_tokens"),
        finish_reason=finish_reason,
        output="".join(pieces) if args.save_outputs else None,
        sent_s=sent_s,
        retries=retries,
    )


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1))))]


def tpot_ms(r: Result) -> float | None:
    """Time per output token after the first one: the decode speed one user sees."""
    if r.ttft_s is None or not r.completion_tokens or r.completion_tokens < 2:
        return None
    return (r.latency_s - r.ttft_s) * 1000 / (r.completion_tokens - 1)


def steady_window(results: list[Result], ramp_s: float) -> tuple[float, float] | None:
    """(start, end) in seconds from the level's start: after the start-up phase, until the last send."""
    sent = [r.sent_s for r in results if r.sent_s is not None]
    if not sent or ramp_s >= max(sent):
        return None
    return ramp_s, max(sent)


def steady(results: list[Result], ramp_s: float) -> list[Result]:
    """Requests sent at or after ramp_s that finished before the last request was sent."""
    window = steady_window(results, ramp_s)
    if window is None:
        return []
    start, end = window
    return [
        r for r in results if r.sent_s is not None and r.sent_s >= start and r.sent_s + r.latency_s <= end
    ]


def closed_loop_ramp(results: list[Result], concurrency: int) -> float:
    """When the opening burst is over: the first request sent after the first N."""
    sent = sorted(r.sent_s for r in results if r.sent_s is not None)
    return sent[concurrency] if len(sent) > concurrency else float("inf")


def time_avg_in_flight(results: list[Result], start: float, end: float) -> float:
    """Average number of requests running between start and end (seconds from the level's start)."""
    total = 0.0
    for r in results:
        if r.sent_s is None:
            continue
        overlap = min(end, r.sent_s + r.latency_s) - max(start, r.sent_s)
        total += max(0.0, overlap)
    return total / (end - start)


def max_in_flight(results: list[Result]) -> int:
    events = []
    for r in results:
        if r.sent_s is not None:
            events += [(r.sent_s, 1), (r.sent_s + r.latency_s, -1)]
    # Ends sort before starts at the same instant.
    running = peak = 0
    for _, step in sorted(events, key=lambda e: (e[0], e[1])):
        running += step
        peak = max(peak, running)
    return peak


def summarize(
    level: tuple[str, float | str], results: list[Result], wall_s: float, ramp_s: float = float("inf")
) -> dict:
    """level is ("concurrency", N), ("rate", R) or ("profile", text); ramp_s ends the start-up phase."""
    ok = [r for r in results if r.ok]
    ttft_ms = [r.ttft_s * 1000 for r in ok if r.ttft_s is not None]
    latency_s = [r.latency_s for r in ok]
    tpot = [t for t in map(tpot_ms, ok) if t is not None]
    prompt = [r.prompt_tokens for r in ok if r.prompt_tokens is not None]
    completion = [r.completion_tokens for r in ok if r.completion_tokens is not None]
    steady_ok = [r for r in steady(results, ramp_s) if r.ok]
    steady_ttft_ms = [r.ttft_s * 1000 for r in steady_ok if r.ttft_s is not None]
    steady_tpot = [t for t in map(tpot_ms, steady_ok) if t is not None]
    steady_latency_s = [r.latency_s for r in steady_ok]

    def stat(values: list[float], p: float) -> float | None:
        v = percentile(values, p)
        return round(v, 2) if v is not None else None

    def mean(values: list[float]) -> float | None:
        return round(statistics.mean(values), 2) if values else None

    lag_ms = [
        (r.sent_s - r.planned_s) * 1000 for r in results if r.sent_s is not None and r.planned_s is not None
    ]
    window = steady_window(results, ramp_s)
    finish_reasons = Counter(r.finish_reason for r in ok)
    name, value = level
    return {
        name: value,
        "requests": len(results),
        "succeeded": len(ok),
        "failed": len(results) - len(ok),
        "retried": sum(r.retries for r in results),
        "wall_time_s": round(wall_s, 2),
        "requests_per_s": round(len(ok) / wall_s, 3),
        "output_tokens_per_s": round(sum(completion) / wall_s, 1) if completion else None,
        "ttft_ms_p50": stat(ttft_ms, 50),
        "ttft_ms_p95": stat(ttft_ms, 95),
        "tpot_ms_mean": mean(tpot),
        "tpot_ms_p95": stat(tpot, 95),
        "latency_s_p50": stat(latency_s, 50),
        "latency_s_p95": stat(latency_s, 95),
        "prompt_tokens_p50": stat(prompt, 50),
        "prompt_tokens_p95": stat(prompt, 95),
        "completion_tokens_p50": stat(completion, 50),
        "completion_tokens_p95": stat(completion, 95),
        # Answers cut off by --max-tokens; a high count means the cap is too low.
        "finish_length": finish_reasons.get("length", 0),
        # Most requests running at the same moment, as seen by the client.
        "max_in_flight": max_in_flight(results),
        # Average requests running during the steady window (Little's law: rate x mean latency).
        "steady_in_flight_mean": round(time_avg_in_flight(results, *window), 1) if window else None,
        # With --rate: how late requests were sent compared with their planned arrival time.
        "send_lag_ms_p95": stat(lag_ms, 95),
        "send_lag_ms_max": round(max(lag_ms), 2) if lag_ms else None,
        # The steady window, in seconds from the start of the level.
        "steady_from_s": round(window[0], 3) if window else None,
        "steady_to_s": round(window[1], 3) if window else None,
        "steady_requests": len(steady_ok),
        "steady_ttft_ms_p50": stat(steady_ttft_ms, 50),
        "steady_ttft_ms_p95": stat(steady_ttft_ms, 95),
        "steady_tpot_ms_mean": mean(steady_tpot),
        "steady_tpot_ms_p95": stat(steady_tpot, 95),
        "steady_latency_s_p50": stat(steady_latency_s, 50),
        "steady_latency_s_p95": stat(steady_latency_s, 95),
        "finish_reasons": dict(finish_reasons),
    }


def breaks_slo(summary: dict, ttft_ms: float, tpot_ms: float) -> bool:
    """True if a level misses the SLO, or has no steady requests to show it meets it."""
    ttft, tpot = summary.get("steady_ttft_ms_p95"), summary.get("steady_tpot_ms_p95")
    return summary["failed"] > 0 or ttft is None or tpot is None or ttft > ttft_ms or tpot > tpot_ms


def level_label(summary: dict) -> tuple[str, str]:
    """("concurrency", "16"), ("rate", "2.5") or ("profile", "0:5,50:15"): the level's Prometheus label."""
    name = next(n for n in ("concurrency", "rate", "profile") if n in summary)
    value = summary[name]
    return name, f"{value:g}" if isinstance(value, float) else str(value)


def is_label(value: str) -> bool:
    """Safe as a Pushgateway URL path segment and a Prometheus label value."""
    return bool(value) and all(c.isalnum() or c in "-_." for c in value)


def metrics_text(summaries: list[dict]) -> str:
    """Prometheus text format: one gauge per numeric summary field, labelled by concurrency or rate."""
    label = level_label(summaries[0])[0]
    fields = [
        k for k in summaries[0] if k != label and any(isinstance(s.get(k), int | float) for s in summaries)
    ]
    lines = []
    for field in fields:
        name = f"instructcoder_{field}"
        lines.append(f"# TYPE {name} gauge")
        for s in summaries:
            if isinstance(s.get(field), int | float):
                lines.append(f'{name}{{{label}="{level_label(s)[1]}"}} {s[field]}')
    return "\n".join(lines) + "\n"


async def push_summaries(
    client: httpx.AsyncClient,
    pushgateway: str,
    run_id: str,
    target: str,
    summaries: list[dict],
    settings: str | None = None,
) -> None:
    """Replace this run and target's group in the Pushgateway with every level so far.

    With settings, the vLLM settings name becomes a label on every metric too.
    """
    url = f"{pushgateway.rstrip('/')}/metrics/job/{PUSH_JOB}/run_id/{run_id}/target/{target}"
    if settings:
        url += f"/settings/{settings}"
    try:
        response = await client.put(url, content=metrics_text(summaries).encode())
        response.raise_for_status()
    except httpx.HTTPError as exc:
        # The JSON and CSV files are the record; Grafana is a convenience.
        print(f"warning: push to {url} failed: {type(exc).__name__}: {exc}", file=sys.stderr)


async def run_level(
    client: httpx.AsyncClient,
    url: str,
    model: str,
    concurrency: int,
    batch: list[tuple[int, dict]],
    args: argparse.Namespace,
    cache_salt: str | None,
) -> tuple[dict, list[Result]]:
    """Closed loop: keep `concurrency` requests in flight until the batch is done."""
    gate = asyncio.Semaphore(concurrency)
    start = time.perf_counter()

    async def limited(index: int, example: dict) -> Result:
        async with gate:
            return await one_request(client, url, model, index, example, args, cache_salt, start)

    results = await asyncio.gather(*(limited(i, ex) for i, ex in batch))
    ramp = closed_loop_ramp(results, concurrency)
    return summarize(("concurrency", concurrency), results, time.perf_counter() - start, ramp), results


def arrival_times(n: int, rate: float, seed: int) -> list[float]:
    """Poisson arrivals: n send times in seconds, with exponential gaps averaging 1/rate."""
    rng = random.Random(f"{seed}-{rate}")
    times, t = [], 0.0
    for _ in range(n):
        times.append(t)
        t += rng.expovariate(rate)
    return times


def parse_profile(text: str) -> list[tuple[float, float]]:
    """ "0:5,50:15" -> [(0, 5), (3000, 15)]: (seconds, requests/s) points. Raises ValueError."""
    points = [(float(m) * 60, float(r)) for m, r in (p.split(":") for p in text.split(","))]
    times = [t for t, _ in points]
    if times[0] != 0 or times != sorted(times) or times[-1] <= 0:
        raise ValueError("minutes must start at 0 and not go back")
    if any(not 0 < r < math.inf for _, r in points) or not math.isfinite(times[-1]):
        raise ValueError("rates must be greater than 0")
    return points


def profile_rate(points: list[tuple[float, float]], t: float) -> float:
    """The planned rate at t seconds; at a sudden change, the new one."""
    for (t0, r0), (t1, r1) in zip(points, points[1:], strict=False):
        if t0 <= t < t1:
            return r0 + (r1 - r0) * (t - t0) / (t1 - t0)
    return points[-1][1]


def profile_arrival_times(points: list[tuple[float, float]], seed: int) -> list[float]:
    """Poisson arrivals at a rate that follows the profile, until it ends.

    The expected number of requests up to a time is the area under the rate line, and it
    grows by an exponential amount averaging 1 between requests. So: draw the amounts, and
    find when the area reaches each total.
    """
    rng = random.Random(f"{seed}-{points}")
    times = []
    target = rng.expovariate(1)
    done = 0.0  # area under the segments before this one
    for (t0, r0), (t1, r1) in zip(points, points[1:], strict=False):
        if t1 == t0:
            continue
        slope = (r1 - r0) / (t1 - t0)
        area = (r0 + r1) / 2 * (t1 - t0)
        while target < done + area:
            need = target - done
            # Solve r0 * x + slope / 2 * x^2 = need; this form also works for slope 0.
            times.append(t0 + 2 * need / (r0 + math.sqrt(r0 * r0 + 2 * slope * need)))
            target += rng.expovariate(1)
        done += area
    return times


def timeline(
    results: list[Result],
    points: list[tuple[float, float]],
    started_at: float,
    slo_ttft_ms: float,
    slo_tpot_ms: float,
    window_s: float = 60,
) -> list[dict]:
    """One row per window_s seconds, about the requests sent in it (not the ones that finished in it)."""
    rows = []
    for k in range(math.ceil(points[-1][0] / window_s)):
        start, end = k * window_s, min((k + 1) * window_s, points[-1][0])
        sent = [r for r in results if r.sent_s is not None and start <= r.sent_s < end]
        ok = [r for r in sent if r.ok]
        ttft = percentile([r.ttft_s * 1000 for r in ok if r.ttft_s is not None], 95)
        tpot = percentile([t for t in map(tpot_ms, ok) if t is not None], 95)
        failed = len(sent) - len(ok)
        p95 = {"failed": failed, "steady_ttft_ms_p95": ttft, "steady_tpot_ms_p95": tpot}
        rows.append(
            {
                "minute": round(start / 60, 2),
                "time_utc": datetime.fromtimestamp(started_at + start, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "planned_rate": round(profile_rate(points, (start + end) / 2), 2),
                "requests": len(sent),
                "failed": failed,
                "in_flight_mean": round(time_avg_in_flight(results, start, end), 1),
                "ttft_ms_p95": round(ttft, 1) if ttft is not None else None,
                "tpot_ms_p95": round(tpot, 1) if tpot is not None else None,
                "meets_slo": not breaks_slo(p95, slo_ttft_ms, slo_tpot_ms),
            }
        )
    return rows


async def run_open_loop(
    client: httpx.AsyncClient,
    url: str,
    model: str,
    level: tuple[str, float | str],
    schedule: list[float],
    batch: list[tuple[int, dict]],
    args: argparse.Namespace,
    cache_salt: str | None,
) -> tuple[dict, list[Result]]:
    """Open loop: send each request at its arrival time, however many are already running."""
    start = time.perf_counter()

    async def at(when: float, index: int, example: dict) -> Result:
        await asyncio.sleep(max(0.0, start + when - time.perf_counter()))
        return await one_request(client, url, model, index, example, args, cache_salt, start)

    results = await asyncio.gather(*(at(w, i, ex) for w, (i, ex) in zip(schedule, batch, strict=True)))
    for result, planned in zip(results, schedule, strict=True):
        result.planned_s = planned
    return summarize(level, results, time.perf_counter() - start, args.ramp_s), results


async def main_async(args: argparse.Namespace) -> int:
    examples = load_examples(args.data_cache)
    rng = random.Random(args.seed)
    points = parse_profile(args.profile) if args.profile else []
    profile_schedule = profile_arrival_times(points, args.seed) if points else []
    if points:
        mode, levels = "profile", [args.profile]
    elif args.rate:
        mode, levels = "rate", [float(r) for r in args.rate.split(",")]
    else:
        mode, levels = "concurrency", [int(c) for c in args.concurrency.split(",")]

    def requests_at(level: float | str) -> int:
        if mode == "profile":
            return len(profile_schedule)
        # With --duration-s every rate level lasts about as long; otherwise --num-requests.
        if mode == "rate" and args.duration_s:
            return max(1, round(level * args.duration_s))
        return args.num_requests

    # At least one distinct example per request, so a long level doesn't repeat prompts
    # (a repeated prompt would hit vLLM's prefix cache).
    most = max(requests_at(level) for level in levels)
    sample = rng.sample(range(len(examples)), min(max(args.sample_size, most), len(examples)))
    url = args.url.rstrip("/")
    out = args.out or Path("benchmarks/instructcoder/results") / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or out.name
    if not is_label(run_id):
        raise SystemExit(f"Run id {run_id!r} may only use letters, digits, '-', '_' and '.'; pass --run-id")
    salt_prefix = None if args.no_cache_salt else f"{run_id}-{args.target}-{uuid.uuid4().hex[:8]}"

    def salt(label: str) -> str | None:
        return f"{salt_prefix}-{label}" if salt_prefix else None

    if mode != "concurrency":
        # Open loop: never make a request wait for a free connection.
        limits = httpx.Limits(
            max_connections=None, max_keepalive_connections=None, keepalive_expiry=KEEPALIVE_EXPIRY_S
        )
    else:
        limits = httpx.Limits(
            max_connections=max(levels) + 4,
            max_keepalive_connections=max(levels) + 4,
            keepalive_expiry=KEEPALIVE_EXPIRY_S,
        )
    timeout = httpx.Timeout(args.timeout, connect=10)
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
        model = args.model or await detect_model(client, url)
        print(
            f"Model: {model}  URL: {url}  target: {args.target}  run: {run_id}  "
            f"{mode} levels: {levels}  requests/level: {[requests_at(level) for level in levels]}"
        )

        warmup = [(sample[0], examples[sample[0]])] * args.warmup
        if warmup:
            await run_level(client, url, model, 1, warmup, args, salt("warmup"))

        summaries = []
        broken = 0
        for n, level in enumerate(levels):
            # The same requests, in the same order, at every level.
            batch = [
                (sample[k % len(sample)], examples[sample[k % len(sample)]])
                for k in range(requests_at(level))
            ]
            # Wall-clock start of the level, to line results up with Prometheus.
            started_at = time.time()
            if mode == "rate":
                level_salt = salt(f"r{level:g}")
                schedule = arrival_times(len(batch), level, args.seed)
                summary, results = await run_open_loop(
                    client, url, model, ("rate", level), schedule, batch, args, level_salt
                )
            elif mode == "profile":
                level_salt = salt("profile")
                summary, results = await run_open_loop(
                    client, url, model, ("profile", level), profile_schedule, batch, args, level_salt
                )
            else:
                level_salt = salt(f"c{level}")
                summary, results = await run_level(client, url, model, level, batch, args, level_salt)
            summaries.append(summary)
            name, value = level_label(summary)
            run_info = {
                "run_id": run_id,
                "target": args.target,
                "model": model,
                "vllm_settings": args.settings,
                "url": url,
                "cache_salt": level_salt,
                "dataset": f"{DATASET}@{REVISION}",
                "split": SPLIT_FILE,
                "seed": args.seed,
                "max_tokens": args.max_tokens,
                "temperature": args.temperature,
                "output_format": args.output_format,
                "ramp_s": args.ramp_s if mode != "concurrency" else None,
                "stop_after_breaks": args.stop_after_breaks or None,
                "started_at": round(started_at, 3),
                "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
            }
            record = {"run": run_info, "summary": summary, "results": [asdict(r) for r in results]}
            file_name = "profile" if mode == "profile" else f"{name}-{value}"
            (out / f"{file_name}.json").write_text(json.dumps(record, indent=2))
            if mode == "profile":
                rows = timeline(results, points, started_at, args.slo_ttft_ms, args.slo_tpot_ms)
                with (out / "timeline.csv").open("w", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                missed = [row["minute"] for row in rows if not row["meets_slo"]]
                print(f"Minutes that missed the SLO: {len(missed)} of {len(rows)} {missed}")
            print(
                f"{name}={value:>4}  ok={summary['succeeded']}/{summary['requests']}  "
                f"out_tok/s={summary['output_tokens_per_s']}  ttft_p95_ms={summary['ttft_ms_p95']}  "
                f"tpot_mean_ms={summary['tpot_ms_mean']}  latency_p95_s={summary['latency_s_p95']}  "
                f"steady: n={summary['steady_requests']} ttft_p95_ms={summary['steady_ttft_ms_p95']} "
                f"tpot_p95_ms={summary['steady_tpot_ms_p95']}  max_in_flight={summary['max_in_flight']}"
            )
            if args.pushgateway:
                await push_summaries(client, args.pushgateway, run_id, args.target, summaries, args.settings)
            if args.stop_after_breaks:
                if breaks_slo(summary, args.slo_ttft_ms, args.slo_tpot_ms):
                    broken += 1
                    print(f"{name}={value} breaks the SLO ({broken} of {args.stop_after_breaks})")
                if broken >= args.stop_after_breaks:
                    print(f"Stopping: {broken} levels broke the SLO; skipped {levels[n + 1 :]}")
                    break
            if args.cooldown and n + 1 < len(levels):
                await asyncio.sleep(args.cooldown)

    columns = [k for k in summaries[0] if k != "finish_reasons"]
    with (out / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(summaries)
    print(f"Results written to {out}")
    return 0 if all(s["failed"] == 0 for s in summaries) else 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--url", default="http://127.0.0.1:8080", help="base URL without /v1 (gateway or vLLM)"
    )
    parser.add_argument("--model", help="model id; default: the single model listed by /v1/models")
    parser.add_argument("--concurrency", default="1,2,4,8,16,32", help="comma-separated concurrency levels")
    parser.add_argument(
        "--rate",
        help="comma-separated arrival rates in requests/s (open loop); replaces --concurrency",
    )
    parser.add_argument(
        "--profile",
        help="minute:rate points for a rate that changes over time, e.g. 0:5,50:15; replaces --rate",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        help="with --rate: send rate x duration requests per level instead of --num-requests",
    )
    parser.add_argument(
        "--ramp-s",
        type=float,
        default=30,
        help="with --rate: seconds at the start of each level left out of the steady_* statistics",
    )
    parser.add_argument("--num-requests", type=int, default=64, help="requests per concurrency level")
    parser.add_argument(
        "--sample-size",
        type=int,
        default=256,
        help="distinct examples drawn from the split (at least --num-requests, up to the split's size)",
    )
    parser.add_argument("--seed", type=int, default=0, help="random seed for choosing examples")
    parser.add_argument("--max-tokens", type=int, default=1024, help="cap on generated tokens per request")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument(
        "--warmup", type=int, default=2, help="unrecorded requests sent before the first level"
    )
    parser.add_argument("--cooldown", type=float, default=0, help="seconds to wait between levels")
    parser.add_argument("--timeout", type=float, default=300, help="per-request read timeout in seconds")
    parser.add_argument("--data-cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out", type=Path, help="results directory; default: results/<UTC timestamp>")
    parser.add_argument("--save-outputs", action="store_true", help="also store generated text per request")
    parser.add_argument(
        "--output-format",
        choices=sorted(OUTPUT_FORMATS),
        default="whole",
        help="whole: reply with the whole edited file; search-replace: reply with only the changes",
    )
    parser.add_argument(
        "--target", default="unlabelled", help="what --url points at, e.g. vllm or gateway (a label)"
    )
    parser.add_argument("--run-id", help="label for this run in Prometheus; default: the --out folder name")
    parser.add_argument("--pushgateway", help="Pushgateway base URL, e.g. http://localhost:9091")
    parser.add_argument(
        "--settings",
        help="name of the vLLM settings under test, e.g. baseline or spec-ngram-k3 (a label); "
        "recorded in each level's file and pushed as the settings label",
    )
    parser.add_argument(
        "--stop-after-breaks",
        type=int,
        default=0,
        help="stop once this many levels have broken the SLO (0: run every level)",
    )
    parser.add_argument("--slo-ttft-ms", type=float, default=1000, help="SLO: steady p95 TTFT in ms")
    parser.add_argument(
        "--slo-tpot-ms", type=float, default=100, help="SLO: steady p95 time per output token in ms"
    )
    parser.add_argument(
        "--no-cache-salt", action="store_true", help="let levels share vLLM's prefix cache (not comparable)"
    )
    args = parser.parse_args(argv)
    if not is_label(args.target):
        parser.error("--target may only use letters, digits, '-', '_' and '.'")
    if args.stop_after_breaks < 0:
        parser.error("--stop-after-breaks must be 0 or more")
    if args.settings is not None and not is_label(args.settings):
        parser.error("--settings may only use letters, digits, '-', '_' and '.'")
    if args.profile:
        if args.rate or args.stop_after_breaks:
            parser.error("--profile can't be combined with --rate or --stop-after-breaks")
        try:
            parse_profile(args.profile)
        except ValueError as exc:
            parser.error(f"--profile must be minute:rate points, e.g. 0:5,50:15 ({exc})")
    if args.rate:
        try:
            rates = [float(r) for r in args.rate.split(",")]
        except ValueError:
            parser.error("--rate must be comma-separated numbers, e.g. 2,3.5,5")
        if any(not r > 0 for r in rates):
            parser.error("--rate values must be greater than 0")
    return args


def main() -> int:
    return asyncio.run(main_async(parse_args()))


if __name__ == "__main__":
    sys.exit(main())
