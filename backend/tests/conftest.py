import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from main import app
    from rooms.room_manager import room_manager

    from rooms.engine import engine

    room_manager.rooms.clear()
    with TestClient(app) as test_client:
        yield test_client
        test_client.portal.call(engine.shutdown)


def start_game(client, host):
    response = client.post(
        f"/rooms/{host['roomCode']}/start", json={"playerId": host["playerId"], "token": host["token"]}
    )
    assert response.status_code == 200, response.text


def create_room(client, username="alice"):
    response = client.post("/rooms/create", json={"username": username})
    assert response.status_code == 200, response.text
    return response.json()


def join_room(client, code, username="bob"):
    response = client.post("/rooms/join", json={"roomCode": code, "username": username})
    assert response.status_code == 200, response.text
    return response.json()


def auth(ws, session):
    ws.send_json({"type": "auth", "playerId": session["playerId"], "token": session["token"]})


def receive_until(ws, message_type, predicate=lambda message: True, limit=200):
    """Read messages until one of the wanted type also satisfies the predicate."""
    for _ in range(limit):
        message = ws.receive_json()
        if message["type"] == message_type and predicate(message):
            return message
    raise AssertionError(f"no matching '{message_type}' message")
