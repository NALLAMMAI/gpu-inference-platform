## Validation of `ic-eks-53162715015`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `ip-10-0-45-114.us-east-2.compute.internal` (g6.xlarge, l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 13 notes, 0 skipped, 63 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=3 | requests succeeded | PASS | 1800/1800 |
| vllm | rate=3 | answers cut off at max_tokens | NOTE | 2 cut off (0.11%): examples 2394, 3151 |
| vllm | rate=3 | steady sample size | PASS | 1701 requests (need 100 for a usable p95) |
| vllm | rate=3 | client sent on time | PASS | send lag p95 1.8 ms, max 12.6 ms |
| vllm | rate=3 | requests did not pile up | PASS | average in flight 8.9 in the first half, 8.5 in the second |
| vllm | rate=3 | TTFT: client vs vLLM | PASS | mean 93 ms client, 79 ms vLLM |
| vllm | rate=3 | time per token: client vs vLLM | PASS | mean 18.4 ms client, 18.4 ms vLLM |
| vllm | rate=3 | requests in flight: client vs vLLM | PASS | average 8.7 client, 8.2 vLLM (running + waiting) |
| vllm | rate=3 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.18 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 1991 |
| vllm | rate=5 | steady sample size | PASS | 2858 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 1.9 ms, max 20.3 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 16.7 in the first half, 16.7 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 108 ms client, 93 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 21.4 ms client, 21.5 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 16.7 client, 17.6 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.19 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=7 | requests succeeded | PASS | 4200/4200 |
| vllm | rate=7 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=7 | steady sample size | PASS | 3948 requests (need 100 for a usable p95) |
| vllm | rate=7 | client sent on time | PASS | send lag p95 2.0 ms, max 38.7 ms |
| vllm | rate=7 | requests did not pile up | PASS | average in flight 30.5 in the first half, 25.8 in the second |
| vllm | rate=7 | TTFT: client vs vLLM | PASS | mean 128 ms client, 111 ms vLLM |
| vllm | rate=7 | time per token: client vs vLLM | PASS | mean 25.7 ms client, 25.8 ms vLLM |
| vllm | rate=7 | requests in flight: client vs vLLM | PASS | average 28.1 client, 25.9 vLLM (running + waiting) |
| vllm | rate=7 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 81, 1013 |
| vllm | rate=9 | steady sample size | PASS | 5043 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 2.2 ms, max 38.4 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 49.2 in the first half, 48.0 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 166 ms client, 146 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 35.3 ms client, 35.1 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 48.6 client, 50.1 vLLM (running + waiting) |
| vllm | rate=9 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 5 cut off (0.08%): examples 81, 627, 1013, 3151, 3801 |
| vllm | rate=10 | steady sample size | PASS | 5634 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 3.4 ms, max 58.1 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 69.6 in the first half, 77.3 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 211 ms client, 189 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 47.1 ms client, 47.4 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 73.4 client, 74.5 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=11 | requests succeeded | PASS | 6600/6600 |
| vllm | rate=11 | answers cut off at max_tokens | NOTE | 3 cut off (0.05%): examples 1013, 3847, 5126 |
| vllm | rate=11 | steady sample size | PASS | 6186 requests (need 100 for a usable p95) |
| vllm | rate=11 | client sent on time | PASS | send lag p95 6.3 ms, max 62.7 ms |
| vllm | rate=11 | requests did not pile up | PASS | average in flight 113.8 in the first half, 109.3 in the second |
| vllm | rate=11 | TTFT: client vs vLLM | PASS | mean 277 ms client, 250 ms vLLM |
| vllm | rate=11 | time per token: client vs vLLM | PASS | mean 64.8 ms client, 65.4 ms vLLM |
| vllm | rate=11 | requests in flight: client vs vLLM | PASS | average 111.6 client, 106.5 vLLM (running + waiting) |
| vllm | rate=11 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=12 | requests succeeded | PASS | 7200/7200 |
| vllm | rate=12 | answers cut off at max_tokens | NOTE | 3 cut off (0.04%): examples 2104, 5126 |
| vllm | rate=12 | steady sample size | PASS | 6551 requests (need 100 for a usable p95) |
| vllm | rate=12 | client sent on time | PASS | send lag p95 10.3 ms, max 66.4 ms |
| vllm | rate=12 | requests did not pile up | PASS | average in flight 175.2 in the first half, 205.0 in the second |
| vllm | rate=12 | TTFT: client vs vLLM | PASS | mean 444 ms client, 410 ms vLLM |
| vllm | rate=12 | time per token: client vs vLLM | PASS | mean 103.4 ms client, 103.3 ms vLLM |
| vllm | rate=12 | requests in flight: client vs vLLM | PASS | average 190.1 client, 177.5 vLLM (running + waiting) |
| vllm | rate=12 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=3 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.974 over 1797 requests |
| vllm | rate=7 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=7 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.975 over 1797 requests |
| vllm | rate=9 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=9 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.973 over 1796 requests |
| vllm | rate=10 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.974 over 2087 requests |
| vllm | rate=11 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=11 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.975 over 2686 requests |
| vllm | rate=12 | outputs vs rate=3 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=12 | same edit as rate=3 | PASS | identical 74%, mean similarity 0.974 over 3283 requests |
