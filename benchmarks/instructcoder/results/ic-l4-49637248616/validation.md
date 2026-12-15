## Validation of `ic-l4-49637248616`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 3 notes, 0 skipped, 18 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=7 | requests succeeded | PASS | 4200/4200 |
| vllm | rate=7 | answers cut off at max_tokens | NOTE | 3 cut off (0.07%): examples 1013, 2832, 5601 |
| vllm | rate=7 | steady sample size | PASS | 3947 requests (need 100 for a usable p95) |
| vllm | rate=7 | client sent on time | PASS | send lag p95 2.1 ms, max 50.2 ms |
| vllm | rate=7 | requests did not pile up | PASS | average in flight 31.6 in the first half, 26.6 in the second |
| vllm | rate=7 | TTFT: client vs vLLM | PASS | mean 138 ms client, 113 ms vLLM |
| vllm | rate=7 | time per token: client vs vLLM | PASS | mean 26.5 ms client, 26.4 ms vLLM |
| vllm | rate=7 | requests in flight: client vs vLLM | PASS | average 29.1 client, 29.4 vLLM (running + waiting) |
| vllm | rate=7 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7.5 | requests succeeded | PASS | 4500/4500 |
| vllm | rate=7.5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=7.5 | steady sample size | PASS | 4240 requests (need 100 for a usable p95) |
| vllm | rate=7.5 | client sent on time | PASS | send lag p95 2.4 ms, max 57.5 ms |
| vllm | rate=7.5 | requests did not pile up | PASS | average in flight 35.5 in the first half, 33.7 in the second |
| vllm | rate=7.5 | TTFT: client vs vLLM | PASS | mean 150 ms client, 124 ms vLLM |
| vllm | rate=7.5 | time per token: client vs vLLM | PASS | mean 29.1 ms client, 28.7 ms vLLM |
| vllm | rate=7.5 | requests in flight: client vs vLLM | PASS | average 34.6 client, 30.9 vLLM (running + waiting) |
| vllm | rate=7.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | same edit as rate=7 | PASS | identical 75%, mean similarity 0.974 over 4197 requests |
