# Stage 5: scale vLLM with load, and route requests between replicas

Status: **in progress**. Part 1 ran on December 28–29, 2026, the first check of Part 2 on January 1, 2027, and tests A and B of Part 3 on January 2. Tests C to F have not run yet.

## Problem

One L4 serves 10 code-edit requests per second within the SLO with k3 + fp8, and tops out at about 11.3 ([Stage 2](stage-2.md)). Beyond that, requests queue and the first token takes seconds. More load needs more GPUs, but only while the load lasts: an idle GPU node costs as much as a busy one.

That raises three questions:

1. **Scaling:** can the platform add a GPU node and a vLLM replica when load rises, and remove them when it falls, without breaking the SLO or losing requests?
2. **Cold start:** a new replica took about 12 minutes to serve on GKE ([Stage 0](stage-0.md)), not counting the time to create a node. What happens to users meanwhile, and how much shorter can it get?
3. **Routing:** with several replicas, does it matter which one gets a request?

## Design

```text
load test -> router (CPU node) -> vLLM replica 1 (GPU node 1)
                               -> vLLM replica 2 (GPU node 2, only under load)

Prometheus reads vLLM's metrics -> KEDA adds or removes replicas
                                -> Karpenter adds or removes GPU nodes for them
```

| Part | Choice | Why |
| --- | --- | --- |
| Cluster | Amazon EKS, `g6.xlarge` GPU nodes (1 × L4 each) | Same GPU as the earlier stages, one replica per node. The GKE setup stays as it is |
| GPU nodes | [Karpenter](https://github.com/aws/karpenter-provider-aws), 0 to 2 nodes | Creates a node when a vLLM pod has nowhere to run, and removes it when empty |
| Replicas | [KEDA](https://github.com/kedacore/keda) 2.21.2, 1 to 2 replicas | Can scale on a Prometheus query |
| Router | [vLLM production-stack](https://github.com/vllm-project/production-stack) router 0.1.14, instead of the FastAPI gateway | Finds ready vLLM pods through the Kubernetes API, and has several routing methods to compare |
| Model | Qwen2.5-Coder-7B-Instruct with k3 + fp8 | The best Stage 2 setting |

**What to scale on: requests in flight per replica** (`vllm:num_requests_running` plus `vllm:num_requests_waiting`). Queue length and KV cache use don't work as early signals here: up to its limit, one L4 had no queue and plenty of free memory. Stage 2 measured, for k3 + fp8:

| Rate (req/s) | Mean in flight | SLO |
| ---: | ---: | --- |
| 7.5 | 35 | pass |
| 10 | 73 | pass |
| 11 | 118 | fail |

The first target is **35 per replica**: scale up at about 7.5 req/s, before the limit of 10. Part 3 tests whether that's early enough.

**Always at least one replica.** With none, there's no vLLM metric to scale on, and the first user would wait for a whole cold start.

## Part 1: scaling and routing with a fake vLLM

A local Kubernetes cluster (`kind`) with [`dev/fake_vllm.py`](../dev/fake_vllm.py) in place of vLLM, scaling from 1 to 8 replicas. It needs no GPU. The fake server gets two new settings: a limit on requests at once, so load causes a queue, and a start-up delay.

It passes when:

- replicas go up under load and back to 1 afterwards, without going up and down repeatedly,
- a new replica gets requests only once it's ready,
- no request fails when a replica is removed. An edit can take over a minute under load, so the pod must finish its requests before it stops,
- the router sends edits of the same file to the same replica.

This checks the configuration only. It says nothing about real speed.

**Result (28–29 December 2026, one run per routing method): passes with session routing, not with prefix-aware routing.** Load went from 3 to 40 req/s for 150 seconds, then back to 3, over 200 files.

| | Prefix-aware | Session |
| --- | ---: | ---: |
| Failed requests | 1,150 of 7,000 | 0 of 6,662 |
| Replicas that served requests | 7 of 8; one served 5,842 of 5,850 | 8 of 8, 458 to 2,392 each |
| Back to 1 replica | not within the test | yes |

- **Prefix-aware routing doesn't use new replicas for files it has already seen.** It keeps sending a file to the replica that served it first, however busy that one is. All 200 files had reached the first replica before the others were ready.
- **Session routing does.** The client sends a file ID in the `x-session-id` header, and the router picks the replica from it. When replicas are added or removed, only some files move. With 4 fixed replicas, all edits of each of 200 files went to one replica, 172 to 212 requests each. It ignores load too, so one very busy file can still overload its replica.
- **The queue from before the scale-up stays on the first replica.** About 1,550 requests were in flight when all 8 were ready, about 60 seconds after the load rose. A real cold start is much longer, so test E matters.

To run it: `make kind-up`, then `make kind-forward` and `make kind-scale-test`.

## Part 2: EKS

Terraform for the cluster in its own folder and state, and GitHub Actions workflows to start, deploy and destroy it, with typed confirmations as on GKE. Settings that only fit GKE, such as the GPU node label, become chart values. The load test moves to its own pod on a CPU node; today it runs inside the vLLM pod, which doesn't work with two of them.

First check: one replica on `g6.xlarge`, sent requests directly, at 7.5 and 10 req/s. The GPU is the same as on GKE but the machine isn't, so the earlier numbers need confirming before anything is compared with them.

**Result (January 1, 2027, one 10-minute trial per rate): one L4 has the same limit on EKS as on GKE.** The check covered the 16-bit baseline as well as k3 + fp8. Each run started at 3 req/s and stopped after two rates broke the SLO. Steady-state p95 time per output token (ms, limit 100):

| Setting | Rate (req/s) | EKS | GKE ([Stage 2](stage-2.md)) | SLO |
| --- | ---: | ---: | ---: | --- |
| Baseline | 5 | 91.8 | 97.5 | pass |
| Baseline | 5.5 | 105.2 | 119.8 | fail |
| k3 + fp8 | 10 | 77.9 | 76.2 | pass |
| k3 + fp8 | 11 | 108.6 | 114.9 | fail |

- **The limit is 5 req/s for the baseline and 10 for k3 + fp8, on both.** At 10 req/s, 73 requests were in flight on both, so the scaling target from Stage 2 still applies.
- **EKS was 2–6% faster in mean time per token at the rates within the SLO that both ran, and equal at 10 req/s.** Stage 1 saw 3–8% between two GKE nodes, so this doesn't show that one cloud is faster.
- **No request failed.** Time per token broke the SLO each time, not time to first token.
- **The two settings ran on different `g6.xlarge` nodes.** Deploying k3 + fp8 made Karpenter create a second node, because the new pod started while the old one still held the GPU.
- **The router only got a smoke test.** The load went straight to vLLM; test A measures the router.

Every rate is on the [benchmark page](../benchmarks/instructcoder/README.md#findings).

## Part 3: measurements

| Test | Setup | Measures |
| --- | --- | --- |
| A. Router cost | 1 replica, direct and through the router | Added time to first token |
| B. Two replicas | 2 fixed replicas, rate raised until the SLO breaks | Whether two L4s serve twice the load of one (20 req/s) |
| C. Routing | 2 fixed replicas, several edits per file: round-robin against session | Prefix cache hit rate, time to first token, balance between replicas |
| D. Slow rise | 1 to 2 replicas, from 5 to 15 req/s over 50 minutes, then 15 for 10 minutes | Whether the second replica is ready before the SLO breaks |
| E. Sudden rise | 1 to 2 replicas, from 5 to 15 req/s at once | How long the SLO is broken, and how many requests fail |
| F. Scale down | Load drops back to 5 req/s | Failed requests, and time until the node is gone |

D to F use round-robin routing, as in B. D and E record when each step happens: load rises, KEDA reacts, the node is ready, the image is pulled, the weights are loaded, the first request is served.

**What to expect:** D rises by 0.2 req/s each minute, so it takes about 12 minutes to go from the scaling target (7.5) to the limit (10), about as long as the GKE cold start. It should be close. E should fail: 15 req/s is more than one L4 can serve, so the queue grows until the second replica is ready.

**Then shorten the cold start,** starting with the slowest step measured, one change at a time, and repeat D and E. Candidates: a faster image pull, and keeping the weights somewhere closer than Hugging Face.

**Results of A and B (January 2, 2027, k3 + fp8, one 10-minute trial per rate): the router costs about 4 ms, and two L4s serve twice the load of one.** Steady-state p95:

| Setup | Rate (req/s) | TTFT (ms) | Time per token (ms) | SLO |
| --- | ---: | ---: | ---: | --- |
| 1 replica, direct | 10 | 332 | 80.2 | pass |
| 1 replica, through the router | 10 | 335 | 80.2 | pass |
| 2 replicas, through the router | 20 | 297 | 78.1 | pass |
| 2 replicas, through the router | 22 | 907 | 174.4 | fail |

- **A: the same request got its first token 1–4 ms later through the router** (median, at 5, 7.5 and 10 req/s). Time per token barely changed.
- **A also found a bug: 3 of 13,500 requests through the router failed.** The likely cause is that vLLM closed idle connections after 5 seconds while the router kept them for 15, so a request could be sent on a connection that was just closing. Reproduced with the fake vLLM, and fixed by making vLLM wait 75 seconds (`keepAliveSeconds`).
- **B ran with the fix: none of 60,000 requests failed.** With two replicas the router also retries on the other one, so this doesn't show which of the two helped.
- **Round-robin shared the load almost evenly up to 20 req/s:** on average 62 and 68 requests running on the two replicas. At 22, above the limit, it was 108 and 170. Round-robin doesn't look at how busy a replica is.

Every rate is on the [benchmark page](../benchmarks/instructcoder/README.md#findings).

### Two things to get right for routing

Found by reading the router's code (0.1.14):

- **With prefix-aware routing, the shared system prompt sends everything to one replica.** Part 1 confirmed it, and uses session routing instead. Prefix-aware routing compares prompts in blocks of 128 characters, and by default one matching block is enough. Our system prompt is 157 characters, so every request matches the first replica, and a new one would get no traffic. `--prefix-min-match-length 256` makes a match need more than the system prompt.
- **The code must come before the instruction.** Requests now start with the instruction, so two different edits to the same file share only the system prompt. Test C puts the file first, for both routing methods.

## Not in this stage

- **More than two replicas on real GPUs.** The setup is the same with a higher maximum. Part 1 tests the scaling logic up to 8.
- **Tensor parallelism** (one model across several GPUs). It comes after this stage, with the 14B model.
- **Scaling to zero replicas,** which needs something in front that holds requests during a cold start.
