## Validation of `ic-l4-49476563184`

vLLM settings: **spec-ngram-k5**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-2qt3` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 5, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 4 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=7 | requests succeeded | PASS | 4200/4200 |
| vllm | rate=7 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 1013 |
| vllm | rate=7 | steady sample size | PASS | 3903 requests (need 100 for a usable p95) |
| vllm | rate=7 | client sent on time | PASS | send lag p95 3.0 ms, max 50.4 ms |
| vllm | rate=7 | requests did not pile up | PASS | average in flight 74.7 in the first half, 58.2 in the second |
| vllm | rate=7 | TTFT: client vs vLLM | PASS | mean 309 ms client, 278 ms vLLM |
| vllm | rate=7 | time per token: client vs vLLM | PASS | mean 60.5 ms client, 60.8 ms vLLM |
| vllm | rate=7 | requests in flight: client vs vLLM | PASS | average 66.4 client, 61.5 vLLM (running + waiting) |
| vllm | rate=7 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.21 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=7.5 | requests succeeded | PASS | 4500/4500 |
| vllm | rate=7.5 | answers cut off at max_tokens | NOTE | 4 cut off (0.09%): examples 1013, 1313, 3832, 5601 |
| vllm | rate=7.5 | steady sample size | PASS | 4140 requests (need 100 for a usable p95) |
| vllm | rate=7.5 | client sent on time | PASS | send lag p95 4.0 ms, max 49.1 ms |
| vllm | rate=7.5 | requests did not pile up | PASS | average in flight 94.5 in the first half, 86.9 in the second |
| vllm | rate=7.5 | TTFT: client vs vLLM | PASS | mean 378 ms client, 345 ms vLLM |
| vllm | rate=7.5 | time per token: client vs vLLM | PASS | mean 76.3 ms client, 76.1 ms vLLM |
| vllm | rate=7.5 | requests in flight: client vs vLLM | PASS | average 90.7 client, 87.8 vLLM (running + waiting) |
| vllm | rate=7.5 | speculative decoding | NOTE | 64% of guessed tokens accepted; 3.22 tokens accepted per guess; 60% of output tokens came from guesses |
| vllm | rate=7 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | same edit as rate=7 | PASS | identical 92%, mean similarity 0.993 over 4197 requests |
