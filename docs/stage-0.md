# Stage 0: a real code model on one L4

Status: **run on November 30, 2026.** Results and Grafana snapshots are under [Observed](#observed).

## Problem

The platform so far served `Qwen/Qwen3-0.6B`, a general chat model that uses about 1.2 GB of the L4's 24 GB, and was benchmarked with synthetic prompts (random 512 tokens in, 256 out). Neither looks like the workload in the [roadmap](ROADMAP.md): editing Python files on request. Stage 0 swaps in a code model that nearly fills the GPU and drives it with real code-edit requests, to get an honest baseline for later stages.

## What changed

| Change | Why |
| --- | --- |
| Model: `Qwen/Qwen2.5-Coder-7B-Instruct` | Code-specialised 7B model; 4 KV heads, so a small KV cache per token (see below) |
| `--max-model-len` 4096 → 8192, now set in `values.yaml` | A request carries a whole file in and a whole file out |
| `--gpu-memory-utilization 0.90` written out | vLLM's default, made visible because Stage 2 tunes it |
| Model cache (`emptyDir`) 10Gi → 30Gi | The 7B weights are about 15 GB; the old limit would evict the Pod during download |
| `benchmarks/instructcoder/load_test.py` | Sends InstructCoder edits at chosen concurrency levels (1–128 in run 2) and records TTFT, time per output token, latency, token counts |
| `run-instructcoder-benchmark.yml` and `instructcoder-dashboard.json` | Runs the load test inside the cluster against vLLM and through the gateway, and shows both in Grafana |
| `tests/smoke_test.py` reads the model id from `/v1/models` | Keeps working whichever model the chart serves |
| `run-final-benchmark.yml` model id | Points the synthetic `vllm bench serve` sweep at the new model |

The vLLM image stays at `v0.11.0`, so the only variable that changes is the model.

## Prediction (before running)

These numbers are worked out from the model config and dataset statistics. The cluster run checks them.

**Does it fit?** 7.6B parameters × 2 bytes (BF16) ≈ **15.2 GB** of weights. vLLM may use 0.90 × 24 GB ≈ 21.6 GB, leaving roughly **5 GB** for the KV cache after weights and working memory.

**KV cache per token.** From `config.json`: 28 layers, 4 KV heads, head size 128.
`2 (K and V) × 28 × 4 × 128 × 2 bytes = 57,344 bytes ≈ 57 KB per token`, so 5 GB holds about **87,000 tokens** across all running requests.

**How big are real requests?** First guess was 800 tokens in + 800 out. The InstructCoder validation split (5,708 examples) says otherwise:

| | Median | 90th percentile | 99th percentile | Max |
| --- | ---: | ---: | ---: | ---: |
| Input code (characters) | 375 | 754 | 1,255 | 2,144 |
| Reference output (characters) | 538 | 1,102 | 1,785 | 2,576 |

At roughly 3.5 characters per token, plus about 60 tokens of system prompt and instruction, a median request holds about **330 tokens** (99th percentile about 950). The KV cache could then hold a few hundred median requests at once. So at concurrency 32 the KV cache should **not** be the limit: compute and memory bandwidth should be.

**Speed for one user.** Each new token needs the full 15.2 GB of weights read from GPU memory. At the L4's roughly 300 GB/s, that is at least **~50 ms per output token** (about 20 tokens/s), versus about 7 ms measured for the 0.6B model on November 8. A median answer of ~150 tokens should take around **8 seconds** at concurrency 1.

**Cold start.** The Pod downloads about 15 GB before it can serve, so expect minutes rather than seconds. (Measured: about 12 minutes including the image pull; see Observed.)

## How the two runs are measured

The load generator runs **inside the vLLM pod**, not on a laptop, so no `kubectl port-forward` tunnel or home internet is in the path. It runs twice with the same seed, so both runs send the same requests:

| Run | Path | What it tells us |
| --- | --- | --- |
| `vllm` | load test → `127.0.0.1:8000` in the same pod | The engine's speed: model + GPU + vLLM settings |
| `gateway` | load test → gateway Service (CPU node) → vLLM Service → vLLM | What a user of the platform gets |

The difference between the two runs is the gateway's cost: one extra network hop, plus a Python proxy limited to 0.5 CPU.

**What is measured, and where:**

- **Client side, by `load_test.py`, per request:** time to first text (TTFT), total time, prompt and output tokens (from vLLM's `usage`), and why it stopped. Per level it computes throughput, p50/p95 TTFT, time per output token, and latency. It writes them to JSON/CSV and pushes them to the Pushgateway as `instructcoder_*{run_id, target, concurrency}`.
- **Server side, by Prometheus, every 15 s during the run:** vLLM's own TTFT histogram, running and waiting requests, KV cache usage, prefix cache hits, DCGM GPU utilisation, and the gateway container's CPU use and throttling.

**Prefix caching.** vLLM keeps the KV cache of prompts it has already seen. Each level and each run sends a different `cache_salt`, so no level reuses another's cached prompts. Without that, every run after the first would look faster than it is. The dashboard's prefix-cache panel should stay low; if it doesn't, the salt isn't working.

**Known limits:**
- The load generator shares the vLLM pod's CPUs with vLLM's API server. That affects both runs the same way, and the client is lightweight (async HTTP), but it isn't free.
- The two runs happen one after the other, not side by side.
- Each run is a single trial.

## How to run it

All billable steps go through the GitHub Actions workflows.

1. Run **Start GPU Inference Platform** (`start-platform.yml`) with confirmation `START_GPU_PLATFORM` and a zone. It creates the cluster and the L4 node and deploys vLLM and the gateway. **This starts billing.**
2. Record the cold start and the KV cache size vLLM reports at startup:

   ```bash
   kubectl get pods -l app=learning-vllm -o wide
   kubectl logs deploy/learning-vllm | grep -iE "KV cache|Maximum concurrency|model weights"
   ```

3. Run **Run InstructCoder Benchmark** (`run-instructcoder-benchmark.yml`) with confirmation `RUN_INSTRUCTCODER_BENCHMARK`. The defaults are concurrency `1,4,16,32,64,128`, 256 requests per level, and a 120 s cooldown (the settings of run 2). It installs or updates Prometheus, Grafana, DCGM Exporter and the Pushgateway, then runs both targets. With the defaults each target takes about 70 minutes (run 2 took 2 h 20 min for both). It creates no new node, but the GPU node keeps billing while it runs.
4. Watch it in Grafana. Port-forward Grafana, import `benchmarks/instructcoder/instructcoder-dashboard.json` (**Dashboards → New → Import**), and pick the run (`ic-l4-<workflow run id>`):

   ```bash
   kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
   ```

5. Download the `instructcoder-benchmark-<run id>-for-repo` artifact from the workflow run and commit its folder under `benchmarks/instructcoder/results/`. It is the same as the `instructcoder-benchmark-<run id>` artifact but without the generated text, which copies dataset code and can contain credential-like example strings. Then fill in the sections below.
6. Shut down with **Terraform Destroy (GKE)** (`DESTROY_GKE`), or scale the GPU pool to 0. Pushgateway and Prometheus data go with the cluster; the artifact and committed files are the record.

## Observed

**Startup, November 30, 2026 (single run):**
- Weights in GPU memory: **14.25 GiB** (predicted 14.2 GiB).
- KV cache: **5.01 GiB = 93,840 tokens** (predicted about 87,000). The 57 KB-per-token formula holds.
- Cold start: **about 12 minutes** (image pull 6 min, weight download 3 min, load and warm-up 3 min).

**Learning:** the 7B model takes longer to start than Kubernetes' default 10-minute rollout deadline, so the Deployment was marked failed while the Pod was still loading. The chart now allows 30 minutes.

**Benchmark, November 30, 2026.** Two runs, each a single trial:

| Run | Concurrency levels | Requests per level | Grafana snapshot | Raw results |
| --- | --- | ---: | --- | --- |
| 1 | 1, 2, 4, 8, 16, 32 | 64 | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/Tp3UVPY9RexdzuTo73in44BJ8P8rxTe2) | [`ic-l4-46343730003`](../benchmarks/instructcoder/results/ic-l4-46343730003/) |
| 2 | 1, 4, 16, 32, 64, 128 | 256 | [snapshot](https://snapshots.raintank.io/dashboard/snapshot/fjVr2Xt7GTrqZdPv7ek0QnTlUF7mtHYH) | [`ic-l4-46518294819`](../benchmarks/instructcoder/results/ic-l4-46518294819/) |

Run 2, straight to vLLM (all requests succeeded; median request 164 prompt + 137 output tokens):

| Concurrency | Output tok/s | TTFT p50 / p95 (ms) | Time per output token (ms) | Latency p50 (s) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 17.1 | 91 / 106 | 58.4 | 8.0 |
| 4 | 65.3 | 139 / 180 | 60.2 | 8.3 |
| 16 | 234.2 | 146 / 797 | 63.9 | 8.9 |
| 32 | 387.6 | 168 / 1,484 | 72.8 | 10.2 |
| 64 | 565.3 | 220 / 2,920 | 87.4 | 12.8 |
| 128 | 692.2 | 1,389 / 5,811 | 115.6 | 17.4 |

- Through the gateway: within 1% of these throughputs at every level.
- KV cache use peaked at 34%. Prefix cache hits were 18%, from the shared system prompt.
- Gateway CPU peaked at 0.25 of its 0.5 cores; throttled in up to 5% of periods, only at concurrency 128.

**Learning:** run 1 (64 requests per level) measured 14% less throughput at concurrency 32. With few requests per level, the last requests of each level run with fewer neighbours and drag the average down. Use enough requests per level (here, 256).

## Why

- **One user is limited by memory bandwidth.** 58 ms per token at concurrency 1 (predicted ≥ 50 ms): each token reads all 15 GB of weights.
- **Batching shares that read.** At concurrency 64 the GPU produces 33× the tokens per second, while each user's time per token rises only 1.5×.
- **At 128, throughput gains flatten.** Throughput rises only 22% over concurrency 64, and each user's time per token goes from 87 to 116 ms. The median time to first token of 1.4 s comes mostly from the opening burst: all 128 requests start at once and wait for each other's prompts, and with 256 requests they are half the sample. After the burst, p95 time to first token was about 0.34 s ([Stage 1](stage-1.md)). vLLM's waiting queue peaked at 19, most likely during that burst. The KV cache was at most 34% full, so it was not the limit, as predicted.

## Result

On one L4, Qwen2.5-Coder-7B serves code edits at 17 tok/s for a single user and about 690 tok/s at concurrency 128. A median edit takes 8 s alone, 13 s at concurrency 64 and 17 s at 128. The gateway adds no measurable cost up to 128.

## Tradeoff

Concurrency trades each user's latency for throughput. Up to 16, latency barely moves (8.0 → 8.9 s median) for 14× the throughput. Concurrency 64 gives 33× the throughput for 60% more latency. Going to 128 adds 22% throughput, but each user's tokens slow from 87 to 116 ms. Where to stop depends on a latency target, which Stage 1 sets.
