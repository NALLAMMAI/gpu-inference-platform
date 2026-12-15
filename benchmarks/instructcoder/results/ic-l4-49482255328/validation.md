## Validation of `ic-l4-49482255328`

vLLM settings: **spec-ngram-k3**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-2qt3` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 6 notes, 0 skipped, 48 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=4 | steady sample size | PASS | 2240 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 2.0 ms, max 35.0 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 25.8 in the first half, 26.4 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 186 ms client, 163 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 39.3 ms client, 39.4 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 26.1 client, 25.2 vLLM (running + waiting) |
| vllm | rate=4 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2844 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 2.0 ms, max 43.5 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 32.1 in the first half, 32.6 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 201 ms client, 177 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 41.9 ms client, 42.1 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 32.4 client, 29.5 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5.5 | steady sample size | PASS | 3099 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 2.1 ms, max 26.8 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 42.0 in the first half, 39.8 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 223 ms client, 196 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 47.0 ms client, 47.3 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 40.9 client, 40.6 vLLM (running + waiting) |
| vllm | rate=5.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=6 | steady sample size | PASS | 3378 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 2.3 ms, max 37.4 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 49.5 in the first half, 41.9 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 236 ms client, 209 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 49.6 ms client, 49.8 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 45.7 client, 43.3 vLLM (running + waiting) |
| vllm | rate=6 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 1013 |
| vllm | rate=6.5 | steady sample size | PASS | 3645 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 2.5 ms, max 31.8 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 60.3 in the first half, 49.7 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 257 ms client, 229 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 55.4 ms client, 55.7 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 55.0 client, 52.4 vLLM (running + waiting) |
| vllm | rate=6.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2400 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2400 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 93%, mean similarity 0.992 over 2400 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2400 requests |
