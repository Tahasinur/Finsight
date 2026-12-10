"""Profile, preferences, thresholds, categories and data controls."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from api.deps import Session, current_session, public_user
from models.rule_engine import RuleThresholds
from services.history import history_entries
from services.ledger import PERIOD_FROM_PREFERENCE
from utils.auth import (
    MAX_AVATAR_BYTES,
    add_custom_category,
    change_user_password,
    clear_user_financial_data,
    delete_custom_category,
    end_other_sessions,
    export_user_data,
    get_user_by_id,
    get_user_categories,
    get_user_preferences,
    get_user_thresholds,
    list_analysis_runs,
    save_user_preferences,
    save_user_thresholds,
    update_user_profile,
    user_avatar_path,
)
from utils.data_loader import DEFAULT_DATA_PATH, EXPENSE_CATEGORIES, INCOME_CATEGORIES, load_transactions, save_transactions

router = APIRouter(tags=["account"])

def module_status(artifacts_dir) -> list[dict]:
    def model(*parts: str) -> str:
        return "Ready" if artifacts_dir.joinpath(*parts).is_file() else "Run python -m ml.train"

    return [
        {"module": "Risk Score", "status": model("risk", "model.joblib"), "uses": "Your card history form"},
        {"module": "Spending Profile", "status": model("clustering", "uci_behaviour_segments.joblib"), "uses": "Your saved card history and monthly ledger"},
        {"module": "Purchase Check", "status": "Ready", "uses": "Your ledger, balance and latest risk score"},
        {"module": "Categorization", "status": model("categorizer", "model.joblib"), "uses": "Transaction descriptions"},
        {"module": "Unusual Activity", "status": model("anomaly", "settings.json"), "uses": "This account's expenses (20 or more)"},
        {"module": "Budget Planner", "status": "Ready when inputs are entered", "uses": "Your budget targets"},
        {"module": "Goals", "status": "Ready when a goal is saved", "uses": "Your goals and savings limit"},
    ]


def _bad_request(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(error))


# ---------------------------------------------------------------- Profile

class ProfileBody(BaseModel):
    display_name: str


class PasswordBody(BaseModel):
    current_password: str
    new_password: str


class BalanceBody(BaseModel):
    initial_balance: float = Field(ge=0)


@router.get("/profile")
def profile(session: Session = Depends(current_session)) -> dict:
    preferences = get_user_preferences(session.user_id, session.db_path)
    return {
        "user": public_user(session.user),
        "transaction_count": int(len(session.ledger())),
        "initial_balance": preferences["initial_balance"],
    }


@router.patch("/profile")
def update_profile(body: ProfileBody, session: Session = Depends(current_session)) -> dict:
    try:
        user = update_user_profile(session.user_id, body.display_name, db_path=session.db_path)
    except ValueError as error:
        raise _bad_request(error) from None
    return public_user(user)


@router.post("/profile/avatar")
async def upload_avatar(file: UploadFile = File(...), session: Session = Depends(current_session)) -> dict:
    data = await file.read(MAX_AVATAR_BYTES + 1)
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Profile pictures must be 5 MB or smaller.")
    try:
        user = update_user_profile(session.user_id, session.user["display_name"], avatar_bytes=data, db_path=session.db_path)
    except ValueError as error:
        raise _bad_request(error) from None
    return public_user(user)


@router.get("/profile/avatar")
def avatar(session: Session = Depends(current_session)) -> FileResponse:
    path = user_avatar_path(session.user, session.db_path)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No profile picture.")
    return FileResponse(path, headers={"Cache-Control": "no-store"})


@router.post("/profile/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: PasswordBody, session: Session = Depends(current_session)) -> Response:
    try:
        change_user_password(session.user_id, body.current_password, body.new_password, session.db_path)
        end_other_sessions(session.user_id, session.token, session.db_path)
    except ValueError as error:
        raise _bad_request(error) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/profile/starting-balance")
def starting_balance(body: BalanceBody, session: Session = Depends(current_session)) -> dict:
    try:
        return save_user_preferences(session.user_id, initial_balance=body.initial_balance, db_path=session.db_path)
    except ValueError as error:
        raise _bad_request(error) from None


@router.get("/history")
def history(session: Session = Depends(current_session)) -> dict:
    return {"entries": history_entries(list_analysis_runs(session.user_id, session.db_path))}


# ---------------------------------------------------------------- Settings

class PreferencesBody(BaseModel):
    dashboard_period: str


class ThresholdsBody(BaseModel):
    savings_low: float = Field(ge=0.01, le=0.30)
    savings_healthy: float = Field(ge=0.10, le=0.50)
    discretionary: float = Field(ge=0.05, le=0.50)
    burn_rate_income: float = Field(ge=0.40, le=1.20)
    debt_income: float = Field(ge=0.05, le=0.50)


class CategoryBody(BaseModel):
    name: str
    category_type: str


@router.get("/settings")
def settings(session: Session = Depends(current_session)) -> dict:
    preferences = get_user_preferences(session.user_id, session.db_path)
    categories = get_user_categories(session.user_id, session.db_path)
    return {
        "preferences": {**preferences, "overview_period": PERIOD_FROM_PREFERENCE.get(preferences["dashboard_period"], "Month")},
        "thresholds": get_user_thresholds(session.user_id, session.db_path).to_dict(),
        "categories": categories,
        "custom_categories": {
            "income": [c for c in categories["income"] if c not in INCOME_CATEGORIES],
            "expense": [c for c in categories["expense"] if c not in EXPENSE_CATEGORIES],
        },
        "ledger_rows": int(len(session.ledger())),
        "module_status": module_status(session.artifacts_dir),
    }


@router.put("/settings/preferences")
def save_preferences(body: PreferencesBody, session: Session = Depends(current_session)) -> dict:
    if body.dashboard_period not in {"This month", "Last 30 days", "Year to date"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose This month, Last 30 days or Year to date.")
    return save_user_preferences(session.user_id, body.dashboard_period, db_path=session.db_path)


@router.put("/settings/thresholds")
def save_thresholds(body: ThresholdsBody, session: Session = Depends(current_session)) -> dict:
    thresholds = RuleThresholds(**body.model_dump())
    save_user_thresholds(session.user_id, thresholds, session.db_path)
    return thresholds.to_dict()


@router.post("/settings/categories", status_code=status.HTTP_201_CREATED)
def add_category(body: CategoryBody, session: Session = Depends(current_session)) -> dict:
    if not body.name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Please enter a category name.")
    try:
        add_custom_category(session.user_id, body.name.strip(), body.category_type.title(), session.db_path)
    except ValueError as error:
        raise _bad_request(error) from None
    return get_user_categories(session.user_id, session.db_path)


@router.delete("/settings/categories/{name:path}")
def remove_category(name: str, session: Session = Depends(current_session)) -> dict:
    try:
        delete_custom_category(session.user_id, name, session.db_path)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Custom category '{name}' not found.") from None
    except ValueError as error:
        raise _bad_request(error) from None
    return get_user_categories(session.user_id, session.db_path)


@router.post("/settings/demo-data")
def load_demo_data(session: Session = Depends(current_session)) -> dict:
    try:
        demo = load_transactions(DEFAULT_DATA_PATH)
        # transaction_id is unique across every account, so each copy needs its own ids.
        demo["transaction_id"] = [str(uuid4()) for _ in range(len(demo))]
        save_transactions(demo, user_id=session.user_id, db_path=session.db_path)
    except (OSError, ValueError) as error:
        raise _bad_request(error) from None
    return {"ledger_rows": int(len(session.ledger()))}


@router.delete("/settings/data", status_code=status.HTTP_204_NO_CONTENT)
def clear_data(session: Session = Depends(current_session)) -> Response:
    try:
        clear_user_financial_data(session.user_id, session.db_path)
    except (OSError, ValueError) as error:
        raise _bad_request(error) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/settings/export")
def export_data(session: Session = Depends(current_session)) -> Response:
    return Response(
        export_user_data(session.user_id, session.db_path),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="finsight_my_data.zip"'},
    )


def refreshed_user(session: Session) -> dict:
    return public_user(get_user_by_id(session.user_id, session.db_path) or session.user)
