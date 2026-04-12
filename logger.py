import json
from datetime import datetime, timezone

from db import get_db
from utils import get_client_ip, truncate


def log_event(request, event_type, paste_id=None, extra=None):
    """Insert a row into access_log."""
    db = get_db()
    db.execute(
        """
        INSERT INTO access_log
            (timestamp, event_type, paste_id, ip_address, user_agent, referrer, country, extra)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now(timezone.utc).isoformat(),
            event_type,
            paste_id,
            get_client_ip(request),
            truncate(request.headers.get("User-Agent")),
            truncate(request.headers.get("Referer")),
            None,  # GeoIP not implemented
            json.dumps(extra) if extra else None,
        ),
    )
    db.commit()
