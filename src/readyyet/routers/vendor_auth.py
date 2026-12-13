"""Vendor sign-in and sign-out."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from readyyet.auth import CurrentVendor, authenticate, end_session, start_session
from readyyet.db import Store
from readyyet.deps import get_store
from readyyet.errors import ApiError, error_responses

router = APIRouter(prefix="/api/vendor", tags=["vendor"])


class SignIn(BaseModel):
    login: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class VendorOut(BaseModel):
    id: int
    display_name: str


@router.post(
    "/sign-in",
    response_model=VendorOut,
    summary="Sign in as a Vendor",
    description="Sets the httpOnly Vendor session cookie. A wrong login and a wrong "
    "password give the same 401.",
    responses=error_responses(401),
)
async def sign_in(
    body: SignIn,
    request: Request,
    response: Response,
    store: Annotated[Store, Depends(get_store)],
) -> VendorOut:
    vendor = await authenticate(store, body.login, body.password)
    if vendor is None:
        raise ApiError(401, "invalid_credentials", "Login or password is wrong.")
    await start_session(request, response, store, vendor["id"])
    request.state.actor = f"vendor:{vendor['id']}"
    return VendorOut(id=vendor["id"], display_name=vendor["display_name"])


@router.get(
    "/me",
    response_model=VendorOut,
    summary="The signed-in Vendor",
    responses=error_responses(401),
)
async def me(vendor: CurrentVendor) -> VendorOut:
    return VendorOut(id=vendor.id, display_name=vendor.display_name)


@router.post(
    "/sign-out",
    status_code=204,
    summary="Sign out",
    description="Ends the session and clears the cookie; the old cookie no longer works. "
    "Succeeds even without a live session.",
)
async def sign_out(
    request: Request, store: Annotated[Store, Depends(get_store)]
) -> Response:
    response = Response(status_code=204)
    await end_session(request, response, store)
    return response
