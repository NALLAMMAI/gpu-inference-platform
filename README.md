# GPU Inference Platform

A hands-on learning project for deploying an **OpenAI-compatible LLM inference service** on **Google Kubernetes Engine (GKE)**, with infrastructure managed by **Terraform**, applications deployed using **Helm**, and CI/CD orchestrated through **GitHub Actions**.

The platform serves an LLM using **vLLM** on one **NVIDIA L4 GPU**. The Helm chart now configures **`Qwen/Qwen2.5-Coder-7B-Instruct`** ([Stage 0](docs/stage-0.md), deployed and benchmarked with code-edit traffic on November 30, 2026). The earlier benchmark results below were measured with **`Qwen/Qwen3-0.6B`**. A **FastAPI gateway** runs separately on a CPU node and forwards inference requests to vLLM over the cluster network. An optional monitoring stack uses **Prometheus**, **Grafana**, and **NVIDIA DCGM Exporter** to observe the GPU and vLLM scheduler.

> **Infrastructure lifecycle:** The GKE cluster and NVIDIA L4 GPU resources are provisioned on demand using Terraform and GitHub Actions. After benchmarking, the infrastructure can be destroyed to avoid ongoing GPU and compute costs. Benchmark results, Grafana dashboard configurations, and deployment manifests are preserved in GitHub for reproducibility.

## Architecture

![GKE CPU and GPU Node Pool Architecture](docs/gke-architecture.png)

The diagram shows the current **single-GPU benchmark layout**: the FastAPI gateway and monitoring stack run in the CPU node pool, while vLLM and the temporary `vllm bench serve` client run inside the **same `learning-vllm` pod** on the L4 GPU node. The client primarily generates HTTP traffic using CPU, while the model server uses the NVIDIA L4 for inference. The cluster namespaces (`default` and `monitoring`) are logical groupings; node-pool selection and scheduling determine where workloads execute.

### Why does most monitoring run on the CPU node pool?

Prometheus scrapes, stores, and queries metrics; Grafana displays dashboards; Pushgateway receives benchmark results; and Prometheus Operator manages monitoring resources. **None needs GPU compute.** Scheduling these components on `cpu-pool` saves the GPU node's CPU and RAM capacity for vLLM scheduling, tokenization, request handling, and inference. It also reduces monitoring-induced interference in performance measurements. The CPU node also hosts the FastAPI gateway, so it isn't dedicated to monitoring alone. Monitoring could technically be scheduled on the GPU node if scheduling constraints and capacity allowed, but it would compete for the same host resources.

### Why does NVIDIA DCGM Exporter run on the GPU node?

**DCGM Exporter needs local access to NVIDIA GPU/driver telemetry** to expose hardware metrics such as GPU utilization, VRAM usage, power consumption, and temperature. It therefore runs in the `monitoring` namespace **on the L4 GPU node**. Prometheus on the CPU node can scrape its HTTP metrics endpoint over the Kubernetes network; Grafana queries Prometheus. DCGM Exporter does not need to run on the CPU node alongside Prometheus, and Prometheus does not need direct physical GPU access.

```text
Client (Cloud Shell / local laptop)
               |
               | HTTP /v1/chat/completions
               v
     [kubectl port-forward: 8080]
               |
               v
     GKE cluster: gpu-inference-learning
     |
     +-- CPU pool: cpu-pool (1 x e2-standard-2)
     |     |
     |     +-- FastAPI gateway Pod
     |           Service: learning-gateway-gateway:8080
     |                  |
     |                  | Internal Kubernetes HTTP
     |                  v
     +-- GPU pool: gpu-l4-pool (0 or 1 x g2-standard-4)
           |
           +-- vLLM Pod: Qwen/Qwen2.5-Coder-7B-Instruct (earlier benchmarks: Qwen/Qwen3-0.6B)
                 NVIDIA L4: 24 GB VRAM
                 Service: learning-vllm:8000
                 Routes: /v1/models, /v1/chat/completions, /metrics
```

**Division of responsibilities:** FastAPI receives and forwards API requests; vLLM handles tokenization, inference scheduling, continuous batching, KV-cache management, and response generation; the L4 runs the underlying transformer computations. Services are **ClusterIP/internal**, not publicly exposed.

## Infrastructure

| Component | Configuration |
| --- | --- |
| Cloud | Google Cloud / GKE Standard, one zone with a free L4 (searched automatically, us-central1 first) |
| Cluster | `gpu-inference-learning` |
| CPU node pool | `cpu-pool`: 1 × `e2-standard-2` (2 vCPUs, 8 GB RAM, 100 GB boot disk) |
| GPU node pool | `gpu-l4-pool`: 0 or 1 × `g2-standard-4` (4 vCPUs, 16 GB RAM, 100 GB boot disk) |
| GPU | 1 × NVIDIA L4, 24 GB VRAM when GPU pool is scaled to 1 |
| Model/server | `Qwen/Qwen2.5-Coder-7B-Instruct` via vLLM `v0.11.0` (Stage 0, benchmarked November 30, 2026); earlier benchmarks below used `Qwen/Qwen3-0.6B` |
| Applications | FastAPI gateway on CPU pool, vLLM on GPU pool |
| IaC / delivery | Terraform + GCS remote state, GitHub Actions OIDC/WIF, Helm |

The GPU pool can exist with **zero worker nodes**. CPU-only infrastructure still incurs cloud charges; an active L4 node adds GPU/VM charges. GPU quota approval does not guarantee zonal capacity.

## Repository layout

| Path | Purpose |
| --- | --- |
| [`terraform/`](terraform/) | GKE cluster, CPU pool, optional NVIDIA L4 GPU pool, remote-state backend |
| [`helm/vllm/`](helm/vllm/) | vLLM Deployment and internal Service, GPU resource request and scheduling |
| [`helm/gateway/`](helm/gateway/) | FastAPI gateway, ConfigMap-backed application code and internal Service |
| [`benchmarks/`](benchmarks/) | Concurrency, varied-prompt and staggered-arrival load tests, final results JSON and reproducible script |
| [`benchmarks/instructcoder/`](benchmarks/instructcoder/) | Code-edit load test using InstructCoder validation examples, its Grafana dashboard, and results (Stage 0 onward) |
| [`benchmarks/README.md`](benchmarks/README.md) | Index of the benchmarks; the current one is [`benchmarks/instructcoder/`](benchmarks/instructcoder/README.md) |
| [`monitoring/`](monitoring/) | Prometheus/Grafana Helm values, DCGM Exporter, vLLM ServiceMonitor and original Grafana dashboard |
| [`tests/`](tests/) | Inference smoke-test script for a live cluster; gateway tests in [`tests/gateway/`](tests/gateway/) that run locally against a fake vLLM |
| [`dev/`](dev/), [`Makefile`](Makefile), [`pyproject.toml`](pyproject.toml) | Local development without a GPU: fake vLLM server, `make check` / `make run-gateway`, Python deps via uv |
| [`.github/workflows/`](.github/workflows/) | Validation, provision, scale, deploy, destroy, and combined startup workflows |
| [`docs/stage-0.md`](docs/stage-0.md) | Stage 0 write-up: switching to a 7B code model, predictions, run steps |
| [`docs/stage-1.md`](docs/stage-1.md) | Stage 1 write-up: latency SLO, requests per second one L4 serves within it |
| [`docs/stage-2.md`](docs/stage-2.md) | Stage 2 write-up: speculative decoding, the repetition-penalty finding, FP8 weights, batch caps, prefix caching and diff output, with requests per second within the SLO |
| [`docs/stage-6.md`](docs/stage-6.md) | Stage 6 write-up: scoring edits with tests on CanItEdit and EditEval, and on three real repositories with their own tests; the Stage 2 speed-ups cost no measurable quality |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Staged plan: bulk code editing with a self-hosted coder model, from one GPU to batch jobs and fine-tuning |
| [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md) | Guide for AI coding agents: architecture, safety rules for billable resources, local checks, conventions |
| [`.claude/`](.claude/) | Claude Code permission rules, hooks that block destructive cloud commands and auto-format Python, local dev server definitions |

## Start the platform

### One workflow (recommended)

Use **[Start GPU Inference Platform](.github/workflows/start-platform.yml)** from **Actions → Run workflow**, on branch `main`. Enter the confirmation text:

```text
START_GPU_PLATFORM
```

Leave **zone** at `auto` (the default). The workflow tries every North American zone that has L4s, us-central1 first, and reserves the first free L4 with a Compute Engine reservation. Each try takes seconds, so a stockout no longer costs a cluster build. It then builds the cluster in that zone, releases the reservation once the GPU node is up (the node keeps its GPU), and names the zone in the run summary. The reservation also deletes itself after 2 hours if a run dies. You can pick one zone instead. The workflow refuses to start in a different zone while a cluster exists, because moving a cluster means deleting it. Every other workflow looks up the cluster's zone itself. The project's GPU quota is still one GPU at a time (`GPUS_ALL_REGIONS = 1`); each region has its own L4 quota of 1.

The workflow runs these operations in order:

1. Authenticate GitHub Actions to Google Cloud using OIDC and Workload Identity Federation.
2. Find a zone with a free L4 and reserve it.
3. Initialize Terraform from the GCS remote state and create the GKE cluster, CPU pool (1 node), and GPU pool (**0 nodes**) in that zone.
4. Apply Terraform again with `gpu_node_count=1` to provision the NVIDIA L4 worker, which uses the reservation.
5. Configure `kubectl`, wait for both node pools to become Ready, and release the reservation.
6. Install the vLLM Helm chart and wait for readiness.
7. Install the FastAPI gateway Helm chart and verify deployments/Services.

**Note:** The combined startup workflow has completed end to end (cluster, L4 node, vLLM and gateway) several times. It creates billable resources. A failed workflow **does not automatically roll back** infrastructure already created: inspect the run and run the destroy workflow if you are stopping.

### Individual workflows (alternative)

These remain useful for learning and troubleshooting:

| Order | Workflow | Input |
| --- | --- | --- |
| 1 | [Terraform Apply (CPU-only GKE)](.github/workflows/terraform-apply.yml) | `DEPLOY_CPU_ONLY` |
| 2 | [Scale NVIDIA L4 GPU Node Pool](.github/workflows/terraform-scale-gpu.yml) | GPU count `1`; confirmation `SCALE_GPU` |
| 3 | [Deploy vLLM](.github/workflows/deploy-vllm.yml) | `DEPLOY_VLLM`; optional `values_file` (see below) |
| 4 | [Deploy FastAPI Gateway](.github/workflows/deploy-gateway.yml) | Manually dispatch |

**Sampling defaults:** vLLM applies the model's recommended sampling settings to any request that doesn't set its own. For Qwen2.5-Coder these include `repetition_penalty` 1.1, so every Stage 0 and Stage 1 request ran with it (found December 14, 2026). vLLM v0.11 skips speculative decoding for any request with a repetition penalty. From Stage 2 the chart sets it to 1.0 (off) with `generationConfigOverride` in `helm/vllm/values.yaml`; the model's other defaults stay.

**vLLM experiments:** Deploy vLLM's `values_file` input takes a file from [`helm/vllm/experiments/`](helm/vllm/experiments/), such as `helm/vllm/experiments/spec-ngram-k3.yaml`. Its `extraArgs` are added to vLLM's arguments. Running the workflow again with `values_file` empty goes back to the baseline in `helm/vllm/values.yaml`. The workflow records the settings name (`baseline` or the file's name) on the vLLM pod, and the InstructCoder benchmark saves it, with the image and every vLLM argument, in `vllm-settings.json` next to its results. The k3 and k5 settings ran on December 14–15, 2026: with k3, one L4 serves 6.5 code-edit requests per second within the SLO, against 5 without speculative decoding ([Stage 2](docs/stage-2.md)). `fp8.yaml` (FP8 weights) and `spec-ngram-k3-fp8.yaml` (FP8 weights plus k3) ran on December 15, 2026: 8.5 and 10 requests per second within the SLO, with about a quarter of the edits changed by FP8's rounding ([Stage 2, part 2](docs/stage-2.md#part-2-fp8-weights)). Capping the batch (`--max-num-seqs` 64 or 96) or turning prefix caching off didn't raise that limit (December 16, 2026; [Stage 2, part 3](docs/stage-2.md#part-3-batch-caps-and-prefix-caching)). Asking for only the changes (SEARCH/REPLACE blocks) makes each edit about a third faster for one user but fits no more users, and a quarter of those edits don't apply ([Stage 2, part 4](docs/stage-2.md#part-4-diff-output)). Scored with tests on CanItEdit and EditEval, all of these settings edit about equally well: 47–48.5% and 62–63% of edits pass (December 16–17, 2026; [Stage 6](docs/stage-6.md#part-1-results)).

**Prerequisites:** A GCP project with billing enabled, the needed GKE/Compute APIs and GPU quotas, the preconfigured GitHub repository variables (`GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, `GCP_SERVICE_ACCOUNT`, `TF_STATE_BUCKET`), authorized Workload Identity Federation, and an existing GCS bucket for Terraform state, whose name is set in `TF_STATE_BUCKET`. For `zone=auto`, the workflow's service account also needs `compute.reservations.create`, `.delete`, `.get` and `.list` (for example a small custom role).

### Verify after startup

In Cloud Shell or another environment authenticated to the project:

```bash
# Use the zone the Start run reported in its summary.
gcloud container clusters get-credentials gpu-inference-learning \
  --zone <ZONE> --project <YOUR_PROJECT_ID>

kubectl get nodes -o wide
kubectl get pods -o wide
kubectl get svc learning-vllm learning-gateway-gateway
```

For direct inference through the gateway, start a port-forward in one terminal:

```bash
kubectl port-forward svc/learning-gateway-gateway 8080:8080
```

From another terminal, check the forwarded API:

```bash
curl -sS http://localhost:8080/v1/models
```

To verify response generation, run the smoke test or load tests below. Local port-forwarding is a temporary development access method, not a public endpoint.

## Benchmarks and findings

Initial benchmarks from **November 4, 2026** measured client-observed latency and aggregate **output-token** throughput on the L4. Results are individual trials, not statistically robust production benchmarks.

| Concurrency | Identical-prompt aggregate throughput |
| ---: | ---: |
| 1 | 52.31 output tokens/s |
| 5 | 135.73 output tokens/s |
| 10 | 279.30 output tokens/s |
| 20 | **318.95 output tokens/s** |

At concurrency 20 with varied prompts: **20/20 succeeded**, **1.987 s** wall-clock, and **273.76 output tokens/s**. Different prompt/output lengths limit direct comparison with the identical-prompt test.

The **staggered-arrival** experiment sent three longer requests at approximately t=0 and two short requests at t=1 second. The later requests completed while the original three were still active. Samples from vLLM's `/metrics` endpoint showed:

```text
running requests: 0 -> 3 -> 4 -> 3 -> 0
waiting requests: 0 in observed samples
```

This is evidence of **dynamic request admission consistent with continuous batching**; it does not directly measure GPU batch membership at each token step or quantify speedup against static batching.

See the [full results, caveats, and charts](benchmarks/early-experiments/gateway-tests.md), including:

- [Throughput vs. concurrency](benchmarks/charts/throughput-vs-concurrency.svg)
- [Average latency vs. concurrency](benchmarks/charts/latency-vs-concurrency.svg)
- [Client-observed staggered request lifetime](benchmarks/charts/continuous-batching-request-lifetime.svg)
- [Sampled vLLM running/waiting requests](benchmarks/charts/continuous-batching-scheduler-metrics.svg)

### Reproduce load tests

With the gateway port-forward running, from the repository root:

These early scripts default to `Qwen/Qwen3-0.6B`; pass `--model` to match the deployed model.

```bash
python3 -m pip install --user httpx
python3 benchmarks/load_test.py 5 --mode identical
python3 benchmarks/load_test.py 20 --mode varied
python3 benchmarks/load_test_continuous_batching.py --delay 1
```

For real code-edit traffic, [`benchmarks/instructcoder/load_test.py`](benchmarks/instructcoder/load_test.py) sends InstructCoder edit requests at the concurrency levels you choose (Stage 0 ran 1–128) and records TTFT, time per output token, latency and token counts. It can hold a fixed number of requests in flight (`--concurrency`) or send them at random times at a set rate (`--rate`, like independent users), and reports `steady_*` statistics that leave out each level's start-up burst and final drain. After each run, [`validate.py`](benchmarks/instructcoder/validate.py) checks that the measurements are sound (the client sent on time, enough steady requests, the client's numbers agree with vLLM's own) and that the saved edits parse and don't change with load. It reads the model id from `/v1/models` and gives every level its own vLLM `cache_salt`, so repeated requests don't hit the prefix cache. Reportable numbers come from the **[Run InstructCoder Benchmark](.github/workflows/run-instructcoder-benchmark.yml)** workflow (confirmation `RUN_INSTRUCTCODER_BENCHMARK`). It runs the script inside the vLLM pod twice with the same requests: straight to vLLM, then through the gateway Service. It pushes each level to the Pushgateway for the [InstructCoder Grafana dashboard](benchmarks/instructcoder/instructcoder-dashboard.json) and uploads the JSON/CSV as two artifacts: the full results, and a copy without the generated text (made by [`strip_outputs.py`](benchmarks/instructcoder/strip_outputs.py)) to commit. Both ran on the cluster on November 30, 2026 (Grafana snapshots of [run 1](https://snapshots.raintank.io/dashboard/snapshot/Tp3UVPY9RexdzuTo73in44BJ8P8rxTe2) and [run 2](https://snapshots.raintank.io/dashboard/snapshot/fjVr2Xt7GTrqZdPv7ek0QnTlUF7mtHYH)); results and analysis in [Stage 0](docs/stage-0.md). Every run since, with its results and snapshot, is listed in the [InstructCoder benchmark README](benchmarks/instructcoder/README.md).

A quick check from a laptop through a port-forward works too, but its timings include the tunnel, so don't report them:

```bash
uv run python benchmarks/instructcoder/load_test.py --concurrency 1 --num-requests 4
```

To inspect vLLM metrics, use a **separate** port-forward:

```bash
kubectl port-forward svc/learning-vllm 8000:8000
```

Then in another terminal:

```bash
curl -sS http://localhost:8000/metrics | grep -i 'num_requests'
```

### Final incident-analysis concurrency benchmark — November 5, 2026

The final experiment used **16 rotating incident-analysis prompts** with an average input size of **387.7 tokens**, `max_tokens=256`, and no worker think time. Each worker sent one request at a time and immediately submitted another after the complete response. Tests ran for 60-second admission windows with 300-second cooldowns, **directly through a port-forward to vLLM** (bypassing the FastAPI gateway).

| Workers | Completed requests | Requests/sec | Aggregate output tokens/sec | p95 end-to-end latency | Errors |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 108 | 1.78 | 455.35 | 2.359 s | 0 |
| 8 | 193 | 3.12 | 798.50 | 2.671 s | 0 |
| 16 | 313 | 5.01 | 1,281.51 | 3.400 s | 0 |

Aggregate output throughput grew **2.81×** from 4 to 16 workers, while p95 completion latency increased about **44%**. This is consistent with a throughput–latency tradeoff from increased concurrent inference. Sampled vLLM waiting requests remained at zero, and KV-cache occupancy was visually around 5% at 16 workers; 30-second Prometheus scrapes may miss transient waiting. **No throughput plateau or maximum-user capacity was established.**

All three runs were single trials. Shared prompt prefixes and repeated scenarios may benefit from prefix caching; nearly every response reached the 256-token cap. These are bounded-output serving measurements, **not proof of incident-response quality or production capacity**.

- [Detailed experimental findings and Grafana screenshots](benchmarks/early-experiments/exploratory-results.md)
- [Recorded results JSON](benchmarks/final-results.json)
- [Benchmark Python script](benchmarks/final-benchmark.py)

### Official vLLM concurrency sweep — November 8, 2026

**[View the 14-panel Grafana benchmark snapshot](https://snapshots.raintank.io/dashboard/snapshot/2byWLRtxB1OAgjZseZNeXhtIgRnvNNFh)** (public, read-only, historical snapshot; not a live dashboard).

The **November 8, 2026** benchmark ran the official `vllm bench serve` client inside the `learning-vllm` pod on the NVIDIA L4 node, targeting `127.0.0.1:8000/v1/chat/completions` (not the FastAPI gateway). **Only one GPU was used.** The GitHub-hosted Actions runner was CPU-only and coordinated `kubectl exec`, copied result files, and published CSV-derived metrics to the in-cluster Pushgateway; it did not execute model inference or require an external GPU/self-hosted runner. It used **128 requests at each of six concurrency levels** (768/768 completed), synthetic requests of **512 input tokens** and **256 output tokens**, with approximately **180 seconds between levels**. Results were published to Pushgateway, collected in Prometheus, and visualized in Grafana. The co-located client may consume GPU-node CPU/RAM, so these figures should not be interpreted as isolated server-only capacity.

| Concurrent requests | Output throughput (output tok/s) | Request throughput (requests/s) | Mean TTFT (ms) | P95 TTFT (ms) | Mean TPOT (ms) | P95 TPOT (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 132.87 | 0.52 | 60.36 | 69.01 | 7.32 | 7.39 |
| 2 | 252.97 | 0.99 | 47.36 | 58.02 | 7.74 | 7.84 |
| 4 | 451.67 | 1.76 | 78.04 | 102.51 | 8.48 | 8.58 |
| 8 | 760.81 | 2.97 | 109.21 | 185.30 | 9.92 | 10.12 |
| 16 | 1,179.06 | 4.61 | 166.97 | 368.55 | 12.56 | 12.99 |
| 32 | 1,611.44 | 6.30 | 244.34 | 740.52 | 18.28 | 18.95 |

**Findings:** Aggregate output throughput increased **12.1×**, from 132.87 to 1,611.44 output tokens/s (concurrency 1 → 32). Meanwhile mean TPOT increased from **7.32 to 18.28 ms** and P95 TTFT from **69.01 to 740.52 ms**. Going from concurrency 16 to 32 increased output throughput by approximately **37%** while mean TPOT rose approximately **46%**, illustrating diminishing throughput gains and a throughput–latency tradeoff. Mean and P95 TPOT remained relatively close, whereas the TTFT tail widened markedly at higher load. This was one run per concurrency level, not a repeated statistical comparison; no saturation ceiling or production-safe concurrency target was established.

**Live TTFT interpretation (first-test spike):** The initial concurrency-1 interval in the Grafana *Live TTFT over time (mean)* panel showed a longer plateau around **35–37 ms**, with later shorter plateaus and a final peak near **39 ms**. **Warm-up effects are a plausible but unverified explanation**: initial requests might encounter cold execution paths/caches or GPU clock ramp-up after idle. Another important factor is test duration: 128 requests at concurrency 1 took approximately **246 s**, whereas concurrency 32 took about **20 s**. The live chart computes a **two-minute rolling server-side mean**, so long tests generate longer plateaus and short tests can appear heavily smoothed. The zero-looking gaps primarily indicate periods with no new TTFT observations and should not be interpreted as zero-latency first tokens. The separate **client-side** benchmark reported **60.36 ms** mean TTFT at concurrency 1 and **244.34 ms** at concurrency 32, so the live spike cannot establish that concurrency 1 is intrinsically slower. To investigate warm-up, repeat concurrency 1 with a controlled warm-up and compare repeated measurements, aligned with the live monitoring series.

Dashboard plots include output and request throughput, **combined Mean/P95 TTFT**, **combined Mean/P95 TPOT**, and throughput versus mean TPOT, alongside live GPU/vLLM telemetry. The latest editable dashboard definition is [`monitoring/gpu-inference-dashboard.benchmark.json`](monitoring/gpu-inference-dashboard.benchmark.json). The [official benchmark workflow](.github/workflows/run-final-benchmark.yml) and [benchmark metrics publisher](benchmarks/) provide the reproducible pipeline.

### Gateway streaming fix — local measurement, November 15, 2026

Until this change, the FastAPI gateway read vLLM's **entire** response before returning anything. For `"stream": true` requests this meant every token reached the client at once, at the end. **Time to first token through the gateway was roughly the full response time.** None of the benchmarks above were affected: the Nov 4 load tests didn't request streaming, and the Nov 5 and Nov 8 benchmarks bypassed the gateway.

The gateway now forwards streamed chunks as vLLM sends them, reuses one connection pool, and closes the upstream request if the client disconnects, so vLLM can stop generating. Measured locally with [`dev/ttft_probe.py`](dev/ttft_probe.py) against the **fake vLLM**, configured to resemble the Nov 8 L4 concurrency-1 means (60 ms TTFT, 7.3 ms per token, 256 tokens). This shows a 10-request sequential run, not a GPU measurement:

| Path | Mean TTFT (ms) | P95 TTFT (ms) |
| --- | ---: | ---: |
| Fake vLLM direct | 63.2 | 63.9 |
| Gateway, **before** (buffered) | 2,219.4 | 2,225.9 |
| Gateway, **after** (streaming passthrough) | 65.8 | 67.1 |

After the change, the gateway adds about **1.6 ms** of TTFT relative to the direct path in the same run (64.2 ms direct). Raw results: [`benchmarks/gateway-streaming/local-2026-11-15.json`](benchmarks/gateway-streaming/local-2026-11-15.json). **Not yet verified on GKE.** The next cluster session should run `dev/ttft_probe.py` against both the gateway and vLLM port-forwards.

## Interactive Grafana benchmark dashboard

**[View the public Grafana snapshot — GPU Inference (November 5, 2026)](https://snapshots.raintank.io/dashboard/snapshot/9WBYMrSxAy3BhRiCADuB8eZkMJL1tYhx)**

This is a **public, read-only snapshot** of the seven-panel GPU and vLLM monitoring dashboard, captured for the November 5, 2026 concurrency benchmark. It includes GPU utilization, VRAM allocation, temperature, power, KV-cache occupancy, running requests, and waiting requests. The snapshot is **historical and does not update live** or require the GKE cluster to stay running.

The [original Grafana dashboard JSON](monitoring/gpu-inference-dashboard.original.json) is archived separately for restoring panel configurations. Recorded throughput and latency are in the [benchmark report](benchmarks/early-experiments/exploratory-results.md).

## GPU and vLLM monitoring

The benchmark environment included **Prometheus, Grafana and NVIDIA DCGM Exporter**. DCGM exposed GPU utilization, framebuffer VRAM usage, temperature and power, while vLLM exposed running requests, waiting requests and KV-cache occupancy. The original seven-panel **GPU Inference** dashboard has been preserved as Grafana's `dashboard.grafana.app/v2` JSON resource.

The repository includes:

- [Prometheus/Grafana stack values](monitoring/stack-values.yaml)
- [DCGM Exporter values](monitoring/dcgm-values.yaml)
- [vLLM ServiceMonitor](monitoring/vllm-servicemonitor.yaml)
- [Original Grafana dashboard configuration](monitoring/gpu-inference-dashboard.original.json)
- [Monitoring deployment and metric verification instructions](monitoring/README.md)

**Reproducibility status:** The monitoring configuration reflects the setup used during the benchmark, but a **clean end-to-end rebuild from the committed files has not been verified**. The normal Start Platform workflow deploys the cluster, vLLM and gateway; it does **not currently install the monitoring stack automatically**. The original dashboard JSON preserves panel definitions and queries, not historical Prometheus samples.

## Further work — scaling and reliability

The staged plan for the next phase (a self-hosted coder model for bulk code editing, from one L4 to batch jobs and fine-tuning) is in [docs/ROADMAP.md](docs/ROADMAP.md).

The current benchmark evaluates **one NVIDIA L4 GPU** with concurrency levels 1–32. Output throughput continued to increase at concurrency 32, but mean TPOT and P95 TTFT rose substantially; the system's saturation point and production-ready capacity have **not** been established.

- **Find the single-GPU saturation point:** Extend the concurrency sweep beyond 32, repeat each level with a controlled warm-up, and evaluate variable input/output token lengths rather than only the fixed 512-input/256-output synthetic workload. Compare throughput against P95 TTFT, TPOT, GPU utilization, and KV-cache occupancy.
- **Scale inference capacity:** Evaluate multiple vLLM replicas and GPU nodes with request routing/load balancing and autoscaling. This is **future work**, not part of the completed single-GPU experiment; it requires additional GPU quota and incurs additional cost.
- **Automate monitoring and validation:** Restore Prometheus, Grafana, and DCGM Exporter on a clean deployment; verify scrape targets and dashboard panels as part of the deployment workflow.
- **Evaluate production-readiness:** Test load spikes, failures and recovery, request authentication, and latency-based scaling policies before broader use.

The completed [benchmark results](benchmarks/final-benchmark/results/) and [Grafana snapshot](https://snapshots.raintank.io/dashboard/snapshot/2byWLRtxB1OAgjZseZNeXhtIgRnvNNFh) provide a baseline for future scaling comparisons.

## Shut down to control costs

Run **[Terraform Destroy (GKE)](.github/workflows/terraform-destroy.yml)** from GitHub Actions and enter:

```text
DESTROY_GKE
```

It removes the **Terraform-managed** GKE cluster and node pools. When the cluster is deleted, its Pods, Deployments and internal Services disappear as well. It intentionally **does not delete** the externally managed Terraform state bucket, GitHub repository, Workload Identity Federation setup, or standalone resources not in Terraform state.

Verify:

```bash
gcloud container clusters list --project=<YOUR_PROJECT_ID>
gcloud compute instances list --project=<YOUR_PROJECT_ID>
gcloud compute disks list --project=<YOUR_PROJECT_ID>
```

Also inspect any independently created disks, load balancers, reserved IPs, NAT resources or storage, and review Google Cloud Billing (which can report costs with a delay). **Do not manually delete the GCS state bucket** if you intend to resume using the existing Terraform workflows.

## Security notes

This is a learning environment, not a production-hardened deployment. The services are internal, and the FastAPI gateway currently does not implement application-level authentication. Avoid publicly exposing inference endpoints without authentication, use least-privilege IAM, and keep credentials/TF state out of source control. Always shut down unused billable resources.
