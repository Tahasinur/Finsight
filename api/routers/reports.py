"""PDF downloads of saved results."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.deps import Session, current_session
from services.history import KINDS as HISTORY_KINDS
from services.serialize import to_jsonable
from utils.auth import list_analysis_runs
from utils.calculations import monthly_financial_metrics

router = APIRouter(prefix="/reports", tags=["reports"])

# The short names the app uses → the module names results are saved under.
MODULES = {kind: module for module, (kind, _) in HISTORY_KINDS.items()}


def _pdf(content: bytes, name: str) -> Response:
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="finsight_{name}_{date.today().isoformat()}.pdf"'},
    )


def _result_pdf(session: Session, run: dict) -> Response:
    from services.reports import result_report  # imported late: matplotlib is only needed for downloads

    try:
        content = result_report(run["module"], run["payload"], session.user["display_name"], run["created_at"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status.HTTP_409_CONFLICT, "This result was saved by an earlier version. Run the tool again.") from None
    return _pdf(content, HISTORY_KINDS[run["module"]][0])


@router.get("/summary.pdf")
def summary_pdf(session: Session = Depends(current_session)) -> Response:
    from services.reports import summary_report

    newest: dict[str, dict] = {}
    for run in list_analysis_runs(session.user_id, session.db_path):
        if run["module"] in HISTORY_KINDS:
            newest.setdefault(run["module"], run)
    monthly = monthly_financial_metrics(session.ledger())
    summary = None if monthly.empty else to_jsonable(monthly.iloc[-1].to_dict())
    runs = [newest[module] for module in HISTORY_KINDS if module in newest]
    return _pdf(summary_report(session.user["display_name"], summary, runs), "report")


@router.get("/latest/{kind}.pdf")
def latest_pdf(kind: str, session: Session = Depends(current_session)) -> Response:
    module = MODULES.get(kind)
    run = next((r for r in list_analysis_runs(session.user_id, session.db_path) if r["module"] == module), None)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nothing to download yet. Run the tool first.")
    return _result_pdf(session, run)


@router.get("/run/{run_id}.pdf")
def run_pdf(run_id: str, session: Session = Depends(current_session)) -> Response:
    # Only this account's results are searched, so another person's id finds nothing.
    run = next((r for r in list_analysis_runs(session.user_id, session.db_path, limit=1000) if r["id"] == run_id), None)
    if run is None or run["module"] not in HISTORY_KINDS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Result not found.")
    return _result_pdf(session, run)
