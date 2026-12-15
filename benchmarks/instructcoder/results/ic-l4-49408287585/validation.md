## Validation of `ic-l4-49408287585`

vLLM settings: **spec-ngram-k3**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-whnq` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 8 notes, 0 skipped, 46 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 1 cut off (0.04%): example 407 |
| vllm | rate=4 | steady sample size | PASS | 2240 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 2.0 ms, max 35.0 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 25.7 in the first half, 26.3 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 186 ms client, 161 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 39.2 ms client, 39.3 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 26.0 client, 25.1 vLLM (running + waiting) |
| vllm | rate=4 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2843 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 2.1 ms, max 46.3 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 32.0 in the first half, 32.5 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 201 ms client, 175 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 41.8 ms client, 41.9 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 32.3 client, 29.4 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5.5 | steady sample size | PASS | 3099 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 2.2 ms, max 34.8 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 41.5 in the first half, 39.2 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 222 ms client, 194 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 46.3 ms client, 46.6 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 40.3 client, 41.0 vLLM (running + waiting) |
| vllm | rate=5.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 3151 |
| vllm | rate=6 | steady sample size | PASS | 3378 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 2.2 ms, max 57.6 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 48.9 in the first half, 41.5 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 233 ms client, 205 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 49.0 ms client, 49.2 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 45.2 client, 43.2 vLLM (running + waiting) |
| vllm | rate=6 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 1013 |
| vllm | rate=6.5 | steady sample size | PASS | 3647 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 2.8 ms, max 35.1 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 59.4 in the first half, 48.8 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 253 ms client, 223 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 54.3 ms client, 54.7 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 54.1 client, 51.9 vLLM (running + waiting) |
| vllm | rate=6.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2399 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2399 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2398 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2399 requests |
