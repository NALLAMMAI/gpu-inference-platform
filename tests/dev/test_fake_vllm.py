"""The fake vLLM's load settings: a limit on requests served at once, and a start-up delay."""

import asyncio
import time

import httpx
import pytest


def _metric(text: str, name: str) -> int:
    line = next(x for x in text.splitlines() if x.startswith(f"vllm:{name}{{"))
    return int(line.split()[-1])


def _body(fake, stream: bool) -> dict:
    return {
        "model": fake.MODEL,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 1,
        "stream": stream,
    }


async def _load(url: str, body: dict, requests: int) -> tuple[int, int]:
    """Send requests together; return (running, waiting) while they are in progress."""
    async with httpx.AsyncClient(base_url=url, timeout=10) as client:
        tasks = [asyncio.create_task(client.post("/v1/chat/completions", json=body)) for _ in range(requests)]
        await asyncio.sleep(0.2)
        text = (await client.get("/metrics")).text
        for response in await asyncio.gather(*tasks):
            assert response.status_code == 200
        after = (await client.get("/metrics")).text
    assert (_metric(after, "num_requests_running"), _metric(after, "num_requests_waiting")) == (0, 0)
    return _metric(text, "num_requests_running"), _metric(text, "num_requests_waiting")


@pytest.mark.parametrize("stream", [False, True])
def test_requests_over_the_limit_wait(fake_vllm_server, fast_vllm, monkeypatch, stream):
    monkeypatch.setattr(fast_vllm, "TTFT_S", 0.5)
    monkeypatch.setattr(fast_vllm, "_slots", asyncio.Semaphore(2))
    assert asyncio.run(_load(fake_vllm_server.url, _body(fast_vllm, stream), 5)) == (2, 3)


def test_no_limit_by_default(fake_vllm_server, fast_vllm, monkeypatch):
    monkeypatch.setattr(fast_vllm, "TTFT_S", 0.5)
    assert asyncio.run(_load(fake_vllm_server.url, _body(fast_vllm, False), 5)) == (5, 0)


def test_startup_delay(serve, fast_vllm, monkeypatch):
    monkeypatch.setattr(fast_vllm, "STARTUP_S", 0.5)
    start = time.monotonic()
    server = serve(fast_vllm.app)  # returns once the server has started
    assert time.monotonic() - start >= 0.5
    assert httpx.get(f"{server.url}/health").status_code == 200
