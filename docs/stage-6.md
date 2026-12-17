# Stage 6: measure edit quality with tests

Status: **Part 1 done** (December 16–17, 2026): every Stage 2 setting scored on CanItEdit and EditEval. Part 2, real repositories, is planned.

## Problem

Stage 2 measured speed, but it checked edit quality only coarsely: does the code parse, and how similar is it to the dataset's reference edit? Neither tells a correct edit from a wrong one. So Stage 2 couldn't say whether FP8 makes edits worse, and Stage 3 couldn't say whether a 14B model edits better.

## Plan

**Part 1: benchmarks with tests.** Two human-written code-editing benchmarks that score an edit by running tests:

- **CanItEdit** (`nuprl/CanItEdit`, revision `3c07f38b`, MIT): 105 Python tasks, each with a detailed and a short ("lazy") instruction and hidden tests. Both instructions are scored, so 210 requests per setting.
- **EditEval** (`qishenghu/InstructCoder`, commit `1e7befb4`, `edit_eval/edit_eval.jsonl`, MIT): 194 tasks with a `check()` test. It comes from the InstructCoder authors, in the same style, so its score is reported as **in-distribution**; CanItEdit is the independent score. Its functions follow HumanEval, which the model may have seen in training, so its scores may be optimistic.

**Score:** the share of tasks whose edited code passes all of its tests (pass@1). There's one reply per task, at temperature 0, as in Stage 2. Whole-file replies.

**Settings:** baseline, k3, fp8 and k3 + fp8, on the same tasks. In principle k3 doesn't change the edits; Stage 2 found it changes about 1 in 10 with BF16. These scores show whether those changes, and FP8's, matter.

**How it runs:**

1. **Generation:** a workflow sends every task to vLLM and saves the replies. This needs the GPU, and takes a few minutes per setting.
2. **Tests:** a separate GitHub Actions job runs the tests in a container **with no network access**, a time limit per task, and only the libraries the tasks need. It runs model-written code, so it never runs on the cluster or a developer's machine. It needs no GPU.
3. **Checking the harness:** replying with each task's reference edit must score 100% (checked locally, and in the test container before every scoring); replying with the unchanged input must score close to 0% (1% locally).

**What gets committed:** per-task pass/fail and scores, not the generated code (as in Stage 2).

**Part 2 (later): real repositories.** A few pinned open-source Python repositories with good test suites, with edit tasks written for them, scored by the repositories' own tests. This is closer to the customer's bulk-edit job, and planned after part 1 works.

## Part 1 results

Each run asked for one whole-file edit of all 404 tasks, at temperature 0, on one L4; none failed. Each is a single run. The edits were tested by [Score Edit Quality](../.github/workflows/score-edit-quality.yml) at commit `9a83a1c`, which retries the speed tests (below). Every run's container check passed: all reference edits passed their tests. Per-task scores: [`benchmarks/edit_quality/results/`](../benchmarks/edit_quality/results/).

| Setting | Requests in flight | CanItEdit (200 tasks) | EditEval (193 tasks) | Time for 404 edits (min) |
| --- | ---: | ---: | ---: | ---: |
| baseline | 16 | 47.5% | 62.7% | 7.0 |
| k3 | 16 | 47.0% | 63.2% | 3.5 |
| fp8 | 16 | 48.0% | 63.2% | 4.3 |
| k3 + fp8 | 16 | 48.0% | 62.2% | 2.3 |
| k3 + fp8 | 1 | 48.0% | 63.2% | 22.7 |
| k3 + fp8 | 64 | 48.5% | 63.2% | 1.1 |

CanItEdit leaves out 10 tasks that need `torch` or `vllm`, which the test container doesn't have; EditEval leaves out `editeval/188`, whose own reference edit fails.

**The speed-ups don't cost measurable quality.** All six runs are within 1.5 points of each other, and with about 200 tasks per benchmark one standard error is about 3.5 points. The edits do change: compared with the baseline, k3 changed 22 of 404 edits and fp8 changed 108, but about as many tasks went from fail to pass as from pass to fail (fp8: 9 and 7). 207 tasks passed in all six runs and 166 failed in all six.

**Load doesn't change quality either.** k3 + fp8 scored the same with 1, 16 or 64 requests in flight, although a quarter of its edits differ between 1 and 16: batching changes the arithmetic slightly, and so a few tokens. With 64 in flight, the same 404 edits took 1.1 minutes instead of the baseline's 7.

**Speed tests are noisy.** 14 tasks assert that the edit makes the code faster, some by only 10%. When the model's edit is about as fast as the original, the test passes or fails by chance. The harness runs these tasks alone and tries a failed one up to 3 times, which makes the reference edits pass reliably, but 3 of the 84 results still changed between the first scoring and this one. Without these 14 tasks, the runs still agree to within about 1.5 points.

**Why edits fail (baseline):** every reply was a complete file in a code block, and none was cut off or failed to parse. So the failures are in what the code does:

| | CanItEdit (105 failed) | EditEval (72 failed) |
| --- | ---: | ---: |
| Wrong result (a test's assertion failed) | 59 | 43 |
| Changed the interface the tests call (name, arguments, attribute) | 18 | 16 |
| Crashed or other error | 16 | 5 |
| Returned the input unchanged | 7 | 8 |
| Timed out (60 s) | 5 | 0 |

At least 13 of the interface failures renamed a function nobody asked to rename (for example `count_distinct_characters` to `count_non_vowel_characters`). On CanItEdit the detailed instructions scored 51% and the short ("lazy") ones 44%; 42 problems were solved with both.

**What this means:** the speed-ups from Stage 2 are safe to use, and better quality has to come from the prompt or the model. A prompt rule against renaming is cheap to try; a larger model is Stage 3. EditEval is in-distribution (see [Plan](#plan)), so CanItEdit's 48% is the independent score.
