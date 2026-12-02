# Official vLLM concurrency sweep (November 8, 2026)

**[Grafana benchmark dashboard snapshot](https://snapshots.raintank.io/dashboard/snapshot/2byWLRtxB1OAgjZseZNeXhtIgRnvNNFh)** — public, read-only historical dashboard with 14 panels. Dashboard source: [`monitoring/gpu-inference-dashboard.benchmark.json`](../../monitoring/gpu-inference-dashboard.benchmark.json).

The **November 8, 2026** benchmark ran the official `vllm bench serve` client inside the `learning-vllm` pod on the NVIDIA L4 node, targeting `127.0.0.1:8000/v1/chat/completions` (not the FastAPI gateway). It used **128 requests at each of six concurrency levels** (768/768 completed), synthetic requests of **512 input tokens** and **256 output tokens**, with approximately **180 seconds between levels**. Results were published to Pushgateway, collected in Prometheus, and visualized in Grafana. The co-located client may consume GPU-node CPU/RAM, so these figures should not be interpreted as isolated server-only capacity.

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

**Metric definitions:** TTFT = time to first generated token; TPOT = time per output token after the first; P95 = 95th percentile across measured requests; output tokens/s = aggregate generated output tokens per elapsed second; requests/s = completed requests per elapsed second. Client-reported benchmark metrics differ from rolling Prometheus server-side TTFT/ITL measurements. The GPU telemetry panel values are not included in the table, and zero sampled waiting requests would not rule out brief queues between scrapes.

## Files

- [`benchmark-monitoring.md`](benchmark-monitoring.md): how results flow to Pushgateway, Prometheus and Grafana, and how the setup was verified.
- [`run-concurrency-sweep.sh`](run-concurrency-sweep.sh) and [`publish-metrics.py`](publish-metrics.py): the sweep and the Pushgateway publisher; [`.github/workflows/run-final-benchmark.yml`](../../.github/workflows/run-final-benchmark.yml) runs them in the cluster.
- [`results/`](results/): raw `vllm bench serve` JSON per concurrency level and `summary.csv`.
