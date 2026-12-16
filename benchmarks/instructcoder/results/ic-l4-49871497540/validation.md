## Validation of `ic-l4-49871497540`

vLLM settings: **baseline**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-lr9l` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0}`

**FAILED**: 1 failed, 1 notes, 0 skipped, 5 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | concurrency=1 | requests succeeded | PASS | 64/64 |
| vllm | concurrency=1 | answers cut off at max_tokens | FAIL | 1 cut off (1.56%): example 3907 |
| vllm | concurrency=1 | steady sample size | NOTE | 62 requests (need 100 for a usable p95) |
| vllm | concurrency=1 | TTFT: client vs vLLM | PASS | mean 99 ms client, 81 ms vLLM |
| vllm | concurrency=1 | time per token: client vs vLLM | PASS | mean 58.4 ms client, 58.4 ms vLLM |
| vllm | concurrency=1 | requests in flight: client vs vLLM | PASS | average 1.0 client, 1.0 vLLM (running + waiting) |
| vllm | concurrency=1 | outputs vs concurrency=1 | PASS | blocks 78%, applies 70%, parses 66%, similarity to reference 0.78 |
