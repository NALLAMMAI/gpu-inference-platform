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
| `output_format` | `whole` | `whole`: the model replies with the whole edited file. `search-replace`: only the changes, as SEARCH/REPLACE blocks, which `validate.py` applies to the input code. Each request also carries one worked example as an earlier turn and ends with a reminder, because with the rules alone the 7B model replied with the whole file every time (2026-12-16). Not yet checked that the model follows the new prompt |
| `stop_after_breaks` | 0 | Stop once this many levels break the SLO (p95 TTFT ≤ 1 s, p95 time per output token ≤ 100 ms, no failures); 0 runs every level. The gateway then runs only the levels vLLM ran |

Stage 1 used `rate=3,3.5,4,4.5,5` and `duration_s=600`. To find a limit in one run, give a long list of rising rates and `stop_after_breaks=2`, for example `rate=4,5,6,7,8,9,10,11,12,13,14`. Each level takes about 12 minutes per target, and the run's time limit is 340 minutes, so with `targets=vllm,gateway` keep the list to what's likely to be needed.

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

  With `output_format=search-replace`, each reply's SEARCH/REPLACE blocks are first applied to the example's input code, and the report also gives the share of replies whose blocks applied (a SEARCH that isn't in the code, or matches more than once, doesn't apply). A SEARCH that matches only once the same indentation is added to each of its lines is accepted, with that indentation added to its REPLACE lines: the model often drops the indentation of code inside a function or class.

  **`validation-scores.csv`** has one row per request (no generated text).

These checks show consistency under load, not correctness: similarity to a reference isn't a test that the edit works.

**Comparing two settings' edits:** [`compare_outputs.py`](compare_outputs.py) pairs the requests of two runs by example (every run sends the same examples) and reports, per level both runs have, how many edits are identical, how similar the others are, and each run's parse rate and output length. It needs the full artifacts, with the text, so download them locally and don't commit them; they're kept for 30 days. Speculative decoding should leave the edits almost unchanged; FP8 rounds the weights and can change them. A search-replace run is compared on its applied code, so it can be compared with a whole-file run (this needs the dataset; `--data-cache` points at it).

## Results in this repository

The workflow uploads two artifacts. Commit only `instructcoder-benchmark-<run id>-for-repo`: [`strip_outputs.py`](strip_outputs.py) makes it by setting every generated `output` to null and gzip-compressing the per-request files (`concurrency-*.json.gz`, `rate-*.json.gz`, `validation-scores.csv.gz`), which makes them about 7 times smaller. `validate.py` reads the compressed files directly. The generated edits copy InstructCoder code, which this repository doesn't publish, and some contain credential-like strings that GitHub's secret scanning blocks. The full artifact, with the text, is kept for 30 days.

## Runs

Stage 0 and 1 runs are single trials. In Stage 2, the baseline is a single trial and k3 and k5 were each run twice, on December 14 and 15. Stage 2 runs before December 15 were validated before concurrency levels got a NOTE for fewer than 100 steady requests, so their 64-request concurrency-1 reports show that check as FAIL. The three penalty-on runs are labelled `baseline` and `spec-ngram-k3` in `vllm-settings.json` and on the dashboard, like the later runs: the label records the experiment file, not the sampling defaults.

From Stage 2, the per-request files are committed compressed (`.json.gz`, `.csv.gz`). Stage 0 and 1 folders keep the uncompressed `.json` files.


| Stage | Run | Load | Target | Results | Grafana |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | concurrency 1–32, 64 requests per level | vllm, gateway | [`ic-l4-46343730003`](results/ic-l4-46343730003/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/Tp3UVPY9RexdzuTo73in44BJ8P8rxTe2) |
| 0 | 2 | concurrency 1–128, 256 requests per level | vllm, gateway | [`ic-l4-46518294819`](results/ic-l4-46518294819/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/fjVr2Xt7GTrqZdPv7ek0QnTlUF7mtHYH) |
| 1 | A | 3–5 req/s, 10 min each | vllm | [`ic-l4-46580939598`](results/ic-l4-46580939598/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/mKcZfKdwqBILpjT2gVS07kZmdnvNzqCL) |
| 1 | B | 3–5 req/s, 10 min each (repeat of A) | vllm | [`ic-l4-46749287837`](results/ic-l4-46749287837/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/siKIIflHJm8ZaXMv6ueFdmD4e5Ha1X2Z) |
| 1 | C | 3.5 and 4 req/s, 10 min each | gateway | [`ic-l4-46761395373`](results/ic-l4-46761395373/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/65FZk2wuQ0sB1NDZpGDMTrQCc2Bh0l81) |
| 2 | baseline, penalty on | concurrency 1, 64 requests | vllm | [`ic-l4-49354115022`](results/ic-l4-49354115022/) | — |
| 2 | baseline, penalty on | 3.5–5 req/s, 10 min each | vllm | [`ic-l4-49358045864`](results/ic-l4-49358045864/) | — |
| 2 | k3, penalty on (guessed nothing) | concurrency 1, 64 requests | vllm | [`ic-l4-49376971526`](results/ic-l4-49376971526/) | — |
| 2 | baseline | concurrency 1, 64 requests | vllm | [`ic-l4-49383214291`](results/ic-l4-49383214291/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/L3xn2xl8xrCjZJlp19JdWXXZvdnx1NQw) |
| 2 | baseline | 3.5–5 req/s, 10 min each | vllm | [`ic-l4-49386088580`](results/ic-l4-49386088580/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/dJvafU00F4r1FhBOQzTfevcqLcBvVZ6o) |
| 2 | baseline | 5.5–6.5 req/s, 10 min each | vllm | [`ic-l4-49396826755`](results/ic-l4-49396826755/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/plYqDxJTvu2xFSk4jH3jw8JVc5WjekSg) |
| 2 | k3 | concurrency 1, 64 requests | vllm | [`ic-l4-49406916823`](results/ic-l4-49406916823/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/45Bu9PsepdWNEFQFWS1ojYCTBauSsABd) |
| 2 | k3 | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49408287585`](results/ic-l4-49408287585/) | — |
| 2 | k5 | concurrency 1, 64 requests | vllm | [`ic-l4-49421049137`](results/ic-l4-49421049137/) | — |
| 2 | k5 | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49422082454`](results/ic-l4-49422082454/) | — |
| 2 | k5 (repeat) | concurrency 1, 64 requests | vllm | [`ic-l4-49467204487`](results/ic-l4-49467204487/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/wZjZmMzTnLU2F34TsdgQd7S7ItkP4udy) |
| 2 | k5 (repeat) | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49467498940`](results/ic-l4-49467498940/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/G9Tg5STH0NjTEJOGbN6bWVBQbHxrvpeV) |
| 2 | k5 | 7 and 7.5 req/s, 10 min each | vllm | [`ic-l4-49476563184`](results/ic-l4-49476563184/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/xeDdkyclVzN9wNCIKy9gwc1XvMgEp1wn) |
| 2 | k3 (repeat) | concurrency 1, 64 requests | vllm | [`ic-l4-49481378259`](results/ic-l4-49481378259/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/NtO8WyRP6X6StkO61kHtyCuTZFL4rq9o) |
| 2 | k3 (repeat) | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49482255328`](results/ic-l4-49482255328/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/PqXrjMkcEHffJT6mfB1DnCJdTRaW0Fji) |
| 2 | k3 | 7 and 7.5 req/s, 10 min each | vllm | [`ic-l4-49491689152`](results/ic-l4-49491689152/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/eb2AnxEVEkAVcyZYqAWFKOSsyH8eBbs0) |
| 2 | fp8 | concurrency 1, 64 requests | vllm | [`ic-l4-49589399842`](results/ic-l4-49589399842/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/WgVao4ns0nMVl0dows56RWcMXZaz6QAa) |
| 2 | fp8 | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49591642715`](results/ic-l4-49591642715/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/FSQANCfmqvzxoFGUlRugsWYbFDVD9oai) |
| 2 | fp8 | 7 and 7.5 req/s, 10 min each | vllm | [`ic-l4-49605408328`](results/ic-l4-49605408328/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/iLyFP5tNm71JATHwkwcqVcJQHD1vg5pM) |
| 2 | fp8 | 8 and 8.5 req/s, 10 min each | vllm | [`ic-l4-49610745150`](results/ic-l4-49610745150/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/t0jsboIahee5XSANyUFqj887VFhK3ygp) |
| 2 | fp8 | 9 and 9.5 req/s, 10 min each | vllm | [`ic-l4-49616024397`](results/ic-l4-49616024397/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/P5mLCBW5X0T539byL0ABe3BaXwGtRPyO) |
| 2 | k3 + fp8 | concurrency 1, 64 requests | vllm | [`ic-l4-49623216818`](results/ic-l4-49623216818/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/NBgp15dwaZqPMU1K2iEjYebQpVXzVkCI) |
| 2 | k3 + fp8 | 4–6.5 req/s, 10 min each | vllm | [`ic-l4-49624279190`](results/ic-l4-49624279190/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/EwMPlH27vFVXIfFhbOKODvgGdNY0EGW4) |
| 2 | k3 + fp8 | 7 and 7.5 req/s, 10 min each | vllm | [`ic-l4-49637248616`](results/ic-l4-49637248616/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/VboNz8xFCdx3X0UwuMddNkf3OG5EwzpS) |
| 2 | k3 + fp8 | 8 and 8.5 req/s, 10 min each | vllm | [`ic-l4-49642396864`](results/ic-l4-49642396864/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/E13jALlS7hlmYe81UYg1IvxiZfpisRMs) |
| 2 | k3 + fp8 | 9 and 9.5 req/s, 10 min each | vllm | [`ic-l4-49647465577`](results/ic-l4-49647465577/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/hVYPytgu7IAbSwxnPXweCVpx7uzVCIKh) |
| 2 | k3 + fp8 | 10 and 11 req/s, 10 min each | vllm | [`ic-l4-49652786818`](results/ic-l4-49652786818/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/qyKpPFekI7tvNiDbXQ2X7JZChwUCfxgo) |
| 2 | k3 + fp8 | 12 and 13 req/s, 10 min each | vllm | [`ic-l4-49657957945`](results/ic-l4-49657957945/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/gpinDzX7Gt9mJkmbAGRl1IQO8FlAw7vk) |
| 2 | k3 + fp8, cap 64 | 9–10.5 req/s, 10 min each | vllm | [`ic-l4-49776372351`](results/ic-l4-49776372351/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/iq6PQLPK5rXEueCho53TUdawnw2qrsGb) |
| 2 | k3 + fp8, cap 96 | 9–11 req/s, 10 min each | vllm | [`ic-l4-49785237893`](results/ic-l4-49785237893/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/88cFhXzQQDZfem3mJVl416AQ4Whbepue) |
| 2 | k3 + fp8, prefix caching off | concurrency 1, 64 requests | vllm | [`ic-l4-49796304283`](results/ic-l4-49796304283/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/bXhK07JzvrZRFursYfwSpqgqybvBaVgs) |
| 2 | k3 + fp8, prefix caching off | 9–10.5 req/s, 10 min each | vllm | [`ic-l4-49797264537`](results/ic-l4-49797264537/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/w9XhSHaTEBbxhwcMi5hbtVOyFEnf3IxL) |
| 2 | k3 + fp8, search-replace | concurrency 1, 64 requests | vllm | [`ic-l4-49859723002`](results/ic-l4-49859723002/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/VIMnXdLgXaDlYYeUKbvIZPqsp2rMa6I1) |
| 2 | k3 + fp8, search-replace | 10, 12 and 14 req/s, 10 min each | vllm | [`ic-l4-49860843640`](results/ic-l4-49860843640/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/IK5EossYJ9mDxSx9y9J8t0DEgGgpvQf0) |
| 2 | baseline, search-replace | concurrency 1, 64 requests | vllm | [`ic-l4-49871497540`](results/ic-l4-49871497540/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/OtC7N20mbH2jc4Ypw5yKmHv0Zr6lAXeQ) |
| 2 | baseline, search-replace | 5 and 6 req/s, 10 min each | vllm | [`ic-l4-49873660094`](results/ic-l4-49873660094/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/KJKlEowCczhlMm3s2vqrw0o5CICieJIH) |
| 2 | baseline, search-replace | 3, 4 and 4.5 req/s, 10 min each | vllm | [`ic-l4-49880319958`](results/ic-l4-49880319958/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/a9kz8idynkpwExhjcaeqP6D1yPxicdb5) |
| 5 | baseline, on EKS | 3–6 req/s, 10 min each | vllm | [`ic-eks-53140199888`](results/ic-eks-53140199888/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/dULXEReCJ0r5IcFHOb5wE0kwDCx5n0d3) |
| 5 | k3 + fp8, on EKS | 3–12 req/s, 10 min each | vllm | [`ic-eks-53162715015`](results/ic-eks-53162715015/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/h2z389poTK6u7H7kETq8wENWWr55mWog) |
| 5 | k3 + fp8, on EKS, router cost | 5, 7.5 and 10 req/s, 10 min each | vllm, router | [`ic-eks-53265398870`](results/ic-eks-53265398870/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/oyQZ0abG2m0yjK7uEEIzE76fwk6aNPxi) |
| 5 | k3 + fp8, on EKS, 2 replicas | 16–24 req/s, 10 min each | router | [`ic-eks-53288286541`](results/ic-eks-53288286541/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/tQwFUGuUy9N3nyUqXwRX8ZJFEQ7ujBUs) |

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

**Stage 2, part 1 (December 14–15, 2026): speculative decoding.** Steady-state p95 time per output token (ms); k3 and k5 give both trials:

| Rate (req/s) | Baseline | k3 | k5 |
| ---: | ---: | ---: | ---: |
| 4 | 93.6 | 62.6 / 62.4 | 60.0 / 60.4 |
| 5 | 97.5 | 65.8 / 66.0 | 64.8 / 65.2 |
| 5.5 | 119.8 | 74.5 / 75.8 | 74.6 / 75.8 |
| 6 | 121.1 | 80.8 / 81.7 | 80.9 / 82.3 |
| 6.5 | 137.8 | 88.0 / 89.5 | 90.0 / 92.2 |
| 7 | | 102.1 | 108.0 |
| 7.5 | | 128.7 | 139.0 |

- **Qwen's default repetition penalty (1.1) blocked speculative decoding** in vLLM v0.11, and was on for every Stage 0 and 1 request. With it on, the baseline matched Stage 1 run A (passed at 4 req/s, failed at 4.5). With it off, the baseline passes at 5 req/s and answers are 8% shorter.
- **k3 and k5 both pass at 6.5 req/s and fail at 7**, against 5 for the baseline.
- **One user:** time per token is 58.5 ms for the baseline, 25.6–25.8 for k3 and 21.8–21.9 for k5.
- **k3 accepts 73–75% of its guessed tokens, k5 63–65%,** at every load.
- **The edits didn't change:** 98.4% parse for every setting, and mean similarity to the reference is 0.79–0.80 with the penalty off.

**Stage 2, part 2 (December 15, 2026): FP8 weights.** Single trials on a different node and zone from part 1. Steady-state p95 time per output token (ms):

| Rate (req/s) | fp8 | k3 + fp8 |
| ---: | ---: | ---: |
| 4 | 50.4 | 33.5 |
| 6.5 | 61.2 | 40.2 |
| 8.5 | 87.2 | 56.0 |
| 9 | 103.9 | 60.1 |
| 10 | | 76.2 |
| 11 | | 114.9 |

- **fp8 passes at 8.5 req/s and k3 + fp8 at 10**, against 5 for the baseline. k3 + fp8 tops out at about 11.3 req/s.
- **One user:** time per token is 35.0 ms with fp8 and 15.2 with k3 + fp8 (58.5 for the baseline).
- **The KV cache doubles** (206,288 tokens) and was never the limit: at most 28% full at fp8's breaking rate.
- **FP8 changes about a quarter of the edits** (72–73% identical to BF16's). Parse rate and similarity to the reference didn't change; a small loss in correctness wouldn't show in these checks.

**Stage 2, part 3 (December 16, 2026): batch caps and prefix caching,** on k3 + fp8, single trials.

- **Batch caps don't raise the limit.** With `--max-num-seqs 96`, k3 + fp8 passes at 10 req/s and breaks at 10.5 on TTFT (2.7 s); with 64 it passes only at 9 and can't complete more than 9.4 req/s. Without a cap it passes at 10 and breaks at 11 on time per token.
- **Prefix caching is worth about 1 req/s:** with it off, k3 + fp8 breaks at 10 req/s on time per token (106 ms).

**Stage 2, part 4 (December 16, 2026): diff output** (`output_format=search-replace`), single trials.

- **One user:** each edit is 30–37% faster (5.2 s against 8.2 for the baseline, 1.4 s against 1.9 for k3 + fp8).
- **Under load, no gain:** k3 + fp8 still passes at 10 req/s; the baseline drops from 5 to 3. Each prompt is about 2.5 times longer (rules plus a worked example).
- **74–77% of edits apply** (with the indentation rule), at every load, against 98% of whole-file edits parsing.

Write-up: [Stage 2](../../docs/stage-2.md).

**Stage 5, EKS check (January 1, 2027):** the baseline and k3 + fp8 on one L4 in AWS (`g6.xlarge`), single trials, each setting on a different node. The client ran in its own pod on the CPU node, not inside the vLLM pod as on GKE. Steady-state p95 time per output token (ms), next to the Stage 2 runs on GKE:

| Rate (req/s) | Baseline, EKS | Baseline, GKE | k3 + fp8, EKS | k3 + fp8, GKE |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 74.5 | | 28.4 | |
| 3.5 | 77.2 | 81.2 | | |
| 4 | 86.4 | 93.6 | | 33.5 |
| 4.5 | 86.1 | 92.0 | | |
| 5 | 91.8 | 97.5 | 33.8 | 34.8 |
| 5.5 | 105.2 | 119.8 | | 36.7 |
| 6 | 110.5 | 121.1 | | 38.8 |
| 7 | | | 40.8 | 42.2 |
| 9 | | | 58.5 | 60.1 |
| 10 | | | 77.9 | 76.2 |
| 11 | | | 108.6 | 114.9 |
| 12 | | | 180.2 | 207.4 |

- **Same limits on both clouds:** the baseline passes at 5 req/s and k3 + fp8 at 10.
- **p95 TTFT stays under 320 ms at every rate within the SLO,** and no request failed.
- **k3 accepts 73–74% of its guessed tokens,** as on GKE.
- **About 98% of edits parse,** at every rate and for both settings.

**Stage 5, router and two replicas (January 2, 2027):** k3 + fp8 on EKS, single trials. Steady-state p95 (ms):

| Replicas | Rate (req/s) | TTFT, direct | TTFT, router | Time per token, direct | Time per token, router |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 161 | 168 | 33.9 | 34.8 |
| 1 | 7.5 | 227 | 231 | 48.6 | 48.2 |
| 1 | 10 | 332 | 335 | 80.2 | 80.2 |
| 2 | 16 | | 193 | | 46.5 |
| 2 | 18 | | 240 | | 61.2 |
| 2 | 20 | | 297 | | 78.1 |
| 2 | 22 | | 907 | | 174.4 |
| 2 | 24 | | 23,490 | | 217.7 |

- **The router adds about 4 ms to the first token,** and almost nothing to the time per token.
- **Two replicas pass at 20 req/s, twice the limit of one,** and fail at 22.
- **The one-replica run failed validation:** 3 of 13,500 requests through the router got an error. The likely cause is fixed, and the two-replica run had none in 60,000.

Write-up: [Stage 5](../../docs/stage-5.md).
