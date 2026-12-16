"""Compare the edits of two InstructCoder runs made with different vLLM settings.

    uv run python benchmarks/instructcoder/compare_outputs.py BASE CANDIDATE \\
        [--out comparison.md] [--save-rows comparison.csv]

BASE and CANDIDATE are results folders with the generated text in them: the full
`instructcoder-benchmark-<run id>` artifacts of runs made with `save_outputs`, not the
`-for-repo` copies, whose outputs are null. Keep the downloaded artifacts out of the
repository: the edits copy InstructCoder code.

Every run uses the same examples (same --seed), so requests are paired by example index,
within each target and level that both runs have (for example vllm, concurrency=1). If an
example was sent more than once in a level, its first answer is used.

Per level, the report gives: how many edits are identical, the similarity of the ones that
differ, and each run's parse rate and mean output length. The rows file has one row per
pair, without the generated text.

Runs made with load_test.py --output-format search-replace are compared on the code their
SEARCH/REPLACE blocks give when applied to the example's input, so a search-replace run can
be compared with a whole-file run. That needs the dataset (--data-cache).

Why: speculative decoding should not change the edits (the model checks every guess), but
FP8 rounds the weights and can. This shows by how much.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402


def first_answers(level: validate.Level) -> dict[int, object]:
    """The first successful answer to each example in a level."""
    answers = {}
    for r in level.results:
        if r.ok and r.output and r.example_index not in answers:
            answers[r.example_index] = r
    return answers


def compare_level(
    base: validate.Level, cand: validate.Level, examples: list[dict] | None = None
) -> list[dict]:
    a, b = first_answers(base), first_answers(cand)
    rows = []
    for index in sorted(a.keys() & b.keys()):
        code_a = validate.edited_code(base, a[index], examples)
        code_b = validate.edited_code(cand, b[index], examples)
        both = code_a is not None and code_b is not None
        rows.append(
            {
                "target": base.target,
                "level": base.label,
                "example_index": index,
                "identical": code_a == code_b if both else None,
                "similarity": round(validate.similarity(code_a, code_b), 4) if both else None,
                "base_parses": validate.parses(code_a),
                "candidate_parses": validate.parses(code_b),
                "base_completion_tokens": a[index].completion_tokens,
                "candidate_completion_tokens": b[index].completion_tokens,
            }
        )
    return rows


def compare(base_dir: Path, cand_dir: Path, data_cache: Path | None = None) -> list[dict]:
    base = {(lv.target, lv.label): lv for levels in validate.find_targets(base_dir) for lv in levels}
    cand = {(lv.target, lv.label): lv for levels in validate.find_targets(cand_dir) for lv in levels}
    shared = sorted(base.keys() & cand.keys(), key=lambda k: (k[0], base[k].load))
    examples = None
    if any(validate.is_search_replace(lv) for k in shared for lv in (base[k], cand[k])):
        examples = validate.load_test.load_examples(data_cache or validate.load_test.DEFAULT_CACHE)
    rows = []
    for key in shared:
        rows += compare_level(base[key], cand[key], examples)
    return rows


def _share(values: list[bool]) -> str:
    return f"{sum(values) / len(values):.1%}" if values else "n/a"


def report(rows: list[dict], base_dir: Path, cand_dir: Path) -> str:
    lines = [
        f"## Edits of `{cand_dir.name}` compared with `{base_dir.name}`",
        "",
        "| Target | Level | Pairs | Identical | Similarity of the others (mean / min) "
        "| Parses (base / candidate) | Mean output tokens (base / candidate) |",
        "| --- | --- | ---: | ---: | --- | --- | --- |",
    ]
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["target"], row["level"]), []).append(row)
    for (target, level), group in groups.items():
        paired = [r for r in group if r["identical"] is not None]
        others = [r["similarity"] for r in paired if not r["identical"]]
        spread = f"{statistics.mean(others):.3f} / {min(others):.3f}" if others else "none differ"
        parses_a = _share([bool(r["base_parses"]) for r in group])
        parses_b = _share([bool(r["candidate_parses"]) for r in group])
        tokens_a = statistics.mean(r["base_completion_tokens"] for r in group)
        tokens_b = statistics.mean(r["candidate_completion_tokens"] for r in group)
        lines.append(
            f"| {target} | {level} | {len(group)} | {_share([r['identical'] for r in paired])} | {spread} "
            f"| {parses_a} / {parses_b} | {tokens_a:.0f} / {tokens_b:.0f} |"
        )
    if not groups:
        lines.append("| | | 0 | | no level with outputs in both runs | | |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("base", type=Path, help="results folder of the run to compare against")
    parser.add_argument("candidate", type=Path, help="results folder of the run with the new settings")
    parser.add_argument("--out", type=Path, help="write the markdown report here (default: print it)")
    parser.add_argument("--save-rows", type=Path, help="write one CSV row per pair here (no generated text)")
    parser.add_argument(
        "--data-cache", type=Path, help="InstructCoder validation split, for search-replace runs"
    )
    args = parser.parse_args(argv)
    for folder in (args.base, args.candidate):
        if not folder.is_dir():
            print(f"No results folder at {folder}", file=sys.stderr)
            return 2
    rows = compare(args.base, args.candidate, args.data_cache)
    text = report(rows, args.base, args.candidate)
    if args.out:
        args.out.write_text(text)
    else:
        print(text, end="")
    if args.save_rows:
        with args.save_rows.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["target"])
            writer.writeheader()
            writer.writerows(rows)
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
