# Stage 2: speed up each edit and fit more users on one L4

Status: **in progress.** Part 1, prompt-lookup speculative decoding, ran on December 14–15, 2026. FP8, prefix caching, scheduler limits and diff output are still to do.

## Problem

Stage 1 found that one L4 serves about 3.5–4 code-edit requests per second within the SLO (p95 TTFT ≤ 1 s, p95 time per output token ≤ 100 ms, no failed requests). Time per token sets the limit. A code edit mostly repeats the input file, so many output tokens could be copied from the prompt instead of generated one at a time.

## Fix

**Prompt-lookup (n-gram) speculative decoding.** Each step, vLLM looks for the last few output tokens in the prompt and guesses that the tokens after them come next. The model checks all the guesses in one pass and keeps them up to the first wrong one. Two settings, in [`helm/vllm/experiments/`](../helm/vllm/experiments/):

- **k3:** guess 3 tokens per step
- **k5:** guess 5 tokens per step

The model checks every guess, so in principle the output is the same as without speculative decoding.

**First, turn off Qwen's default repetition penalty.** vLLM applies the model's recommended sampling settings to every request that doesn't set its own. Qwen2.5-Coder's include `repetition_penalty` 1.1, and vLLM v0.11 skips speculative decoding for any request with a repetition penalty. The first k3 run guessed no tokens at all. The chart now sets the penalty to 1.0 (off) for every setting, so the baseline was measured again.

## Observed

All runs: vLLM direct, Poisson arrivals, 10 minutes per rate, and 64 requests at concurrency 1. Results and Grafana snapshots are under [Runs](#runs). The baseline is a single trial; k3 and k5 were each run twice, on December 14 and 15. The two days ran on different GPU nodes (the node pool was scaled to 0 in between), and the trials agree to within 3%. The 7 and 7.5 req/s levels ran only on December 15.

**One user (concurrency 1):**

| | Baseline | k3 | k5 |
| --- | ---: | ---: | ---: |
| Mean time per token (ms) | 58.5 | 25.8 / 25.6 | 21.9 / 21.8 |
| Median time per edit (s) | 8.2 | 3.4 / 3.4 | 2.8 / 2.8 |
| Output tokens/s | 17.0 | 36.0 / 36.3 | 41.4 / 41.6 |
| Guessed tokens accepted | | 75% | 63–65% |
| Tokens accepted per guess | | 2.2 | 3.2 |
| Output tokens that came from guesses | | 54–55% | 59–60% |

**Under load, steady-state p95 time per output token (ms), SLO ≤ 100:**

| Rate (req/s) | Baseline | k3 | k5 |
| ---: | ---: | ---: | ---: |
| 4 | 93.6 | 62.6 / 62.4 | 60.0 / 60.4 |
| 5 | 97.5 | 65.8 / 66.0 | 64.8 / 65.2 |
| 5.5 | 119.8 | 74.5 / 75.8 | 74.6 / 75.8 |
| 6 | 121.1 | 80.8 / 81.7 | 80.9 / 82.3 |
| 6.5 | 137.8 | 88.0 / 89.5 | 90.0 / 92.2 |
| 7 | | 102.1 | 108.0 |
| 7.5 | | 128.7 | 139.0 |

- **No request failed in any run.** p95 TTFT stayed under 600 ms; every level that failed the SLO failed on time per token.
- **Acceptance doesn't change with load:** k3 accepts 73–74% at every rate, k5 64%.
- **The edits didn't change:** 98.4% parse and mean similarity to the reference is 0.79–0.80 for the baseline, k3 and k5. At concurrency 1, 57 of 64 k3 edits are identical to the baseline's. The other 7 differ slightly, probably from floating-point near-ties between tokens; not verified.
- **The KV cache is 13% smaller with speculative decoding:** 81,568 tokens instead of 93,840.
- **The repetition penalty mattered on its own.** With it on, the baseline passed at 4 req/s (99.9 ms) and failed at 4.5, the same as Stage 1 run A. Turning it off made answers 8% shorter (168 → 154 tokens on average at concurrency 1), with the same parse rate and similarity 0.76 → 0.78. Whether that's better quality isn't shown.

## Runs

The final k3 and k5 runs (December 15) and the baseline they're compared with (December 14), vLLM direct. Every run is listed in the [InstructCoder benchmark README](../benchmarks/instructcoder/README.md#runs).

| Settings | Load | Results | Grafana |
| --- | --- | --- | --- |
| baseline | concurrency 1 | [`ic-l4-49383214291`](../benchmarks/instructcoder/results/ic-l4-49383214291/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/L3xn2xl8xrCjZJlp19JdWXXZvdnx1NQw) |
| baseline | 3.5–5 req/s | [`ic-l4-49386088580`](../benchmarks/instructcoder/results/ic-l4-49386088580/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/dJvafU00F4r1FhBOQzTfevcqLcBvVZ6o) |
| baseline | 5.5–6.5 req/s | [`ic-l4-49396826755`](../benchmarks/instructcoder/results/ic-l4-49396826755/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/plYqDxJTvu2xFSk4jH3jw8JVc5WjekSg) |
| k3 | concurrency 1 | [`ic-l4-49481378259`](../benchmarks/instructcoder/results/ic-l4-49481378259/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/NtO8WyRP6X6StkO61kHtyCuTZFL4rq9o) |
| k3 | 4–6.5 req/s | [`ic-l4-49482255328`](../benchmarks/instructcoder/results/ic-l4-49482255328/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/PqXrjMkcEHffJT6mfB1DnCJdTRaW0Fji) |
| k3 | 7 and 7.5 req/s | [`ic-l4-49491689152`](../benchmarks/instructcoder/results/ic-l4-49491689152/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/eb2AnxEVEkAVcyZYqAWFKOSsyH8eBbs0) |
| k5 | concurrency 1 | [`ic-l4-49467204487`](../benchmarks/instructcoder/results/ic-l4-49467204487/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/wZjZmMzTnLU2F34TsdgQd7S7ItkP4udy) |
| k5 | 4–6.5 req/s | [`ic-l4-49467498940`](../benchmarks/instructcoder/results/ic-l4-49467498940/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/G9Tg5STH0NjTEJOGbN6bWVBQbHxrvpeV) |
| k5 | 7 and 7.5 req/s | [`ic-l4-49476563184`](../benchmarks/instructcoder/results/ic-l4-49476563184/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/xeDdkyclVzN9wNCIKy9gwc1XvMgEp1wn) |

## Why

- **One user:** each step's time is mostly reading the 15 GB of weights, about 50 ms (Stage 1). Checking 3 or 5 extra tokens in the same pass costs little, so every accepted guess is an almost free token. k5 accepts about one more token per step than k3, so it's 15% faster.
- **Under load:** with about 90 requests in flight, each step also does real work for every token it checks: 4 per request with k3, 6 with k5. k5 throws away 1.8 guessed tokens per request per step, k3 0.8, so k5's steps get longer and cancel its gain. This is the usual explanation and fits the numbers; we didn't profile the GPU to show it.
- **Why acceptance is high:** a code edit copies most of the input file. On work that copies less from the prompt, such as new code or chat, the gain would be smaller. Not measured.
- **Smaller KV cache:** most likely vLLM reserves more working memory for checking guesses when it sizes the cache at start-up. Not verified.

## Result

With the penalty off and k3, one L4 serves **6.5 code-edit requests per second within the SLO**, up from 5 for the baseline: 30% more, comparing the highest rates that passed. Each edit takes about half as long at every load tested (median 4.9 vs 10.8 s at 4 req/s). k3 and k5 both break between 6.5 and 7 req/s; rates were tested in steps of 0.5.

## Tradeoff

- **k3 vs k5:** k5 is 15% faster for one user, k3 has 5–7% lower p95 time per token at 7–7.5 req/s and lower TTFT under load. Both fit the same load. The deployment target is a shared server, so **k3 is the setting to keep**. k4 wasn't tested.
- **Memory:** 13% less KV cache, which didn't limit these loads.
- **Workload:** the gain depends on edits copying their input. No quality cost was measured.
