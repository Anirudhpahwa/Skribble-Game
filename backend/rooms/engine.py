"""Runs games: reacts to players and timers, then tells everyone what changed."""
import asyncio
import os
import time
from typing import Dict, Optional, Tuple

from rooms.hub import hub
from rooms.game import MIN_PLAYERS
from rooms.room_manager import Player, Room, room_manager
from rooms.storage import store

MAX_CHAT = 100
# How long a dropped player has to reconnect before the game moves on.
GRACE_SECONDS = float(os.getenv("DISCONNECT_GRACE_SECONDS", "20"))
ROOM_IDLE_SECONDS = float(os.getenv("ROOM_IDLE_SECONDS", "600"))


class Engine:
    def __init__(self):
        self.timers: Dict[str, asyncio.Task] = {}
        self.watchers: Dict[Tuple[str, str], asyncio.Task] = {}

    async def start(self, room: Room, player: Player) -> None:
        room.start(player, time.time())
        await self._publish_turn(room)

    async def draw(self, room: Room, player: Player, message: dict) -> None:
        if not (room.status == "playing" and room.game.can_draw(player.id)):
            return
        relay = room.canvas.apply(message)
        if relay:
            store.mark_dirty(room)
            # The drawer has already painted strokes; undo/clear go to all so
            # every client applies them in the server's order.
            await hub.broadcast(room, relay, exclude=player.id if relay["type"] == "stroke" else None)

    async def chat(self, room: Room, player: Player, text) -> None:
        if not isinstance(text, str) or not text.strip():
            return
        text = text.strip()[:MAX_CHAT]
        game = room.game if room.status == "playing" else None

        if game and game.guess(room.players, player, text, time.time()):
            await self._announce(room, f"{player.username} guessed the word!", "correct")
            if game.everyone_guessed(room.players):
                await self._reveal(room)
            else:
                await hub.broadcast_state(room)
            return

        message = {"type": "chat", "from": player.username, "text": text, "kind": "chat"}
        if game and game.phase == "drawing" and game.knows_word(player.id):
            # People who know the word can only talk among themselves.
            message["kind"] = "private"
            for other in room.players:
                if game.knows_word(other.id):
                    await hub.send(room, other.id, message)
        else:
            await hub.broadcast(room, message)

    async def player_joined(self, room: Room, player: Player) -> None:
        player.connected = True
        player.away = False
        watcher = self.watchers.pop((room.code, player.id), None)
        if watcher:
            watcher.cancel()
        room.pass_host()  # covers the host having left while nobody else was here

    def watch(self, room: Room, player: Player) -> None:
        """Give a disconnected player a grace period (a refresh is not leaving)."""
        key = (room.code, player.id)
        previous = self.watchers.pop(key, None)
        if previous:
            previous.cancel()
        self.watchers[key] = asyncio.create_task(self._after_grace(room, player))

    async def _after_grace(self, room: Room, player: Player) -> None:
        await asyncio.sleep(GRACE_SECONDS)
        if player.connected or player not in room.players:
            return
        player.away = True
        if room.status == "lobby":
            room.remove_player(player)
        room.pass_host()

        here = [p for p in room.players if p.connected]
        if room.status == "playing" and here:
            game = room.game
            if len(here) < MIN_PLAYERS:
                await self._finish(room)
            elif game.phase == "drawing" and (game.drawer_id == player.id or game.everyone_guessed(room.players)):
                await self._reveal(room)
        await hub.broadcast_state(room)

        if not here:
            await asyncio.sleep(ROOM_IDLE_SECONDS)
            if not any(p.connected for p in room.players):
                await self._delete(room)

    async def _delete(self, room: Room) -> None:
        timer = self.timers.pop(room.code, None)
        if timer:
            timer.cancel()
        room_manager.delete_room(room.code)
        await store.delete_room(room.code)

    async def _finish(self, room: Room) -> None:
        timer = self.timers.pop(room.code, None)
        if timer and timer is not asyncio.current_task():
            timer.cancel()
        room.status = "finished"
        await store.save_match(room)
        await self._announce(room, "Game over!")
        await hub.broadcast_state(room)

    async def _announce(self, room: Room, text: str, kind: str = "system") -> None:
        await hub.broadcast(room, {"type": "chat", "from": None, "text": text, "kind": kind})

    async def _publish_turn(self, room: Room) -> None:
        room.canvas.strokes.clear()
        await hub.broadcast(room, {"type": "canvas", "strokes": []})
        await hub.broadcast_state(room)
        self.schedule(room)

    async def _reveal(self, room: Room) -> None:
        room.game.reveal(time.time())
        await self._announce(room, f"The word was {room.game.word}.")
        await hub.broadcast_state(room)
        self.schedule(room)

    def schedule(self, room: Room) -> None:
        """(Re)arm the single timer that ends the current phase."""
        previous: Optional[asyncio.Task] = self.timers.pop(room.code, None)
        if previous and previous is not asyncio.current_task():
            previous.cancel()
        self.timers[room.code] = asyncio.create_task(
            self._expire(room, room.game.turn, room.game.phase, max(0.0, room.game.deadline - time.time()))
        )

    async def _expire(self, room: Room, turn: int, phase: str, delay: float) -> None:
        await asyncio.sleep(delay)
        game = room.game
        if room.status != "playing" or (game.turn, game.phase) != (turn, phase):
            return
        if phase == "drawing":
            await self._reveal(room)
        elif game.next_turn(room.players, time.time()):
            await self._publish_turn(room)
        else:
            await self._finish(room)

    def resume(self, room: Room) -> None:
        """Re-arm the timers of a room restored from storage."""
        for player in room.players:
            self.watch(room, player)
        if room.status == "playing":
            self.schedule(room)

    def shutdown(self) -> None:
        for task in (*self.timers.values(), *self.watchers.values()):
            task.cancel()
        self.timers.clear()
        self.watchers.clear()


engine = Engine()
