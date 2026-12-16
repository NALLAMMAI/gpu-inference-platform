## Validation of `ic-l4-49860843640`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-lr9l` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**FAILED**: 3 failed, 5 notes, 0 skipped, 24 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | FAIL | 42 cut off (0.70%): examples 10, 22, 64, 101, 699, 795, 823, 1201, 1285, 1490, ... |
| vllm | rate=10 | steady sample size | PASS | 5641 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 6.3 ms, max 64.2 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 72.2 in the first half, 74.1 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 249 ms client, 213 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 61.4 ms client, 61.6 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 73.2 client, 68.8 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 66% of guessed tokens accepted; 1.98 tokens accepted per guess; 52% of output tokens came from guesses |
| vllm | rate=12 | requests succeeded | PASS | 7200/7200 |
| vllm | rate=12 | answers cut off at max_tokens | FAIL | 63 cut off (0.88%): examples 10, 15, 22, 101, 327, 335, 627, 823, 1201, 1285, ... |
| vllm | rate=12 | steady sample size | PASS | 6188 requests (need 100 for a usable p95) |
| vllm | rate=12 | client sent on time | PASS | send lag p95 21.7 ms, max 95.0 ms |
| vllm | rate=12 | requests did not pile up | NOTE | average in flight 273.6 in the first half, 488.4 in the second; the rate is above what the server sustains |
| vllm | rate=12 | TTFT: client vs vLLM | PASS | mean 11095 ms client, 11902 ms vLLM |
| vllm | rate=12 | time per token: client vs vLLM | PASS | mean 186.7 ms client, 189.4 ms vLLM |
| vllm | rate=12 | requests in flight: client vs vLLM | PASS | average 381.0 client, 365.9 vLLM (running + waiting) |
| vllm | rate=12 | speculative decoding | NOTE | 66% of guessed tokens accepted; 1.98 tokens accepted per guess; 53% of output tokens came from guesses |
| vllm | rate=14 | requests succeeded | PASS | 8400/8400 |
| vllm | rate=14 | answers cut off at max_tokens | FAIL | 69 cut off (0.82%): examples 10, 15, 22, 64, 101, 327, 335, 566, 627, 795, ... |
| vllm | rate=14 | steady sample size | PASS | 6067 requests (need 100 for a usable p95) |
| vllm | rate=14 | client sent on time | PASS | send lag p95 28.2 ms, max 278.0 ms |
| vllm | rate=14 | requests did not pile up | NOTE | average in flight 612.6 in the first half, 1502.3 in the second; the rate is above what the server sustains |
| vllm | rate=14 | TTFT: client vs vLLM | PASS | mean 53602 ms client, 56617 ms vLLM |
| vllm | rate=14 | time per token: client vs vLLM | PASS | mean 197.5 ms client, 197.2 ms vLLM |
| vllm | rate=14 | requests in flight: client vs vLLM | PASS | average 1057.4 client, 1008.7 vLLM (running + waiting) |
| vllm | rate=14 | speculative decoding | NOTE | 66% of guessed tokens accepted; 1.97 tokens accepted per guess; 52% of output tokens came from guesses |
| vllm | rate=10 | outputs vs rate=10 | PASS | blocks 82%, applies 55%, parses 53%, similarity to reference 0.78 |
| vllm | rate=12 | outputs vs rate=10 | PASS | blocks 82%, applies 55%, parses 53%, similarity to reference 0.78 |
| vllm | rate=12 | same edit as rate=10 | PASS | identical 75%, mean similarity 0.973 over 3865 requests |
| vllm | rate=14 | outputs vs rate=10 | PASS | blocks 82%, applies 55%, parses 53%, similarity to reference 0.78 |
| vllm | rate=14 | same edit as rate=10 | PASS | identical 75%, mean similarity 0.973 over 4523 requests |
