"""FastAPI dependencies shared by routers."""

from fastapi import Request

from readyyet.db import Store


def get_store(request: Request) -> Store:
    return Store(request.app.state.db)
