## Validation of `ic-l4-49647465577`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 4 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 4 cut off (0.07%): examples 81, 407, 1013, 3847 |
| vllm | rate=9 | steady sample size | PASS | 5048 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 3.9 ms, max 59.7 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 51.5 in the first half, 48.4 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 178 ms client, 149 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 36.1 ms client, 36.1 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 49.9 client, 46.4 vLLM (running + waiting) |
| vllm | rate=9 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9.5 | requests succeeded | PASS | 5700/5700 |
| vllm | rate=9.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 81, 407 |
| vllm | rate=9.5 | steady sample size | PASS | 5342 requests (need 100 for a usable p95) |
| vllm | rate=9.5 | client sent on time | PASS | send lag p95 5.5 ms, max 71.1 ms |
| vllm | rate=9.5 | requests did not pile up | PASS | average in flight 64.3 in the first half, 61.0 in the second |
| vllm | rate=9.5 | TTFT: client vs vLLM | PASS | mean 203 ms client, 169 ms vLLM |
| vllm | rate=9.5 | time per token: client vs vLLM | PASS | mean 42.2 ms client, 42.0 ms vLLM |
| vllm | rate=9.5 | requests in flight: client vs vLLM | PASS | average 62.6 client, 58.8 vLLM (running + waiting) |
| vllm | rate=9.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=9.5 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=9.5 | same edit as rate=9 | PASS | identical 74%, mean similarity 0.973 over 5395 requests |
