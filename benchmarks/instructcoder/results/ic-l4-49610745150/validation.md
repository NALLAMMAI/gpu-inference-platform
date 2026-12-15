## Validation of `ic-l4-49610745150`

vLLM settings: **fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8`

**PASSED**: 0 failed, 2 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=8 | requests succeeded | PASS | 4800/4800 |
| vllm | rate=8 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 1013, 2394 |
| vllm | rate=8 | steady sample size | PASS | 4438 requests (need 100 for a usable p95) |
| vllm | rate=8 | client sent on time | PASS | send lag p95 8.4 ms, max 53.8 ms |
| vllm | rate=8 | requests did not pile up | PASS | average in flight 79.9 in the first half, 76.7 in the second |
| vllm | rate=8 | TTFT: client vs vLLM | PASS | mean 174 ms client, 137 ms vLLM |
| vllm | rate=8 | time per token: client vs vLLM | PASS | mean 66.6 ms client, 65.6 ms vLLM |
| vllm | rate=8 | requests in flight: client vs vLLM | PASS | average 78.3 client, 73.0 vLLM (running + waiting) |
| vllm | rate=8.5 | requests succeeded | PASS | 5100/5100 |
| vllm | rate=8.5 | answers cut off at max_tokens | NOTE | 4 cut off (0.08%): examples 407, 1013, 3151, 5601 |
| vllm | rate=8.5 | steady sample size | PASS | 4756 requests (need 100 for a usable p95) |
| vllm | rate=8.5 | client sent on time | PASS | send lag p95 9.9 ms, max 74.1 ms |
| vllm | rate=8.5 | requests did not pile up | PASS | average in flight 99.4 in the first half, 90.5 in the second |
| vllm | rate=8.5 | TTFT: client vs vLLM | PASS | mean 191 ms client, 152 ms vLLM |
| vllm | rate=8.5 | time per token: client vs vLLM | PASS | mean 74.4 ms client, 74.4 ms vLLM |
| vllm | rate=8.5 | requests in flight: client vs vLLM | PASS | average 94.9 client, 93.1 vLLM (running + waiting) |
| vllm | rate=8 | outputs vs rate=8 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=8.5 | outputs vs rate=8 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=8.5 | same edit as rate=8 | PASS | identical 75%, mean similarity 0.973 over 4795 requests |
