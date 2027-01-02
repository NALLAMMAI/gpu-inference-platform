# Agent guide: GPU Inference Platform

Instructions for AI coding agents (Claude Code, Codex, Cursor, and others) working in this repository. Humans should start with [README.md](README.md).

## What this project is

A learning and portfolio project that serves an OpenAI-compatible LLM API on Google Kubernetes Engine:

- **Terraform** (`terraform/`) creates a GKE Standard cluster `gpu-inference-learning` in one zone; the provider region is derived from it. `start-platform.yml` defaults to `zone=auto`: `.github/scripts/reserve-l4.sh` tries North American L4 zones in order (us-central1 first), holds the first free L4 with a Compute Engine reservation (`l4-probe-<run id>`, auto-deleted after 2 h, released by `.github/scripts/release-l4-reservations.sh` once the GPU node is up), and builds the cluster there. `terraform-apply.yml` takes a fixed `zone`; the other workflows find the cluster's zone themselves. The cluster has a CPU pool (`cpu-pool`, 1 × e2-standard-2) and an NVIDIA L4 pool (`gpu-l4-pool`, 0 or 1 × g2-standard-4). State lives in a GCS bucket.
- **Terraform for EKS** (`terraform/eks/`, Stage 5 Part 2; created for a session and destroyed after it) describes a second cluster, `gpu-inference-eks` in us-east-2, with its own state in an S3 bucket: public subnets, one CPU node (`cpu-pool`), and the roles and queue Karpenter needs. `karpenter/gpu-nodes.yaml` lets Karpenter add up to two `g6.xlarge` nodes; the names in it must match `terraform/eks/variables.tf`, which `terraform test` checks. The GKE Terraform doesn't use this folder. Helm settings for EKS: `helm/vllm/eks.yaml` and `helm/router/eks.yaml` (chart defaults are for GKE), `monitoring/eks-*.yaml` (used after the GKE files), and `karpenter/*values.yaml` for Karpenter and NVIDIA's device plugin.
- **vLLM** (`helm/vllm/`, release `learning`) serves `Qwen/Qwen2.5-Coder-7B-Instruct` on the L4 (Stage 0; earlier benchmarks used `Qwen/Qwen3-0.6B`). Model, `maxModelLen`, `gpuMemoryUtilization` and the model cache size are set in `helm/vllm/values.yaml`. `generationConfigOverride` replaces some of the model's default sampling settings for requests that don't set them; it turns off Qwen's default `repetition_penalty` of 1.1, which blocks speculative decoding in vLLM v0.11. Extra vLLM arguments go in `extraArgs` (empty by default). `autoscaling` (KEDA, on requests in flight per pod) and `drainSeconds` (time to finish requests before a pod stops) are off by default. Experiments set them in `helm/vllm/experiments/*.yaml`, which `deploy-vllm.yml` takes as its `values_file` input; leaving that input empty deploys the baseline. The workflow sets `settingsName` to the file's name (or `baseline`), which the chart puts on the vLLM pod as the `vllm-settings` annotation. Service `learning-vllm:8000`, routes `/v1/models`, `/v1/chat/completions`, `/health`, `/metrics`.
- **FastAPI gateway** (`helm/gateway/`, release `learning-gateway`) runs on the CPU pool and forwards requests to vLLM. Service `learning-gateway-gateway:8080`. Its code is `helm/gateway/files/main.py`, shipped in a ConfigMap and installed with `pip` at pod start (no custom image yet). It forwards `"stream": true` responses chunk by chunk through one shared httpx connection pool. Timeouts come from `GATEWAY_CONNECT_TIMEOUT_S` (default 5) and `GATEWAY_READ_TIMEOUT_S` (default 120, the maximum gap between chunks).
- **Monitoring** (`monitoring/`): kube-prometheus-stack 94.3.0 (release `monitoring`, namespace `monitoring`; Prometheus also scrapes the kubelet's cAdvisor, keeping only container CPU metrics), the Pushgateway chart 3.11.2, NVIDIA DCGM Exporter 4.8.4 on the GPU node, and a vLLM ServiceMonitor. Grafana dashboards are stored as JSON.
- **Benchmarks** (`benchmarks/`): early load tests, the official `vllm bench serve` concurrency sweep in `benchmarks/final-benchmark/` (results, Pushgateway publisher, dashboard), and the InstructCoder code-edit load test in `benchmarks/instructcoder/` (downloads a pinned dataset revision at run time; the data isn't committed). `run-instructcoder-benchmark.yml` runs it inside the vLLM pod against vLLM directly and through the gateway, and pushes per-level summaries to the Pushgateway (`instructcoder_*` metrics, labels `run_id`, `target`, and `concurrency` or `rate`). Before the load test it writes `vllm-settings.json` (settings name, image, vLLM arguments, node) from the running vLLM pod, and passes the name to `load_test.py --settings`, which saves it in each level's file and adds it as a `settings` Pushgateway label. It loads the server either closed loop (`--concurrency`, N requests always in flight) or open loop (`--rate`, Poisson arrivals; `--profile`, a rate that changes over time, for autoscaling tests, which also writes one row per minute to `timeline.csv`); with `--stop-after-breaks N` (workflow input `stop_after_breaks`) it stops once N levels break the SLO, so one run can find a limit; with `--output-format search-replace` (workflow input `output_format`) the model replies with only the changes, as SEARCH/REPLACE blocks, which `validate.py` and `compare_outputs.py` apply to the input code before checking. It reports `steady_*` statistics that leave out each level's start-up burst and final drain. `benchmarks/instructcoder/compare_outputs.py` compares two runs' edits by example (identical share, similarity, parse rate) from their full artifacts, which stay local. `benchmarks/instructcoder/validate.py` checks a results folder (client on time, enough steady requests, client vs vLLM's own Prometheus histograms, speculative-decoding acceptance when it's on, and, with saved outputs, that the edits parse and don't change with load); the workflow runs it after the load test and writes `validation.md` next to the results, plus `validation-prometheus.json` with vLLM's side of the client-vs-vLLM comparison (every query and answer), so it can be checked after the cluster is gone, and `validation-scores.csv` with one row per request (parses, similarity to the reference and to the lowest-load edit; no generated text). The workflow uploads two artifacts: this run's full results, and `-for-repo`, a copy made by `strip_outputs.py` with every generated `output` set to null and the per-request files gzip-compressed (`.json.gz`, `validation-scores.csv.gz`; `validate.py` reads them). Commit only the `-for-repo` copy: the edits copy InstructCoder code, which the repo doesn't publish, and some contains credential-like strings that GitHub's secret scanning blocks. `benchmarks/edit_quality/` (Stage 6) scores edits by running tests: `tasks.py` downloads CanItEdit and EditEval at pinned revisions, `generate.py` asks vLLM for whole-file edits, and `run_tests.py` runs each task's tests and writes pass/fail per task; it runs model-written code only with `--sandboxed`, inside the no-network container from its `Dockerfile`, never on a developer machine or the cluster. `run-edit-quality.yml` (confirmation `RUN_EDIT_QUALITY`) generates the edits inside the vLLM pod, then a second job with no cloud credentials (`score-edit-quality.yml`, a reusable workflow) checks the container with the reference edits and runs the tests there. `score-edit-quality.yml` can also be run on its own with an earlier run's `run_id`, to score its saved edits again with the current harness, with no cluster. For Part 2, `repos.py` downloads three pinned repositories (click, more-itertools, boltons) and `check-edit-repos.yml` runs their own test suites offline in the container from `repos.Dockerfile`, under coverage, then `pick_tidy.py` picks the tidy-up edit tasks from the covered functions by rule. `find-edit-history.yml` runs `find_history.py`, which finds fix-and-feature tasks in the repositories' git history and checks each one's tests fail before the commit and pass after, in the same container. `repo_score.py` scores edits to these tasks' functions with the repositories' tests; `run-repo-edits.yml` (confirmation `RUN_REPO_EDITS`) asks vLLM for the edits with `repo_generate.py`, then `score-repo-edits.yml` checks the harness without a model (`--mode reference`) and scores the edits in the same container; run on its own with a `run_id`, it scores an earlier run's replies again. Tests: `tests/benchmarks/`. Stage write-ups live in `docs/stage-N.md`.
- **GitHub Actions** (`.github/workflows/`) is the only way infrastructure is created, scaled, deployed, benchmarked, or destroyed. Workflows authenticate with OIDC / Workload Identity Federation using repo variables `GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, `GCP_SERVICE_ACCOUNT`. The GKE Terraform workflows read the state bucket name from `TF_STATE_BUCKET` and pass it to `terraform init -backend-config`, because `terraform/backend.tf` doesn't name the bucket.
- **EKS workflows** (`eks-plan.yml`, `eks-start.yml`, `eks-deploy.yml`, `eks-benchmark.yml`, `eks-destroy.yml`, `eks-timer.yml`; first served a model on January 1, 2027, and two replicas on January 2; autoscaling hasn't run on EKS yet) sign in to AWS with OIDC too, using the role in the secret `AWS_ROLE_ARN` and the state bucket in the variable `AWS_STATE_BUCKET`. Both are created once by hand from `terraform/eks/github-access.yaml` (steps in `terraform/eks/README.md`). They only work from `main`, and all but `eks-timer.yml` share the `terraform-eks-state` concurrency group. `eks-start.yml` starts `eks-timer.yml` (confirmation `DESTROY_EKS_LATER`), which runs `eks-destroy.yml` after `destroy_after_hours` unless someone has already destroyed the cluster; running it by hand replaces the timer (`.github/scripts/eks-timer.sh`). `eks-destroy.yml` first runs `.github/scripts/delete-karpenter-nodes.sh`, because Terraform doesn't know about the GPU nodes Karpenter creates. `eks-benchmark.yml` (confirmation `RUN_EKS_BENCHMARK`) runs `load_test.py` from its own pod on the CPU node (`benchmarks/instructcoder/load-pod.yaml`, driven by `.github/scripts/run-eks-load-test.sh`) and validates it like the GKE benchmark. With its `profile` input it also records when pods and GPU nodes come and go (`benchmarks/instructcoder/scaling_log.py`). `publish-router-image.yml` pushes the router image to GitHub's registry. IAM roles in `terraform/eks/` must have names starting with `gpu-inference-eks`, or the role can't manage them.

All Services are ClusterIP. Access is through `kubectl port-forward` only. The gateway has no authentication.

## Safety rules (cost and destruction)

This project runs on a personal GCP account. A running L4 node costs real money every hour, and the cluster is often deleted between sessions.

- **Never** run `terraform apply`, `terraform destroy`, `gcloud ... create/delete`, `kubectl delete`, `kubectl scale`, `helm install/upgrade/uninstall`, or any command that creates, scales, or deletes cloud resources. These go through the GitHub Actions workflows, which require typed confirmation text. If such an action is needed, explain it and let the human run the workflow.
- Read-only cluster commands (`kubectl get/describe/logs`, `helm list/status`) are fine **if** the human says the cluster is running. Do not assume it exists.
- Never commit `*.tfstate`, `*.tfvars` (except `*.tfvars.example`), `.env`, keys, tokens, or kubeconfig files.
- Do not hardcode the GCP project ID or state bucket name in new files. Use `vars.GCP_PROJECT_ID` and `vars.TF_STATE_BUCKET` in workflows and placeholders in docs.
- Trigger a workflow (`gh workflow run`, `gh run rerun`) only when the human asks for it in the conversation. Before running it, say which workflow it is, its inputs (including the confirmation string), and whether it creates, scales, or destroys billable resources. Never trigger one on your own initiative. Never change repo secrets or variables.

For Claude Code, these rules are enforced in [`.claude/settings.json`](.claude/settings.json): read-only commands are pre-approved; pushes to `main`, merges, workflow runs, `kubectl exec` and `terraform plan` ask first; destructive commands plus reads of state, tfvars, `.env` and credential files are denied. Per-developer overrides go in `.claude/settings.local.json`, which is git-ignored. These rules match commands by text, so they're a guardrail, not a security boundary. Follow the rules above even when a command form isn't covered.

Two Claude Code hooks in [`.claude/hooks/`](.claude/hooks/) (registered in `.claude/settings.json`) back this up:

- **`guard_destructive.py`** (`PreToolUse`, Bash): parses the **whole** command (`&&`/`;`/`|` chains, newlines, `bash -c '…'`, `eval`, `$(…)` and backticks, `env`/`sudo`/`timeout` wrappers, full paths such as `/usr/local/bin/terraform`) and blocks any simple command that runs `terraform apply/destroy/import/state rm…`, `kubectl delete/apply/scale/patch/rollout restart…`, `helm install/upgrade/uninstall/rollback`, `gcloud … create/delete/update/resize` or IAM-policy changes, `gh secret/variable set|delete`, `gh repo delete`, or a force or delete push. Words that only appear as data, such as commit messages, `grep` patterns, `echo` text and heredoc bodies, are ignored. It exits 2 with a message telling the agent to use the workflows and ask the human. Tests: `tests/hooks/`.
- **`format_python.py`** (`PostToolUse`, Edit/Write): runs `ruff format` and `ruff check --fix` on an edited `.py` file in ruff's scope. If ruff finds something it can't fix, it reports it back to the agent.

If you change `BLOCKED` in the guard, add cases to `tests/hooks/test_guard_destructive.py`, both commands that must be blocked and look-alikes that must not be.

## Working locally (no cluster needed)

These checks need no GPU or cloud access. CI runs the same ones in `.github/workflows/validate.yml`. Python tooling uses [uv](https://docs.astral.sh/uv/) and Python 3.12, matching the gateway image.

```bash
make setup        # uv sync: .venv with gateway deps, pytest, ruff
make check        # ruff lint + format check, gateway tests; helm/terraform checks if installed
make test         # gateway tests only
make fmt          # apply ruff fixes and formatting
make helm-check   # helm lint + template for both charts (needs helm)
make tf-check     # terraform fmt -check + validate, no backend; a mock plan for EKS (needs terraform)
```

`helm` and `terraform` may not be installed on the developer's Mac. `make check` says when it skips them. Report that instead of claiming they passed.

**Fake vLLM.** `dev/fake_vllm.py` imitates the vLLM endpoints this repo uses (`/health`, `/v1/models`, `/v1/chat/completions` with and without `"stream": true`, and `/metrics` with `vllm:*` gauges). It has configurable time-to-first-token and per-token delays (`FAKE_VLLM_TTFT_MS`, `FAKE_VLLM_TPOT_MS`), and for scaling tests a limit on requests served at once (`FAKE_VLLM_MAX_RUNNING`; the rest wait) and a start-up delay (`FAKE_VLLM_STARTUP_S`). `dev/Dockerfile` packs it into a container image. Tests: `tests/dev/`. Use it to develop the gateway without a GPU:

```bash
make run-fake-vllm   # terminal 1: fake vLLM on 127.0.0.1:8001
make run-gateway     # terminal 2: gateway on 127.0.0.1:8080 -> fake vLLM, auto-reload
make smoke-local     # terminal 3: tests/smoke_test.py through the local gateway
make ttft-local      # terminal 3: streaming TTFT/total latency via dev/ttft_probe.py
```

The same two servers are defined in `.claude/launch.json` (`fake-vllm`, `gateway`).

**Local Kubernetes cluster (Stage 5 Part 1).** `dev/kind/cluster.sh` creates a `kind` cluster in Docker with Prometheus, KEDA, the vLLM production-stack router (`helm/router/`, image from `router/Dockerfile`; by default requests with the same `x-session-id` header go to the same pod) and the fake vLLM running from the real `helm/vllm` chart with `dev/kind/vllm-values.yaml`. `make kind-up`, `make kind-apply` and `make kind-down` change the cluster with `helm` and `kubectl`, so **a person runs them, not an agent**. With `make kind-forward` running, `make kind-routing-test` and `make kind-scale-test` (`dev/kind/load.py`) only send requests and read, so agents may run them. The cluster has its own kubeconfig, `~/.kube/kind-gpu-inference`; `~/.kube/config` isn't touched.

**Gateway tests** (`tests/gateway/`, shared fixtures in `tests/conftest.py`) run the real `helm/gateway/files/main.py` and the fake vLLM as uvicorn servers on free ports and test them over HTTP. Known gaps (`/metrics`, request IDs) are `xfail(strict=True)`. When you implement one, its test passes, pytest reports XPASS as a failure, and you must remove the marker.

Fake-vLLM results say nothing about real latency or throughput. Benchmarks need the real cluster.

Against a running cluster, with a port-forward open: `python3 tests/smoke_test.py` (vLLM on :8000 by default, or set `VLLM_BASE_URL=http://localhost:8080` for the gateway).

## Conventions

- **Honest documentation.** The README separates what was verified, when, and under what conditions from what wasn't. Keep that standard: date measurements, label single trials as single trials, and never claim something was tested end to end unless it was. Mark unverified work as unverified.
- **Pin versions.** Container image tags, Helm chart versions, and Python packages are pinned. Keep them pinned when adding new ones.
- **Keep workloads on the right pool.** Only vLLM (and DCGM Exporter, which doesn't request the GPU) goes on `gpu-l4-pool`. Everything else uses `nodeSelector: cloud.google.com/gke-nodepool: cpu-pool`.
- **Workflows that change infrastructure** take a `workflow_dispatch` confirmation string (for example `START_GPU_PLATFORM`, `DESTROY_GKE`, `RUN_BENCHMARK`, `RUN_INSTRUCTCODER_BENCHMARK`) and share the `terraform-gke-state` concurrency group. Follow the same pattern for new ones.
- **Gateway changes:** edit `helm/gateway/files/main.py` and run `make check`. The Deployment's checksum annotation restarts the pod when it changes. Add new Python dependencies, with pinned versions, to **both** the `pip install` line in `helm/gateway/templates/deployment.yaml` and `pyproject.toml` (then `uv lock`).
- **Benchmark results** are committed as raw JSON/CSV next to the script that produced them, and summarised in that benchmark's README (for example `benchmarks/instructcoder/README.md`) and the main README. `benchmarks/README.md` is a short index.
- Commit messages are short imperative sentences describing the change (see `git log`).

## Where things are

| Task | Look in |
| --- | --- |
| Cluster, node pools, GPU count | `terraform/main.tf`, `terraform/variables.tf` |
| EKS cluster and its GPU nodes (Stage 5) | `terraform/eks/`, `karpenter/gpu-nodes.yaml` |
| vLLM args, image, GPU scheduling | `helm/vllm/values.yaml`, `helm/vllm/templates/deployment.yaml`; experiment settings in `helm/vllm/experiments/` |
| Gateway behaviour | `helm/gateway/files/main.py`, tests in `tests/gateway/` |
| Request router (Stage 5) | `helm/router/`, `router/Dockerfile` |
| Local Kubernetes cluster (Stage 5) | `dev/kind/`, tests in `tests/dev/` |
| Local dev servers, Python deps | `Makefile`, `pyproject.toml`, `dev/fake_vllm.py` |
| Agent permissions and hooks | `.claude/settings.json`, `.claude/hooks/`, tests in `tests/hooks/` |
| Start / scale / deploy / destroy | `.github/workflows/` (`start-platform.yml` is the all-in-one); L4 zone search in `.github/scripts/`, tests in `tests/scripts/` |
| Official benchmark pipeline | `.github/workflows/run-final-benchmark.yml`, `benchmarks/final-benchmark/` |
| Code-edit benchmark (vLLM vs gateway) | `.github/workflows/run-instructcoder-benchmark.yml`, `benchmarks/instructcoder/` |
| Edit quality with tests (Stage 6) | `.github/workflows/run-edit-quality.yml`, `.github/workflows/score-edit-quality.yml`; Part 2: `run-repo-edits.yml`, `score-repo-edits.yml`; `benchmarks/edit_quality/` |
| Monitoring setup and verification | `monitoring/README.md`, `benchmarks/final-benchmark/benchmark-monitoring.md` |
| Roadmap | `docs/ROADMAP.md` (staged plan); README section "Further work — scaling and reliability" |
