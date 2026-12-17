from fastapi import APIRouter

from rooms.storage import store

router = APIRouter()


@router.get("")
async def recent_matches():
    return await store.recent_matches()
