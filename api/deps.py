"""Session cookie handling and per-request dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from fastapi import Depends, HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from api.config import Settings
from utils.auth import get_user_by_id
from utils.data_loader import load_transactions

SESSION_COOKIE = "finsight_session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="finsight-session")


def issue_token(settings: Settings, user_id: str) -> str:
    """Signed session token: set as the web cookie, or handed to mobile clients as a bearer token."""
    return _serializer(settings).dumps({"uid": user_id})


def start_session(response: Response, settings: Settings, user_id: str) -> None:
    token = issue_token(settings, user_id)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )


def end_session(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


@dataclass
class Session:
    user: dict
    db_path: Path

    @property
    def user_id(self) -> str:
        return self.user["user_id"]

    @property
    def is_admin(self) -> bool:
        return self.user.get("role") == "admin"

    def ledger(self) -> pd.DataFrame:
        return load_transactions(user_id=self.user_id, db_path=self.db_path)


def _request_token(request: Request) -> str | None:
    """The browser's session cookie, else an ``Authorization: Bearer`` token (mobile app)."""
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie:
        return cookie
    scheme, _, credentials = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and credentials.strip():
        return credentials.strip()
    return None


def current_session(request: Request, settings: Settings = Depends(get_settings)) -> Session:
    token = _request_token(request)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    try:
        data = _serializer(settings).loads(token, max_age=settings.session_days * 86400)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session expired. Sign in again.") from None
    user = get_user_by_id(str(data.get("uid", "")), settings.db_path)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found. Sign in again.")
    return Session(user=user, db_path=settings.db_path)


def admin_session(session: Session = Depends(current_session)) -> Session:
    if not session.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That page is only available to administrators.")
    return session


def public_user(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "display_name": user["display_name"],
        "role": user["role"],
        "has_avatar": bool(user.get("avatar_filename")),
        "created_at": user.get("created_at"),
    }
