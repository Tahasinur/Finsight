"""The account's transaction ledger: list, add, edit, delete, import, export."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from api.deps import Session, current_session
from services import ml_models
from services.ledger import (
    ALL_EXPENSES,
    ALL_INCOME,
    AUTO_TYPE,
    DEFAULT_CATEGORY,
    INFER_CATEGORY,
    STANDARD_COLUMNS,
    build_mapped_transactions,
    suggest_mapping,
    transaction_record,
)
from utils.auth import get_user_categories
from utils.data_loader import add_transaction, delete_transaction, import_transactions, update_transaction

router = APIRouter(prefix="/transactions", tags=["transactions"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class TransactionBody(BaseModel):
    date: date
    type: str
    category: str
    amount: float = Field(gt=0)
    description: str = Field(min_length=1, max_length=200)


def _payload(body: TransactionBody) -> dict:
    return {
        "date": body.date,
        "type": body.type.strip().lower(),
        "category": body.category.strip(),
        "amount": float(body.amount),
        "description": body.description.strip(),
    }


def _check_category(payload: dict, session: Session, current: str | None = None) -> None:
    """The category must belong to the chosen type. An edit may keep a category that was since deleted."""
    allowed = get_user_categories(session.user_id, session.db_path).get(payload["type"])
    if allowed is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Transaction type must be either 'income' or 'expense'.")
    if payload["category"] not in allowed and payload["category"] != current:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"'{payload['category']}' is not a {payload['type']} category. Choose from: {', '.join(allowed)}.")


@router.get("")
def list_transactions(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    ordered = frame.sort_values("date", ascending=False, kind="stable") if not frame.empty else frame
    return {
        "transactions": [transaction_record(row) for _, row in ordered.iterrows()],
        "categories": get_user_categories(session.user_id, session.db_path),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(body: TransactionBody, session: Session = Depends(current_session)) -> dict:
    payload = _payload(body)
    _check_category(payload, session)
    try:
        new_id = add_transaction(payload, user_id=session.user_id, db_path=session.db_path)
    except (OSError, ValueError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return {"transaction_id": new_id}


@router.put("/{transaction_id}")
def edit_transaction(transaction_id: str, body: TransactionBody, session: Session = Depends(current_session)) -> dict:
    payload = _payload(body)
    frame = session.ledger()
    existing = frame.loc[frame["transaction_id"] == transaction_id, "category"]
    _check_category(payload, session, None if existing.empty else str(existing.iloc[0]))
    try:
        update_transaction(transaction_id, payload, user_id=session.user_id, db_path=session.db_path)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found.") from None
    except (OSError, ValueError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return {"transaction_id": transaction_id}


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_transaction(transaction_id: str, session: Session = Depends(current_session)) -> Response:
    try:
        delete_transaction(transaction_id, user_id=session.user_id, db_path=session.db_path)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found.") from None
    except (OSError, ValueError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/export")
def export_csv(session: Session = Depends(current_session)) -> Response:
    frame = session.ledger().copy()
    if not frame.empty:
        frame["date"] = frame["date"].dt.strftime("%Y-%m-%d")
    return Response(
        frame.to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="finsight_transactions.csv"'},
    )


async def _read_csv(upload: UploadFile) -> tuple[bytes, pd.DataFrame]:
    raw = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "CSV files must be 10 MB or smaller.")
    try:
        return raw, pd.read_csv(BytesIO(raw))
    except Exception as error:  # pandas raises several parser error types
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Could not parse CSV file: {error}") from None


def _model_categories(mapped: pd.DataFrame, session: Session) -> int:
    """Replace keyword guesses with the text classifier where it is confident. Returns how many."""
    predictions = ml_models.suggest_with_history(session.artifacts_dir, session.ledger(), mapped["description"].tolist(), mapped["type"].tolist())
    if predictions is None:
        return 0
    allowed = get_user_categories(session.user_id, session.db_path)
    used = 0
    for index, kind, (label, confidence, _source) in zip(mapped.index, mapped["type"], predictions):
        category = ml_models.usable_category(label, kind, allowed) if label else None
        if category and confidence >= 0.6:
            mapped.at[index, "category"] = category
            used += 1
    return used


def _is_standard(frame: pd.DataFrame) -> bool:
    return STANDARD_COLUMNS.issubset({str(c).strip().casefold() for c in frame.columns})


@router.post("/import/inspect")
async def inspect_csv(file: UploadFile = File(...), session: Session = Depends(current_session)) -> dict:
    _, frame = await _read_csv(file)
    columns = [str(c) for c in frame.columns]
    return {
        "rows": int(len(frame)),
        "columns": columns,
        "standard": _is_standard(frame),
        "suggested": suggest_mapping(columns),
        "type_options": [AUTO_TYPE, ALL_EXPENSES, ALL_INCOME],
        "category_options": [INFER_CATEGORY, DEFAULT_CATEGORY],
        "preview": frame.head(5).astype(str).to_dict(orient="records"),
    }


@router.post("/import")
async def import_csv(
    file: UploadFile = File(...),
    date_column: str | None = Form(None),
    amount_column: str | None = Form(None),
    type_column: str | None = Form(None),
    category_column: str | None = Form(None),
    description_column: str | None = Form(None),
    session: Session = Depends(current_session),
) -> dict:
    raw, frame = await _read_csv(file)
    by_model = 0
    if not _is_standard(frame):
        mapping = [date_column, amount_column, type_column, category_column, description_column]
        if not all(mapping):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Map the date, amount, type, category and description columns first.")
        try:
            mapped = build_mapped_transactions(frame, date_column, amount_column, type_column, category_column, description_column)
        except KeyError as error:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Column {error} is not in this file.") from None
        if category_column == INFER_CATEGORY:
            by_model = _model_categories(mapped, session)
        buffer = BytesIO()
        mapped.to_csv(buffer, index=False)
        raw = buffer.getvalue()
    try:
        count = import_transactions(raw, user_id=session.user_id, db_path=session.db_path)
    except (OSError, ValueError, pd.errors.ParserError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return {"imported": int(count), "categorised_by_model": by_model}
