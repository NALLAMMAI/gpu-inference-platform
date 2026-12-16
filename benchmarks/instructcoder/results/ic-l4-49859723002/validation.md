## Validation of `ic-l4-49859723002`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-lr9l` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**FAILED**: 1 failed, 2 notes, 0 skipped, 5 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | concurrency=1 | requests succeeded | PASS | 64/64 |
| vllm | concurrency=1 | answers cut off at max_tokens | FAIL | 1 cut off (1.56%): example 3907 |
| vllm | concurrency=1 | steady sample size | NOTE | 62 requests (need 100 for a usable p95) |
| vllm | concurrency=1 | TTFT: client vs vLLM | PASS | mean 67 ms client, 50 ms vLLM |
| vllm | concurrency=1 | time per token: client vs vLLM | PASS | mean 18.9 ms client, 18.9 ms vLLM |
| vllm | concurrency=1 | requests in flight: client vs vLLM | PASS | average 1.0 client, 1.0 vLLM (running + waiting) |
| vllm | concurrency=1 | speculative decoding | NOTE | 71% of guessed tokens accepted; 2.12 tokens accepted per guess; 55% of output tokens came from guesses |
| vllm | concurrency=1 | outputs vs concurrency=1 | PASS | blocks 83%, applies 48%, parses 47%, similarity to reference 0.74 |
