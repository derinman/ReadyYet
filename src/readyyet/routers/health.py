from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from readyyet.deps import StoreDep

router = APIRouter(prefix="/api", tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]


@router.get("/health", response_model=Health, summary="Check the API and database")
async def health(store: StoreDep) -> Health:
    await store.ping()
    return Health(status="ok")
