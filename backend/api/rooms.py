from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from rooms.engine import engine
from rooms.hub import hub
from rooms.room_manager import RoomError, room_manager
from rooms.storage import store

router = APIRouter()


class CreateRoomRequest(BaseModel):
    username: str = Field(max_length=20)


class JoinRoomRequest(BaseModel):
    roomCode: str
    username: str = Field(max_length=20)


class StartGameRequest(BaseModel):
    playerId: str
    token: str


def clean_username(username: str) -> str:
    username = username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username is required")
    return username


def session(room, player) -> dict:
    return {"roomCode": room.code, "playerId": player.id, "token": player.token}


@router.post("/create")
async def create_room(request: CreateRoomRequest):
    room, player = room_manager.create_room(clean_username(request.username))
    store.mark_dirty(room)
    return session(room, player)


@router.post("/join")
async def join_room(request: JoinRoomRequest):
    username = clean_username(request.username)
    try:
        room = room_manager.get_room(request.roomCode)
        player = room.add_player(username)
    except RoomError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    await hub.broadcast_state(room)
    return session(room, player)


@router.get("/{room_code}")
async def get_room(room_code: str):
    try:
        return room_manager.get_room(room_code).to_public()
    except RoomError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)


@router.post("/{room_code}/start")
async def start_game(room_code: str, request: StartGameRequest):
    try:
        room = room_manager.get_room(room_code)
        player = room.authenticate(request.playerId, request.token)
        if not player:
            raise RoomError("Invalid player session", 403)
        await engine.start(room, player)
    except RoomError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    return {"success": True}
