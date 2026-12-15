## Validation of `ic-l4-49422082454`

vLLM settings: **spec-ngram-k5**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-whnq` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 5, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 8 notes, 0 skipped, 46 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=4 | steady sample size | PASS | 2243 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 1.9 ms, max 35.3 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 22.8 in the first half, 23.2 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 189 ms client, 165 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 34.3 ms client, 34.5 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 23.0 client, 22.1 vLLM (running + waiting) |
| vllm | rate=4 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 59% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2845 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 2.0 ms, max 26.3 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 28.6 in the first half, 29.6 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 204 ms client, 179 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 37.1 ms client, 37.1 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 29.1 client, 27.4 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 3832 |
| vllm | rate=5.5 | steady sample size | PASS | 3102 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 2.1 ms, max 27.5 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 38.1 in the first half, 35.9 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 228 ms client, 201 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 41.9 ms client, 42.1 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 37.0 client, 36.7 vLLM (running + waiting) |
| vllm | rate=5.5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 2 cut off (0.06%): examples 407, 3832 |
| vllm | rate=6 | steady sample size | PASS | 3381 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 2.2 ms, max 30.5 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 45.4 in the first half, 38.3 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 242 ms client, 216 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 44.7 ms client, 45.0 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 41.8 client, 40.9 vLLM (running + waiting) |
| vllm | rate=6 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 4 cut off (0.10%): examples 407, 1013, 3832, 5601 |
| vllm | rate=6.5 | steady sample size | PASS | 3651 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 2.2 ms, max 66.0 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 56.3 in the first half, 46.6 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 267 ms client, 238 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 50.7 ms client, 50.9 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 51.4 client, 50.3 vLLM (running + waiting) |
| vllm | rate=6.5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.19 tokens accepted per guess; 59% of output tokens came from guesses |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2400 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2399 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2398 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2398 requests |
