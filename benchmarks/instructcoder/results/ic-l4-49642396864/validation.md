## Validation of `ic-l4-49642396864`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 3 notes, 0 skipped, 18 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=8 | requests succeeded | PASS | 4800/4800 |
| vllm | rate=8 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=8 | steady sample size | PASS | 4494 requests (need 100 for a usable p95) |
| vllm | rate=8 | client sent on time | PASS | send lag p95 2.8 ms, max 52.6 ms |
| vllm | rate=8 | requests did not pile up | PASS | average in flight 38.7 in the first half, 36.8 in the second |
| vllm | rate=8 | TTFT: client vs vLLM | PASS | mean 156 ms client, 128 ms vLLM |
| vllm | rate=8 | time per token: client vs vLLM | PASS | mean 30.4 ms client, 30.0 ms vLLM |
| vllm | rate=8 | requests in flight: client vs vLLM | PASS | average 37.7 client, 35.9 vLLM (running + waiting) |
| vllm | rate=8 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=8.5 | requests succeeded | PASS | 5100/5100 |
| vllm | rate=8.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 1013 |
| vllm | rate=8.5 | steady sample size | PASS | 4796 requests (need 100 for a usable p95) |
| vllm | rate=8.5 | client sent on time | PASS | send lag p95 3.1 ms, max 51.4 ms |
| vllm | rate=8.5 | requests did not pile up | PASS | average in flight 47.8 in the first half, 43.5 in the second |
| vllm | rate=8.5 | TTFT: client vs vLLM | PASS | mean 170 ms client, 141 ms vLLM |
| vllm | rate=8.5 | time per token: client vs vLLM | PASS | mean 34.0 ms client, 34.1 ms vLLM |
| vllm | rate=8.5 | requests in flight: client vs vLLM | PASS | average 45.7 client, 43.6 vLLM (running + waiting) |
| vllm | rate=8.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=8 | outputs vs rate=8 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=8.5 | outputs vs rate=8 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=8.5 | same edit as rate=8 | PASS | identical 75%, mean similarity 0.973 over 4799 requests |
