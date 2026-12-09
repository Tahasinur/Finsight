"""Admin Console and Model Evaluation (admins only)."""

from __future__ import annotations

from uuid import uuid4

import re

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from sklearn.metrics import silhouette_score

from api.deps import Session, admin_session
from models.spending_clustering import fit_spending_clusters
from services import ml_models
from services.serialize import to_jsonable
from utils.auth import get_admin_system_stats, get_latest_analysis_run, list_user_summaries
from utils.calculations import transaction_fingerprint
from utils.data_loader import DEFAULT_DATA_PATH, load_transactions, save_transactions

router = APIRouter(prefix="/admin", tags=["admin"])


def _clustering(frame) -> dict:
    if frame.empty:
        return {"available": False, "message": "Insufficient data for reliable evaluation."}
    try:
        result = fit_spending_clusters(frame, fingerprint=transaction_fingerprint(frame))
    except ValueError as error:
        return {"available": False, "message": f"Insufficient data for reliable evaluation. {error}"}
    assignments = result.assignments
    clusters = assignments["cluster"].nunique()
    silhouette, note = None, None
    if len(assignments) > clusters > 1:
        silhouette = float(silhouette_score(result.scaled_features, assignments["cluster"]))
        if len(assignments) < 6:
            note = "Exploratory: fewer than six monthly observations are available."
    else:
        note = "Insufficient data for a silhouette score."
    distribution = assignments.groupby(["cluster", "profile"], as_index=False).size().rename(columns={"size": "months"})
    return {
        "available": True,
        "inertia": float(result.model.inertia_),
        "silhouette": silhouette,
        "note": note,
        "observations": int(len(assignments)),
        "distribution": to_jsonable(distribution),
        "points": to_jsonable(assignments[["month", "profile", "savings_ratio", "discretionary_ratio"]]),
    }


@router.get("/console")
def console(session: Session = Depends(admin_session)) -> dict:
    try:
        stats = get_admin_system_stats(session.user_id, session.db_path)
        users = list_user_summaries(session.user_id, session.db_path)
    except PermissionError as error:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(error)) from None
    demo = load_transactions(DEFAULT_DATA_PATH)
    return {
        "stats": to_jsonable(stats),
        "users": to_jsonable(users),
        "example_ledger": {"rows": int(len(demo))},
    }


@router.post("/copy-example")
def copy_example(session: Session = Depends(admin_session)) -> dict:
    try:
        demo = load_transactions(DEFAULT_DATA_PATH)
        demo["transaction_id"] = [str(uuid4()) for _ in range(len(demo))]
        save_transactions(demo, user_id=session.user_id, db_path=session.db_path)
    except (OSError, ValueError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Could not copy the example data: {error}") from None
    return {"ledger_rows": int(len(session.ledger()))}


@router.get("/example.csv")
def example_csv(session: Session = Depends(admin_session)) -> Response:
    return Response(
        DEFAULT_DATA_PATH.read_bytes(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="finsight_example_transactions.csv"'},
    )


FIGURE_FOLDERS = {"risk": ("risk", "figures"), "clustering": ("clustering", "figures")}


@router.get("/figures/{group}/{name}")
def figure(group: str, name: str, session: Session = Depends(admin_session)) -> FileResponse:
    """A picture the training script saved. Only plain .png names in the two known folders are served."""
    folder = FIGURE_FOLDERS.get(group)
    if folder is None or not re.fullmatch(r"[a-z0-9_]+\.png", name):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such figure.")
    path = session.artifacts_dir.joinpath(*folder, name)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such figure. Run: python -m ml.train")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=300"})


@router.get("/model-lab")
def model_lab(session: Session = Depends(admin_session)) -> dict:
    """Everything the training script measured, exactly as it wrote it."""
    def read(*parts: str):
        return ml_models.load_artifact(session.artifacts_dir, *parts)

    return to_jsonable(
        {
            "risk": read("risk", "metrics.json"),
            "clustering": read("clustering", "uci_behaviour_metrics.json"),
            "clustering_accounts": read("clustering", "berka_profile_metrics.json"),
            "categorizer": read("categorizer", "metrics.json"),
            "anomaly": read("anomaly", "metrics.json"),
        }
    )


@router.get("/model-evaluation")
def model_evaluation(session: Session = Depends(admin_session)) -> dict:
    frame = session.ledger()
    fingerprint = transaction_fingerprint(frame)

    def current(module: str):
        run = get_latest_analysis_run(session.user_id, module, session.db_path)
        return to_jsonable(run) if run and run.get("transaction_fingerprint") == fingerprint else None

    budget, goal, rules = current("budget_optimizer"), current("goal_planner"), current("rule_advisor")
    return {
        "clustering": _clustering(frame),
        "budget": None
        if budget is None
        else {
            "constraints": len(budget["result"]["constraints"]),
            "feasible": budget["result"]["feasible"],
            "status": budget["result"]["status"],
            "statistics": budget["result"]["statistics"],
        },
        "goal": None
        if goal is None
        else {
            "nodes_explored": goal["result"]["nodes_explored"],
            "path_length": goal["result"]["path_length"],
            "final_cost": goal["result"]["final_cost"],
            "feasible": goal["result"]["feasible"],
            "path": [
                {"month": s.get("month"), "g": s.get("g"), "h": s.get("h"), "f": s.get("f")}
                for s in goal["result"]["selected_path"]
            ],
        },
        "rules": None
        if rules is None
        else {
            "evaluated": len(rules["rules"]),
            "triggered": sum(1 for r in rules["rules"] if r["result"] == "Triggered"),
            "rows": [{k: r[k] for k in ("rule_id", "condition", "result", "priority")} for r in rules["rules"]],
        },
    }
