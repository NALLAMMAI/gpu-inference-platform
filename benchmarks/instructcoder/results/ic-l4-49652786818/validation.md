## Validation of `ic-l4-49652786818`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 4 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): examples 1013, 5023 |
| vllm | rate=10 | steady sample size | PASS | 5635 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 6.1 ms, max 66.6 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 72.6 in the first half, 74.1 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 223 ms client, 189 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 47.0 ms client, 47.5 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 73.3 client, 74.3 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=11 | requests succeeded | PASS | 6600/6600 |
| vllm | rate=11 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): examples 1013, 5126 |
| vllm | rate=11 | steady sample size | PASS | 6178 requests (need 100 for a usable p95) |
| vllm | rate=11 | client sent on time | PASS | send lag p95 9.6 ms, max 62.3 ms |
| vllm | rate=11 | requests did not pile up | PASS | average in flight 122.7 in the first half, 112.3 in the second |
| vllm | rate=11 | TTFT: client vs vLLM | PASS | mean 305 ms client, 261 ms vLLM |
| vllm | rate=11 | time per token: client vs vLLM | PASS | mean 68.2 ms client, 68.5 ms vLLM |
| vllm | rate=11 | requests in flight: client vs vLLM | PASS | average 117.5 client, 109.7 vLLM (running + waiting) |
| vllm | rate=11 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | outputs vs rate=10 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=11 | outputs vs rate=10 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=11 | same edit as rate=10 | PASS | identical 76%, mean similarity 0.977 over 6596 requests |
