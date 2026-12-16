# Stage 2: speed up each edit and fit more users on one L4

Status: **done.** Part 1, prompt-lookup speculative decoding, ran on December 14–15, 2026; part 2, [FP8 weights](#part-2-fp8-weights), on December 15; part 3, [batch caps and prefix caching](#part-3-batch-caps-and-prefix-caching), and part 4, [diff output](#part-4-diff-output), on December 16. FP8 KV cache moved to Stage 3.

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

## Part 2: FP8 weights

### Fix

**`--quantization fp8`:** vLLM converts the model's weights from BF16 (16 bits) to FP8 (8 bits) when it loads them, so each step reads half as many bytes, and the L4 can do the maths in FP8. The KV cache stays BF16. Two settings, in [`helm/vllm/experiments/`](../helm/vllm/experiments/):

- **fp8:** FP8 weights alone
- **k3 + fp8:** FP8 weights with k3 speculative decoding

Unlike speculative decoding, FP8 changes the model's outputs: each weight is rounded to 3 bits of precision instead of 7.

### Observed

All runs on December 15, 2026, vLLM direct, single trials. They ran on a different GPU node and zone from part 1 (us-east4-c instead of us-central1-b); part 1's two nodes differed by up to 3%.

**At start-up:** the model takes 8.1 GiB of GPU memory instead of about 15, and the KV cache holds 206,288 tokens instead of 93,840 (194,016 with k3).

**One user (concurrency 1):**

| | Baseline | k3 | fp8 | k3 + fp8 |
| --- | ---: | ---: | ---: | ---: |
| Mean time per token (ms) | 58.5 | 25.6 | 35.0 | 15.2 |
| Median time per edit (s) | 8.2 | 3.4 | 4.8 | 1.9 |
| Output tokens/s | 17.0 | 36.3 | 28.4 | 60.8 |
| p95 TTFT (ms) | 108 | 105 | 74 | 73 |

**Under load, steady-state p95 time per output token (ms), SLO ≤ 100:**

| Rate (req/s) | Baseline | k3 | fp8 | k3 + fp8 |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 93.6 | 62.4 | 50.4 | 33.5 |
| 5 | 97.5 | 66.0 | 52.4 | 34.8 |
| 5.5 | 119.8 | 75.8 | 57.7 | 36.7 |
| 6.5 | 137.8 | 89.5 | 61.2 | 40.2 |
| 7.5 | | 128.7 | 77.6 | 47.8 |
| 8.5 | | | 87.2 | 56.0 |
| 9 | | | 103.9 | 60.1 |
| 9.5 | | | 148.6 | 70.7 |
| 10 | | | | 76.2 |
| 11 | | | | 114.9 |
| 12 | | | | 207.4 |

- **No request failed in any run.** p95 TTFT stayed under 500 ms up to 11 req/s; every level that failed the SLO failed on time per token.
- **k3 + fp8 tops out at about 11.3 req/s.** At 12 and 13 req/s it still completed only 11.3 per second, the queue grew to over 1,000 requests, and p95 TTFT reached 3.5 s and 53 s.
- **Memory was never the limit:** at fp8's breaking rate the KV cache peaked at 28% full, and no request waited.
- **Acceptance is the same as with BF16:** k3 + fp8 accepts 73–75% of its guessed tokens at every load.
- **FP8 changes about a quarter of the edits.** 72–73% of edits are identical to BF16's at every rate tested, for fp8 vs the baseline and for k3 + fp8 vs k3. The others are mostly close (mean similarity about 0.9), but a few are quite different (as low as 0.15). Parse rate (98.4%) and mean similarity to the reference (0.79–0.80) didn't change.
- **With FP8, k3 changes edits too.** In principle speculative decoding doesn't change the output, and with BF16, 89% of k3's edits matched the baseline's at concurrency 1. With FP8 it's 77% (k3 + fp8 vs fp8), and 74–75% under load. Most likely FP8 rounding makes near-ties more common, so the different batch shapes speculative decoding uses tip more of them. Not verified.

### Why

- **One user:** each step reads the weights. FP8 halves that, so time per token drops 40%, not 50%: the rest of the step doesn't shrink. TTFT drops too, because reading the prompt is maths, which the L4 does faster in FP8. Speculative decoding can't speed that up.
- **Under load:** every step is cheaper, so the batch can grow further before time per token reaches 100 ms. k3 then gets about 2.2 tokens per step on top, so the gains multiply.
- **Edits change because of rounding:** at temperature 0 the model picks its top token. Where two tokens are nearly tied, FP8's small changes to the scores can swap them, and the rest of the edit follows a different path.

These are the usual explanations and fit the numbers; we didn't profile the GPU.

### Result

One L4 serves **8.5 code-edit requests per second within the SLO with fp8, and 10 with k3 + fp8**, against 5 for the baseline: 70% more and twice as many. Each edit is about 4× faster for one user (1.9 s against 8.2 s), and 4× faster at 4 req/s (median 2.7 s against 10.8 s). fp8 breaks between 8.5 and 9 req/s, k3 + fp8 between 10 and 11.

### Tradeoff

- **Quality is not measured, only checked coarsely.** Parse rate and similarity to the reference can't see a small loss in correctness, which lower precision would be expected to cause. Measuring it needs tests that run the code.
- **Outputs differ from BF16** for about a quarter of edits. If outputs must match BF16 exactly, k3 alone gives 30% more load with no change in principle.
- **FP8 KV cache** (`--kv-cache-dtype fp8`) wasn't tested: memory wasn't the limit here. It fits Stage 3's larger model, where memory will be tight.

### Runs

| Settings | Load | Results | Grafana |
| --- | --- | --- | --- |
| fp8 | concurrency 1 | [`ic-l4-49589399842`](../benchmarks/instructcoder/results/ic-l4-49589399842/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/WgVao4ns0nMVl0dows56RWcMXZaz6QAa) |
| fp8 | 4–6.5 req/s | [`ic-l4-49591642715`](../benchmarks/instructcoder/results/ic-l4-49591642715/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/FSQANCfmqvzxoFGUlRugsWYbFDVD9oai) |
| fp8 | 7 and 7.5 req/s | [`ic-l4-49605408328`](../benchmarks/instructcoder/results/ic-l4-49605408328/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/iLyFP5tNm71JATHwkwcqVcJQHD1vg5pM) |
| fp8 | 8 and 8.5 req/s | [`ic-l4-49610745150`](../benchmarks/instructcoder/results/ic-l4-49610745150/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/t0jsboIahee5XSANyUFqj887VFhK3ygp) |
| fp8 | 9 and 9.5 req/s | [`ic-l4-49616024397`](../benchmarks/instructcoder/results/ic-l4-49616024397/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/P5mLCBW5X0T539byL0ABe3BaXwGtRPyO) |
| k3 + fp8 | concurrency 1 | [`ic-l4-49623216818`](../benchmarks/instructcoder/results/ic-l4-49623216818/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/NBgp15dwaZqPMU1K2iEjYebQpVXzVkCI) |
| k3 + fp8 | 4–6.5 req/s | [`ic-l4-49624279190`](../benchmarks/instructcoder/results/ic-l4-49624279190/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/EwMPlH27vFVXIfFhbOKODvgGdNY0EGW4) |
| k3 + fp8 | 7 and 7.5 req/s | [`ic-l4-49637248616`](../benchmarks/instructcoder/results/ic-l4-49637248616/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/VboNz8xFCdx3X0UwuMddNkf3OG5EwzpS) |
| k3 + fp8 | 8 and 8.5 req/s | [`ic-l4-49642396864`](../benchmarks/instructcoder/results/ic-l4-49642396864/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/E13jALlS7hlmYe81UYg1IvxiZfpisRMs) |
| k3 + fp8 | 9 and 9.5 req/s | [`ic-l4-49647465577`](../benchmarks/instructcoder/results/ic-l4-49647465577/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/hVYPytgu7IAbSwxnPXweCVpx7uzVCIKh) |
| k3 + fp8 | 10 and 11 req/s | [`ic-l4-49652786818`](../benchmarks/instructcoder/results/ic-l4-49652786818/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/qyKpPFekI7tvNiDbXQ2X7JZChwUCfxgo) |
| k3 + fp8 | 12 and 13 req/s | [`ic-l4-49657957945`](../benchmarks/instructcoder/results/ic-l4-49657957945/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/gpinDzX7Gt9mJkmbAGRl1IQO8FlAw7vk) |

## Part 3: batch caps and prefix caching

### Fix

Two separate tests on k3 + fp8. Each changes one vLLM setting ([`helm/vllm/experiments/`](../helm/vllm/experiments/)):

- **Batch cap** (`--max-num-seqs 64` and `96`): vLLM puts at most that many requests in a batch, and the rest wait in its queue. No earlier run set this, and the default was never reached below 12 req/s. A smaller batch makes each step faster, at the cost of waiting before the first token.
- **Prefix caching off** (`--no-enable-prefix-caching`): vLLM v0.11 turns prefix caching on by default, so every earlier run reused the system prompt's KV cache across requests. With it off, each request computes it again.

### Observed

All runs were on December 16, 2026: vLLM direct, whole-file replies, single trials, on one GPU node in us-east4-c. The no-cap numbers are from part 2 (December 15, a different node in the same zone). Today's k3 + fp8 concurrency-1 control matched them: 15.3 ms per token, against 15.2.

**Steady-state p95 time per token / p95 TTFT (SLO ≤ 100 ms / ≤ 1 s; bold breaks it):**

| Rate (req/s) | No cap | Cap 96 | Cap 64 | Prefix caching off |
| ---: | --- | --- | --- | --- |
| 9 | 60 ms / 0.27 s | 61 ms / 0.28 s | 61 ms / 0.94 s | 72 ms / 0.33 s |
| 10 | 76 ms / 0.33 s | 78 ms / 0.55 s | 69 ms / **31 s** | **106 ms** / 0.45 s |
| 10.5 | | 85 ms / **2.7 s** | 69 ms / **46 s** | **141 ms** / 0.56 s |
| 11 | **115 ms** / 0.46 s | 91 ms / **15.8 s** | | |

- **Cap 64 tops out at 9.4 req/s.** At 10 and 10.5 req/s it still completed only 9.4 requests per second. On average 225 and 328 requests were in vLLM (running plus waiting), and TTFT grew to 31 and 46 s. Time per token stayed under 70 ms.
- **Cap 96 moves the break from time per token to TTFT.** At 11 req/s, time per token was 91 ms instead of 115, but requests waited: 199 in vLLM on average, with p95 TTFT at 15.8 s. It already broke at 10.5 req/s, on TTFT (2.7 s).
- **Prefix caching off breaks one level earlier,** at 10 req/s instead of 11, on time per token. For one user, p95 TTFT rises from 71 to 86 ms, and time per token is unchanged (15.5 ms).
- **No request failed.** Parse rate (98%) and similarity to the reference (0.79–0.80) are the same as with the defaults.
- **Three validation checks fail, but the measurements are fine.** The client-vs-vLLM checks fail at the heavily queued levels and at one user without prefix caching, because the gap goes over the checks' fixed tolerance. The client and vLLM agree within 3%.

### Why

- **A cap limits how many requests finish per second.** At these loads a request spends about 6–7 s in the batch, so 64 places finish at most about 9.4 requests per second (64 ÷ 6.8 s). Above that rate the queue, and with it TTFT, grows without limit. 96 places allow about 10.5 per second.
- **Without a cap, the batch grows instead.** Each step gets slower, so time per token rises with the load, and at 11 req/s it crosses 100 ms first. A 1 s TTFT budget is too small to absorb a growing queue, so trading TTFT for time per token doesn't pay with this SLO.
- **Without prefix caching,** the system prompt is computed again for every request. That work runs in the same steps as generation, so every step gets a little slower.

These are the usual explanations and fit the numbers; we didn't profile the GPU.

### Result

Neither change helps here. **k3 + fp8 with vLLM's defaults stays the best setting, at 10 req/s within the SLO.** With a cap of 96 it also passes at 10 req/s but breaks at 10.5; with 64 it passes only at 9. Prefix caching is worth about 1 req/s, so it stays on (the default). A cap could help with an SLO that allows a longer wait for the first token.

### Runs

| Settings | Load | Results | Grafana |
| --- | --- | --- | --- |
| cap 64 | 9–10.5 req/s | [`ic-l4-49776372351`](../benchmarks/instructcoder/results/ic-l4-49776372351/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/iq6PQLPK5rXEueCho53TUdawnw2qrsGb) |
| cap 96 | 9–11 req/s | [`ic-l4-49785237893`](../benchmarks/instructcoder/results/ic-l4-49785237893/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/88cFhXzQQDZfem3mJVl416AQ4Whbepue) |
| prefix caching off | concurrency 1 | [`ic-l4-49796304283`](../benchmarks/instructcoder/results/ic-l4-49796304283/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/bXhK07JzvrZRFursYfwSpqgqybvBaVgs) |
| prefix caching off | 9–10.5 req/s | [`ic-l4-49797264537`](../benchmarks/instructcoder/results/ic-l4-49797264537/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/w9XhSHaTEBbxhwcMi5hbtVOyFEnf3IxL) |

## Part 4: diff output

### Fix

**`output_format=search-replace`:** the model replies with only the changes, as SEARCH/REPLACE blocks, instead of the whole edited file. The benchmark applies the blocks to the input code before checking the result. Two settings: the baseline and k3 + fp8.

With the rules alone, the 7B model still replied with whole files. Each request now also carries one worked example as an earlier turn, and ends with a reminder. The prompt grows from 166 to about 410 tokens. A SEARCH also matches if the model dropped the code's indentation by a uniform amount.

### Observed

All runs were on December 16, 2026: vLLM direct, single trials, on one GPU node in us-east4-c. The whole-file numbers are from parts 1 and 2.

| | Baseline, whole | Baseline, search-replace | k3 + fp8, whole | k3 + fp8, search-replace |
| --- | ---: | ---: | ---: | ---: |
| Median output tokens (one user) | 140 | 88 | 137 | 80 |
| **Median time per edit, one user** | 8.2 s | **5.2 s** | 1.9 s | **1.4 s** |
| **Highest rate within the SLO** | 5 req/s | **3 req/s** | 10 req/s | **10 req/s** |
| Edits that work | 98% parse | **70–75% apply** | 98% parse | **76–77% apply** |

- **For one user, edits are 30–37% faster:** replies are about 40% shorter.
- **Under load, there's no gain.** k3 + fp8 passes at 10 req/s, as with whole files, but with p95 time per token at 98.6 ms instead of 76. It tops out at about 10.7 req/s (11.3 with whole files). The baseline passes only at 3 req/s; it misses at 4 and 4.5 by 1–2 ms (whole files: passes at 5).
- **A quarter of the edits don't apply,** at every load. The reply has no block, or a SEARCH that isn't in the code, or matches more than once. Without the indentation rule, only about half apply.
- **0.7–0.9% of replies hit the 1,024-token limit,** mostly by repeating the same lines (with whole files, none did). Edits that apply are about as similar to the reference (0.78–0.81) as whole-file edits (0.79–0.80).

### Why

- **One user:** time per edit is mostly generation, and replies are shorter.
- **Under load:** every request's prompt is about 2.5 times longer. Reading prompts runs in the same steps as generating, so each step gets slower. That cancels out the shorter replies, and for the baseline it's a net loss.
- **The short replies save little here** because InstructCoder's files are short: a whole edited file is about 140 tokens. On longer files the saving would be larger. Not tested.

These are the usual explanations and fit the numbers; we didn't profile the GPU.

### Result

**Whole-file replies stay the default for this workload.** Search-replace makes each edit faster for one user, but it doesn't fit more users on one L4, and a quarter of its edits don't apply. A tool using it would need a whole-file fallback for those. It would be worth testing again on longer files, or with a model that follows the format better.

### Runs

| Settings | Load | Results | Grafana |
| --- | --- | --- | --- |
| k3 + fp8, search-replace | concurrency 1 | [`ic-l4-49859723002`](../benchmarks/instructcoder/results/ic-l4-49859723002/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/VIMnXdLgXaDlYYeUKbvIZPqsp2rMa6I1) |
| k3 + fp8, search-replace | 10, 12 and 14 req/s | [`ic-l4-49860843640`](../benchmarks/instructcoder/results/ic-l4-49860843640/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/IK5EossYJ9mDxSx9y9J8t0DEgGgpvQf0) |
| baseline, search-replace | concurrency 1 | [`ic-l4-49871497540`](../benchmarks/instructcoder/results/ic-l4-49871497540/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/OtC7N20mbH2jc4Ypw5yKmHv0Zr6lAXeQ) |
| baseline, search-replace | 5 and 6 req/s | [`ic-l4-49873660094`](../benchmarks/instructcoder/results/ic-l4-49873660094/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/KJKlEowCczhlMm3s2vqrw0o5CICieJIH) |
| baseline, search-replace | 3, 4 and 4.5 req/s | [`ic-l4-49880319958`](../benchmarks/instructcoder/results/ic-l4-49880319958/) | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/a9kz8idynkpwExhjcaeqP6D1yPxicdb5) |

The two k3 + fp8 runs were validated before the indentation rule was added, so their `validation.md` files show 48–55% applying; the figures above are re-scored with the rule.
