"""Admin Console and Model Evaluation (admins only)."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sklearn.metrics import silhouette_score

from api.deps import Session, admin_session
from models.purchase_classifier import CLASS_NAMES, SYNTHETIC_DATASET_PATH
from models.spending_clustering import fit_spending_clusters
from models.purchase_classifier import train_purchase_models
from services import ml_models
from services.serialize import to_jsonable
from utils.auth import get_admin_system_stats, get_latest_analysis_run, list_user_summaries
from utils.calculations import transaction_fingerprint
from utils.data_loader import DEFAULT_DATA_PATH, load_transactions, save_transactions

router = APIRouter(prefix="/admin", tags=["admin"])


def _classifier_metrics() -> dict:
    models = train_purchase_models()
    return {
        "training_rows": models.training_rows,
        "test_rows": models.test_rows,
        "class_names": CLASS_NAMES,
        "models": [
            {
                "model": name,
                "accuracy": m.accuracy,
                "precision": m.precision,
                "recall": m.recall,
                "f1": m.f1,
                "confusion_matrix": to_jsonable(m.confusion_matrix),
            }
            for name, m in models.evaluation.items()
        ],
    }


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
    synthetic_rows = None
    if SYNTHETIC_DATASET_PATH.is_file():
        with SYNTHETIC_DATASET_PATH.open("r", encoding="utf-8") as handle:
            synthetic_rows = max(0, sum(1 for _ in handle) - 1)
    return {
        "stats": to_jsonable(stats),
        "users": to_jsonable(users),
        "classifiers": _classifier_metrics(),
        "example_ledger": {"rows": int(len(demo)), "clustering": _clustering(demo)},
        "synthetic_rows": synthetic_rows,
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


@router.get("/synthetic.csv")
def synthetic_csv(session: Session = Depends(admin_session)) -> Response:
    if not SYNTHETIC_DATASET_PATH.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Synthetic training data is generated the first time the purchase models load.")
    return Response(
        SYNTHETIC_DATASET_PATH.read_bytes(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="finsight_synthetic_purchase_training.csv"'},
    )


@router.get("/model-lab")
def model_lab(session: Session = Depends(admin_session)) -> dict:
    """Everything the training script measured, exactly as it wrote it."""
    def read(*parts: str):
        return ml_models.load_artifact(session.artifacts_dir, *parts)

    return to_jsonable(
        {
            "risk": read("risk", "metrics.json"),
            "clustering": read("clustering", "uci_behaviour_metrics.json"),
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
        "classifiers": _classifier_metrics(),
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
