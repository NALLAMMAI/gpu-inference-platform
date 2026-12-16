## Validation of `ic-l4-49776372351`

vLLM settings: **spec-ngram-k3-fp8-seqs64**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-02baf3a0-kqg1` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2} --max-num-seqs 64`

**FAILED**: 1 failed, 8 notes, 0 skipped, 23 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=9 | requests succeeded | PASS | 5400/5400 |
| vllm | rate=9 | answers cut off at max_tokens | NOTE | 2 cut off (0.04%): examples 1013, 3151 |
| vllm | rate=9 | steady sample size | PASS | 5041 requests (need 100 for a usable p95) |
| vllm | rate=9 | client sent on time | PASS | send lag p95 4.6 ms, max 60.0 ms |
| vllm | rate=9 | requests did not pile up | PASS | average in flight 53.4 in the first half, 50.0 in the second |
| vllm | rate=9 | TTFT: client vs vLLM | PASS | mean 286 ms client, 255 ms vLLM |
| vllm | rate=9 | time per token: client vs vLLM | PASS | mean 36.9 ms client, 36.8 ms vLLM |
| vllm | rate=9 | requests in flight: client vs vLLM | PASS | average 51.7 client, 47.0 vLLM (running + waiting) |
| vllm | rate=9 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10 | requests succeeded | PASS | 6000/6000 |
| vllm | rate=10 | answers cut off at max_tokens | NOTE | 4 cut off (0.07%): examples 81, 3151, 3847, 5601 |
| vllm | rate=10 | steady sample size | PASS | 5320 requests (need 100 for a usable p95) |
| vllm | rate=10 | client sent on time | PASS | send lag p95 6.8 ms, max 87.0 ms |
| vllm | rate=10 | requests did not pile up | NOTE | average in flight 180.3 in the first half, 295.8 in the second; the rate is above what the server sustains |
| vllm | rate=10 | TTFT: client vs vLLM | PASS | mean 17413 ms client, 17407 ms vLLM |
| vllm | rate=10 | time per token: client vs vLLM | PASS | mean 43.7 ms client, 43.7 ms vLLM |
| vllm | rate=10 | requests in flight: client vs vLLM | PASS | average 238.0 client, 225.5 vLLM (running + waiting) |
| vllm | rate=10 | speculative decoding | NOTE | 73% of guessed tokens accepted; 2.20 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=10.5 | requests succeeded | PASS | 6300/6300 |
| vllm | rate=10.5 | answers cut off at max_tokens | NOTE | 1 cut off (0.02%): example 5250 |
| vllm | rate=10.5 | steady sample size | PASS | 5384 requests (need 100 for a usable p95) |
| vllm | rate=10.5 | client sent on time | PASS | send lag p95 7.2 ms, max 90.7 ms |
| vllm | rate=10.5 | requests did not pile up | NOTE | average in flight 240.4 in the first half, 467.0 in the second; the rate is above what the server sustains |
| vllm | rate=10.5 | TTFT: client vs vLLM | FAIL | mean 27900 ms client, 27219 ms vLLM |
| vllm | rate=10.5 | time per token: client vs vLLM | PASS | mean 43.7 ms client, 43.7 ms vLLM |
| vllm | rate=10.5 | requests in flight: client vs vLLM | PASS | average 353.7 client, 327.7 vLLM (running + waiting) |
| vllm | rate=10.5 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=9 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10 | same edit as rate=9 | PASS | identical 74%, mean similarity 0.973 over 5686 requests |
| vllm | rate=10.5 | outputs vs rate=9 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=10.5 | same edit as rate=9 | PASS | identical 75%, mean similarity 0.974 over 5988 requests |
