from datetime import datetime, timezone


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetimes to UTC (SQLite often returns naive)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
