## Validation of `ic-l4-49467498940`

vLLM settings: **spec-ngram-k5**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-2qt3` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 5, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 7 notes, 0 skipped, 47 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=4 | steady sample size | PASS | 2243 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 1.9 ms, max 35.1 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 22.9 in the first half, 23.3 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 190 ms client, 168 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 34.4 ms client, 34.5 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 23.1 client, 23.4 vLLM (running + waiting) |
| vllm | rate=4 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 59% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2845 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 2.0 ms, max 24.9 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 28.9 in the first half, 29.8 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 205 ms client, 181 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 37.3 ms client, 37.6 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 29.3 client, 26.8 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.19 tokens accepted per guess; 59% of output tokens came from guesses |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5.5 | steady sample size | PASS | 3102 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 2.1 ms, max 51.5 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 38.7 in the first half, 36.5 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 232 ms client, 206 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 42.6 ms client, 43.0 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 37.6 client, 38.0 vLLM (running + waiting) |
| vllm | rate=5.5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.20 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 3832 |
| vllm | rate=6 | steady sample size | PASS | 3380 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 2.1 ms, max 31.3 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 46.1 in the first half, 39.1 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 246 ms client, 220 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 45.5 ms client, 45.7 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 42.6 client, 39.8 vLLM (running + waiting) |
| vllm | rate=6 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.19 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.05%): examples 1013, 3151 |
| vllm | rate=6.5 | steady sample size | PASS | 3648 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 2.2 ms, max 58.1 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 57.8 in the first half, 46.5 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 271 ms client, 243 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 51.5 ms client, 51.8 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 52.1 client, 50.1 vLLM (running + waiting) |
| vllm | rate=6.5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.19 tokens accepted per guess; 59% of output tokens came from guesses |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.992 over 2400 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2400 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 93%, mean similarity 0.993 over 2399 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 92%, mean similarity 0.993 over 2399 requests |
