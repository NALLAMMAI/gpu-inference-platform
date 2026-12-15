## Validation of `ic-l4-49396826755`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-8a298f0d-whnq` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**PASSED**: 0 failed, 3 notes, 0 skipped, 26 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.06%): examples 407, 3832 |
| vllm | rate=5.5 | steady sample size | PASS | 3064 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 6.8 ms, max 45.1 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 83.8 in the first half, 79.9 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 232 ms client, 196 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 98.9 ms client, 99.0 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 81.9 client, 81.6 vLLM (running + waiting) |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 5601 |
| vllm | rate=6 | steady sample size | PASS | 3342 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 8.1 ms, max 32.4 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 94.6 in the first half, 84.8 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 242 ms client, 206 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 103.0 ms client, 103.2 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 89.7 client, 86.9 vLLM (running + waiting) |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.05%): examples 1013, 3832 |
| vllm | rate=6.5 | steady sample size | PASS | 3593 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 10.5 ms, max 65.1 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 118.3 in the first half, 97.3 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 265 ms client, 223 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 114.3 ms client, 114.3 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 107.8 client, 108.4 vLLM (running + waiting) |
| vllm | rate=5.5 | outputs vs rate=5.5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | outputs vs rate=5.5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=5.5 | PASS | identical 93%, mean similarity 0.993 over 3297 requests |
| vllm | rate=6.5 | outputs vs rate=5.5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=5.5 | PASS | identical 92%, mean similarity 0.993 over 3298 requests |
