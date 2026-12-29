# The vLLM production-stack router (Stage 5), built from the 0.1.14 release's source:
#   docker build -t llm-router:0.1.14 router
# The published image (lmcache/lmstack-router:v0.1.14) is 4.2 GB and amd64 only, because it
# includes vLLM and PyTorch for routing methods we don't use. This one leaves them out, so it
# supports session, prefix-aware and round-robin routing, but not kvaware or loadaware.
FROM python:3.12.13-slim
# The commit tagged vllm-stack-0.1.14.
ARG COMMIT=405a2fa79992754d31f754c31b1eabb7183a540e
ENV SETUPTOOLS_SCM_PRETEND_VERSION=0.1.14
COPY constraints.txt /tmp/
RUN pip install --no-cache-dir -c /tmp/constraints.txt \
    "https://github.com/vllm-project/production-stack/archive/${COMMIT}.tar.gz"
USER 65534:65534
ENTRYPOINT ["vllm-router"]
