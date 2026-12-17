# Edit quality with tests (Stage 6)

Scores the model's code edits by running tests, instead of comparing them with a reference by eye. Plan and results: [`docs/stage-6.md`](../../docs/stage-6.md).

**Status:** Part 1 scored December 16–17, 2026: six runs (four settings, three loads). Part 2 scored December 17, 2026: baseline and k3 + fp8 on the 205 repository tasks. Results: [`docs/stage-6.md`](../../docs/stage-6.md#part-1-results) ([Part 2](../../docs/stage-6.md#part-2-results)); per-task scores in [`results/`](results/) (`eq-l4-*` for Part 1, `repo-l4-*` for Part 2)

## Benchmarks

Downloaded at a pinned revision when the task list is built; the data isn't committed.

| Benchmark | Source | License | Tasks | Notes |
| --- | --- | --- | --- | --- |
| **CanItEdit** (Cassano et al., [arXiv 2312.12450](https://arxiv.org/abs/2312.12450)) | [`nuprl/CanItEdit`](https://huggingface.co/datasets/nuprl/CanItEdit), revision `3c07f38b` | MIT | 105 problems × 2 instructions (detailed and short) = 210 | Independent of InstructCoder |
| **EditEval** (Li et al., ACL 2024 SRW, [arXiv 2310.20329](https://arxiv.org/abs/2310.20329)) | [`qishenghu/InstructCoder`](https://github.com/qishenghu/InstructCoder) `edit_eval/edit_eval.jsonl`, commit `1e7befb4` | MIT (repository license) | 194 | Same authors and style as InstructCoder, so its score is **in-distribution**; functions follow HumanEval |

Both are public, so the model may have seen some tasks in training: absolute scores may be optimistic, while comparisons between settings of the same model are not affected.

## Files

| File | What it does | Runs where |
| --- | --- | --- |
| [`tasks.py`](tasks.py) | Downloads both benchmarks and writes `tasks.jsonl`: instruction, input code, reference edit, tests. `program()` builds the script that tests an edit | Anywhere (needs `pyarrow`, in the dev dependencies) |
| [`generate.py`](generate.py) | Sends each task's instruction and input code to vLLM, with the same whole-file prompt as the InstructCoder benchmark, at temperature 0, and saves `replies.jsonl` and `run.json`. The reference edit and the tests are never sent | Next to vLLM (needs `httpx`; imports `../instructcoder/load_test.py`) |
| [`run_tests.py`](run_tests.py) | Runs each task's tests against the edit in a new Python process with a time limit; writes `scores.csv` (task, status, seconds, last error line, tries; no code) and `summary.json` (pass rate per benchmark) | Model replies: **only** in the test container, with `--sandboxed`. Reference and unchanged modes: anywhere |
| [`Dockerfile`](Dockerfile) | The test container: Python 3.12 and the pinned libraries the tasks import. Run with no network, a read-only file system, memory, CPU and process limits | GitHub Actions |
| [`repos.py`](repos.py) | Part 2: downloads click, more-itertools and boltons at pinned commits (not committed) and runs each one's own whole test suite; writes `suites.json` (tests, failures, errors, skipped). Runs only the repositories' code | Download anywhere; suites in [`repos.Dockerfile`](repos.Dockerfile)'s container, by **Check Edit Repositories** (`check-edit-repos.yml`) |
| [`pick_tidy.py`](pick_tidy.py) | Part 2: picks the tidy-up edit tasks by rule (see [the plan](../../docs/stage-6.md#part-2-plan-real-repositories)): functions the suite covers (80% of statements, from `repos.py check --coverage`) with 5 lines to 6,000 characters, matched to the edits they need, up to 15 per edit per repository drawn with a fixed seed. Writes `tidy_tasks.jsonl` and `tidy_summary.md`. `done()` checks that an edit was made | Anywhere: it only parses the code with `ast`; run by Check Edit Repositories |
| [`find_history.py`](find_history.py) | Part 2: finds the fix-and-feature tasks. `search` keeps commits before the pinned release that change one existing function (and nothing else in its file) plus a test file, up to 60 per repository, newest first; `verify` runs each one's changed test files at the commit (must pass) and with the function as it was before (some must fail: the task's tests), keeping up to 20 per repository. Writes `history_tasks.jsonl` (with an instruction drafted from the commit message, to review) and `history_summary.md` | `search`: anywhere (reads git history). `verify`: in the repos container, by **Find Edit History Tasks** (`find-edit-history.yml`) |
| [`repo_score.py`](repo_score.py) | Part 2: scores edits to the repositories' functions. `prepare` downloads the pinned repositories, each history task's commit and its function before the commit. `score` puts the model's function in place of the original (a method may come inside its class; import lines and type variables (`T = TypeVar("T")`) in the reply that the file doesn't have are added after the file's imports; other code in the reply is dropped) and runs the tests: a tidy-up task passes if the whole suite passes and `done()` finds the change; a fix-and-feature task passes if every test in the commit's changed test files passes. Writes `scores.csv` and `summary.json`; `--mode reference` checks the harness without a model (Score Repository Edits) | `prepare`: needs the network, runs no project code. `score`: in the test container from `repos.Dockerfile`, model replies only with `--sandboxed` |
| [`repo_generate.py`](repo_generate.py) | Part 2: `prompts` builds each task's chat messages (the instruction, the file and class, the file's import lines and the function; never the tests or the commit), mixing repositories and kinds so `--limit N` gives a spread. `ask` sends them through `generate.py` at temperature 0 and writes `replies.jsonl` and `run.json` | `prompts`: anywhere, after `repo_score.py prepare`. `ask`: inside the vLLM pod |

**Statuses:** `pass`; `fail` (a test failed or the code raised); `timeout` (60 s); `no_code` (no python code block in the reply); `missing_library` (the task needs `torch` or `vllm`, which the container doesn't have: 5 CanItEdit problems); `broken_task` (the benchmark's own reference fails: `editeval/188`). The last two are left out of the pass rate.

**Randomness:** 20 tasks draw random test inputs; every program seeds `random` and `numpy` with 0 first, so a run's result doesn't depend on chance.

**Speed tests:** 14 tasks' tests time the edit and assert a speed-up (for example "3 times faster than the original"): CanItEdit 47, 55 and 60 (both instructions) and EditEval 31, 103, 131, 141, 156, 159, 161 and 167. On GitHub's shared runners even the reference edits failed them now and then. So they run after the other tasks, one at a time, and a failed one is tried up to 3 times; it passes if any try passes. `summary.json` counts the passes that needed a retry (`passed_on_retry`).

**Part 2 tidy-up tasks:** [`repo_tasks/tidy_tasks.jsonl`](repo_tasks/tidy_tasks.jsonl) holds the 145 tasks `pick_tidy.py` drew (seed 20261217) in Check Edit Repositories run 49996041257, on December 17, 2026; [`repo_tasks/tidy_summary.md`](repo_tasks/tidy_summary.md) counts them per repository and edit. Each line names the file, function, line range, edit and instruction; the repositories' code isn't committed. To check the list, run that workflow again and compare its `tidy_tasks.jsonl` artifact with this file: the same pinned repositories and seed give the same tasks.

**Part 2 fix-and-feature tasks:** [`repo_tasks/history_tasks.jsonl`](repo_tasks/history_tasks.jsonl) holds the 60 tasks (20 per repository) that `find_history.py` found and checked in Find Edit History Tasks run 50002351424, on December 17, 2026; [`repo_tasks/history_summary.md`](repo_tasks/history_summary.md) shows how many commits each step kept. Each line names the commit, file, function, line range, the tests that fail before the commit and pass after, the commit's first line, and the instruction. The instructions were drafted by hand from each commit and its tests, then reviewed: they say what should change in behaviour, not how to code it. The functions' code and full commit messages aren't committed.

## Running it

**Run Edit Quality (Stage 6)** (`run-edit-quality.yml`, confirmation `RUN_EDIT_QUALITY`) scores whatever vLLM is running; deploy the settings first with Deploy vLLM. It creates no resources.

1. **generate** (uses the cluster): builds `tasks.jsonl`, copies it with `generate.py` and `load_test.py` into the vLLM pod, asks for every edit, and records `vllm-settings.json`. Input `limit` asks only the first N tasks, for a quick check. Input `concurrency` (default 16) sets how many requests are in flight at once; batch shapes can slightly change temperature-0 edits, so compare settings at the same value, and compare values on one setting to check quality under load.
2. **score** (no cloud credentials; the steps are in `score-edit-quality.yml`): builds the test container, runs the reference edits in it (the job stops unless all pass), then runs the model's edits with no network, a read-only file system, 4 GB of memory, 2 CPUs and 512 processes.

Artifacts: `edit-quality-<run id>-attempt<N>` (with the generated code; keep it local) and `edit-quality-<run id>-attempt<N>-for-repo` (`scores.csv`, `summary.json`, `run.json`, `vllm-settings.json`, and `scored-by.json` with the harness commit; commit this one to `results/`). `N` is the run attempt, so re-running the score job adds new artifacts instead of a second pair with the same names.

**Score Edit Quality (Stage 6)** (`score-edit-quality.yml`, input `run_id`) scores an earlier run's saved edits again with the harness on the branch it runs from, for example after a harness fix. It downloads that run's `edit-quality-replies-<run id>` artifact (kept 30 days), so it needs no cluster or GPU and creates no cloud resources. Its artifacts are `edit-quality-<run id>-rescore<this run id>-attempt<N>` and the matching `-for-repo`. Re-running an old run's score job wouldn't do this: a re-run uses the code of the run's original commit.

**Run Repository Edits (Stage 6)** (`run-repo-edits.yml`, confirmation `RUN_REPO_EDITS`; inputs `limit` and `concurrency` as above) does the same for the 205 Part 2 tasks. Its generate job downloads the pinned repositories and builds the prompts on the runner, then asks the vLLM pod; its score job, `score-repo-edits.yml`, runs the harness check first (the job stops unless it passes), then puts each reply's function in place and runs the tests in the container from `repos.Dockerfile`. Artifacts: `repo-edits-<run id>-attempt<N>` (with the generated code; keep it local) and `-for-repo` (no code; commit this one). **Score Repository Edits** (`score-repo-edits.yml`, input `run_id`) scores an earlier run's `repo-edits-replies-<run id>` artifact again; with no `run_id`, and on pull requests, it runs only the harness check.

## Harness check

Locally, on December 17, 2026, running only benchmark code (no model output):

| Mode | CanItEdit | EditEval |
| --- | --- | --- |
| Reference edits (should all pass) | 100% (200 of 200 runnable) | 100% (193 of 193) |
| Unchanged input (should mostly fail) | 1% | 1% |

Three repeated reference runs gave the same result.

```bash
uv run python benchmarks/edit_quality/tasks.py --out /tmp/tasks.jsonl
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with scipy==1.18.1 \
  --with scikit-learn==1.10.0 --with z3-solver==5.5.0.0 --with autograd==1.9.1 --with flask==3.1.3 \
  python benchmarks/edit_quality/run_tests.py --tasks /tmp/tasks.jsonl --mode reference --out /tmp/reference
```

Tests: [`tests/benchmarks/test_edit_quality.py`](../../tests/benchmarks/test_edit_quality.py).
