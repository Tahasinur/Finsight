"""Session cookie handling and per-request dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from fastapi import Depends, HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from api.config import Settings
from utils.auth import create_session, end_user_session, get_user_by_id, session_user_id
from utils.data_loader import load_transactions

SESSION_COOKIE = "finsight_session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="finsight-session")


def start_session(response: Response, settings: Settings, user_id: str) -> None:
    session_token = create_session(user_id, settings.session_days, settings.db_path)
    response.set_cookie(
        SESSION_COOKIE,
        _serializer(settings).dumps({"sid": session_token}),
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )


def read_session_token(request: Request, settings: Settings) -> str | None:
    """The signed token from the cookie, or None if there is none or it was tampered with."""
    cookie = request.cookies.get(SESSION_COOKIE)
    if not cookie:
        return None
    try:
        data = _serializer(settings).loads(cookie, max_age=settings.session_days * 86400)
    except (BadSignature, SignatureExpired):
        return None
    return str(data.get("sid", "")) or None if isinstance(data, dict) else None


def end_session(request: Request, response: Response, settings: Settings) -> None:
    token = read_session_token(request, settings)
    if token:
        end_user_session(token, settings.db_path)
    response.delete_cookie(SESSION_COOKIE, path="/")


@dataclass
class Session:
    user: dict
    db_path: Path
    token: str
    artifacts_dir: Path

    @property
    def user_id(self) -> str:
        return self.user["user_id"]

    @property
    def is_admin(self) -> bool:
        return self.user.get("role") == "admin"

    def ledger(self) -> pd.DataFrame:
        return load_transactions(user_id=self.user_id, db_path=self.db_path)


def current_session(request: Request, settings: Settings = Depends(get_settings)) -> Session:
    if not request.cookies.get(SESSION_COOKIE):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    token = read_session_token(request, settings)
    user_id = session_user_id(token, settings.db_path) if token else None
    user = get_user_by_id(user_id, settings.db_path) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session expired. Sign in again.")
    return Session(user=user, db_path=settings.db_path, token=token, artifacts_dir=settings.artifacts_dir)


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
