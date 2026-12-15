## Validation of `ic-l4-49657957945`

vLLM settings: **spec-ngram-k3-fp8**, image `vllm/vllm-openai:v0.11.0`, node `gke-gpu-inference-learnin-gpu-l4-pool-e3b707fe-jjkr` (g2-standard-4, nvidia-l4).

vLLM arguments: `--model Qwen/Qwen2.5-Coder-7B-Instruct --host 0.0.0.0 --port 8000 --max-model-len 8192 --gpu-memory-utilization 0.9 --override-generation-config {"repetition_penalty": 1.0} --quantization fp8 --speculative-config {"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4, "prompt_lookup_min": 2}`

**PASSED**: 0 failed, 5 notes, 0 skipped, 16 passed.

| Target | Level | Check | Result | Detail |
| --- | --- | --- | --- | --- |
| vllm | rate=12 | requests succeeded | PASS | 7200/7200 |
| vllm | rate=12 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): example 5126 |
| vllm | rate=12 | steady sample size | PASS | 6501 requests (need 100 for a usable p95) |
| vllm | rate=12 | client sent on time | PASS | send lag p95 19.1 ms, max 84.8 ms |
| vllm | rate=12 | requests did not pile up | PASS | average in flight 218.7 in the first half, 258.1 in the second |
| vllm | rate=12 | TTFT: client vs vLLM | PASS | mean 1191 ms client, 1192 ms vLLM |
| vllm | rate=12 | time per token: client vs vLLM | PASS | mean 126.1 ms client, 126.8 ms vLLM |
| vllm | rate=12 | requests in flight: client vs vLLM | PASS | average 238.4 client, 221.8 vLLM (running + waiting) |
| vllm | rate=12 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=13 | requests succeeded | PASS | 7800/7800 |
| vllm | rate=13 | answers cut off at max_tokens | NOTE | 2 cut off (0.03%): example 5126 |
| vllm | rate=13 | steady sample size | PASS | 6400 requests (need 100 for a usable p95) |
| vllm | rate=13 | client sent on time | PASS | send lag p95 25.7 ms, max 144.1 ms |
| vllm | rate=13 | requests did not pile up | NOTE | average in flight 446.3 in the first half, 834.6 in the second; the rate is above what the server sustains |
| vllm | rate=13 | TTFT: client vs vLLM | PASS | mean 29002 ms client, 30106 ms vLLM |
| vllm | rate=13 | time per token: client vs vLLM | PASS | mean 141.5 ms client, 141.7 ms vLLM |
| vllm | rate=13 | requests in flight: client vs vLLM | PASS | average 640.5 client, 605.5 vLLM (running + waiting) |
| vllm | rate=13 | speculative decoding | NOTE | 74% of guessed tokens accepted; 2.21 tokens accepted per guess; 54% of output tokens came from guesses |
| vllm | rate=12 | outputs vs rate=12 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=13 | outputs vs rate=12 | PASS | code block 100%, parses 98%, similarity to reference 0.80 |
| vllm | rate=13 | same edit as rate=12 | PASS | identical 98%, mean similarity 0.999 over 7797 requests |
