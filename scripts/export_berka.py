"""Export the PKDD'99 Financial ("Berka") tables to CSV, on your own computer.

The CTU Relational Dataset Repository serves this dataset only from a public
MariaDB server (port 3306). Cloud sandboxes often cannot reach that port, so run
this once on a normal computer:

    pip install pandas sqlalchemy pymysql
    python scripts/export_berka.py

It writes ``data/raw/berka/<table>.csv`` (about 70 MB). Read-only guest access
and its credentials are published on https://relational.fel.cvut.cz/dataset/Financial.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

# Public, read-only guest account published by the CTU repository for this purpose.
DATABASE_URL = "mysql+pymysql://guest:ctu-relational@relational.fel.cvut.cz:3306/financial"
TABLES = ["account", "client", "disp", "trans", "loan", "order", "card", "district"]
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "berka"


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(DATABASE_URL)
    with engine.connect() as connection:
        for table in TABLES:
            frame = pd.read_sql(text(f"SELECT * FROM `{table}`"), connection)
            path = OUTPUT_DIR / f"{table}.csv"
            frame.to_csv(path, index=False)
            print(f"{table:<9} {len(frame):>9,} rows -> {path}")


if __name__ == "__main__":
    main()
