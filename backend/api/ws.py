import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from rooms.hub import hub
from rooms.room_manager import RoomError, room_manager

router = APIRouter()

UNAUTHORIZED = 4401
NOT_FOUND = 4404


async def receive_message(websocket: WebSocket) -> dict:
    """Next JSON object from the client; anything malformed is an empty dict."""
    try:
        message = json.loads(await websocket.receive_text())
    except (json.JSONDecodeError, KeyError):
        return {}
    return message if isinstance(message, dict) else {}


@router.websocket("/ws/{room_code}")
async def websocket_endpoint(websocket: WebSocket, room_code: str):
    await websocket.accept()
    try:
        room = room_manager.get_room(room_code)
    except RoomError:
        await websocket.close(code=NOT_FOUND)
        return

    player = None
    try:
        # The token goes in the first message, not the URL, so it is never logged.
        hello = await receive_message(websocket)
        if hello.get("type") == "auth":
            player = room.authenticate(str(hello.get("playerId", "")), str(hello.get("token", "")))
        if not player:
            await websocket.close(code=UNAUTHORIZED)
            return

        await hub.attach(room, player.id, websocket)
        player.connected = True
        await hub.broadcast_state(room)
        # Replay the drawing so late joiners and reconnects see the same canvas.
        await websocket.send_json({"type": "canvas", "strokes": room.canvas.strokes})

        while True:
            message = await receive_message(websocket)
            relay = room.canvas.apply(message)
            if relay:
                # The sender has already painted strokes; undo/clear go to all
                # so every client applies them in the server's order.
                skip = player.id if relay["type"] == "stroke" else None
                await hub.broadcast(room, relay, exclude=skip)
    except WebSocketDisconnect:
        pass
    finally:
        if player and hub.detach(room, player.id, websocket):
            player.connected = False
            await hub.broadcast_state(room)
