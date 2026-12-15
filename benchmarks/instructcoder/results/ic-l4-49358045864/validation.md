## Validation of `ic-l4-49358045864`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-whnq` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9`

**PASSED**: 0 failed, 4 notes, 0 skipped, 35 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| vllm | rate=3.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.05%): example 407 |
| vllm | rate=3.5 | steady sample size | PASS | 1959 requests (need 100 for a usable p95) |
| vllm | rate=3.5 | client sent on time | PASS | send lag p95 2.2 ms, max 20.3 ms |
| vllm | rate=3.5 | requests did not pile up | PASS | average in flight 45.0 in the first half, 42.5 in the second |
| vllm | rate=3.5 | TTFT: client vs vLLM | PASS | mean 183 ms client, 156 ms vLLM |
| vllm | rate=3.5 | time per token: client vs vLLM | PASS | mean 80.6 ms client, 80.6 ms vLLM |
| vllm | rate=3.5 | requests in flight: client vs vLLM | PASS | average 43.8 client, 42.5 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4 | steady sample size | PASS | 2224 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 4.6 ms, max 44.5 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 58.9 in the first half, 62.0 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 205 ms client, 174 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 89.6 ms client, 89.9 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 60.5 client, 57.1 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | PASS | 2700/2700 |
| vllm | rate=4.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4.5 | steady sample size | PASS | 2484 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 5.3 ms, max 25.1 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 68.1 in the first half, 66.0 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 215 ms client, 183 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 92.8 ms client, 92.7 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 67.0 client, 66.3 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 407 |
| vllm | rate=5 | steady sample size | PASS | 2800 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 6.6 ms, max 27.4 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 75.8 in the first half, 77.9 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 226 ms client, 192 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 98.1 ms client, 98.2 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 76.9 client, 73.5 vLLM (running + waiting) |
| vllm | rate=3.5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4 | same edit as rate=3.5 | PASS | identical 90%, mean similarity 0.989 over 2096 requests |
| vllm | rate=4.5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4.5 | same edit as rate=3.5 | PASS | identical 90%, mean similarity 0.988 over 2096 requests |
| vllm | rate=5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=5 | same edit as rate=3.5 | PASS | identical 90%, mean similarity 0.989 over 2096 requests |
