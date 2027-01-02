## Validation of `ic-eks-53288286541`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `ip-10-0-18-117.us-east-2.compute.internal` (g6.xlarge, l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 12 notes, 0 skipped, 42 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| router | rate=16 | requests succeeded | PASS | 9600/9600 |
| router | rate=16 | answers cut off at max_tokens | NOTE | 8 cut off (0.08%): examples 81, 1013, 2394, 3151, 5250 |
| router | rate=16 | steady sample size | PASS | 9080 requests (need 100 for a usable p95) |
| router | rate=16 | client sent on time | PASS | send lag p95 2.3 ms, max 75.7 ms |
| router | rate=16 | requests did not pile up | PASS | average in flight 68.7 in the first half, 74.2 in the second |
| router | rate=16 | TTFT: client vs vLLM | PASS | mean 134 ms client, 113 ms vLLM |
| router | rate=16 | time per token: client vs vLLM | PASS | mean 28.6 ms client, 28.6 ms vLLM |
| router | rate=16 | requests in flight: client vs vLLM | PASS | average 71.5 client, 74.1 vLLM (running + waiting) |
| router | rate=16 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=18 | requests succeeded | PASS | 10800/10800 |
| router | rate=18 | answers cut off at max_tokens | NOTE | 5 cut off (0.05%): examples 81, 627, 1013, 3151, 5601 |
| router | rate=18 | steady sample size | PASS | 10079 requests (need 100 for a usable p95) |
| router | rate=18 | client sent on time | PASS | send lag p95 3.4 ms, max 100.7 ms |
| router | rate=18 | requests did not pile up | PASS | average in flight 101.3 in the first half, 105.4 in the second |
| router | rate=18 | TTFT: client vs vLLM | PASS | mean 165 ms client, 140 ms vLLM |
| router | rate=18 | time per token: client vs vLLM | PASS | mean 36.9 ms client, 36.7 ms vLLM |
| router | rate=18 | requests in flight: client vs vLLM | PASS | average 103.4 client, 101.8 vLLM (running + waiting) |
| router | rate=18 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=20 | requests succeeded | PASS | 12000/12000 |
| router | rate=20 | answers cut off at max_tokens | NOTE | 5 cut off (0.04%): examples 81, 1013, 5250, 5601 |
| router | rate=20 | steady sample size | PASS | 11268 requests (need 100 for a usable p95) |
| router | rate=20 | client sent on time | PASS | send lag p95 5.4 ms, max 141.2 ms |
| router | rate=20 | requests did not pile up | PASS | average in flight 145.2 in the first half, 153.2 in the second |
| router | rate=20 | TTFT: client vs vLLM | PASS | mean 207 ms client, 179 ms vLLM |
| router | rate=20 | time per token: client vs vLLM | PASS | mean 48.1 ms client, 48.2 ms vLLM |
| router | rate=20 | requests in flight: client vs vLLM | PASS | average 149.2 client, 141.6 vLLM (running + waiting) |
| router | rate=20 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=22 | requests succeeded | PASS | 13200/13200 |
| router | rate=22 | answers cut off at max_tokens | NOTE | 9 cut off (0.07%): examples 81, 407, 1013, 3151, 5023, 5126 |
| router | rate=22 | steady sample size | PASS | 12068 requests (need 100 for a usable p95) |
| router | rate=22 | client sent on time | PASS | send lag p95 12.7 ms, max 168.7 ms |
| router | rate=22 | requests did not pile up | NOTE | average in flight 220.8 in the first half, 393.6 in the second; the rate is above what the server sustains |
| router | rate=22 | TTFT: client vs vLLM | PASS | mean 480 ms client, 455 ms vLLM |
| router | rate=22 | time per token: client vs vLLM | PASS | mean 87.2 ms client, 86.4 ms vLLM |
| router | rate=22 | requests in flight: client vs vLLM | PASS | average 307.2 client, 290.2 vLLM (running + waiting) |
| router | rate=22 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=24 | requests succeeded | PASS | 14400/14400 |
| router | rate=24 | answers cut off at max_tokens | NOTE | 7 cut off (0.05%): examples 81, 1013, 5126 |
| router | rate=24 | steady sample size | PASS | 12518 requests (need 100 for a usable p95) |
| router | rate=24 | client sent on time | PASS | send lag p95 33.8 ms, max 1012.8 ms |
| router | rate=24 | requests did not pile up | NOTE | average in flight 377.5 in the first half, 869.7 in the second; the rate is above what the server sustains |
| router | rate=24 | TTFT: client vs vLLM | PASS | mean 6998 ms client, 7371 ms vLLM |
| router | rate=24 | time per token: client vs vLLM | PASS | mean 124.7 ms client, 124.5 ms vLLM |
| router | rate=24 | requests in flight: client vs vLLM | PASS | average 623.6 client, 584.8 vLLM (running + waiting) |
| router | rate=24 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| router | rate=16 | outputs vs rate=16 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=18 | outputs vs rate=16 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=18 | same edit as rate=16 | PASS | identical 74%, mean similarity 0.972 over 10788 requests |
| router | rate=20 | outputs vs rate=16 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=20 | same edit as rate=16 | PASS | identical 74%, mean similarity 0.972 over 11987 requests |
| router | rate=22 | outputs vs rate=16 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=22 | same edit as rate=16 | PASS | identical 73%, mean similarity 0.972 over 13182 requests |
| router | rate=24 | outputs vs rate=16 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| router | rate=24 | same edit as rate=16 | PASS | identical 74%, mean similarity 0.971 over 14384 requests |
