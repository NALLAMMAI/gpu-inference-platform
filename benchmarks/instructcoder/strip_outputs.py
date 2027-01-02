"""Copy a load-test results folder without the generated text, ready to commit.

    python3 benchmarks/instructcoder/strip_outputs.py RESULTS OUT

RESULTS is a folder written by load_test.py, or a folder of such folders (one per
target). OUT gets the same files and layout, except that:
- every request's `output` in the concurrency-N.json / rate-R.json / profile.json files is set to null,
  each file's run info says so, and the file is written gzip-compressed as .json.gz;
- validation-scores.csv (one row per request) is gzip-compressed to validation-scores.csv.gz.
summary.csv, validation.md and anything else are copied unchanged. validate.py reads the
.json.gz files directly.

Why compress: the per-request files are most of a run's size (about 7 MB for a run of
five 10-minute rate levels) and gzip makes them about 7 times smaller.

Why: the generated edits are close copies of InstructCoder's code, which this
repository doesn't publish (the dataset card states no license), and some of that code
contains credential-like example strings that GitHub's secret scanning rejects. The
full results stay in the workflow artifact; the measurements are all kept here.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import sys
from pathlib import Path

LEVEL_FILE = re.compile(r"^((concurrency|rate)-[0-9.]+|profile)\.json(\.gz)?$")
COMPRESS = {"validation-scores.csv"}  # per-request files copied compressed
NOTE = "removed before committing; the full text is in the workflow artifact"


def strip(results: Path, out: Path) -> int:
    """Copy results to out without generated text. Returns how many outputs were removed."""
    removed = 0
    for src in sorted(p for p in results.rglob("*") if p.is_file()):
        dst = out / src.relative_to(results)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.name in COMPRESS:
            write_gz(dst.with_name(src.name + ".gz"), src.read_bytes())
            continue
        if not LEVEL_FILE.match(src.name):
            shutil.copy2(src, dst)
            continue
        raw = gzip.decompress(src.read_bytes()) if src.suffix == ".gz" else src.read_bytes()
        record = json.loads(raw)
        for r in record.get("results", []):
            if r.get("output") is not None:
                removed += 1
            r["output"] = None
        record.setdefault("run", {})["outputs"] = NOTE
        name = src.name if src.suffix == ".gz" else src.name + ".gz"
        write_gz(dst.with_name(name), json.dumps(record, indent=2).encode())
    return removed


def write_gz(path: Path, data: bytes) -> None:
    # mtime=0 so the same data always gives the same bytes (no spurious git changes).
    path.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    results, out = Path(args[0]), Path(args[1])
    if not results.is_dir():
        print(f"No results folder at {results}", file=sys.stderr)
        return 2
    if out.resolve() == results.resolve() or results.resolve() in out.resolve().parents:
        print("OUT must be outside RESULTS", file=sys.stderr)
        return 2
    removed = strip(results, out)
    print(f"Copied {results} to {out}; removed {removed} generated outputs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
