# Benchmarks

| Benchmark | Model | When | What it measures |
| --- | --- | --- | --- |
| [InstructCoder code-edit benchmark](instructcoder/README.md) | `Qwen/Qwen2.5-Coder-7B-Instruct` | Stage 0 and 1, from November 30, 2026 | Real code-edit requests on one L4: throughput, TTFT, time per token, vLLM vs gateway, requests per second within a latency SLO, edits checked under load. **The current benchmark.** |
| [Edit quality with tests](edit_quality/README.md) | `Qwen/Qwen2.5-Coder-7B-Instruct` | Stage 6, December 16–17, 2026 | Share of edits that pass the task's tests on CanItEdit and EditEval, and on click, more-itertools and boltons with their own tests |
| [Official `vllm bench serve` sweep](final-benchmark/README.md) | `Qwen/Qwen3-0.6B` | November 8, 2026 | Synthetic 512-in / 256-out requests at concurrency 1–32, published to Grafana |
| [Early experiments](early-experiments/) | `Qwen/Qwen3-0.6B` | November 4–5, 2026 | First checks, kept for history: [bursts through the gateway and continuous batching](early-experiments/gateway-tests.md), and [sustained load sent directly to vLLM](early-experiments/exploratory-results.md) |

Stage write-ups with the analysis are in [`docs/`](../docs/): [Stage 0](../docs/stage-0.md), [Stage 1](../docs/stage-1.md).

Results are committed as raw JSON and CSV next to the script that produced them. Every measurement is a single trial unless its page says otherwise.

## Costs and safety

The GKE GPU VM incurs charges while it is running. Scale the GPU node pool back to zero or run the Terraform destroy workflow when experiments finish. The API is intentionally internal to the cluster and exposed only through temporary port-forwarding.
