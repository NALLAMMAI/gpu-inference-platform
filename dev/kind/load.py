"""Scaling and routing tests for Stage 5 Part 1, against the fake vLLM behind the router.

    routing   Send several edits of the same files, and see which pod served each one.
    scale     Send light, heavy, then light load; watch replicas go up and come back to the minimum.

It only sends requests and reads the Deployment (`kubectl get`); it changes nothing in the cluster.
Run through `make kind-routing-test` and `make kind-scale-test`. Exits 1 if a check fails.
The timings are the fake server's, so they say nothing about real vLLM's speed.
"""

import argparse
import asyncio
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmarks" / "instructcoder"))
from load_test import SYSTEM_PROMPT  # noqa: E402

SESSION_HEADER = "x-session-id"  # sessionHeader in helm/router/values.yaml
INSTRUCTIONS = ["Add type hints.", "Add docstrings.", "Rename x to value.", "Add input validation."]


def edit_request(model: str, file: int, instruction: str, max_tokens: int) -> dict:
    """One edit request with the file before the instruction, so edits to a file share a prefix."""
    code = "\n".join(f"def file_{file}_function_{i}(x):\n    return x + {i}" for i in range(12))
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Code:\n```python\n{code}\n```\n\nInstruction: {instruction}"},
        ],
        "max_tokens": max_tokens,
        "stream": True,
    }


async def send(client: httpx.AsyncClient, file: int, body: dict) -> tuple[str | None, str | None]:
    """Send one streaming edit of a file. Return (pod that served it, error); one of them is None."""
    pod, done = None, False
    try:
        async with client.stream(
            "POST", "/v1/chat/completions", json=body, headers={SESSION_HEADER: f"file-{file}"}
        ) as response:
            if response.status_code != 200:
                return None, f"HTTP {response.status_code}"
            async for line in response.aiter_lines():
                if line == "data: [DONE]":
                    done = True
                elif line.startswith("data: ") and pod is None:
                    pod = json.loads(line[6:]).get("system_fingerprint")
    except httpx.HTTPError as error:
        return None, type(error).__name__
    return (pod, None) if done else (None, "reply cut off")


def new_client(url: str) -> httpx.AsyncClient:
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=100)
    return httpx.AsyncClient(base_url=url, timeout=httpx.Timeout(300, connect=10), limits=limits)


async def model_name(client: httpx.AsyncClient) -> str:
    response = await client.get("/v1/models")
    response.raise_for_status()
    return response.json()["data"][0]["id"]


def report(checks: dict[str, bool]) -> bool:
    print()
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    return all(checks.values())


# --- routing ---------------------------------------------------------------------------------


def routing_checks(served: dict[int, list[str]], errors: int, expect: str) -> dict[str, bool]:
    """Checks for one routing run. `served` maps a file to the pods that served its edits."""
    together = sum(len(set(pods)) == 1 for pods in served.values())
    pods = Counter(pod for pods in served.values() for pod in pods)
    checks = {"no request failed": errors == 0, "more than one pod served requests": len(pods) > 1}
    if expect != "roundrobin":
        checks["every file's edits went to one pod"] = together == len(served)
    return checks


async def routing(args: argparse.Namespace) -> bool:
    served: dict[int, list[str]] = defaultdict(list)
    errors: Counter = Counter()
    async with new_client(args.url) as client:
        model = await model_name(client)
        for instruction in INSTRUCTIONS:
            # One round per instruction: each file's next edit arrives after its last one finished.
            results = await asyncio.gather(
                *(send(client, file, edit_request(model, file, instruction, 4)) for file in range(args.files))
            )
            for file, (pod, error) in enumerate(results):
                if error:
                    errors[error] += 1
                else:
                    served[file].append(pod or "unknown")
    together = sum(len(set(pods)) == 1 for pods in served.values())
    print(f"{args.files} files, {len(INSTRUCTIONS)} edits each")
    print(f"files whose edits all went to one pod: {together} of {len(served)}")
    for pod, count in Counter(p for pods in served.values() for p in pods).most_common():
        print(f"  {pod}: {count} requests")
    if errors:
        print(f"errors: {dict(errors)}")
    return report(routing_checks(served, errors.total(), args.expect))


# --- scaling ---------------------------------------------------------------------------------


def direction_changes(replicas: list[int]) -> int:
    """How often the replica count turned from rising to falling or back. Up then down is 1."""
    steps = [b - a for a, b in zip(replicas, replicas[1:], strict=False) if a != b]
    return sum((a > 0) != (b > 0) for a, b in zip(steps, steps[1:], strict=False))


async def replicas(args: argparse.Namespace) -> tuple[int, int]:
    """(wanted, ready) replicas of the vLLM Deployment."""
    process = await asyncio.create_subprocess_exec(
        "kubectl", "--kubeconfig", args.kubeconfig, "--context", args.context,
        "get", "deployment", args.deployment, "-o", "json",
        stdout=asyncio.subprocess.PIPE,
    )  # fmt: skip
    output, _ = await process.communicate()
    if process.returncode:
        raise RuntimeError(f"kubectl get deployment {args.deployment} failed")
    deployment = json.loads(output)
    return deployment["spec"]["replicas"], deployment["status"].get("readyReplicas", 0)


async def scale(args: argparse.Namespace) -> bool:
    phases = [("light", args.low, args.warmup_s), ("heavy", args.high, args.high_s)]
    phases.append(("light again", args.low, args.down_s))
    in_flight: set[asyncio.Task] = set()
    outcomes: list[tuple[str | None, str | None]] = []
    history: list[int] = []
    rng = random.Random(0)
    start = time.monotonic()
    state = {"phase": "", "rate": 0.0}

    async with new_client(args.url) as client:
        model = await model_name(client)
        history.append((await replicas(args))[0])
        if history[0] != args.min_replicas:
            print(f"The test starts from {args.min_replicas} replicas, but there are {history[0]}.")
            return False

        async def watch() -> None:
            print(f"{'time':>5}  {'phase':<11} {'req/s':>5} {'in flight':>9} {'wanted':>6} {'ready':>5}")
            while True:
                wanted, ready = await replicas(args)
                history.append(wanted)
                print(
                    f"{time.monotonic() - start:4.0f}s  {state['phase']:<11} {state['rate']:>5g}"
                    f" {len(in_flight):>9} {wanted:>6} {ready:>5}",
                    flush=True,
                )
                await asyncio.sleep(5)

        def finished(task: asyncio.Task) -> None:
            in_flight.discard(task)
            outcomes.append(task.result())

        watcher = asyncio.create_task(watch())
        for phase, rate, seconds in phases:
            state.update(phase=phase, rate=rate)
            phase_end = time.monotonic() + seconds
            next_send = time.monotonic()
            while (now := time.monotonic()) < phase_end and not watcher.done():
                if phase == "light again" and history[-1] == args.min_replicas:
                    break
                if now >= next_send:
                    file = rng.randrange(200)
                    body = edit_request(model, file, rng.choice(INSTRUCTIONS), args.max_tokens)
                    task = asyncio.create_task(send(client, file, body))
                    in_flight.add(task)
                    task.add_done_callback(finished)
                    next_send += rng.expovariate(rate)  # random arrivals, like independent users
                await asyncio.sleep(max(0.0, min(next_send - time.monotonic(), 0.5)))
        while in_flight:
            await asyncio.wait(in_flight)
        if watcher.done():
            watcher.result()  # raises what stopped it
        watcher.cancel()

    pods = Counter(pod for pod, error in outcomes if not error)
    errors = Counter(error for _, error in outcomes if error)
    print(f"\n{len(outcomes)} requests, {errors.total()} failed {dict(errors) if errors else ''}")
    print(f"served by {len(pods)} pods, {min(pods.values(), default=0)}-{max(pods.values(), default=0)} each")
    return report(
        {
            "no request failed": not errors,
            f"scaled up to {args.max_replicas} replicas": max(history) == args.max_replicas,
            "every new replica served requests": len(pods) >= max(history),
            f"came back to {args.min_replicas}": history[-1] == args.min_replicas,
            "went up once and down once": direction_changes(history) == 1,
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:8080", help="the router")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("routing")
    p.add_argument("--files", type=int, default=24)
    p.add_argument("--expect", choices=["session", "prefixaware", "roundrobin"], default="session")

    p = commands.add_parser("scale")
    p.add_argument("--low", type=float, default=3, help="light load, requests per second")
    p.add_argument("--high", type=float, default=40, help="heavy load, requests per second")
    p.add_argument("--warmup-s", type=float, default=15)
    p.add_argument("--high-s", type=float, default=150)
    p.add_argument("--down-s", type=float, default=480, help="longest wait for the scale-down")
    p.add_argument("--max-tokens", type=int, default=36)
    p.add_argument("--min-replicas", type=int, default=1)
    p.add_argument("--max-replicas", type=int, default=8)
    p.add_argument("--deployment", default="learning-vllm")
    p.add_argument("--kubeconfig", required=True)
    p.add_argument("--context", default="kind-gpu-inference")

    args = parser.parse_args()
    passed = asyncio.run({"routing": routing, "scale": scale}[args.command](args))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
