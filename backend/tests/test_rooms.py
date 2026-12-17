import pytest
from starlette.websockets import WebSocketDisconnect

from conftest import auth, create_room, join_room, receive_until


def test_create_returns_camel_case_session(client):
    session = create_room(client)
    assert set(session) == {"roomCode", "playerId", "token"}


def test_room_snapshot_never_exposes_tokens(client):
    session = create_room(client)
    snapshot = client.get(f"/rooms/{session['roomCode']}").json()
    assert snapshot["hostId"] == session["playerId"]
    assert snapshot["status"] == "lobby"
    assert snapshot["players"][0]["isHost"] is True
    assert "token" not in str(snapshot)


def test_duplicate_username_is_rejected(client):
    session = create_room(client, "alice")
    response = client.post("/rooms/join", json={"roomCode": session["roomCode"], "username": "ALICE"})
    assert response.status_code == 409


def test_join_unknown_room(client):
    response = client.post("/rooms/join", json={"roomCode": "NOPE00", "username": "bob"})
    assert response.status_code == 404


def test_only_the_host_with_a_valid_token_can_start(client):
    host = create_room(client)
    guest = join_room(client, host["roomCode"])
    url = f"/rooms/{host['roomCode']}/start"
    # A guest cannot start, even by claiming the host's public player id.
    assert client.post(url, json={"playerId": guest["playerId"], "token": guest["token"]}).status_code == 403
    assert client.post(url, json={"playerId": host["playerId"], "token": guest["token"]}).status_code == 403
    assert client.post(url, json={"playerId": host["playerId"], "token": host["token"]}).status_code == 200


def test_lobby_updates_are_pushed_over_websocket(client):
    host = create_room(client)
    code = host["roomCode"]
    with client.websocket_connect(f"/ws/{code}") as host_ws:
        auth(host_ws, host)
        receive_until(host_ws, "state")

        guest = join_room(client, code)
        state = receive_until(host_ws, "state", lambda m: len(m["room"]["players"]) == 2)
        assert [p["username"] for p in state["room"]["players"]] == ["alice", "bob"]

        with client.websocket_connect(f"/ws/{code}") as guest_ws:
            auth(guest_ws, guest)
            receive_until(host_ws, "state", lambda m: all(p["connected"] for p in m["room"]["players"]))
        # guest socket closed
        receive_until(host_ws, "state", lambda m: m["room"]["players"][1]["connected"] is False)

        client.post(f"/rooms/{code}/start", json={"playerId": host["playerId"], "token": host["token"]})
        receive_until(host_ws, "state", lambda m: m["room"]["status"] == "playing")


@pytest.mark.parametrize("token", ["", "wrong"])
def test_websocket_rejects_bad_credentials(client, token):
    host = create_room(client)
    with client.websocket_connect(f"/ws/{host['roomCode']}") as ws:
        auth(ws, {"playerId": host["playerId"], "token": token})
        with pytest.raises(WebSocketDisconnect) as error:
            ws.receive_json()
    assert error.value.code == 4401
