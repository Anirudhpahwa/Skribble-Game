"""Live WebSocket connections, one per player."""
from typing import Dict, Optional

from fastapi import WebSocket

from rooms.room_manager import Room
from rooms.storage import store

REPLACED = 4000


class Hub:
    def __init__(self):
        self.connections: Dict[str, Dict[str, WebSocket]] = {}

    async def attach(self, room: Room, player_id: str, websocket: WebSocket) -> None:
        sockets = self.connections.setdefault(room.code, {})
        previous = sockets.get(player_id)
        sockets[player_id] = websocket
        if previous is not None:
            try:
                await previous.close(code=REPLACED)
            except RuntimeError:
                pass  # already closed

    def detach(self, room: Room, player_id: str, websocket: WebSocket) -> bool:
        """Drop the socket. False when a newer socket has already replaced it."""
        sockets = self.connections.get(room.code, {})
        if sockets.get(player_id) is not websocket:
            return False
        del sockets[player_id]
        if not sockets:
            self.connections.pop(room.code, None)
        return True

    async def broadcast(self, room: Room, message: dict, exclude: Optional[str] = None) -> None:
        for player_id, websocket in list(self.connections.get(room.code, {}).items()):
            if player_id == exclude:
                continue
            try:
                await websocket.send_json(message)
            except Exception:
                # A dead peer must not break delivery to the others; its own
                # receive loop will detach it.
                pass

    async def send(self, room: Room, player_id: str, message: dict) -> None:
        websocket = self.connections.get(room.code, {}).get(player_id)
        if websocket:
            try:
                await websocket.send_json(message)
            except Exception:
                pass

    async def broadcast_state(self, room: Room) -> None:
        # Every change to a room passes through here, so persist it too.
        store.mark_dirty(room)
        # Built per player: only some of them may see the word.
        for player_id in list(self.connections.get(room.code, {})):
            await self.send(room, player_id, {"type": "state", "room": room.to_public(player_id)})


hub = Hub()
