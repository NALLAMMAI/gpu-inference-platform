## Validation of `ic-l4-49591642715`

vLLM settings: **fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8`

**PASSED**: 0 failed, 3 notes, 0 skipped, 46 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 2 cut off (0.08%): examples 407, 2394 |
| vllm | rate=4 | steady sample size | PASS | 2238 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 2.2 ms, max 36.3 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 28.3 in the first half, 28.3 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 116 ms client, 92 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 44.5 ms client, 44.6 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 28.3 client, 28.8 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 81 |
| vllm | rate=5 | steady sample size | PASS | 2842 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 2.8 ms, max 49.0 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 34.9 in the first half, 35.0 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 124 ms client, 98 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 47.3 ms client, 47.3 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 35.0 client, 33.4 vLLM (running + waiting) |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5.5 | steady sample size | PASS | 3098 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 3.7 ms, max 30.9 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 43.2 in the first half, 40.7 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 132 ms client, 105 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 50.5 ms client, 50.6 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 41.9 client, 37.3 vLLM (running + waiting) |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=6 | steady sample size | PASS | 3382 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 4.2 ms, max 36.5 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 48.4 in the first half, 43.1 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 137 ms client, 109 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 52.2 ms client, 52.3 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 45.7 client, 47.8 vLLM (running + waiting) |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 407 |
| vllm | rate=6.5 | steady sample size | PASS | 3644 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 5.3 ms, max 57.2 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 55.8 in the first half, 48.2 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 143 ms client, 113 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 54.7 ms client, 54.8 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 52.0 client, 50.5 vLLM (running + waiting) |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 75%, mean similarity 0.973 over 2396 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 74%, mean similarity 0.972 over 2397 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 74%, mean similarity 0.973 over 2397 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 73%, mean similarity 0.972 over 2397 requests |
