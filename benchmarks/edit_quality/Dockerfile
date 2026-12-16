# Test container for Stage 6: runs model-written code against each task's tests.
# Built with network access (to install the libraries the tasks import); run with none:
#   docker build -t edit-quality-tests benchmarks/edit_quality
#   docker run --rm --network none --read-only --tmpfs /tmp --memory 4g --cpus 2 \
#     --pids-limit 512 --user 65534:65534 -v "$PWD/work:/work" edit-quality-tests \
#     python /harness/run_tests.py --tasks /work/tasks.jsonl --replies /work/replies.jsonl \
#     --out /work/scores --sandboxed
# torch and vllm aren't installed: the 5 CanItEdit problems that need them are reported as
# missing_library and left out of the pass rate.
FROM python:3.12.13-slim
RUN pip install --no-cache-dir \
    numpy==2.5.5 pandas==3.1.2 scipy==1.18.1 scikit-learn==1.10.0 \
    z3-solver==5.5.0.0 autograd==1.9.1 flask==3.1.3
COPY tasks.py run_tests.py /harness/
WORKDIR /tmp
