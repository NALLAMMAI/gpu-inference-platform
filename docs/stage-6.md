# Stage 6: measure edit quality with tests

Status: **done** (December 16–17, 2026). Part 1: every Stage 2 setting scored on CanItEdit and EditEval. Part 2: baseline and k3 + fp8 scored on three real repositories with their own tests. The Stage 3 models will be scored on the same tasks as part of Stage 3.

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

**Part 2: real repositories:** see [Part 2 plan](#part-2-plan-real-repositories) and [Part 2 results](#part-2-results).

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

## Part 2 plan: real repositories

**Why:** CanItEdit and EditEval tasks are short, self-contained programs. A real bulk-edit job changes code inside a project, where an edit can break callers and other tests. Part 2 scores the same settings on real code, with each project's own test suite.

**Repositories,** pinned to a release, downloaded at run time (not committed):

| Repository | Release | License | Why |
| --- | --- | --- | --- |
| [pallets/click](https://github.com/pallets/click) | 8.5.1 | BSD-3-Clause | Command-line library; large pytest suite |
| [more-itertools/more-itertools](https://github.com/more-itertools/more-itertools) | v11.2.1 | MIT | Many small, independent functions; standard-library tests |
| [mahmoud/boltons](https://github.com/mahmoud/boltons) | 26.2.0 | BSD-3-Clause | About 30 utility modules of mixed style; pytest suite |

None of the three needs other packages at run time, so their tests can run in the no-network test container with only pytest added. Before any task is written, each suite must pass, offline, in that container at the pinned release.

**What one task is:** one function or method, with its file's imports for context, and an instruction. The model returns the edited function; the harness puts it back into the file and runs the repository's tests. Whole files don't fit: most of these modules are longer than the 8,192-token context allows for a file in and a file out.

**Tasks are chosen by scripts, not by hand,** so neither easy nor hard ones are picked on purpose. The scripts and the task list they make (repository, file, function, instruction, and for history tasks the commit) are committed; the repositories' code isn't. The list is reviewed before any run.

**Kind 1: tidy-up edits** (about 150), like a bulk-edit job. They must not change behaviour, so a task passes if the whole test suite still passes **and** a check with `ast` finds the change was made: returning the code unchanged fails.

| Edit | Asked only if the function… | Done if… |
| --- | --- | --- |
| Add type hints | has an argument or return without a hint | every argument and the return have one |
| Add a docstring | has none | it has one |
| Use f-strings | formats strings with `%` or `.format()` | none of those are left |
| Rename a local variable | has a local variable with a one- or two-letter name (not a loop counter such as `i`) | the old name is gone and the new one has at least 3 letters |
| Use an early return | has an `if` around its whole body | that `if` is gone |

How functions are picked:

1. List every function and method in the library code, with its size.
2. Keep those the test suite runs, measured with coverage: at least 80% of their lines. Otherwise a passing suite proves nothing.
3. Keep those at least 5 lines long (shorter ones make trivial tasks) and small enough to fit in the context, and match each to the edits it needs (no type-hint task for a function that has hints).
4. Draw 15 per edit per repository (fewer where fewer qualify) at random, with a fixed seed, so anyone rerunning the script gets the same tasks. Each instruction comes from a fixed template, such as "Add type hints to every argument and the return value of `{function}`. Don't change what it does."

The `ast` checks only see that a change exists, not that it's right: a wrong type hint passes if the tests do.

**Kind 2: fixes and features from the project's history** (up to 20 per repository). A script searches each repository's history before the pinned release for commits that change one function in the library code and add or change a test, where that test fails before the commit and passes after it. It takes the newest that fit the context. The model gets the function before the commit and an instruction drafted by hand from the commit and its tests, then reviewed: it says what should change, not how. It passes if every test in the commit's changed test files passes. The rest of the suite isn't run: each task sits at its own older commit, and only those test files were checked to pass offline. How many commits qualify is the first thing to find out.

**Size:** about 200 tasks, like Part 1, so one standard error is about 3.5 points.

**Settings:** baseline and k3 + fp8, at 16 requests in flight, then the Stage 3 models. **Checks first:** for kind 1, the original code must pass the suite and fail the change check; for kind 2, the commit's code must pass and the code before it must fail the commit's test. For both, every original function must go back into its file unchanged through the reply parser.

## Part 2 results

Each run asked once for all 205 tasks (145 tidy-up, 60 fix-and-feature) at temperature 0, with 16 requests in flight, on one L4. No request failed, and every reply contained the function and parsed. Each is a single run. Both were scored by [Score Repository Edits](../.github/workflows/score-repo-edits.yml) at commit `3ce5097`, whose harness check passed: every original function goes back into its file unchanged, each suite passes at its release, and every history task passes with the commit's function and fails with the one before it. Per-task scores: `repo-l4-*` in [`benchmarks/edit_quality/results/`](../benchmarks/edit_quality/results/).

| Setting | Tidy-up (145 tasks) | Fix and feature (60 tasks) | Time for 205 edits (min) |
| --- | ---: | ---: | ---: |
| baseline | 95.2% (138) | 38.3% (23) | 4.7 |
| k3 + fp8 | 95.2% (138) | 33.3% (20) | 1.4 |

Tidy-up by edit, the same for both settings: type hints 30 of 33, docstring 45 of 45, f-strings 16 of 17, rename a local variable 43 of 45, early return 4 of 5.

**Tidy-ups almost always pass; fixes and features mostly don't.** Of the baseline's 7 tidy-up failures, 3 returned the function without the change and 4 broke tests (one f-string edit broke 54 click tests). The `ast` checks only see that a change was made, so a wrong type hint passes if the tests do. Fixes and features passed 38%, below CanItEdit's 48%. In 32 of the 37 failures, none of the tests the commit made pass passed; in the other 5, some did.

**k3 + fp8 changed 56 of the 205 replies,** mostly docstrings (28). On tidy-ups, one task went from pass to fail and one from fail to pass. On fixes and features, 3 tasks the baseline passed failed, and none went the other way. With 60 tasks one standard error is about 6 points, and 3 changes all in one direction happen by chance about 1 time in 4, so these two runs don't show a loss. k3 + fp8 made the 205 edits 3.3 times faster.

**The scorer had to accept what the model adds.** Replies sometimes put a method inside its class, or add imports or type variables (`T = TypeVar("T")`) above the function. The scorer keeps those (and drops any other code outside the function). Keeping type variables alone raised the baseline's tidy-up score from 129 to 138.

**What this means:** on real code, as in Part 1, k3 + fp8 is safe for tidy-up edits, the bulk-edit job Stage 2 made faster. Fixes and features are where the 7B model is weak, and where a possible small cost of k3 + fp8 would show; telling would need repeated runs or more tasks. The Stage 3 models will be scored on the same 205 tasks.
