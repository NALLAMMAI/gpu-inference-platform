## Validation of `ic-l4-49880319958`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-lr9l` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**FAILED**: 3 failed, 0 notes, 0 skipped, 26 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3 | requests succeeded | PASS | 1800/1800 |
| vllm | rate=3 | answers cut off at max_tokens | FAIL | 16 cut off (0.89%): examples 15, 101, 327, 1285, 1396, 1685, 1702, 1987, 2935, 3073, ... |
| vllm | rate=3 | steady sample size | PASS | 1678 requests (need 100 for a usable p95) |
| vllm | rate=3 | client sent on time | PASS | send lag p95 2.1 ms, max 17.2 ms |
| vllm | rate=3 | requests did not pile up | PASS | average in flight 30.9 in the first half, 29.9 in the second |
| vllm | rate=3 | TTFT: client vs vLLM | PASS | mean 182 ms client, 157 ms vLLM |
| vllm | rate=3 | time per token: client vs vLLM | PASS | mean 77.4 ms client, 77.5 ms vLLM |
| vllm | rate=3 | requests in flight: client vs vLLM | PASS | average 30.4 client, 28.9 vLLM (running + waiting) |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | FAIL | 16 cut off (0.67%): examples 15, 101, 327, 1285, 1396, 1702, 1987, 2935, 3052, 3194, ... |
| vllm | rate=4 | steady sample size | PASS | 2221 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 3.2 ms, max 20.8 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 47.8 in the first half, 50.1 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 210 ms client, 181 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 89.0 ms client, 89.0 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 48.9 client, 47.5 vLLM (running + waiting) |
| vllm | rate=4.5 | requests succeeded | PASS | 2700/2700 |
| vllm | rate=4.5 | answers cut off at max_tokens | FAIL | 21 cut off (0.78%): examples 15, 101, 327, 795, 1396, 1689, 1702, 1887, 2106, 2935, ... |
| vllm | rate=4.5 | steady sample size | PASS | 2495 requests (need 100 for a usable p95) |
| vllm | rate=4.5 | client sent on time | PASS | send lag p95 3.7 ms, max 24.0 ms |
| vllm | rate=4.5 | requests did not pile up | PASS | average in flight 55.8 in the first half, 53.1 in the second |
| vllm | rate=4.5 | TTFT: client vs vLLM | PASS | mean 220 ms client, 189 ms vLLM |
| vllm | rate=4.5 | time per token: client vs vLLM | PASS | mean 91.9 ms client, 91.8 ms vLLM |
| vllm | rate=4.5 | requests in flight: client vs vLLM | PASS | average 54.5 client, 53.7 vLLM (running + waiting) |
| vllm | rate=3 | outputs vs rate=3 | PASS | blocks 80%, applies 74%, parses 72%, similarity to reference 0.81 |
| vllm | rate=4 | outputs vs rate=3 | PASS | blocks 80%, applies 74%, parses 72%, similarity to reference 0.81 |
| vllm | rate=4 | same edit as rate=3 | PASS | identical 93%, mean similarity 0.992 over 1325 requests |
| vllm | rate=4.5 | outputs vs rate=3 | PASS | blocks 80%, applies 74%, parses 71%, similarity to reference 0.81 |
| vllm | rate=4.5 | same edit as rate=3 | PASS | identical 92%, mean similarity 0.992 over 1323 requests |
