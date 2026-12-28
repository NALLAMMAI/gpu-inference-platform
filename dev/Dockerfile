# The fake vLLM as a container, for scaling tests on a local Kubernetes cluster (Stage 5):
#   docker build -t fake-vllm:dev dev
#   docker run --rm -p 8001:8000 fake-vllm:dev
# Same port as real vLLM (8000), same Python packages as pyproject.toml.
FROM python:3.12.13-slim
RUN pip install --no-cache-dir fastapi==0.115.12 uvicorn==0.34.2
COPY fake_vllm.py /app/
USER 65534:65534
# exec form: uvicorn gets Kubernetes' stop signal and finishes its open requests first.
CMD ["uvicorn", "fake_vllm:app", "--app-dir", "/app", "--host", "0.0.0.0", "--port", "8000"]
