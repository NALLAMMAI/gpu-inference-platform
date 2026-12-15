## Validation of `ic-l4-49616024397`

vLLM settings: **fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8`

**PASSED**: 0 failed, 2 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 1013, 3151 |
| vllm | rate=9 | steady sample size | PASS | 4959 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 10.8 ms, max 62.8 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 111.6 in the first half, 100.0 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 202 ms client, 161 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 80.7 ms client, 80.1 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 105.8 client, 99.9 vLLM (running + waiting) |
| vllm | rate=9.5 | requests succeeded | PASS | 5700/5700 |
| vllm | rate=9.5 | answers cut off at max_tokens | NOTE | 3 cut off (0.05%): examples 81, 1013, 5126 |
| vllm | rate=9.5 | steady sample size | PASS | 5198 requests (need 100 for a usable p95) |
| vllm | rate=9.5 | client sent on time | PASS | send lag p95 15.1 ms, max 78.7 ms |
| vllm | rate=9.5 | requests did not pile up | PASS | average in flight 175.9 in the first half, 141.3 in the second |
| vllm | rate=9.5 | TTFT: client vs vLLM | PASS | mean 264 ms client, 214 ms vLLM |
| vllm | rate=9.5 | time per token: client vs vLLM | PASS | mean 113.1 ms client, 112.8 ms vLLM |
| vllm | rate=9.5 | requests in flight: client vs vLLM | PASS | average 158.6 client, 151.2 vLLM (running + waiting) |
| vllm | rate=9 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=9.5 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=9.5 | same edit as rate=9 | PASS | identical 73%, mean similarity 0.973 over 5395 requests |
