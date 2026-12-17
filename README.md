# Scribble Arena

A real-time multiplayer drawing and guessing game. One player draws a secret word while everyone else races to guess it in chat.

## Features

- Private rooms with invite codes, up to 8 players, host-controlled start and rematch
- Turn-based rounds with a server-side timer, time-based scoring and a final scoreboard
- Live drawing over WebSockets: brush, colour palette, eraser, undo, clear, mouse and touch
- The secret word is only sent to players who are allowed to see it
- Reconnects resync automatically; if the host or drawer leaves, the game carries on

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS, HTML5 Canvas |
| Backend | Python, FastAPI, native WebSockets |
| Live state | Redis (rooms, sessions, game and drawing survive a backend restart) |
| History | PostgreSQL (finished matches, `GET /matches`) |
| Infrastructure | Docker Compose |

## Run it

```bash
docker compose up --build
```

Open <http://localhost:3000> in two tabs, create a room in one and join it from the other. To change ports or game timings, copy `.env.example` to `.env`.

## How it works

```
Browser ── HTTP: create / join / start ──▶ FastAPI ──▶ Redis (live rooms)
   ▲  └──── WebSocket: strokes, chat ────▶    │
   └───────── state, strokes, chat ◀──────────┘──────▶ PostgreSQL (results)
```

- **Server is authoritative.** It owns the stroke list, the timer and the scores, and rejects drawing from anyone but the current drawer.
- **Identity.** Each player gets a public id and a secret token, kept per browser tab. The token is sent in the first WebSocket message, never in a URL.
- **Ordering.** Every connection has its own send queue, so messages arrive in server order and a slow client does not stall the rest.
- **Resync.** On every connect the server replays the room state and the canvas.
- **Drawing performance.** New segments are painted incrementally, outside React state, and network messages are batched to one per animation frame.

Stroke relay from one client to seven others measures about 1 ms on localhost (`e2e/test_latency.py`). Real-world latency is dominated by network distance.

The backend keeps rooms in process memory and persists them to Redis, so it is designed to run as a single instance.

## Tests

Backend:

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

Browser end-to-end (starts its own servers on ports 8100 and 3100):

```bash
cd frontend && npm ci && cd ..
pip install -r e2e/requirements.txt
playwright install chromium
pytest e2e
```

Docker stack smoke test (storage, restart recovery, a full game):

```bash
TOTAL_ROUNDS=1 TURN_SECONDS=60 REVEAL_SECONDS=1 docker compose up -d --build --wait
python e2e/docker_smoke.py
```
