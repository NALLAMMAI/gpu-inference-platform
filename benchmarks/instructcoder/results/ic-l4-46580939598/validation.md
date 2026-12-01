## Validation of `ic-l4-46580939598`

**FAILED**: 5 failed, 0 notes, 0 skipped, 44 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3 | requests succeeded | PASS | 1800/1800 |
| vllm | rate=3 | none cut off at max_tokens | FAIL | 1 cut off |
| vllm | rate=3 | steady sample size | PASS | 1670 requests (need 100 for a usable p95) |
| vllm | rate=3 | client sent on time | PASS | send lag p95 2.3 ms, max 22.4 ms |
| vllm | rate=3 | requests did not pile up | PASS | average in flight 37.2 in the first half, 35.9 in the second |
| vllm | rate=3 | TTFT: client vs vLLM | PASS | mean 174 ms client, 149 ms vLLM |
| vllm | rate=3 | time per token: client vs vLLM | PASS | mean 77.2 ms client, 77.3 ms vLLM |
| vllm | rate=3 | requests in flight: client vs vLLM | PASS | average 36.6 client, 35.9 vLLM (running + waiting) |
| vllm | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| vllm | rate=3.5 | none cut off at max_tokens | FAIL | 1 cut off |
| vllm | rate=3.5 | steady sample size | PASS | 1958 requests (need 100 for a usable p95) |
| vllm | rate=3.5 | client sent on time | PASS | send lag p95 2.2 ms, max 19.1 ms |
| vllm | rate=3.5 | requests did not pile up | PASS | average in flight 44.9 in the first half, 42.7 in the second |
| vllm | rate=3.5 | TTFT: client vs vLLM | PASS | mean 183 ms client, 156 ms vLLM |
| vllm | rate=3.5 | time per token: client vs vLLM | PASS | mean 80.8 ms client, 80.8 ms vLLM |
| vllm | rate=3.5 | requests in flight: client vs vLLM | PASS | average 43.8 client, 43.2 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | none cut off at max_tokens | FAIL | 1 cut off |
| vllm | rate=4 | steady sample size | PASS | 2224 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 4.4 ms, max 44.4 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 58.9 in the first half, 62.1 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 206 ms client, 175 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 89.8 ms client, 90.0 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 60.5 client, 61.4 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | PASS | 2700/2700 |
| vllm | rate=4.5 | none cut off at max_tokens | FAIL | 1 cut off |
| vllm | rate=4.5 | steady sample size | PASS | 2485 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 5.5 ms, max 22.7 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 68.4 in the first half, 66.4 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 216 ms client, 184 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 93.1 ms client, 93.1 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 67.4 client, 68.7 vLLM (running + waiting) |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | none cut off at max_tokens | FAIL | 1 cut off |
| vllm | rate=5 | steady sample size | PASS | 2797 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 7.1 ms, max 48.9 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 75.6 in the first half, 78.1 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 226 ms client, 193 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 98.4 ms client, 98.3 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 76.8 client, 75.4 vLLM (running + waiting) |
| vllm | rate=3 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=3.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=3.5 | same edit as rate=3 | PASS | identical 89%, mean similarity 0.988 over 1796 requests |
| vllm | rate=4 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4 | same edit as rate=3 | PASS | identical 90%, mean similarity 0.990 over 1797 requests |
| vllm | rate=4.5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=4.5 | same edit as rate=3 | PASS | identical 90%, mean similarity 0.990 over 1796 requests |
| vllm | rate=5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| vllm | rate=5 | same edit as rate=3 | PASS | identical 90%, mean similarity 0.990 over 1797 requests |
