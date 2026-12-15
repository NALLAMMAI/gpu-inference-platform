## Validation of `ic-l4-49605408328`

vLLM settings: **fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8`

**PASSED**: 0 failed, 2 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=7 | requests succeeded | PASS | 4200/4200 |
| vllm | rate=7 | answers cut off at max_tokens | NOTE | 2 cut off (0.05%): examples 1013, 5601 |
| vllm | rate=7 | steady sample size | PASS | 3903 requests (need 100 for a usable p95) |
| vllm | rate=7 | client sent on time | PASS | send lag p95 6.2 ms, max 95.7 ms |
| vllm | rate=7 | requests did not pile up | PASS | average in flight 65.4 in the first half, 56.4 in the second |
| vllm | rate=7 | TTFT: client vs vLLM | PASS | mean 153 ms client, 121 ms vLLM |
| vllm | rate=7 | time per token: client vs vLLM | PASS | mean 58.6 ms client, 58.5 ms vLLM |
| vllm | rate=7 | requests in flight: client vs vLLM | PASS | average 60.9 client, 60.8 vLLM (running + waiting) |
| vllm | rate=7.5 | requests succeeded | PASS | 4500/4500 |
| vllm | rate=7.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 407 |
| vllm | rate=7.5 | steady sample size | PASS | 4187 requests (need 100 for a usable p95) |
| vllm | rate=7.5 | client sent on time | PASS | send lag p95 7.6 ms, max 41.9 ms |
| vllm | rate=7.5 | requests did not pile up | PASS | average in flight 73.2 in the first half, 69.8 in the second |
| vllm | rate=7.5 | TTFT: client vs vLLM | PASS | mean 166 ms client, 131 ms vLLM |
| vllm | rate=7.5 | time per token: client vs vLLM | PASS | mean 63.7 ms client, 62.9 ms vLLM |
| vllm | rate=7.5 | requests in flight: client vs vLLM | PASS | average 71.5 client, 68.8 vLLM (running + waiting) |
| vllm | rate=7 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | outputs vs rate=7 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | same edit as rate=7 | PASS | identical 75%, mean similarity 0.974 over 4197 requests |
