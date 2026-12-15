# InstructCoder code-edit benchmark

The main benchmark for this platform. Each request asks the model to apply one instruction from [InstructCoder](https://huggingface.co/datasets/likaixin/InstructCoder) to one piece of Python code and return the whole edited file, as a bulk code-editing customer would. It measures how fast one L4 serves these edits, and checks that the edits don't change with load.

Analysis of each stage is in [Stage 0](../../docs/stage-0.md) and [Stage 1](../../docs/stage-1.md). This page covers how the benchmark works and lists every run.

## Test setup

| | |
| --- | --- |
| Model | `Qwen/Qwen2.5-Coder-7B-Instruct` on one NVIDIA L4, vLLM v0.11.0 |
| Data | Validation split of `likaixin/InstructCoder`, pinned revision `6a778a72`. It is downloaded at run time and not committed (the dataset card states no license). |
| Request | Streamed chat completion, `temperature` 0, `max_tokens` 1,024. Each load level gets its own vLLM `cache_salt`, so levels don't reuse each other's prompt cache. |
| Client | [`load_test.py`](load_test.py), run inside the vLLM pod by the workflow |
| Targets | `vllm`: straight to `127.0.0.1:8000` (the engine's speed). `gateway`: through the FastAPI gateway Service (what a platform user gets). |
| Measured | Time to first token (TTFT), time per output token, total latency, tokens, failures. `steady_*` statistics leave out each level's start-up and final drain. |

**Two ways to apply load:**
- **Closed loop** (`--concurrency N`, Stage 0): N requests are always in flight. All N start together, so the first N wait for each other's prompts.
- **Open loop** (`--rate R`, Stage 1): requests arrive at random (Poisson) times, R per second on average, like independent users. Arrival times come from the seed, so every target gets the same ones.

## Running it

Run **Run InstructCoder Benchmark** (`.github/workflows/run-instructcoder-benchmark.yml`) on a running cluster, with confirmation `RUN_INSTRUCTCODER_BENCHMARK`. The GPU node bills while it runs.

| Input | Default | Meaning |
| --- | --- | --- |
| `concurrency` | `1,4,16,32,64,128` | Closed-loop levels |
| `rate` | empty | Open-loop rates in requests/s; replaces `concurrency` when set |
| `duration_s` | empty | With `rate`: seconds per level (rate × duration requests) |
| `num_requests` | 256 | Requests per level when `duration_s` is empty |
| `targets` | `vllm,gateway` | Both (same requests), or one |
| `cooldown` | 120 | Seconds between levels and between targets |
| `save_outputs` | true | Save the generated text so the edits can be checked |

Stage 1 used `rate=3,3.5,4,4.5,5` and `duration_s=600`.

The workflow benchmarks whatever vLLM is running. Before the load test it reads the vLLM pod and writes **`vllm-settings.json`** next to the results:
- the settings name: `baseline`, or the experiment file's name (such as `spec-ngram-k3`) that Deploy vLLM put on the pod;
- the image, every vLLM argument, and the node and machine type.

The name is also saved in each level's file (`run.vllm_settings`) and pushed to the Pushgateway as the `settings` label. Runs before Stage 2 don't have it.

Watch a run in Grafana. Import [`instructcoder-dashboard.json`](instructcoder-dashboard.json) and pick the run ID (`ic-l4-<workflow run id>`). The "vLLM settings" menu narrows the run list to one setting:
- concurrency runs fill the top section,
- rate runs fill the "Rate runs" section.

To try the script locally against the fake vLLM (no GPU; the numbers mean nothing), see the examples at the top of [`load_test.py`](load_test.py).

## Validation

After the load test, the workflow runs [`validate.py`](validate.py) and writes three files next to the results. The report starts with the vLLM settings from `vllm-settings.json`, or says they weren't recorded.

- **`validation.md`:** PASS / NOTE / FAIL for each level:
  - every request succeeded,
  - few answers were cut off at `max_tokens`,
  - enough steady-state requests for a p95 (a fail at a rate level, only a note at a concurrency level, where short runs such as 64 requests at concurrency 1 are deliberate),
  - the client sent on time,
  - requests did not pile up,
  - retried requests are listed as a NOTE.
- **Client vs vLLM:** the client's TTFT, time per token and requests in flight are compared with vLLM's own Prometheus histograms over the same window. **`validation-prometheus.json`** keeps every query and answer, so this can be checked after the cluster is gone.
- **Speculative decoding** (only when it's on): a NOTE with the share of guessed tokens accepted, tokens accepted per guess, and the share of output tokens that came from guesses. The dashboard's "Live during the run" section shows the same over time, plus acceptance by guess position.
- **Outputs:**
  - each edit is in a code block,
  - each edit parses,
  - each edit's similarity to the dataset's reference,
  - each edit is the same as at the lowest load.
  
  **`validation-scores.csv`** has one row per request (no generated text).

These checks show consistency under load, not correctness: similarity to a reference isn't a test that the edit works.

## Results in this repository

The workflow uploads two artifacts. Commit only `instructcoder-benchmark-<run id>-for-repo`: [`strip_outputs.py`](strip_outputs.py) makes it by setting every generated `output` to null. The generated edits copy InstructCoder code, which this repository doesn't publish, and some contain credential-like strings that GitHub's secret scanning blocks. The full artifact, with the text, is kept for 30 days.

## Runs

All runs are single trials.

| Stage | Run | Load | Target | Results | Grafana |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | concurrency 1–32, 64 requests per level | vllm, gateway | [`ic-l4-46343730003`](results/ic-l4-46343730003/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/Tp3UVPY9RexdzuTo73in44BJ8P8rxTe2) |
| 0 | 2 | concurrency 1–128, 256 requests per level | vllm, gateway | [`ic-l4-46518294819`](results/ic-l4-46518294819/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/fjVr2Xt7GTrqZdPv7ek0QnTlUF7mtHYH) |
| 1 | A | 3–5 req/s, 10 min each | vllm | [`ic-l4-46580939598`](results/ic-l4-46580939598/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/mKcZfKdwqBILpjT2gVS07kZmdnvNzqCL) |
| 1 | B | 3–5 req/s, 10 min each (repeat of A) | vllm | [`ic-l4-46749287837`](results/ic-l4-46749287837/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/siKIIflHJm8ZaXMv6ueFdmD4e5Ha1X2Z) |
| 1 | C | 3.5 and 4 req/s, 10 min each | gateway | [`ic-l4-46761395373`](results/ic-l4-46761395373/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/65FZk2wuQ0sB1NDZpGDMTrQCc2Bh0l81) |

## Findings

**Stage 0 (November 30, 2026), run 2, vLLM direct:**

| Concurrency | Output tok/s | TTFT p50 / p95 (ms) | Time per output token (ms) | Latency p50 (s) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 17.1 | 91 / 106 | 58.4 | 8.0 |
| 4 | 65.3 | 139 / 180 | 60.2 | 8.3 |
| 16 | 234.2 | 146 / 797 | 63.9 | 8.9 |
| 32 | 387.6 | 168 / 1,484 | 72.8 | 10.2 |
| 64 | 565.3 | 220 / 2,920 | 87.4 | 12.8 |
| 128 | 692.2 | 1,389 / 5,811 | 115.6 | 17.4 |

- Throughput grows about 40× from 1 to 128 requests in flight.
- Each user's tokens slow down as the batch grows.
- The gateway costs no measurable throughput.
- At high concurrency, TTFT is inflated by the closed loop's opening burst. That's why Stage 1 switched to open-loop load.

**Stage 1 (December 1, 2026):** the SLO is p95 TTFT ≤ 1 s, p95 time per output token ≤ 100 ms, and no failed requests. Steady state, p95 time per output token (ms):

| Rate (req/s) | Run A | Run B | Run C (gateway) |
| ---: | ---: | ---: | ---: |
| 3 | 81.6 | 84.1 | |
| 3.5 | 85.1 | 88.2 | 88.4 |
| 4 | 99.9 | 107.5 | 107.5 |
| 4.5 | 101.2 | 107.9 | |
| 5 | 107.3 | 115.5 | |

- **One L4 serves about 3.5 code-edit requests per second within the SLO** (about 45 in flight). 4 req/s passed once and failed twice.
- **Time per token sets the limit; TTFT stays under 400 ms.** vLLM never queued a request.
- **The gateway adds 22–35 ms to p95 TTFT and nothing to time per token.**
- **Run B was 3–8% slower than run A** on a different node.
- **Edits don't change with load:** about 98% parse at every rate, and about 90% are identical to the lowest-load edit.
- **One prompt (example 407) loops** until the 1,024-token cap at every rate.
