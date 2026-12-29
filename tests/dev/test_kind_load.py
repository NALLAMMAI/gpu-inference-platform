"""The pass/fail rules of the local scaling and routing tests (dev/kind/load.py)."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "dev" / "kind" / "load.py"
spec = importlib.util.spec_from_file_location("kind_load", PATH)
load = importlib.util.module_from_spec(spec)
spec.loader.exec_module(load)


@pytest.mark.parametrize(
    ("replicas", "changes"),
    [([1, 1, 1], 0), ([1, 4, 8, 8], 0), ([1, 4, 8, 8, 4, 1], 1), ([1, 4, 2, 6, 1], 3)],
)
def test_direction_changes(replicas, changes):
    assert load.direction_changes(replicas) == changes


def test_routing_checks():
    good = load.routing_checks({0: ["a", "a"], 1: ["b", "b"]}, 0, "session")
    assert all(good.values())
    split = load.routing_checks({0: ["a", "b"], 1: ["b", "b"]}, 0, "session")
    assert not split["every file's edits went to one pod"]
    one_pod = load.routing_checks({0: ["a", "a"], 1: ["a", "a"]}, 0, "session")
    assert not one_pod["more than one pod served requests"]


def test_edits_of_one_file_differ_only_after_the_file():
    """The router's threshold (256 characters) must sit between the system prompt and the file."""

    def prompt(file: int, instruction: str) -> str:
        messages = load.edit_request("m", file, instruction, 1)["messages"]
        return "\n".join(m["content"] for m in messages)

    def shared(a: str, b: str) -> int:
        return next(i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y)

    first, second = load.INSTRUCTIONS[:2]
    assert shared(prompt(1, first), prompt(2, first)) < 256
    assert shared(prompt(1, first), prompt(1, second)) >= 256


def test_session_header_matches_the_router_chart():
    values = (PATH.parents[2] / "helm" / "router" / "values.yaml").read_text()
    assert f"sessionHeader: {load.SESSION_HEADER}\n" in values
