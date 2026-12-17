# Test container for Stage 6 Part 2: runs the pinned repositories' own test suites.
# Built with network access (to install pytest and coverage); run with none:
#   docker build -t edit-quality-repos -f benchmarks/edit_quality/repos.Dockerfile benchmarks/edit_quality
#   docker run --rm --network none --read-only --tmpfs /tmp:exec --memory 4g --cpus 2 \
#     --pids-limit 512 --user 65534:65534 -v "$PWD/work/repos:/repos:ro" -v "$PWD/check:/out" \
#     edit-quality-repos python /harness/repos.py check --cache-dir /repos --out /out
# Separate from the Part 1 image (Dockerfile), so Part 1 scores keep the same container.
# The three repositories need no other packages at run time; coverage is for picking tasks.
FROM python:3.12.13-slim
# click's pager tests run `less`. It comes from the base image's Debian release (not pinned
# to a version: the pinned base image fixes the release).
RUN apt-get update && apt-get install -y --no-install-recommends less \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==9.2.0 coverage==7.18.0
COPY repos.py pick_tidy.py find_history.py repo_score.py /harness/
WORKDIR /tmp
