# Roadmap: bulk code editing with a self-hosted coder model

Status as of **December 17, 2026**: Stages 0, 1, 2 and 6 done (Stage 2: speculative decoding, FP8 weights, batch caps, prefix caching and diff output, see [`stage-2.md`](stage-2.md); Stage 6: edit quality scored with tests, see [`stage-6.md`](stage-6.md)). Nothing below has been run yet unless a stage's write-up says so.

## The customer problem

A team has hundreds of Python files that all need the same kind of change, for example "add type hints", "replace deprecated API X with Y" or "add input validation". Doing it by hand is slow. Sending the whole codebase to a hosted model API may be too expensive, or not allowed by their data policy.

The proposed solution is a coding model the team hosts itself, on its own GPUs. It applies the instruction to every file in an overnight batch, and the repository's tests check that each edit is correct. The project ends with a recommendation that compares this against a hosted batch API on cost, quality and turnaround time.

The same model also serves interactive edits (one file, while a developer waits), where latency matters more than cost per file. Stages 1–2 measure and improve that; Stages 4 and 8 cover the overnight batch.

## Data

| Dataset | Role in this project |
| --- | --- |
| [InstructCoder](https://huggingface.co/datasets/happylkx/InstructCoder): about 114k Python (instruction, input code, edited code) examples | Realistic request traffic for load tests, then fine-tuning data in Stage 7 |
| CanItEdit: human-written code-editing benchmark with hidden tests, independent of InstructCoder | Held-out exam. Scores edit quality; never used for training |
| EditEval: human-written code-editing benchmark with tests, by the InstructCoder authors | Second exam, labelled in-distribution because it shares InstructCoder's style; never used for training |
| Real open-source Python repositories with test suites | Stand-in for the customer's code. Their tests decide whether an edit is correct |

## Stages

Each stage follows the same loop: push the system until something breaks or gets too slow, measure it, explain why, fix it, and record the cost of the fix. Each one gets a write-up in `docs/stage-N.md` with the sections **Problem / Observed / Why / Fix / Result / Tradeoff**.

| Stage | Work | Question it answers | GPU |
| --- | --- | --- | --- |
| 0 | Replace `Qwen/Qwen3-0.6B` with `Qwen/Qwen2.5-Coder-7B-Instruct`; load-test with InstructCoder prompts | What changes when a real model nearly fills a 24 GB L4? | 1 × L4 |
| 1 | Raise load until latency targets fail; SLO set to p95 TTFT ≤ 1 s and p95 time per output token ≤ 100 ms | How many requests per second can one L4 serve within the SLO, directly and through the gateway? | 1 × L4 |
| 2 | Speed up each edit and fit more users: prompt-lookup speculative decoding, FP8 weights, prefix caching, scheduler limits, diff output instead of whole files | How much lower can time per token and total edit time go on one L4, how much more load fits within the SLO, and at what quality cost? | 1 × L4 |
| 3 | Try a 14B model; it does not fit in BF16. On one L4: FP8 weights, FP8 weights plus FP8 KV cache, and 4-bit. Later, BF16 with tensor parallelism across two L4s on one node | Can one L4 serve a 14B model within the SLO, how many requests fit when the KV cache is small, and does the larger model edit better? | 1 × L4; 2 × L4 for tensor parallelism (needs GPU quota of 2) |
| 4 | Replace request-by-request API calls with an offline batch job (Kubernetes Job, queue, resumable, spot nodes) | How much cheaper is batch per file, and how does it survive preemption? | 1 × L4 |
| 5 | Two vLLM replicas with KEDA autoscaling, behind an existing LLM-aware router instead of the FastAPI gateway | Cold-start time, routing, and what scaling costs | 2 × L4 (needs GPU quota of 2) |
| 6 | Score edits with tests on CanItEdit and EditEval, then on real repositories | How good are the edits, measured by tests rather than by eye? | 1 × L4 |
| 7 | Improve quality step by step: prompt, then more context, then a LoRA fine-tune on InstructCoder, then compare with a hosted batch API | When is fine-tuning worth it compared with prompting? | 1 × A100 (spot) |
| 8 | Decision memo: cost per 1,000 files on L4, A100 and a hosted API, plus a demo | What should the customer actually do? | none |

**Order.** Stage numbers are names, not the order of work. The one-GPU stages come first: 2, 6, 4, 7, then 3 on one L4. The two-GPU work (Stage 3's tensor parallelism, then Stage 5) follows once the project has a GPU quota of 2.

- **Stage 6 comes early** because Stages 2 and 3 leave edit quality unmeasured: does FP8, 4-bit or a larger model edit better? Its tests answer that.
- **Stage 4 (batch) comes before Stage 5 (replicas)** because the customer's job is an overnight batch. Throughput and cost per file matter more than per-request latency, and a batch job calls vLLM directly, without a gateway.
- **Stage 3 runs just before its tensor-parallel part,** so all the 14B results are compared together and scored with Stage 6's tests.

## Related

- Current single-GPU baseline: [Benchmarks and findings](../README.md#benchmarks-and-findings)
- Earlier scaling ideas: [Further work — scaling and reliability](../README.md#further-work--scaling-and-reliability)
