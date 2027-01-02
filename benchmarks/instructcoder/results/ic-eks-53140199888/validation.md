## Validation of `ic-eks-53140199888`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `ip-10-0-31-168.us-east-2.compute.internal` (g6.xlarge, l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**PASSED**: 0 failed, 5 notes, 0 skipped, 64 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3 | requests succeeded | PASS | 1800/1800 |
| vllm | rate=3 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=3 | steady sample size | PASS | 1673 requests (need 100 for a usable p95) |
| vllm | rate=3 | client sent on time | PASS | send lag p95 2.0 ms, max 15.9 ms |
| vllm | rate=3 | requests did not pile up | PASS | average in flight 32.4 in the first half, 30.5 in the second |
| vllm | rate=3 | TTFT: client vs vLLM | PASS | mean 150 ms client, 133 ms vLLM |
| vllm | rate=3 | time per token: client vs vLLM | PASS | mean 71.2 ms client, 71.2 ms vLLM |
| vllm | rate=3 | requests in flight: client vs vLLM | PASS | average 31.5 client, 30.9 vLLM (running + waiting) |
| vllm | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| vllm | rate=3.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.05%): example 407 |
| vllm | rate=3.5 | steady sample size | PASS | 1965 requests (need 100 for a usable p95) |
| vllm | rate=3.5 | client sent on time | PASS | send lag p95 2.1 ms, max 14.7 ms |
| vllm | rate=3.5 | requests did not pile up | PASS | average in flight 38.5 in the first half, 36.3 in the second |
| vllm | rate=3.5 | TTFT: client vs vLLM | PASS | mean 159 ms client, 142 ms vLLM |
| vllm | rate=3.5 | time per token: client vs vLLM | PASS | mean 73.7 ms client, 73.7 ms vLLM |
| vllm | rate=3.5 | requests in flight: client vs vLLM | PASS | average 37.4 client, 35.9 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4 | steady sample size | PASS | 2226 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 2.8 ms, max 16.9 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 49.1 in the first half, 50.8 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 172 ms client, 152 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 79.1 ms client, 79.3 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 50.0 client, 49.0 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | PASS | 2700/2700 |
| vllm | rate=4.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=4.5 | steady sample size | PASS | 2493 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 2.7 ms, max 21.2 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 55.1 in the first half, 54.3 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 178 ms client, 158 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 80.7 ms client, 80.7 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 54.7 client, 54.5 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | NOTE | 2 cut off (0.07%): examples 407, 3832 |
| vllm | rate=5 | steady sample size | PASS | 2808 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 3.6 ms, max 20.9 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 60.7 in the first half, 62.8 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 185 ms client, 164 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 84.3 ms client, 84.2 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 61.8 client, 61.7 vLLM (running + waiting) |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.06%): examples 3151, 3832 |
| vllm | rate=5.5 | steady sample size | PASS | 3066 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 4.2 ms, max 37.4 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 76.4 in the first half, 73.7 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 200 ms client, 177 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 90.9 ms client, 90.9 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 75.1 client, 74.1 vLLM (running + waiting) |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 3832 |
| vllm | rate=6 | steady sample size | PASS | 3350 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 4.4 ms, max 25.7 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 86.6 in the first half, 78.9 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 211 ms client, 188 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 95.1 ms client, 95.4 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 82.7 client, 79.7 vLLM (running + waiting) |
| vllm | rate=3 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=3.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=3.5 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.991 over 1799 requests |
| vllm | rate=4 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=4 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.993 over 1799 requests |
| vllm | rate=4.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=4.5 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.993 over 1800 requests |
| vllm | rate=5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=3 | PASS | identical 91%, mean similarity 0.992 over 1799 requests |
| vllm | rate=5.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.992 over 1799 requests |
| vllm | rate=6 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.992 over 1800 requests |
