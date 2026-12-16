## Validation of `ic-l4-49785237893`

vLLM settings: **spec-ngram-k3-fp8-seqs96**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-kqg1` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2} --max-num-seqs 96`

**FAILED**: 1 failed, 8 notes, 0 skipped, 34 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 1013, 2394 |
| vllm | rate=9 | steady sample size | PASS | 5046 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 4.5 ms, max 58.9 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 51.8 in the first half, 49.7 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 183 ms client, 150 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 36.8 ms client, 36.5 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 50.7 client, 51.6 vLLM (running + waiting) |
| vllm | rate=9 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 4 cut off (0.07%): examples 81, 798, 1013, 5250 |
| vllm | rate=10 | steady sample size | PASS | 5635 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 6.3 ms, max 82.7 ms |
| vllm | rate=10 | requests did not pile up | PASS | average in flight 76.7 in the first half, 75.2 in the second |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 269 ms client, 234 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 48.1 ms client, 48.7 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 76.0 client, 78.2 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10.5 | requests succeeded | PASS | 6300/6300 |
| vllm | rate=10.5 | answers cut off at max_tokens | NOTE | 3 cut off (0.05%): examples 1013, 3151, 5250 |
| vllm | rate=10.5 | steady sample size | PASS | 5873 requests (need 100 for a usable p95) |
| vllm | rate=10.5 | client sent on time | PASS | send lag p95 8.1 ms, max 57.0 ms |
| vllm | rate=10.5 | requests did not pile up | PASS | average in flight 96.6 in the first half, 81.3 in the second |
| vllm | rate=10.5 | TTFT: client vs vLLM | PASS | mean 630 ms client, 606 ms vLLM |
| vllm | rate=10.5 | time per token: client vs vLLM | PASS | mean 52.5 ms client, 52.5 ms vLLM |
| vllm | rate=10.5 | requests in flight: client vs vLLM | PASS | average 88.9 client, 86.2 vLLM (running + waiting) |
| vllm | rate=10.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=11 | requests succeeded | PASS | 6600/6600 |
| vllm | rate=11 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): examples 81, 5250 |
| vllm | rate=11 | steady sample size | PASS | 5993 requests (need 100 for a usable p95) |
| vllm | rate=11 | client sent on time | PASS | send lag p95 9.8 ms, max 108.0 ms |
| vllm | rate=11 | requests did not pile up | PASS | average in flight 174.5 in the first half, 236.6 in the second |
| vllm | rate=11 | TTFT: client vs vLLM | FAIL | mean 9939 ms client, 9774 ms vLLM |
| vllm | rate=11 | time per token: client vs vLLM | PASS | mean 57.8 ms client, 57.8 ms vLLM |
| vllm | rate=11 | requests in flight: client vs vLLM | PASS | average 205.6 client, 198.9 vLLM (running + waiting) |
| vllm | rate=11 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | same edit as rate=9 | PASS | identical 74%, mean similarity 0.973 over 5686 requests |
| vllm | rate=10.5 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10.5 | same edit as rate=9 | PASS | identical 75%, mean similarity 0.974 over 5987 requests |
| vllm | rate=11 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=11 | same edit as rate=9 | PASS | identical 75%, mean similarity 0.975 over 6286 requests |
