## Validation of `ic-l4-49797264537`

vLLM settings: **spec-ngram-k3-fp8-no-prefix-cache**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-kqg1` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2} --no-enable-prefix-caching`

**PASSED**: 0 failed, 6 notes, 0 skipped, 26 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 3 cut off (0.06%): examples 1013, 5126, 5250 |
| vllm | rate=9 | steady sample size | PASS | 5036 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 4.7 ms, max 59.5 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 62.2 in the first half, 58.1 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 213 ms client, 179 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 43.5 ms client, 43.2 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 60.2 client, 61.8 vLLM (running + waiting) |
| vllm | rate=9 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 3 cut off (0.05%): examples 81, 1013, 3801 |
| vllm | rate=10 | steady sample size | PASS | 5619 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 7.8 ms, max 75.6 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 98.0 in the first half, 100.0 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 290 ms client, 251 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 63.1 ms client, 63.7 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 99.0 client, 102.1 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10.5 | requests succeeded | PASS | 6300/6300 |
| vllm | rate=10.5 | answers cut off at max_tokens | NOTE | 3 cut off (0.05%): examples 81, 1013, 5126 |
| vllm | rate=10.5 | steady sample size | PASS | 5815 requests (need 100 for a usable p95) |
| vllm | rate=10.5 | client sent on time | PASS | send lag p95 10.1 ms, max 79.3 ms |
| vllm | rate=10.5 | requests did not pile up | PASS | average in flight 144.2 in the first half, 116.7 in the second |
| vllm | rate=10.5 | TTFT: client vs vLLM | PASS | mean 355 ms client, 311 ms vLLM |
| vllm | rate=10.5 | time per token: client vs vLLM | PASS | mean 80.9 ms client, 80.9 ms vLLM |
| vllm | rate=10.5 | requests in flight: client vs vLLM | PASS | average 130.5 client, 123.4 vLLM (running + waiting) |
| vllm | rate=10.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | same edit as rate=9 | PASS | identical 75%, mean similarity 0.975 over 5686 requests |
| vllm | rate=10.5 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10.5 | same edit as rate=9 | PASS | identical 76%, mean similarity 0.975 over 5986 requests |
