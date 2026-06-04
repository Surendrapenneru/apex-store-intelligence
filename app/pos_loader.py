import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import POS_CSV_PATH
from app.database import PosTransactionRow


def load_pos_transactions(db: Session, csv_path: Path | None = None) -> int:
    path = csv_path or POS_CSV_PATH
    if not path.exists():
        return 0

    loaded = 0
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            txn_id = row["transaction_id"]
            if db.get(PosTransactionRow, txn_id):
                continue
            db.add(
                PosTransactionRow(
                    transaction_id=txn_id,
                    store_id=row["store_id"],
                    timestamp=datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")),
                    basket_value_inr=float(row["basket_value_inr"]),
                )
            )
            loaded += 1

    if loaded:
        db.commit()
    return loaded
