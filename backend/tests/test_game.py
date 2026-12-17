import pytest

from conftest import auth, create_room, join_room, receive_until, start_game
from rooms import game as rules
from rooms.room_manager import room_manager


def playing(message):
    return message["room"]["status"] == "playing"


def in_phase(phase, turn):
    return lambda m: playing(m) and (m["room"]["game"]["phase"], m["room"]["game"]["turn"]) == (phase, turn)


@pytest.fixture
def table(client):
    """Three connected players. Yields (code, host session, [sockets])."""
    host = create_room(client)
    code = host["roomCode"]
    sessions = [host, join_room(client, code, "bob"), join_room(client, code, "carol")]
    sockets, contexts = [], []
    for session in sessions:
        context = client.websocket_connect(f"/ws/{code}")
        socket = context.__enter__()
        contexts.append(context)
        auth(socket, session)
        receive_until(socket, "canvas")
        sockets.append(socket)
    yield code, host, sockets
    for context in reversed(contexts):
        context.__exit__(None, None, None)


def test_a_lone_player_cannot_start(client):
    host = create_room(client)
    response = client.post(f"/rooms/{host['roomCode']}/start", json=host)
    assert response.status_code == 409


def test_only_the_drawer_is_told_the_word(client, table):
    code, host, (alice, bob, carol) = table
    start_game(client, host)
    states = [receive_until(s, "state", playing)["room"]["game"] for s in (alice, bob, carol)]
    word = states[0]["word"]
    assert word and states[1]["word"] is None and states[2]["word"] is None
    assert states[1]["hint"] == " ".join("_" for _ in word)
    assert client.get(f"/rooms/{code}").json()["game"]["word"] is None


def test_guessing_scores_and_never_leaks_the_word(client, table):
    code, host, (alice, bob, carol) = table
    start_game(client, host)
    word = receive_until(alice, "state", playing)["room"]["game"]["word"]

    bob.send_json({"type": "chat", "text": "definitely wrong"})
    assert receive_until(carol, "chat")["text"] == "definitely wrong"

    bob.send_json({"type": "chat", "text": f"  {word.upper()} "})
    notice = receive_until(carol, "chat", lambda m: m["kind"] == "correct")
    assert notice["text"] == "bob guessed the word!"

    # Those who know the word can't spoil it for carol.
    bob.send_json({"type": "chat", "text": f"psst it is {word}"})
    alice.send_json({"type": "chat", "text": word})
    # (The two senders race, so wait for bob's line specifically.)
    receive_until(alice, "chat", lambda m: m["kind"] == "private" and m["from"] == "bob")

    carol.send_json({"type": "chat", "text": word})
    seen = []
    while True:
        message = carol.receive_json()
        seen.append(message)
        if message["type"] == "state" and message["room"]["game"]["phase"] == "reveal":
            break
    assert not any(m["type"] == "chat" and m["kind"] == "private" for m in seen)

    scores = {p["username"]: p["score"] for p in message["room"]["players"]}
    assert scores["alice"] == 50  # drawer: 25 per correct guess
    assert scores["bob"] >= scores["carol"] > 50  # earlier guess, at least as many points


def test_full_game_rotates_drawers_and_finishes(client, table, monkeypatch):
    monkeypatch.setattr(rules, "TOTAL_ROUNDS", 2)
    monkeypatch.setattr(rules, "TURN_SECONDS", 0.05)
    monkeypatch.setattr(rules, "REVEAL_SECONDS", 0.02)
    code, host, (alice, bob, carol) = table
    start_game(client, host)

    drawers, words = [], []
    while True:
        room = receive_until(alice, "state")["room"]
        if room["status"] == "finished":
            break
        if room["status"] == "playing" and room["game"]["phase"] == "reveal" and room["game"]["turn"] > len(drawers):
            drawers.append(room["game"]["drawerId"])
            words.append(room["game"]["word"])

    ids = [p["id"] for p in room["players"]]
    assert drawers == ids * 2
    assert len(set(words)) == 6

    start_game(client, host)  # rematch
    again = receive_until(alice, "state", playing)["room"]
    assert again["game"]["round"] == 1
    assert [p["score"] for p in again["players"]] == [0, 0, 0]


def test_each_turn_starts_with_a_blank_canvas(client, table, monkeypatch):
    monkeypatch.setattr(rules, "TURN_SECONDS", 0.3)
    monkeypatch.setattr(rules, "REVEAL_SECONDS", 0.02)
    code, host, (alice, bob, carol) = table
    start_game(client, host)
    receive_until(alice, "state", playing)
    alice.send_json({"type": "stroke", "id": "a", "color": "#000000", "size": 3, "points": [[1, 1]]})
    receive_until(bob, "stroke")
    receive_until(bob, "state", in_phase("drawing", 2))
    assert room_manager.get_room(code).canvas.strokes == []
