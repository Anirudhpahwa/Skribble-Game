"""Room and player-session state."""
import secrets
import time
from typing import Dict, List, Optional

from rooms.drawing import Canvas
from rooms.game import MIN_PLAYERS, Game

MAX_PLAYERS = 8
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I


class RoomError(Exception):
    """A room operation that cannot be done. `status_code` maps to HTTP."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class Player:
    def __init__(self, username: str, is_host: bool = False):
        self.id = secrets.token_hex(8)
        # Secret proof of identity. Player ids are public, tokens never are.
        self.token = secrets.token_urlsafe(24)
        self.username = username
        self.is_host = is_host
        self.score = 0
        self.connected = False
        self.away = False  # gone for longer than the reconnect grace period

    def to_record(self) -> dict:
        return dict(vars(self))

    @classmethod
    def from_record(cls, record: dict) -> "Player":
        player = cls(record["username"])
        vars(player).update(record)
        player.connected = False  # sockets never survive a restart
        return player

    def to_public(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "score": self.score,
            "isHost": self.is_host,
            "connected": self.connected,
        }


class Room:
    def __init__(self, code: str):
        self.code = code
        self.players: List[Player] = []
        self.status = "lobby"  # lobby, playing, finished
        self.created_at = time.time()
        self.canvas = Canvas()
        self.game: Optional[Game] = None

    @property
    def host_id(self) -> Optional[str]:
        return next((p.id for p in self.players if p.is_host), None)

    def get_player(self, player_id: str) -> Optional[Player]:
        return next((p for p in self.players if p.id == player_id), None)

    def authenticate(self, player_id: str, token: str) -> Optional[Player]:
        player = self.get_player(player_id)
        if player and secrets.compare_digest(player.token.encode(), token.encode()):
            return player
        return None

    def remove_player(self, player: Player) -> None:
        self.players.remove(player)
        if player.is_host:
            player.is_host = False
            self.pass_host()

    def pass_host(self) -> None:
        """Move the host role once the host is really gone, not just blinking."""
        current = next((p for p in self.players if p.is_host), None)
        if current and (current.connected or not current.away):
            return
        heir = next((p for p in self.players if p.connected), None)
        if not heir and not current:
            heir = next(iter(self.players), None)
        if heir:
            if current:
                current.is_host = False
            heir.is_host = True

    def add_player(self, username: str) -> Player:
        if self.status != "lobby":
            raise RoomError("The game has already started", 409)
        if len(self.players) >= MAX_PLAYERS:
            raise RoomError("Room is full", 409)
        if any(p.username.lower() == username.lower() for p in self.players):
            raise RoomError("That username is taken in this room", 409)
        player = Player(username, is_host=not self.players)
        self.players.append(player)
        return player

    def start(self, player: Player, now: float) -> None:
        """Begin a game from the lobby, or a rematch after one has finished."""
        if not player.is_host:
            raise RoomError("Only the host can start the game", 403)
        if self.status == "playing":
            raise RoomError("The game has already started", 409)
        for gone in [p for p in self.players if p.away and not p.connected]:
            self.remove_player(gone)
        if len(self.players) < MIN_PLAYERS:
            raise RoomError(f"At least {MIN_PLAYERS} players are needed", 409)
        for each in self.players:
            each.score = 0
        self.status = "playing"
        self.game = Game()
        self.game.next_turn(self.players, now)

    def to_record(self) -> dict:
        """Everything needed to rebuild the room, secrets included."""
        return {
            "code": self.code,
            "status": self.status,
            "createdAt": self.created_at,
            "players": [p.to_record() for p in self.players],
            "strokes": self.canvas.strokes,
            "game": dict(vars(self.game)) if self.game else None,
        }

    @classmethod
    def from_record(cls, record: dict) -> "Room":
        room = cls(record["code"])
        room.status = record["status"]
        room.created_at = record["createdAt"]
        room.players = [Player.from_record(p) for p in record["players"]]
        room.canvas = Canvas(record["strokes"])
        if record["game"]:
            room.game = Game()
            vars(room.game).update(record["game"])
        return room

    def to_public(self, viewer_id: Optional[str] = None) -> dict:
        return {
            "game": self.game.to_public(viewer_id, time.time()) if self.game else None,
            "roomCode": self.code,
            "players": [p.to_public() for p in self.players],
            "hostId": self.host_id,
            "status": self.status,
        }


class RoomManager:
    def __init__(self):
        self.rooms: Dict[str, Room] = {}

    def create_room(self, username: str) -> tuple:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        while code in self.rooms:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        room = Room(code)
        player = room.add_player(username)
        self.rooms[code] = room
        return room, player

    def restore(self, records) -> List[Room]:
        restored = [Room.from_record(record) for record in records]
        self.rooms.update({room.code: room for room in restored})
        return restored

    def delete_room(self, code: str) -> None:
        self.rooms.pop(code, None)

    def get_room(self, code: str) -> Room:
        room = self.rooms.get(code.strip().upper())
        if not room:
            raise RoomError("Room not found", 404)
        return room


room_manager = RoomManager()
