"""Runtime settings read from the environment."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from utils.paths import AUTH_DB_PATH

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = ROOT / "frontend" / "dist"
SECRET_FILE = ROOT / ".finsight_secret"
# Local test accounts recreated on every launch; git-ignored and absent in deployments.
TEST_ACCOUNTS_FILE = ROOT / "LOCAL_TEST_ACCOUNTS.json"
ARTIFACTS_DIR = ROOT / "artifacts"


def _secret_key() -> str:
    """FINSIGHT_SECRET_KEY, else a random key kept in a git-ignored local file so sign-ins survive restarts."""
    from_env = os.environ.get("FINSIGHT_SECRET_KEY", "").strip()
    if from_env:
        return from_env
    if SECRET_FILE.is_file():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    key = secrets.token_urlsafe(48)
    SECRET_FILE.write_text(key, encoding="utf-8")
    return key


@dataclass(frozen=True)
class Settings:
    db_path: Path
    secret_key: str
    session_days: int = 7
    secure_cookies: bool = False
    test_accounts_file: Path | None = None
    artifacts_dir: Path = ARTIFACTS_DIR


def load_settings() -> Settings:
    db_override = os.environ.get("FINSIGHT_DB_PATH", "").strip()
    return Settings(
        db_path=Path(db_override) if db_override else AUTH_DB_PATH,
        secret_key=_secret_key(),
        secure_cookies=os.environ.get("FINSIGHT_SECURE_COOKIES", "").strip() == "1",
        test_accounts_file=TEST_ACCOUNTS_FILE,
        artifacts_dir=Path(os.environ.get("FINSIGHT_ARTIFACTS_DIR", "").strip() or ARTIFACTS_DIR),
    )
