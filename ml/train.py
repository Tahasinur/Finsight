"""Rebuild every model and metric from scratch.

    python -m ml.train                      # everything
    python -m ml.train risk categorizer     # only some parts
    python -m ml.train --quick              # small smoke run (numbers are not meaningful)

Outputs go to ``artifacts/`` (git-ignored); the API loads them from there.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from ml.data import PROJECT_ROOT

ARTIFACTS = PROJECT_ROOT / "artifacts"
PARTS = ["risk", "clusters", "categorizer", "anomaly"]


def run(part: str, out: Path, quick: bool) -> None:
    if part == "risk":
        from ml.data import load_credit_default
        from ml.risk import train_risk
        from ml.splits import SPLIT_PATH

        train_risk(load_credit_default(), out / "risk", split_path=SPLIT_PATH, quick=quick)
    elif part == "clusters":
        from ml.clustering import run_uci, summarise

        print(summarise(run_uci(out / "clustering")))
        from ml.berka_data import BERKA_DIR

        if (BERKA_DIR / "trans.csv").is_file() or (BERKA_DIR / "trans.asc").is_file():
            from ml.clustering import run_berka

            print(summarise(run_berka(out / "clustering")))
        else:
            print("  Berka segments skipped: run `python scripts/export_berka.py` first")
    elif part == "categorizer":
        from ml.categorizer import train_categorizer
        from ml.data import DatasetError
        from ml.text_data import load_moneydata, load_synthetic

        try:
            real = load_moneydata()
        except (DatasetError, OSError) as error:
            # Mendeley refuses some automated downloads; a browser download into data/raw/ works.
            print(f"  real-ledger test skipped: {error}")
            real = None
        train_categorizer(load_synthetic(), real, out / "categorizer", quick=quick)
    else:
        from ml.anomaly import train_anomaly
        from ml.anomaly_data import load_identity_theft

        train_anomaly(load_identity_theft(300 if quick else 3000), out / "anomaly", quick=quick)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("parts", nargs="*", help=f"any of: {', '.join(PARTS)} (default: all)")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out", type=Path, default=ARTIFACTS)
    args = parser.parse_args()
    unknown = set(args.parts) - set(PARTS)
    if unknown:
        parser.error(f"unknown part(s): {', '.join(sorted(unknown))}")
    for part in args.parts or PARTS:
        started = time.perf_counter()
        print(f"== {part}", flush=True)
        run(part, args.out, args.quick)
        print(f"== {part} done in {time.perf_counter() - started:.0f}s", flush=True)


if __name__ == "__main__":
    main()
