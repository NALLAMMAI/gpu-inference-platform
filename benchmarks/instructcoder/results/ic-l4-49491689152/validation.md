## Validation of `ic-l4-49491689152`

vLLM settings: **spec-ngram-k3**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-2qt3` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 4 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=7 | requests succeeded | PASS | 4200/4200 |
| vllm | rate=7 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 1013 |
| vllm | rate=7 | steady sample size | PASS | 3898 requests (need 100 for a usable p95) |
| vllm | rate=7 | client sent on time | PASS | send lag p95 3.3 ms, max 54.2 ms |
| vllm | rate=7 | requests did not pile up | PASS | average in flight 75.8 in the first half, 61.9 in the second |
| vllm | rate=7 | TTFT: client vs vLLM | PASS | mean 288 ms client, 256 ms vLLM |
| vllm | rate=7 | time per token: client vs vLLM | PASS | mean 63.6 ms client, 63.8 ms vLLM |
| vllm | rate=7 | requests in flight: client vs vLLM | PASS | average 68.9 client, 65.4 vLLM (running + waiting) |
| vllm | rate=7 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7.5 | requests succeeded | PASS | 4500/4500 |
| vllm | rate=7.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 1013 |
| vllm | rate=7.5 | steady sample size | PASS | 4139 requests (need 100 for a usable p95) |
| vllm | rate=7.5 | client sent on time | PASS | send lag p95 5.4 ms, max 62.6 ms |
| vllm | rate=7.5 | requests did not pile up | PASS | average in flight 94.8 in the first half, 85.6 in the second |
| vllm | rate=7.5 | TTFT: client vs vLLM | PASS | mean 341 ms client, 305 ms vLLM |
| vllm | rate=7.5 | time per token: client vs vLLM | PASS | mean 77.1 ms client, 76.3 ms vLLM |
| vllm | rate=7.5 | requests in flight: client vs vLLM | PASS | average 90.2 client, 87.4 vLLM (running + waiting) |
| vllm | rate=7.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | same edit as rate=7 | PASS | identical 93%, mean similarity 0.993 over 4199 requests |
