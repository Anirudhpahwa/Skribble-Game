"""Checks a running `docker compose` stack: storage, a full game, a restart.

    TOTAL_ROUNDS=1 TURN_SECONDS=20 REVEAL_SECONDS=1 docker compose up -d --build --wait
    python e2e/docker_smoke.py
"""
import asyncio
import json
import os
import subprocess
import time
import urllib.request

import websockets

PORT = os.environ.get("BACKEND_PORT", "8000")
FRONTEND = f"http://localhost:{os.environ.get('FRONTEND_PORT', '3000')}"
API = f"http://localhost:{PORT}"
PROJECT = os.environ.get("COMPOSE_PROJECT_NAME", "scribble-arena")


def call(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(API + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def wait_healthy():
    for _ in range(90):
        try:
            return call("/health")
        except OSError:
            time.sleep(1)
    raise RuntimeError("backend did not come back")


async def connect(session):
    socket = await websockets.connect(f"ws://localhost:{PORT}/ws/{session['roomCode']}")
    await socket.send(json.dumps({"type": "auth", "playerId": session["playerId"], "token": session["token"]}))
    return socket


async def state_where(socket, predicate):
    while True:
        message = json.loads(await asyncio.wait_for(socket.recv(), 30))
        if message["type"] == "state" and predicate(message["room"]):
            return message["room"]


async def play():
    assert wait_healthy() == {"status": "ok", "redis": "ok", "postgres": "ok"}
    with urllib.request.urlopen(FRONTEND, timeout=120) as page:
        assert b"Scribble Arena" in page.read()
    print("health: redis ok, postgres ok; frontend serves")

    host = call("/rooms/create", {"username": "alice"})
    code = host["roomCode"]
    guest = call("/rooms/join", {"roomCode": code, "username": "bob"})
    call(f"/rooms/{code}/start", {"playerId": host["playerId"], "token": host["token"]})
    alice = await connect(host)
    word = (await state_where(alice, lambda r: r["status"] == "playing"))["game"]["word"]
    await alice.send(json.dumps({"type": "stroke", "id": "a", "color": "#000000", "size": 3, "points": [[5, 5]]}))
    await asyncio.sleep(1)
    await alice.close()

    subprocess.run(["docker", "compose", "-p", PROJECT, "restart", "backend"], check=True, capture_output=True)
    wait_healthy()
    alice, bob = await connect(host), await connect(guest)
    room = await state_where(alice, lambda r: r["status"] == "playing")
    assert [p["username"] for p in room["players"]] == ["alice", "bob"]
    while True:
        message = json.loads(await alice.recv())
        if message["type"] == "canvas":
            assert message["strokes"][0]["points"] == [[5, 5]], message
            break
    print("restart: room, sessions, game and drawing restored from Redis")

    if room["game"]["turn"] == 1 and room["game"]["phase"] == "drawing":
        await bob.send(json.dumps({"type": "chat", "text": word}))
    room = await state_where(alice, lambda r: r["game"]["turn"] == 2)
    second = (await state_where(bob, lambda r: r["game"]["turn"] == 2))["game"]["word"]
    await alice.send(json.dumps({"type": "chat", "text": second}))
    await state_where(alice, lambda r: r["status"] == "finished")

    match = call("/matches")[0]
    assert match["roomCode"] == code and {p["username"] for p in match["players"]} == {"alice", "bob"}
    print("finished match stored in PostgreSQL:", match["players"])
    await alice.close()
    await bob.close()


asyncio.run(play())
