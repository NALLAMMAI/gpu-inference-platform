# Stage 6: measure edit quality with tests

Status: **planned.** The harness is built and checked locally ([`benchmarks/edit_quality/`](../benchmarks/edit_quality/)); no model edits have been scored yet.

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
3. **Checking the harness first, locally with the fake vLLM:**
   - replying with each task's reference edit must score 100%;
   - replying with the unchanged input must score close to 0%.

**What gets committed:** per-task pass/fail and scores, not the generated code (as in Stage 2).

**Part 2 (later): real repositories.** A few pinned open-source Python repositories with good test suites, with edit tasks written for them, scored by the repositories' own tests. This is closer to the customer's bulk-edit job, and planned after part 1 works.
