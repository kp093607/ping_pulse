"""MongoDB connection manager and index setup for PingPulse.

Stores high-volume time-series ping logs and alert delivery logs in MongoDB.
MONGO_URI is read from Django settings / environment (default: mongodb://localhost:27017).
Works with both local MongoDB Community Server and MongoDB Atlas (mongodb+srv://).
"""

import logging
import threading
from datetime import datetime, timezone

from django.conf import settings
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)

TTL_90_DAYS_SECONDS = 90 * 24 * 60 * 60
FRIENDLY_MONGO_ERROR = (
    "MongoDB is not running. Start the MongoDB service or set MONGO_URI."
)

_lock = threading.Lock()
_client = None
_indexes_ready = False


class MongoUnavailableError(RuntimeError):
    """Raised when MongoDB cannot be reached."""


def utc_now():
    """Return a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def get_client():
    """Return a thread-safe singleton MongoClient."""
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = MongoClient(
                    settings.MONGO_URI,
                    serverSelectionTimeoutMS=2500,
                    connectTimeoutMS=2500,
                    socketTimeoutMS=5000,
                    tz_aware=True,
                )
    return _client


def get_db(ensure=True):
    """Return the configured MongoDB database, ensuring indexes idempotently once."""
    global _indexes_ready
    client = get_client()
    db_name = getattr(settings, "MONGO_DB_NAME", "pingpulse")
    db = client[db_name]
    if ensure and not _indexes_ready:
        with _lock:
            if not _indexes_ready:
                try:
                    ensure_indexes(db)
                    _indexes_ready = True
                except PyMongoError as exc:
                    raise MongoUnavailableError(FRIENDLY_MONGO_ERROR) from exc
    return db


def ensure_indexes(db):
    """Create required query and 90-day TTL indexes on ping_logs and alert_logs."""
    ping_logs = db["ping_logs"]
    ping_logs.create_index(
        [("monitor_id", ASCENDING), ("checked_at", DESCENDING)],
        name="ping_monitor_checked_idx",
    )
    ping_logs.create_index(
        [("user_id", ASCENDING), ("checked_at", DESCENDING)],
        name="ping_user_checked_idx",
    )
    ping_logs.create_index(
        [("checked_at", ASCENDING)],
        name="ping_ttl_90d_idx",
        expireAfterSeconds=TTL_90_DAYS_SECONDS,
    )

    alert_logs = db["alert_logs"]
    alert_logs.create_index(
        [("user_id", ASCENDING), ("sent_at", DESCENDING)],
        name="alert_user_sent_idx",
    )
    alert_logs.create_index(
        [("monitor_id", ASCENDING), ("sent_at", DESCENDING)],
        name="alert_monitor_sent_idx",
    )


def ensure_startup_indexes():
    """Attempt idempotent index creation at startup; return (ok, message)."""
    try:
        get_db(ensure=True)
        return True, "MongoDB connected and indexes verified."
    except MongoUnavailableError as exc:
        logger.warning("%s", exc)
        return False, str(exc)


def check_mongo_health():
    """Ping MongoDB and verify index readiness. Returns (ok, detail)."""
    try:
        client = get_client()
        client.admin.command("ping")
        get_db(ensure=True)
        return True, "ok"
    except (PyMongoError, MongoUnavailableError):
        return False, FRIENDLY_MONGO_ERROR


def get_ping_logs():
    return get_db()["ping_logs"]


def get_alert_logs():
    return get_db()["alert_logs"]


def record_ping_log(doc):
    """Insert a single ping check document into ping_logs."""
    doc.setdefault("checked_at", utc_now())
    return get_ping_logs().insert_one(doc)


def batch_record_ping_logs(docs):
    """Batch-insert multiple ping_log docs in a single write (Atlas free-tier friendly)."""
    if not docs:
        return None
    for doc in docs:
        doc.setdefault("checked_at", utc_now())
    return get_ping_logs().insert_many(docs, ordered=False)


def record_alert_log(
    user_id, monitor_id, channel, kind, success, message, sent_at=None
):
    """Insert an alert delivery entry into alert_logs."""
    doc = {
        "user_id": user_id,
        "monitor_id": monitor_id,
        "channel": channel,
        "kind": kind,
        "sent_at": sent_at or utc_now(),
        "success": bool(success),
        "message": str(message)[:1000],
    }
    return get_alert_logs().insert_one(doc)


def reset_client():
    """Reset the singleton client (useful for tests or config reloads)."""
    global _client, _indexes_ready
    with _lock:
        if _client is not None:
            _client.close()
        _client = None
        _indexes_ready = False
