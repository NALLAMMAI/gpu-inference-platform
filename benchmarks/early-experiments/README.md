# Early experiments (November 4–5, 2026)

The first load tests, with the small `Qwen/Qwen3-0.6B` model on one L4, run from Cloud Shell through a port-forward. They are superseded by the [InstructCoder benchmark](../instructcoder/README.md) and kept for history.

- [`gateway-tests.md`](gateway-tests.md) (November 4): bursts of 1–20 requests through the FastAPI gateway, and a staggered-arrival test showing vLLM admitting new requests into a running batch.
- [`exploratory-results.md`](exploratory-results.md) (November 5): about 60 s of closed-loop load sent directly to vLLM, with three prompt types, Grafana screenshots and findings.

The scripts and charts they use stay in [`benchmarks/`](../): `load_test.py`, `load_test_continuous_batching.py`, `final-benchmark.py`, `final-results.json` and `charts/`.
