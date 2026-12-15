## Validation of `ic-l4-49386088580`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-whnq` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**PASSED**: 0 failed, 1 notes, 0 skipped, 38 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| vllm | rate=3.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=3.5 | steady sample size | PASS | 1963 requests (need 100 for a usable p95) |
| vllm | rate=3.5 | client sent on time | PASS | send lag p95 2.2 ms, max 29.0 ms |
| vllm | rate=3.5 | requests did not pile up | PASS | average in flight 40.3 in the first half, 37.8 in the second |
| vllm | rate=3.5 | TTFT: client vs vLLM | PASS | mean 176 ms client, 149 ms vLLM |
| vllm | rate=3.5 | time per token: client vs vLLM | PASS | mean 77.2 ms client, 77.2 ms vLLM |
| vllm | rate=3.5 | requests in flight: client vs vLLM | PASS | average 39.1 client, 38.7 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4 | steady sample size | PASS | 2225 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 4.1 ms, max 21.7 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 52.1 in the first half, 53.6 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 194 ms client, 164 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 83.8 ms client, 83.8 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 52.9 client, 52.4 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | PASS | 2700/2700 |
| vllm | rate=4.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=4.5 | steady sample size | PASS | 2493 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 4.3 ms, max 23.9 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 58.8 in the first half, 57.2 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 201 ms client, 170 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 85.7 ms client, 85.6 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 58.0 client, 55.0 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2805 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 5.2 ms, max 56.9 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 64.7 in the first half, 66.3 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 209 ms client, 178 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 89.5 ms client, 89.5 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 65.5 client, 63.5 vLLM (running + waiting) |
| vllm | rate=3.5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=4 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=4 | same edit as rate=3.5 | PASS | identical 92%, mean similarity 0.992 over 2099 requests |
| vllm | rate=4.5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=4.5 | same edit as rate=3.5 | PASS | identical 91%, mean similarity 0.991 over 2100 requests |
| vllm | rate=5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=3.5 | PASS | identical 92%, mean similarity 0.992 over 2100 requests |
