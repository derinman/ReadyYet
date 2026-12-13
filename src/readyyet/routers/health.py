from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from readyyet.db import Store
from readyyet.deps import get_store

router = APIRouter(prefix="/api", tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]


@router.get("/health", response_model=Health, summary="Check the API and database")
async def health(store: Annotated[Store, Depends(get_store)]) -> Health:
    await store.ping()
    return Health(status="ok")
