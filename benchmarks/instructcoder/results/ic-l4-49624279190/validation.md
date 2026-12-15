## Validation of `ic-l4-49624279190`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 9 notes, 0 skipped, 45 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=4 | requests succeeded | PASS | 2400/2400 |
| vllm | rate=4 | answers cut off at max_tokens | NOTE | 2 cut off (0.08%): examples 407, 3151 |
| vllm | rate=4 | steady sample size | PASS | 2249 requests (need 100 for a usable p95) |
| vllm | rate=4 | client sent on time | PASS | send lag p95 1.9 ms, max 35.1 ms |
| vllm | rate=4 | requests did not pile up | PASS | average in flight 14.2 in the first half, 14.3 in the second |
| vllm | rate=4 | TTFT: client vs vLLM | PASS | mean 112 ms client, 91 ms vLLM |
| vllm | rate=4 | time per token: client vs vLLM | PASS | mean 21.2 ms client, 21.3 ms vLLM |
| vllm | rate=4 | requests in flight: client vs vLLM | PASS | average 14.3 client, 13.6 vLLM (running + waiting) |
| vllm | rate=4 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.18 tokens accepted per guess; 53% of output tokens came from guesses |
| vllm | rate=5 | requests succeeded | PASS | 3000/3000 |
| vllm | rate=5 | answers cut off at max_tokens | PASS | 0 cut off (0.00%) |
| vllm | rate=5 | steady sample size | PASS | 2859 requests (need 100 for a usable p95) |
| vllm | rate=5 | client sent on time | PASS | send lag p95 1.9 ms, max 40.7 ms |
| vllm | rate=5 | requests did not pile up | PASS | average in flight 17.3 in the first half, 17.3 in the second |
| vllm | rate=5 | TTFT: client vs vLLM | PASS | mean 117 ms client, 95 ms vLLM |
| vllm | rate=5 | time per token: client vs vLLM | PASS | mean 22.2 ms client, 22.1 ms vLLM |
| vllm | rate=5 | requests in flight: client vs vLLM | PASS | average 17.3 client, 16.8 vLLM (running + waiting) |
| vllm | rate=5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=5.5 | requests succeeded | PASS | 3300/3300 |
| vllm | rate=5.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 407 |
| vllm | rate=5.5 | steady sample size | PASS | 3111 requests (need 100 for a usable p95) |
| vllm | rate=5.5 | client sent on time | PASS | send lag p95 2.0 ms, max 27.0 ms |
| vllm | rate=5.5 | requests did not pile up | PASS | average in flight 21.1 in the first half, 19.9 in the second |
| vllm | rate=5.5 | TTFT: client vs vLLM | PASS | mean 123 ms client, 101 ms vLLM |
| vllm | rate=5.5 | time per token: client vs vLLM | PASS | mean 23.4 ms client, 23.4 ms vLLM |
| vllm | rate=5.5 | requests in flight: client vs vLLM | PASS | average 20.5 client, 18.2 vLLM (running + waiting) |
| vllm | rate=5.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6 | requests succeeded | PASS | 3600/3600 |
| vllm | rate=6 | answers cut off at max_tokens | NOTE | 1 cut off (0.03%): example 407 |
| vllm | rate=6 | steady sample size | PASS | 3410 requests (need 100 for a usable p95) |
| vllm | rate=6 | client sent on time | PASS | send lag p95 2.0 ms, max 31.8 ms |
| vllm | rate=6 | requests did not pile up | PASS | average in flight 24.0 in the first half, 21.0 in the second |
| vllm | rate=6 | TTFT: client vs vLLM | PASS | mean 129 ms client, 104 ms vLLM |
| vllm | rate=6 | time per token: client vs vLLM | PASS | mean 24.2 ms client, 24.2 ms vLLM |
| vllm | rate=6 | requests in flight: client vs vLLM | PASS | average 22.5 client, 21.8 vLLM (running + waiting) |
| vllm | rate=6 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=6.5 | requests succeeded | PASS | 3900/3900 |
| vllm | rate=6.5 | answers cut off at max_tokens | NOTE | 2 cut off (0.05%): examples 81, 1013 |
| vllm | rate=6.5 | steady sample size | PASS | 3669 requests (need 100 for a usable p95) |
| vllm | rate=6.5 | client sent on time | PASS | send lag p95 2.1 ms, max 53.5 ms |
| vllm | rate=6.5 | requests did not pile up | PASS | average in flight 27.1 in the first half, 23.6 in the second |
| vllm | rate=6.5 | TTFT: client vs vLLM | PASS | mean 132 ms client, 108 ms vLLM |
| vllm | rate=6.5 | time per token: client vs vLLM | PASS | mean 25.2 ms client, 25.2 ms vLLM |
| vllm | rate=6.5 | requests in flight: client vs vLLM | PASS | average 25.3 client, 22.7 vLLM (running + waiting) |
| vllm | rate=6.5 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=4 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.79 |
| vllm | rate=5 | same edit as rate=4 | PASS | identical 75%, mean similarity 0.974 over 2397 requests |
| vllm | rate=5.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=5.5 | same edit as rate=4 | PASS | identical 74%, mean similarity 0.973 over 2397 requests |
| vllm | rate=6 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6 | same edit as rate=4 | PASS | identical 74%, mean similarity 0.973 over 2397 requests |
| vllm | rate=6.5 | outputs vs rate=4 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=6.5 | same edit as rate=4 | PASS | identical 74%, mean similarity 0.975 over 2396 requests |
