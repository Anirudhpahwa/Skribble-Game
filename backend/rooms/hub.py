"""Live WebSocket connections, one per player.

Each connection has its own outbound queue and writer task. Queuing never
blocks, so one slow client cannot delay the others, and every client receives
messages in exactly the order the server produced them.
"""
import asyncio
import json
from typing import Dict, Optional

from fastapi import WebSocket

from rooms.room_manager import Room
from rooms.storage import store

REPLACED = 4000
TOO_SLOW = 4001
MAX_QUEUED = 1000


class Connection:
    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.queue: asyncio.Queue = asyncio.Queue(MAX_QUEUED)
        self.writer = asyncio.create_task(self._write())

    def put(self, message: dict) -> None:
        # Serialise now: the objects inside keep changing after this call.
        try:
            self.queue.put_nowait(json.dumps(message))
        except asyncio.QueueFull:
            self.close(TOO_SLOW)

    def close(self, code: int) -> None:
        """Drop anything unsent and close. The client resyncs if it returns."""
        while not self.queue.empty():
            self.queue.get_nowait()
        self.queue.put_nowait(code)

    async def _write(self) -> None:
        try:
            while True:
                item = await self.queue.get()
                if isinstance(item, int):
                    await self.websocket.close(code=item)
                    return
                await self.websocket.send_text(item)
        except Exception:
            pass  # dead peer; its receive loop detaches it


class Hub:
    def __init__(self):
        self.connections: Dict[str, Dict[str, Connection]] = {}

    async def attach(self, room: Room, player_id: str, websocket: WebSocket) -> None:
        connections = self.connections.setdefault(room.code, {})
        previous = connections.get(player_id)
        connections[player_id] = Connection(websocket)
        if previous:
            previous.close(REPLACED)

    def detach(self, room: Room, player_id: str, websocket: WebSocket) -> bool:
        """Drop the socket. False when a newer socket has already replaced it."""
        connections = self.connections.get(room.code, {})
        current = connections.get(player_id)
        if not current or current.websocket is not websocket:
            return False
        current.writer.cancel()
        del connections[player_id]
        if not connections:
            self.connections.pop(room.code, None)
        return True

    async def broadcast(self, room: Room, message: dict, exclude: Optional[str] = None) -> None:
        for player_id, connection in list(self.connections.get(room.code, {}).items()):
            if player_id != exclude:
                connection.put(message)

    async def send(self, room: Room, player_id: str, message: dict) -> None:
        connection = self.connections.get(room.code, {}).get(player_id)
        if connection:
            connection.put(message)

    async def broadcast_state(self, room: Room) -> None:
        # Every change to a room passes through here, so persist it too.
        store.mark_dirty(room)
        # Built per player: only some of them may see the word.
        for player_id in list(self.connections.get(room.code, {})):
            await self.send(room, player_id, {"type": "state", "room": room.to_public(player_id)})


hub = Hub()
