"""Sign up, sign in, sign out and the current account."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from api.config import Settings
from api.deps import Session, current_session, end_session, get_settings, issue_token, public_user, start_session
from utils.auth import AccountLockedError, authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginBody(BaseModel):
    email: str
    password: str


class RegisterBody(BaseModel):
    email: str
    display_name: str
    password: str


def _authenticate(body: LoginBody, settings: Settings) -> dict:
    try:
        user = authenticate_user(body.email, body.password, settings.db_path)
    except AccountLockedError as error:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password did not match an account.")
    return user


@router.post("/login")
def login(body: LoginBody, response: Response, settings: Settings = Depends(get_settings)) -> dict:
    user = _authenticate(body, settings)
    start_session(response, settings, user["user_id"])
    return public_user(user)


@router.post("/token")
def token(body: LoginBody, settings: Settings = Depends(get_settings)) -> dict:
    """Sign in for the mobile app: returns a bearer token instead of setting a cookie."""
    user = _authenticate(body, settings)
    return {"token": issue_token(settings, user["user_id"]), "token_type": "bearer", "user": public_user(user)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterBody, response: Response, settings: Settings = Depends(get_settings)) -> dict:
    try:
        user = register_user(body.email, body.display_name, body.password, settings.db_path)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    start_session(response, settings, user["user_id"])
    return public_user(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, settings: Settings = Depends(get_settings)) -> Response:
    end_session(request, response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me")
def me(session: Session = Depends(current_session)) -> dict:
    return public_user(session.user)
