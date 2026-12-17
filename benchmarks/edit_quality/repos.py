"""Stage 6 Part 2: the pinned repositories and their own test suites.

Downloads each repository at a pinned commit (the data isn't committed) and runs its whole
test suite, to check that the suite passes offline in the test container before any task is
written for it. This runs only the repositories' own code, never model output.

    python repos.py fetch --cache-dir work/repos          # needs the network
    python repos.py check --cache-dir work/repos --out work/check   # runs offline
    python repos.py check --cache-dir work/repos --out work/check --coverage
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CACHE = Path.home() / ".cache" / "gpu-inference-platform" / "edit-quality-repos"
PYTEST = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml", "{junit}"]


@dataclass(frozen=True)
class Repo:
    owner: str
    name: str
    tag: str
    commit: str  # the tag's commit: what is downloaded
    license: str
    source: str  # folder to put on PYTHONPATH (the package isn't installed)
    package: str  # the library's own code, relative to the repository root
    command: tuple[str, ...]  # arguments after `python`; {junit} is the pytest report path

    @property
    def url(self) -> str:
        return self.url_at(self.commit)

    def url_at(self, commit: str) -> str:
        return f"https://codeload.github.com/{self.owner}/{self.name}/tar.gz/{commit}"


REPOS = {
    "click": Repo(
        "pallets",
        "click",
        "8.5.1",
        "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        "BSD-3-Clause",
        "src",
        "src/click",
        (*PYTEST, "tests"),
    ),
    "more-itertools": Repo(
        "more-itertools",
        "more-itertools",
        "v11.2.1",
        "4aeb4338ae1407d8da9723e86da99efeb446f719",
        "MIT",
        ".",
        "more_itertools",
        # Its own command (Makefile): unittest, which also runs the doctests (load_tests).
        ("-m", "unittest"),
    ),
    "boltons": Repo(
        "mahmoud",
        "boltons",
        "26.2.0",
        "4332b35a278d694f30c99881faa61cde695c7a96",
        "BSD-3-Clause",
        ".",
        "boltons",
        # Its own command (tox.ini): the tests plus the modules' doctests.
        (*PYTEST, "--doctest-modules", "boltons", "tests"),
    ),
}

UNITTEST_RAN = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)
UNITTEST_COUNTS = re.compile(r"(failures|errors|skipped|expected failures)=(\d+)")


def fetch(repo: Repo, cache_dir: Path, commit: str | None = None) -> Path:
    """The repository at its pinned commit (or another), downloaded once into cache_dir."""
    commit = commit or repo.commit
    root = cache_dir / f"{repo.name}-{commit}"
    if root.is_dir():
        return root
    cache_dir.mkdir(parents=True, exist_ok=True)
    archive = cache_dir / f"{repo.name}-{commit}.tar.gz"
    with urllib.request.urlopen(repo.url_at(commit), timeout=60) as resp, archive.open("wb") as f:
        shutil.copyfileobj(resp, f)
    with tarfile.open(archive) as tar:
        tar.extractall(cache_dir, filter="data")  # no links or paths outside cache_dir
    archive.unlink()
    if not root.is_dir():
        raise RuntimeError(f"{repo.url_at(commit)} did not unpack to {root}")
    return root


def counts_from_junit(path: Path) -> dict:
    suites = ET.parse(path).getroot()
    if suites.tag == "testsuite":
        suites = [suites]
    total = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        for key in total:
            total[key] += int(suite.get(key, 0))
    return total


def counts_from_unittest(output: str) -> dict:
    ran = UNITTEST_RAN.search(output)
    found = dict(UNITTEST_COUNTS.findall(output))
    return {
        "tests": int(ran.group(1)) if ran else 0,
        "failures": int(found.get("failures", 0)),
        "errors": int(found.get("errors", 0)),
        "skipped": int(found.get("skipped", 0)),
    }


def write_metadata(repo: Repo, folder: Path) -> Path:
    """A minimal installed-package record (name and version) next to the code.

    The package isn't installed (that needs its build tool, offline), but some tests read
    its version with importlib.metadata, as click's do. This is what they find instead.
    """
    version = repo.tag.removeprefix("v")
    dist = folder / f"{repo.name.replace('-', '_')}-{version}.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {repo.name}\nVersion: {version}\n")
    return dist


def read_coverage(report: Path, work: Path) -> dict:
    """{file relative to the repository: {"executed": [...], "missing": [...]}} from coverage json."""
    files = json.loads(report.read_text())["files"]
    out = {}
    for name, data in files.items():
        path = Path(name)
        rel = (path if path.is_absolute() else work / path).resolve().relative_to(work.resolve())
        out[rel.as_posix()] = {"executed": data["executed_lines"], "missing": data["missing_lines"]}
    return out


def run_suite(
    repo: Repo, root: Path, timeout_s: float, coverage: bool = False, files: dict[str, str] | None = None
) -> dict:
    """Run the whole suite in a copy of the repository; counts and whether it passed.

    files ({path relative to the repository: text}) replace those files in the copy.

    With coverage, the suite runs under coverage.py, measuring the library's own code, and
    the result has the lines each file ran and didn't ("coverage").
    """
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / repo.name
        shutil.copytree(root, work)
        for rel, text in (files or {}).items():
            (work / rel).write_text(text, encoding="utf-8")
        write_metadata(repo, work / repo.source)
        junit = Path(tmp) / "junit.xml"
        cmd = [sys.executable, *(a.replace("{junit}", str(junit)) for a in repo.command)]
        data_file = Path(tmp) / ".coverage"
        if coverage:
            measure = ["-m", "coverage", "run", "--data-file", str(data_file), "--source", repo.package]
            cmd = [sys.executable, *measure, *cmd[1:]]
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tmp,
            "PYTHONPATH": str(work / repo.source),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        start = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return {"passed": False, "exit_code": None, "error": f"timed out after {timeout_s} s"}
        seconds = round(time.perf_counter() - start, 1)
        output = proc.stdout + proc.stderr
        counts = counts_from_junit(junit) if junit.exists() else counts_from_unittest(output)
        lines = {}
        if coverage and data_file.exists():
            report = Path(tmp) / "coverage.json"
            subprocess.run(
                [sys.executable, "-m", "coverage", "json", "--data-file", str(data_file), "-o", str(report)],
                cwd=work,
                env=env,
                capture_output=True,
                check=True,
                timeout=300,
            )
            lines = {"coverage": read_coverage(report, work)}
    return (
        lines
        | counts
        | {
            "passed": proc.returncode == 0 and counts["tests"] > 0,
            "exit_code": proc.returncode,
            "seconds": seconds,
            "tail": output.strip().splitlines()[-15:],
        }
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("fetch", "check"))
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out", type=Path, help="folder for suites.json (check)")
    parser.add_argument("--timeout-s", type=float, default=900)
    parser.add_argument(
        "--coverage", action="store_true", help="also write coverage-<repo>.json (for picking tasks)"
    )
    args = parser.parse_args(argv)

    if args.step == "fetch":
        for repo in REPOS.values():
            print(f"{repo.name} {repo.tag}: {fetch(repo, args.cache_dir)}")
        return 0
    if not args.out:
        parser.error("check needs --out")
    results = {}
    for key, repo in REPOS.items():
        root = args.cache_dir / f"{repo.name}-{repo.commit}"
        if not root.is_dir():
            parser.error(f"{root} is missing: run `fetch` first")
        results[key] = {"tag": repo.tag, "commit": repo.commit, "command": list(repo.command)}
        results[key] |= run_suite(repo, root, args.timeout_s, args.coverage)
        if "coverage" in results[key]:
            args.out.mkdir(parents=True, exist_ok=True)
            covered = results[key].pop("coverage")
            (args.out / f"coverage-{key}.json").write_text(json.dumps(covered) + "\n")
        r = results[key]
        print(
            f"{key}: {'PASS' if r['passed'] else 'FAIL'}  tests={r.get('tests')} "
            f"failures={r.get('failures')} errors={r.get('errors')} skipped={r.get('skipped')}"
        )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "suites.json").write_text(json.dumps(results, indent=2) + "\n")
    return 0 if all(r["passed"] for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
