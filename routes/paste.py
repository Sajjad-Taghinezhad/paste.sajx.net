import os
from datetime import datetime, timezone

import bcrypt
from flask import (
    Blueprint,
    Response,
    abort,
    redirect,
    render_template,
    request,
    session,
    stream_with_context,
    url_for,
)

from auth import validate_csrf
from db import get_db
from logger import log_event
from utils import get_client_ip

paste_bp = Blueprint("paste", __name__)

CHUNK_SIZE = 8 * 1024  # 8KB


# ── Landing ──────────────────────────────────────────────────────────────────

@paste_bp.route("/")
def index():
    return redirect(url_for("admin.login"))


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_paste_or_404(paste_id):
    db = get_db()
    paste = db.execute("SELECT * FROM pastes WHERE id = ?", (paste_id,)).fetchone()
    if not paste:
        abort(404)
    # Check expiry
    if paste["expires_at"]:
        try:
            exp = datetime.fromisoformat(paste["expires_at"])
            if exp.tzinfo is None:
                from datetime import timezone as tz
                exp = exp.replace(tzinfo=tz.utc)
            if datetime.now(timezone.utc) > exp:
                abort(404)
        except ValueError:
            pass
    return paste


def _is_rate_limited(paste_id, ip):
    """Return True if the IP has exceeded 5 failed password attempts in 10 min."""
    db = get_db()
    cutoff = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    # 10 minutes ago
    from datetime import timedelta
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    count = db.execute(
        """
        SELECT COUNT(*) FROM access_log
        WHERE event_type = 'password_attempt_failed'
          AND paste_id = ?
          AND ip_address = ?
          AND timestamp >= ?
        """,
        (paste_id, ip, cutoff),
    ).fetchone()[0]
    return count >= 5


def _unlock_key(paste_id):
    return f"unlocked_{paste_id}"


# ── View paste ────────────────────────────────────────────────────────────────

@paste_bp.route("/<paste_id>", methods=["GET", "POST"])
def view(paste_id):
    paste = _get_paste_or_404(paste_id)
    db = get_db()

    # Password-protected
    if paste["password_hash"]:
        # Already unlocked this session?
        if not session.get(_unlock_key(paste_id)):
            ip = get_client_ip(request)

            if request.method == "POST":
                if not validate_csrf(request.form.get("csrf_token")):
                    return render_template(
                        "password_prompt.html", paste_id=paste_id,
                        error="Invalid request.",
                    )

                if _is_rate_limited(paste_id, ip):
                    log_event(request, "password_attempt_failed", paste_id=paste_id,
                              extra={"reason": "rate_limited"})
                    return render_template(
                        "password_prompt.html", paste_id=paste_id,
                        error="Too many attempts. Try again later.",
                    )

                submitted = request.form.get("password", "")
                if bcrypt.checkpw(submitted.encode(), paste["password_hash"].encode()):
                    session[_unlock_key(paste_id)] = True
                    log_event(request, "password_attempt_success", paste_id=paste_id)
                else:
                    log_event(request, "password_attempt_failed", paste_id=paste_id)
                    return render_template(
                        "password_prompt.html", paste_id=paste_id,
                        error="Incorrect password.",
                    )
            else:
                return render_template(
                    "password_prompt.html", paste_id=paste_id,
                    error=None,
                )

    # Increment view count
    db.execute("UPDATE pastes SET view_count = view_count + 1 WHERE id = ?", (paste_id,))
    db.commit()
    log_event(request, "paste_viewed", paste_id=paste_id)

    if paste["type"] == "text":
        return render_template("paste_text.html", paste=paste)
    else:
        return render_template("paste_file.html", paste=paste)


# ── Raw text ─────────────────────────────────────────────────────────────────

@paste_bp.route("/raw/<paste_id>")
def raw(paste_id):
    paste = _get_paste_or_404(paste_id)
    if paste["type"] != "text":
        abort(404)
    if paste["password_hash"] and not session.get(_unlock_key(paste_id)):
        return redirect(url_for("paste.view", paste_id=paste_id))
    return Response(paste["content"], mimetype="text/plain; charset=utf-8")


# ── File download with Range support ─────────────────────────────────────────

@paste_bp.route("/dl/<paste_id>")
def download(paste_id):
    paste = _get_paste_or_404(paste_id)
    if paste["type"] != "file":
        abort(404)
    if paste["password_hash"] and not session.get(_unlock_key(paste_id)):
        return redirect(url_for("paste.view", paste_id=paste_id))

    filepath = paste["filepath"]
    if not filepath or not os.path.isfile(filepath):
        abort(404)

    filesize = paste["filesize"] or os.path.getsize(filepath)
    mimetype = paste["mimetype"] or "application/octet-stream"
    filename = paste["filename"] or "download"

    range_header = request.headers.get("Range")

    if range_header:
        # Parse "bytes=start-end"
        try:
            range_val = range_header.strip().replace("bytes=", "")
            parts = range_val.split("-")
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if parts[1] else filesize - 1
        except (ValueError, IndexError):
            return Response(status=416, headers={"Content-Range": f"bytes */{filesize}"})

        if start >= filesize or end >= filesize or start > end:
            return Response(status=416, headers={"Content-Range": f"bytes */{filesize}"})

        length = end - start + 1

        def generate_partial():
            with open(filepath, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        headers = {
            "Content-Range": f"bytes {start}-{end}/{filesize}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
            "Content-Disposition": f'attachment; filename="{filename}"',
        }
        db = get_db()
        db.execute("UPDATE pastes SET download_count = download_count + 1 WHERE id = ?", (paste_id,))
        db.commit()
        log_event(request, "paste_downloaded", paste_id=paste_id,
                  extra={"range": f"{start}-{end}"})
        return Response(
            stream_with_context(generate_partial()),
            status=206,
            mimetype=mimetype,
            headers=headers,
        )

    # Full download
    def generate_full():
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk

    db = get_db()
    db.execute("UPDATE pastes SET download_count = download_count + 1 WHERE id = ?", (paste_id,))
    db.commit()
    log_event(request, "paste_downloaded", paste_id=paste_id)

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(filesize),
        "Content-Disposition": f'attachment; filename="{filename}"',
    }
    return Response(
        stream_with_context(generate_full()),
        status=200,
        mimetype=mimetype,
        headers=headers,
    )
