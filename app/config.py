from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "store_intelligence.db"
STORE_LAYOUT_PATH = DATA_DIR / "store_layout.json"
POS_CSV_PATH = DATA_DIR / "pos_transactions.csv"

# Billing zone correlation window for conversion (seconds)
CONVERSION_WINDOW_SEC = 300
BILLING_ZONE = "BILLING"
STALE_FEED_MINUTES = 10
HEATMAP_MIN_SESSIONS = 20
