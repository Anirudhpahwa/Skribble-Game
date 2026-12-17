"""Persistence: Redis holds live rooms, PostgreSQL holds finished matches.

Both are optional. Without REDIS_URL / DATABASE_URL the game runs in memory,
and an outage is logged rather than allowed to interrupt play.
"""
import asyncio
import json
import logging
from typing import Dict, List, Optional

import asyncpg
import redis.asyncio as redis

log = logging.getLogger("scribble.storage")

ROOM_PREFIX = "scribble:room:"
ROOM_TTL_SECONDS = 6 * 60 * 60
WRITE_DELAY = 0.25  # batches the bursts of changes that drawing produces

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    id          SERIAL PRIMARY KEY,
    room_code   TEXT NOT NULL,
    rounds      INTEGER NOT NULL,
    players     JSONB NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class Store:
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self.postgres: Optional[asyncpg.Pool] = None
        self._dirty: Dict[str, object] = {}
        self._writer: Optional[asyncio.Task] = None

    async def connect(self, redis_url: Optional[str], database_url: Optional[str]) -> None:
        if redis_url:
            self.redis = redis.from_url(redis_url, decode_responses=True, socket_timeout=2)
        if database_url:
            dsn = database_url.replace("postgresql+asyncpg://", "postgresql://")
            for attempt in range(10):
                try:
                    self.postgres = await asyncpg.create_pool(dsn, min_size=1, max_size=5, timeout=5)
                    await self.postgres.execute(SCHEMA)
                    break
                except (OSError, asyncpg.PostgresError, asyncio.TimeoutError) as error:
                    log.warning("PostgreSQL not ready (%s), attempt %d", error, attempt + 1)
                    await asyncio.sleep(1)

    async def close(self) -> None:
        if self._writer:
            self._writer.cancel()
            self._writer = None
        await self.flush()
        if self.redis:
            await self.redis.aclose()
            self.redis = None
        if self.postgres:
            await self.postgres.close()
            self.postgres = None

    # Live rooms -----------------------------------------------------------

    def mark_dirty(self, room) -> None:
        """Queue this room to be written shortly."""
        if not self.redis:
            return
        self._dirty[room.code] = room
        if not self._writer or self._writer.done():
            self._writer = asyncio.create_task(self._write_later())

    async def _write_later(self) -> None:
        while self._dirty:
            await asyncio.sleep(WRITE_DELAY)
            await self.flush()

    async def flush(self) -> None:
        if not self.redis:
            return
        rooms, self._dirty = self._dirty, {}
        for code, room in rooms.items():
            try:
                await self.redis.set(ROOM_PREFIX + code, json.dumps(room.to_record()), ex=ROOM_TTL_SECONDS)
            except redis.RedisError as error:
                log.warning("could not save room %s: %s", code, error)

    async def delete_room(self, code: str) -> None:
        self._dirty.pop(code, None)
        if self.redis:
            try:
                await self.redis.delete(ROOM_PREFIX + code)
            except redis.RedisError as error:
                log.warning("could not delete room %s: %s", code, error)

    async def load_rooms(self) -> List[dict]:
        if not self.redis:
            return []
        try:
            keys = [key async for key in self.redis.scan_iter(ROOM_PREFIX + "*")]
            return [json.loads(value) for value in await self.redis.mget(keys) if value] if keys else []
        except redis.RedisError as error:
            log.warning("could not load rooms: %s", error)
            return []

    # Match history --------------------------------------------------------

    async def save_match(self, room) -> None:
        if not self.postgres:
            return
        players = [{"username": p.username, "score": p.score} for p in room.players]
        players.sort(key=lambda p: p["score"], reverse=True)
        try:
            await self.postgres.execute(
                "INSERT INTO matches (room_code, rounds, players) VALUES ($1, $2, $3::jsonb)",
                room.code, room.game.round, json.dumps(players),
            )
        except (OSError, asyncpg.PostgresError) as error:
            log.warning("could not save match for %s: %s", room.code, error)

    async def recent_matches(self, limit: int = 10) -> List[dict]:
        if not self.postgres:
            return []
        rows = await self.postgres.fetch(
            "SELECT room_code, rounds, players, finished_at FROM matches ORDER BY id DESC LIMIT $1", limit
        )
        return [
            {
                "roomCode": row["room_code"],
                "rounds": row["rounds"],
                "players": json.loads(row["players"]),
                "finishedAt": row["finished_at"].isoformat(),
            }
            for row in rows
        ]

    async def status(self) -> dict:
        async def check(client, ping) -> str:
            if not client:
                return "disabled"
            try:
                await ping()
                return "ok"
            except Exception:
                return "unavailable"

        return {
            "redis": await check(self.redis, lambda: self.redis.ping()),
            "postgres": await check(self.postgres, lambda: self.postgres.fetchval("SELECT 1")),
        }


store = Store()
