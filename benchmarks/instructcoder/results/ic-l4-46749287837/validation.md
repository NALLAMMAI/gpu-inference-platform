## Validation of `ic-l4-46749287837`

**FAILED**: 2 failed, 5 notes, 0 skipped, 42 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3 | requests succeeded | FAIL | 1799/1800 |
| vllm | rate=3 | answers cut off at max_tokens | NOTE | 1 cut off (0.06%): example 407 |
| vllm | rate=3 | steady sample size | PASS | 1669 requests (need 100 for a usable p95) |
| vllm | rate=3 | client sent on time | PASS | send lag p95 2.2 ms, max 25.3 ms |
| vllm | rate=3 | requests did not pile up | PASS | average in flight 38.3 in the first half, 36.5 in the second |
| vllm | rate=3 | TTFT: client vs vLLM | PASS | mean 182 ms client, 158 ms vLLM |
| vllm | rate=3 | time per token: client vs vLLM | PASS | mean 79.0 ms client, 79.1 ms vLLM |
| vllm | rate=3 | requests in flight: client vs vLLM | PASS | average 37.4 client, 36.2 vLLM (running + waiting) |
| vllm | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| vllm | rate=3.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.05%): example 407 |
| vllm | rate=3.5 | steady sample size | PASS | 1958 requests (need 100 for a usable p95) |
| vllm | rate=3.5 | client sent on time | PASS | send lag p95 2.7 ms, max 18.8 ms |
| vllm | rate=3.5 | requests did not pile up | PASS | average in flight 46.6 in the first half, 43.6 in the second |
| vllm | rate=3.5 | TTFT: client vs vLLM | PASS | mean 193 ms client, 166 ms vLLM |
| vllm | rate=3.5 | time per token: client vs vLLM | PASS | mean 83.0 ms client, 83.0 ms vLLM |
| vllm | rate=3.5 | requests in flight: client vs vLLM | PASS | average 45.1 client, 44.5 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4 | steady sample size | PASS | 2223 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 5.1 ms, max 42.6 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 62.0 in the first half, 65.7 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 219 ms client, 189 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 94.4 ms client, 94.7 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 63.8 client, 61.6 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | FAIL | 2699/2700 |
| vllm | rate=4.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4.5 | steady sample size | PASS | 2482 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 6.1 ms, max 29.9 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 72.6 in the first half, 70.0 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 232 ms client, 202 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 98.4 ms client, 98.4 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 71.3 client, 72.0 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 407 |
| vllm | rate=5 | steady sample size | PASS | 2792 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 6.6 ms, max 38.9 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 80.3 in the first half, 83.8 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 244 ms client, 211 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 105.0 ms client, 104.8 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 82.1 client, 79.5 vLLM (running + waiting) |
| vllm | rate=3 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=3.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=3.5 | same edit as rate=3 | PASS | identical 90%, mean similarity 0.990 over 1795 requests |
| vllm | rate=4 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4 | same edit as rate=3 | PASS | identical 88%, mean similarity 0.988 over 1796 requests |
| vllm | rate=4.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4.5 | same edit as rate=3 | PASS | identical 89%, mean similarity 0.988 over 1795 requests |
| vllm | rate=5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=5 | same edit as rate=3 | PASS | identical 90%, mean similarity 0.988 over 1796 requests |
