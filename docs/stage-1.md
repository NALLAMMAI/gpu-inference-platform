# Stage 1: how much traffic one L4 serves within a latency target

Status: **done.** Three runs on December 1, 2026: run A, a repeat on another node (run B), and the same load through the gateway (run C).

## Problem

Stage 0 measured throughput at a fixed number of requests in flight. A customer needs a different number: how many edit requests per second one L4 can take while each developer still gets a responsive edit.

## SLO

For an interactive edit (one file, a developer waiting):

- p95 time to first token ≤ 1 s
- p95 time per output token ≤ 100 ms (about 10 tokens/s or faster per user)
- no failed requests

## Fix (to the measurement)

Stage 0's load test started all N requests at once, so the first N waited for each other's prompts. In Stage 0 run 2 at concurrency 128, the first 128 requests had a median time to first token of 4.1 s; the rest, 0.27 s. Stage 1 changes how load is measured:

- **Arrival rate:** requests arrive at random times at a set rate (open loop), like independent users.
- **Steady state:** statistics leave out each level's start-up and final drain.
- **Validation of every run:** the client sent on time, its numbers agree with vLLM's own, and the edits don't change with load.

## Observed

Run A (`ic-l4-46580939598`): vLLM direct, 10 minutes per rate, single trial ([Grafana snapshot](https://snapshots.raintank.io/dashboard/snapshot/mKcZfKdwqBILpjT2gVS07kZmdnvNzqCL), [results](../benchmarks/instructcoder/results/ic-l4-46580939598/)).

| Rate (req/s) | Avg in flight | Output tok/s | TTFT p95 (ms) | Time per token p95 (ms) | Latency p50 (s) | SLO |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 3 | 37 | 458 | 248 | 81.6 | 10.7 | pass |
| 3.5 | 44 | 522 | 258 | 85.1 | 11.1 | pass |
| 4 | 61 | 643 | 295 | 99.9 | 12.3 | pass, at the edge |
| 4.5 | 67 | 697 | 323 | 101.2 | 12.8 | fail |
| 5 | 77 | 741 | 329 | 107.3 | 13.5 | fail |

- **No queue:** vLLM never made a request wait (waiting stayed at 0), and the KV cache was 10–25% full.
- **The measurements hold up:**
  - time per token agrees with vLLM's own to within 0.2%, and requests in flight to within 2%,
  - time to first token is 25–33 ms higher than vLLM's (HTTP).
- **The edits didn't change with load:** 98% parse at every rate, 90% are identical to the 3 req/s edit, and mean similarity is 0.99. This shows consistency, not correctness; tests check correctness in Stage 6.
- **One prompt loops:** InstructCoder example 407 makes the model repeat `5d` until the 1,024-token cap, at every rate.

Run B (`ic-l4-46749287837`): run A repeated, vLLM direct ([Grafana snapshot](https://snapshots.raintank.io/dashboard/snapshot/siKIIflHJm8ZaXMv6ueFdmD4e5Ha1X2Z), [results](../benchmarks/instructcoder/results/ic-l4-46749287837/)). Run C (`ic-l4-46761395373`): 3.5 and 4 req/s through the gateway ([Grafana snapshot](https://snapshots.raintank.io/dashboard/snapshot/65FZk2wuQ0sB1NDZpGDMTrQCc2Bh0l81), [results](../benchmarks/instructcoder/results/ic-l4-46761395373/)). Single trials.

| Rate (req/s) | Run | TTFT p95 (ms) | Time per token p95 (ms) | Latency p50 (s) | SLO |
| ---: | --- | ---: | ---: | ---: | --- |
| 3 | B | 257 | 84.1 | 11.0 | pass |
| 3.5 | B | 274 | 88.2 | 11.5 | pass |
| 3.5 | C (gateway) | 296 | 88.4 | 11.6 | pass |
| 4 | B | 323 | 107.5 | 12.9 | fail |
| 4 | C (gateway) | 358 | 107.5 | 12.9 | fail |
| 4.5 | B | 347 | 107.9 | 13.5 | fail |
| 5 | B | 362 | 115.5 | 14.4 | fail |

- **Run B was 3–8% slower than run A at every rate**, on a different node, with the same throughput. At 4 req/s, p95 time per token went from 99.9 to 107.5 ms.
- **The gateway added 22–35 ms to p95 time to first token and nothing to time per token.** Its CPU peaked at 0.29 of its 0.5-core limit.
- **Two run B requests failed before any response** (connection errors at 0.0 s). The likely cause is a client keep-alive race in the load test, not the server; this is unverified. Run C passed validation; run B failed it only because of these two errors.

## Why

- **Time per token sets the limit, not time to first token.** vLLM puts every running request into one batch. Each step reads the 15 GB of weights once for the whole batch, plus every request's cached context. Reading the weights alone takes about 50 ms at the L4's 300 GB/s memory bandwidth; Stage 0 measured 58 ms per token with one request in flight. More requests make each step longer, so everyone's tokens slow down. At about 60 requests in flight, the step reaches about 100 ms.
- **Time to first token stays low because nothing queues:** a new request joins the batch at the next step.

## Result

One L4 serves about **3.5 code-edit requests per second** (about 45 in flight) within the SLO, directly or through the gateway. 4 req/s is at the edge: it passed once (99.9 ms) and failed twice (107.5 ms).

## Tradeoff

From 3 to 5 req/s, throughput rises 62% (458 → 741 tok/s), while p95 time per token rises 31%. The SLO stops between 3.5 and 4 req/s. Going from 4 to 5 adds 15% throughput for 7% slower tokens, but crosses the target. A looser target, such as 110 ms per token, would allow about 4.5 req/s.
