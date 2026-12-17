import asyncio
import json

import pytest

from conftest import auth, create_room, join_room, receive_until, start_game
from rooms import engine as engine_module
from rooms import hub as hub_module
from rooms.room_manager import Room, room_manager


@pytest.fixture(autouse=True)
def short_grace(monkeypatch):
    monkeypatch.setattr(engine_module, "GRACE_SECONDS", 0.2)


def connect(client, session):
    context = client.websocket_connect(f"/ws/{session['roomCode']}")
    socket = context.__enter__()
    auth(socket, session)
    receive_until(socket, "canvas")
    return context, socket


def close(*contexts):
    for context in contexts:
        context.__exit__(None, None, None)


def test_a_player_who_leaves_the_lobby_is_removed_and_host_moves(client):
    host = create_room(client)
    guest = join_room(client, host["roomCode"])
    host_context, _ = connect(client, host)
    guest_context, guest_ws = connect(client, guest)
    close(host_context)
    state = receive_until(guest_ws, "state", lambda m: len(m["room"]["players"]) == 1)
    assert state["room"]["hostId"] == guest["playerId"]
    close(guest_context)


def test_a_quick_reconnect_keeps_identity_and_host(client, monkeypatch):
    monkeypatch.setattr(engine_module, "GRACE_SECONDS", 5)
    host = create_room(client)
    context, _ = connect(client, host)
    close(context)
    context, socket = connect(client, host)
    room = client.get(f"/rooms/{host['roomCode']}").json()
    assert room["hostId"] == host["playerId"] and room["players"][0]["connected"]
    close(context)


def test_the_turn_ends_when_the_drawer_does_not_come_back(client):
    host = create_room(client)
    code = host["roomCode"]
    others = [join_room(client, code, "bob"), join_room(client, code, "carol")]
    host_context, _ = connect(client, host)
    (bob_context, bob), (carol_context, _) = [connect(client, session) for session in others]
    start_game(client, host)
    close(host_context)  # alice was drawing
    state = receive_until(
        bob, "state", lambda m: m["room"]["game"] and m["room"]["game"]["phase"] == "reveal"
    )
    assert state["room"]["hostId"] == others[0]["playerId"]
    close(bob_context, carol_context)


def test_the_game_ends_when_only_one_player_remains(client):
    host = create_room(client)
    guest = join_room(client, host["roomCode"])
    host_context, alice = connect(client, host)
    guest_context, _ = connect(client, guest)
    start_game(client, host)
    close(guest_context)
    receive_until(alice, "state", lambda m: m["room"]["status"] == "finished")
    close(host_context)


def test_abandoned_rooms_are_deleted(client, monkeypatch):
    monkeypatch.setattr(engine_module, "ROOM_IDLE_SECONDS", 0.1)
    host = create_room(client)
    context, _ = connect(client, host)
    close(context)
    client.portal.call(asyncio.sleep, 0.6)
    assert host["roomCode"] not in room_manager.rooms


def test_opening_a_second_tab_closes_the_first(client):
    host = create_room(client)
    first_context, first = connect(client, host)
    second_context, _ = connect(client, host)
    message = first.receive()
    while message["type"] != "websocket.close":
        message = first.receive()
    assert message["code"] == hub_module.REPLACED
    close(second_context, first_context)


def test_a_stalled_client_does_not_delay_the_others():
    class Socket:
        def __init__(self, stalled=False):
            self.stalled, self.received = stalled, []

        async def send_text(self, text):
            if self.stalled:
                await asyncio.sleep(3600)
            self.received.append(json.loads(text))

        async def close(self, code):
            pass

    async def scenario():
        hub, room = hub_module.Hub(), Room("STALL1")
        stalled, healthy = Socket(stalled=True), Socket()
        await hub.attach(room, "slow", stalled)
        await hub.attach(room, "fast", healthy)
        for number in range(50):
            await asyncio.wait_for(hub.broadcast(room, {"type": "n", "n": number}), 0.1)
        await asyncio.sleep(0.05)
        assert [m["n"] for m in healthy.received] == list(range(50))  # all, in order
        for player, socket in (("slow", stalled), ("fast", healthy)):
            hub.detach(room, player, socket)

    asyncio.run(scenario())


def test_host_is_kept_while_still_inside_the_grace_period(client, monkeypatch):
    """Changing page drops the host's socket briefly; others connect meanwhile."""
    monkeypatch.setattr(engine_module, "GRACE_SECONDS", 5)
    host = create_room(client)
    guest = join_room(client, host["roomCode"])
    host_context, _ = connect(client, host)
    close(host_context)
    guest_context, _ = connect(client, guest)
    room = client.get(f"/rooms/{host['roomCode']}").json()
    close(guest_context)  # before asserting, so a failure can't hang teardown
    assert room["hostId"] == host["playerId"]
