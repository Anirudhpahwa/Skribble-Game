"""Relay latency over real sockets (localhost, so it excludes network distance)."""
import asyncio
import json
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import websockets

from conftest import BACKEND_PORT

API = f"http://127.0.0.1:{BACKEND_PORT}"


def post(path, body):
    request = urllib.request.Request(
        API + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)


async def connect(session):
    socket = await websockets.connect(f"ws://127.0.0.1:{BACKEND_PORT}/ws/{session['roomCode']}")
    await socket.send(json.dumps({"type": "auth", **{k: session[k] for k in ("playerId", "token")}}))
    while json.loads(await socket.recv())["type"] != "canvas":
        pass
    return socket


async def measure(host, guests):
    sender = await connect(host)
    receivers = [await connect(guest) for guest in guests]
    # Only the drawer can draw, and the host has the first turn.
    await asyncio.to_thread(
        post, f"/rooms/{host['roomCode']}/start", {k: host[k] for k in ("playerId", "token")}
    )
    samples = []

    async def next_stroke(socket):
        while json.loads(await socket.recv())["type"] != "stroke":
            pass

    for i in range(200):
        start = time.perf_counter()
        await sender.send(
            json.dumps({"type": "stroke", "id": f"s{i}", "color": "#000000", "size": 3, "points": [[1, 1]]})
        )
        await asyncio.wait_for(asyncio.gather(*map(next_stroke, receivers)), 5)
        samples.append((time.perf_counter() - start) * 1000)
    for socket in (sender, *receivers):
        await socket.close()
    return samples


def test_stroke_relay_to_seven_clients_is_fast(backend):
    host = post("/rooms/create", {"username": "p0"})
    guests = [post("/rooms/join", {"roomCode": host["roomCode"], "username": f"p{i}"}) for i in range(1, 8)]
    # Own thread: Playwright's sync API already runs a loop on this one.
    with ThreadPoolExecutor(1) as pool:
        samples = pool.submit(asyncio.run, measure(host, guests)).result()
    median, p95 = statistics.median(samples), statistics.quantiles(samples, n=20)[-1]
    print(f"\nrelay to 7 clients: median {median:.1f} ms, p95 {p95:.1f} ms")
    assert median < 50
