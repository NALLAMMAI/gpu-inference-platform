## Validation of `ic-l4-49873660094`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-lr9l` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**FAILED**: 2 failed, 0 notes, 0 skipped, 17 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | FAIL | 22 cut off (0.73%): examples 15, 101, 327, 795, 1285, 1396, 1689, 1702, 1887, 1987, ... |
| vllm | rate=5 | steady sample size | PASS | 2812 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 4.8 ms, max 41.0 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 61.8 in the first half, 62.7 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 231 ms client, 199 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 97.3 ms client, 97.2 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 62.2 client, 60.6 vLLM (running + waiting) |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | FAIL | 25 cut off (0.69%): examples 15, 101, 327, 795, 1285, 1396, 1617, 1689, 1702, 1887, ... |
| vllm | rate=6 | steady sample size | PASS | 3349 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 7.4 ms, max 38.4 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 93.2 in the first half, 82.1 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 273 ms client, 237 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 115.2 ms client, 115.4 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 87.6 client, 84.3 vLLM (running + waiting) |
| vllm | rate=5 | outputs vs rate=5 | PASS | blocks 80%, applies 74%, parses 72%, similarity to reference 0.81 |
| vllm | rate=6 | outputs vs rate=5 | PASS | blocks 80%, applies 75%, parses 72%, similarity to reference 0.81 |
| vllm | rate=6 | same edit as rate=5 | PASS | identical 93%, mean similarity 0.993 over 2204 requests |
