## Validation of `ic-l4-49796304283`

vLLM settings: **spec-ngram-k3-fp8-no-prefix-cache**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-kqg1` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2} --no-enable-prefix-caching`

**FAILED**: 1 failed, 2 notes, 0 skipped, 5 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | concurrency=1 | requests succeeded | PASS | 64/64 |
| vllm | concurrency=1 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | concurrency=1 | steady sample size | NOTE | 62 requests (need 100 for a usable p95) |
| vllm | concurrency=1 | TTFT: client vs vLLM | PASS | mean 68 ms client, 52 ms vLLM |
| vllm | concurrency=1 | time per token: client vs vLLM | PASS | mean 15.6 ms client, 15.6 ms vLLM |
| vllm | concurrency=1 | requests in flight: client vs vLLM | FAIL | average 1.0 client, 0.8 vLLM (running + waiting) |
| vllm | concurrency=1 | speculative decoding | NOTE | 75% of guessed tokens accepted; 2.24 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | concurrency=1 | outputs vs concurrency=1 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
