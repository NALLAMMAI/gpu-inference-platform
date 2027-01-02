## Validation of `ic-eks-53265398870`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `ip-10-0-8-65.us-east-2.compute.internal` (g6.xlarge, l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**FAILED**: 2 failed, 11 notes, 0 skipped, 51 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| router | rate=5 | requests succeeded | PASS | 3000/3000 |
| router | rate=5 | answers cut off at max_tokens | NOTE | 2 cut off (0.07%): examples 407, 2394 |
| router | rate=5 | steady sample size | PASS | 2859 requests (need 100 for a usable p95) |
| router | rate=5 | client sent on time | PASS | send lag p95 1.8 ms, max 20.7 ms |
| router | rate=5 | requests did not pile up | PASS | average in flight 17.2 in the first half, 17.2 in the second |
| router | rate=5 | TTFT: client vs vLLM | PASS | mean 115 ms client, 96 ms vLLM |
| router | rate=5 | time per token: client vs vLLM | PASS | mean 22.1 ms client, 22.1 ms vLLM |
| router | rate=5 | requests in flight: client vs vLLM | PASS | average 17.2 client, 15.1 vLLM (running + waiting) |
| router | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=7.5 | requests succeeded | FAIL | 4498/4500 |
| router | rate=7.5 | answers cut off at max_tokens | NOTE | 4 cut off (0.09%): examples 407, 1013, 2394, 5250 |
| router | rate=7.5 | steady sample size | PASS | 4237 requests (need 100 for a usable p95) |
| router | rate=7.5 | client sent on time | PASS | send lag p95 1.9 ms, max 42.8 ms |
| router | rate=7.5 | requests did not pile up | PASS | average in flight 35.6 in the first half, 33.6 in the second |
| router | rate=7.5 | TTFT: client vs vLLM | PASS | mean 148 ms client, 124 ms vLLM |
| router | rate=7.5 | time per token: client vs vLLM | PASS | mean 29.2 ms client, 28.5 ms vLLM |
| router | rate=7.5 | requests in flight: client vs vLLM | PASS | average 34.6 client, 32.7 vLLM (running + waiting) |
| router | rate=7.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=10 | requests succeeded | FAIL | 5999/6000 |
| router | rate=10 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): examples 1013, 3847 |
| router | rate=10 | steady sample size | PASS | 5632 requests (need 100 for a usable p95) |
| router | rate=10 | client sent on time | PASS | send lag p95 2.7 ms, max 56.0 ms |
| router | rate=10 | requests did not pile up | PASS | average in flight 76.3 in the first half, 77.0 in the second |
| router | rate=10 | TTFT: client vs vLLM | PASS | mean 225 ms client, 197 ms vLLM |
| router | rate=10 | time per token: client vs vLLM | PASS | mean 49.1 ms client, 49.6 ms vLLM |
| router | rate=10 | requests in flight: client vs vLLM | PASS | average 76.6 client, 77.5 vLLM (running + waiting) |
| router | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=5 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| router | rate=7.5 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=7.5 | same edit as rate=5 | PASS | identical 74%, mean similarity 0.973 over 2995 requests |
| router | rate=10 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=10 | same edit as rate=5 | PASS | identical 72%, mean similarity 0.971 over 3287 requests |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2860 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 1.9 ms, max 20.8 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 16.6 in the first half, 17.0 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 110 ms client, 94 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 21.6 ms client, 21.6 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 16.8 client, 16.5 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7.5 | requests succeeded | PASS | 4500/4500 |
| vllm | rate=7.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 407, 1013 |
| vllm | rate=7.5 | steady sample size | PASS | 4241 requests (need 100 for a usable p95) |
| vllm | rate=7.5 | client sent on time | PASS | send lag p95 2.1 ms, max 39.1 ms |
| vllm | rate=7.5 | requests did not pile up | PASS | average in flight 35.4 in the first half, 34.2 in the second |
| vllm | rate=7.5 | TTFT: client vs vLLM | PASS | mean 145 ms client, 126 ms vLLM |
| vllm | rate=7.5 | time per token: client vs vLLM | PASS | mean 29.3 ms client, 28.9 ms vLLM |
| vllm | rate=7.5 | requests in flight: client vs vLLM | PASS | average 34.8 client, 32.4 vLLM (running + waiting) |
| vllm | rate=7.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 1013 |
| vllm | rate=10 | steady sample size | PASS | 5632 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 3.9 ms, max 58.2 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 75.5 in the first half, 76.8 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 221 ms client, 197 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 48.9 ms client, 49.3 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 76.2 client, 72.6 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=7.5 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7.5 | same edit as rate=5 | PASS | identical 74%, mean similarity 0.973 over 2998 requests |
| vllm | rate=10 | outputs vs rate=5 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | same edit as rate=5 | PASS | identical 73%, mean similarity 0.973 over 3290 requests |
