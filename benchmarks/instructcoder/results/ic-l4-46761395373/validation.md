## Validation of `ic-l4-46761395373`

**PASSED**: 0 failed, 2 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| gateway | rate=3.5 | requests succeeded | PASS | 2100/2100 |
| gateway | rate=3.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.05%): example 407 |
| gateway | rate=3.5 | steady sample size | PASS | 1958 requests (need 100 for a usable p95) |
| gateway | rate=3.5 | client sent on time | PASS | send lag p95 1.7 ms, max 19.8 ms |
| gateway | rate=3.5 | requests did not pile up | PASS | average in flight 46.7 in the first half, 43.6 in the second |
| gateway | rate=3.5 | TTFT: client vs vLLM | PASS | mean 208 ms client, 165 ms vLLM |
| gateway | rate=3.5 | time per token: client vs vLLM | PASS | mean 83.1 ms client, 83.1 ms vLLM |
| gateway | rate=3.5 | requests in flight: client vs vLLM | PASS | average 45.2 client, 43.5 vLLM (running + waiting) |
| gateway | rate=4 | requests succeeded | PASS | 2400/2400 |
| gateway | rate=4 | answers cut off at max_tokens | NOTE | 2 cut off (0.08%): examples 407, 5126 |
| gateway | rate=4 | steady sample size | PASS | 2222 requests (need 100 for a usable p95) |
| gateway | rate=4 | client sent on time | PASS | send lag p95 1.7 ms, max 39.2 ms |
| gateway | rate=4 | requests did not pile up | PASS | average in flight 62.1 in the first half, 66.0 in the second |
| gateway | rate=4 | TTFT: client vs vLLM | PASS | mean 241 ms client, 187 ms vLLM |
| gateway | rate=4 | time per token: client vs vLLM | PASS | mean 94.6 ms client, 94.6 ms vLLM |
| gateway | rate=4 | requests in flight: client vs vLLM | PASS | average 64.1 client, 65.6 vLLM (running + waiting) |
| gateway | rate=3.5 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| gateway | rate=4 | outputs vs rate=3.5 | PASS | code block 100%, parses 98%, similarity to reference 0.78 |
| gateway | rate=4 | same edit as rate=3.5 | PASS | identical 90%, mean similarity 0.990 over 2095 requests |
