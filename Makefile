# Local development targets. None of these touch GCP, GKE, or Terraform state.
# Python tooling runs through uv (https://docs.astral.sh/uv/).

FAKE_VLLM_PORT ?= 8001
GATEWAY_PORT ?= 8080
ROUTER_PORT ?= 8090
KIND_KUBECONFIG = $(HOME)/.kube/kind-gpu-inference

.PHONY: help setup test lint fmt helm-check tf-check check run-fake-vllm run-gateway smoke-local ttft-local \
	kind-up kind-apply kind-down kind-forward kind-routing-test kind-scale-test

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

setup: ## Create .venv with gateway deps, pytest and ruff
	uv sync

test: ## Run gateway tests against the fake vLLM server
	uv run pytest

lint: ## Ruff lint and format check
	uv run ruff check
	uv run ruff format --check

fmt: ## Apply ruff fixes and formatting
	uv run ruff check --fix
	uv run ruff format

helm-check: ## Lint and render the Helm charts (needs helm)
	helm lint helm/vllm
	helm template learning helm/vllm > /dev/null
	for f in helm/vllm/experiments/*.yaml; do helm lint helm/vllm -f $$f && helm template learning helm/vllm -f $$f > /dev/null || exit 1; done
	helm lint helm/gateway
	helm template learning-gateway helm/gateway > /dev/null
	helm lint helm/vllm -f dev/kind/vllm-values.yaml
	helm template learning helm/vllm -f dev/kind/vllm-values.yaml > /dev/null
	helm lint helm/router
	helm template learning-router helm/router > /dev/null
	helm lint helm/vllm -f helm/vllm/eks.yaml
	helm template learning helm/vllm -f helm/vllm/eks.yaml -f helm/vllm/experiments/spec-ngram-k3-fp8.yaml --set autoscaling.enabled=true > /dev/null
	helm lint helm/router -f helm/router/eks.yaml

tf-check: ## terraform fmt and validate without a backend (needs terraform)
	terraform -chdir=terraform fmt -check
	terraform -chdir=terraform init -backend=false -input=false > /dev/null
	terraform -chdir=terraform validate
	terraform -chdir=terraform/eks fmt -check -recursive
	terraform -chdir=terraform/eks init -backend=false -lockfile=readonly -input=false > /dev/null
	terraform -chdir=terraform/eks validate
	terraform -chdir=terraform/eks test

check: lint test ## Everything that needs only Python (lint + test)
	@command -v helm > /dev/null && $(MAKE) helm-check || echo "helm not installed: skipped helm-check"
	@command -v terraform > /dev/null && $(MAKE) tf-check || echo "terraform not installed: skipped tf-check"

run-fake-vllm: ## Fake vLLM on 127.0.0.1:$(FAKE_VLLM_PORT)
	uv run uvicorn fake_vllm:app --app-dir dev --host 127.0.0.1 --port $(FAKE_VLLM_PORT)

run-gateway: ## Gateway on 127.0.0.1:$(GATEWAY_PORT), forwarding to the fake vLLM
	VLLM_BASE_URL=http://127.0.0.1:$(FAKE_VLLM_PORT) \
	  uv run uvicorn main:app --app-dir helm/gateway/files --host 127.0.0.1 --port $(GATEWAY_PORT) --reload

smoke-local: ## Run tests/smoke_test.py against the local gateway
	VLLM_BASE_URL=http://127.0.0.1:$(GATEWAY_PORT) uv run python tests/smoke_test.py

ttft-local: ## Measure streaming TTFT through the local gateway (dev/ttft_probe.py)
	uv run python dev/ttft_probe.py --url http://127.0.0.1:$(GATEWAY_PORT)

# Local Kubernetes cluster for Stage 5 (needs Docker, kind and helm). The first three
# create, change or delete that cluster, so a person runs them, not an agent.
kind-up: ## Create the local cluster with Prometheus, KEDA, router and fake vLLM
	dev/kind/cluster.sh up

kind-apply: ## Apply changes; options: ROUTING=prefixaware PREFIX_MIN=0 MIN_REPLICAS=4
	ROUTING=$(ROUTING) PREFIX_MIN=$(PREFIX_MIN) MIN_REPLICAS=$(MIN_REPLICAS) dev/kind/cluster.sh apply

kind-down: ## Delete the local cluster
	dev/kind/cluster.sh down

kind-forward: ## Open the router on 127.0.0.1:$(ROUTER_PORT) (keep it running)
	kubectl --kubeconfig $(KIND_KUBECONFIG) --context kind-gpu-inference \
	  port-forward service/learning-router $(ROUTER_PORT):8080

kind-routing-test: ## Do edits to one file reach one pod? (needs MIN_REPLICAS=4, kind-forward)
	uv run python dev/kind/load.py --url http://127.0.0.1:$(ROUTER_PORT) routing

kind-scale-test: ## Do pods go up under load and back down? 5 to 11 minutes (needs kind-forward)
	uv run python dev/kind/load.py --url http://127.0.0.1:$(ROUTER_PORT) scale --kubeconfig $(KIND_KUBECONFIG)
