from fastapi import APIRouter

from rooms.storage import store

router = APIRouter()


@router.get("")
async def health_check():
    return {"status": "ok", **await store.status()}
