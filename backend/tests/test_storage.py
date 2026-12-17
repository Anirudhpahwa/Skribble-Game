import asyncio
import json

from rooms.room_manager import Room, RoomManager


def test_a_live_game_survives_serialisation():
    manager = RoomManager()
    room, host = manager.create_room("alice")
    guest = room.add_player("bob")
    host.connected = guest.connected = True
    room.start(host, now=1000.0)
    room.canvas.apply({"type": "stroke", "id": "a", "color": "#000000", "size": 3, "points": [[1, 2]]})

    restored = RoomManager().restore([json.loads(json.dumps(room.to_record()))])[0]

    assert restored.authenticate(guest.id, guest.token).username == "bob"
    assert restored.status == "playing"
    assert vars(restored.game) == vars(room.game)
    assert restored.canvas.strokes == room.canvas.strokes
    assert not any(player.connected for player in restored.players)


def test_health_reports_storage_disabled_without_urls(client):
    assert client.get("/health").json() == {"status": "ok", "redis": "disabled", "postgres": "disabled"}
    assert client.get("/matches").json() == []
