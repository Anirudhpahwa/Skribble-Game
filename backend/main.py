import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.health import router as health_router
from api.test import router as test_router
from api.rooms import router as rooms_router
from api.ws import router as ws_router
from api.matches import router as matches_router
from rooms.engine import engine
from rooms.room_manager import room_manager
from rooms.storage import store


@asynccontextmanager
async def lifespan(app: FastAPI):
    await store.connect(os.getenv("REDIS_URL"), os.getenv("DATABASE_URL"))
    # Rooms that were live before a restart carry on where they left off.
    for room in room_manager.restore(await store.load_rooms()):
        engine.resume(room)
    yield
    engine.shutdown()
    await store.close()

app = FastAPI(title="Scribble Arena API", lifespan=lifespan)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router, prefix="/health", tags=["health"])
app.include_router(test_router, prefix="/test", tags=["test"])
app.include_router(rooms_router, prefix="/rooms", tags=["rooms"])
app.include_router(ws_router)
app.include_router(matches_router, prefix="/matches", tags=["matches"])

# Root endpoint
@app.get("/")
async def root():
    return {"message": "Welcome to Scribble Arena API"}
