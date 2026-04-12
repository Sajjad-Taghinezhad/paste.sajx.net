import mimetypes
import os
import uuid
from datetime import datetime, timezone

import bcrypt
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth import login_required, validate_csrf
from db import get_db
from logger import log_event
from utils import generate_file_uuid, generate_paste_id

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# ── Auth ────────────────────────────────────────────────────────────────────

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin.dashboard"))

    error = None
    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf_token")):
            error = "Invalid request."
        else:
            password = request.form.get("password", "")
            stored_hash = current_app.config.get("ADMIN_PASSWORD_HASH", "")
            if stored_hash and bcrypt.checkpw(password.encode(), stored_hash.encode()):
                session.permanent = True
                session["admin_logged_in"] = True
                log_event(request, "admin_login")
                return redirect(url_for("admin.dashboard"))
            else:
                log_event(request, "admin_login_failed")
                error = "Invalid password."

    return render_template("login.html", error=error)


@admin_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


# ── Dashboard ────────────────────────────────────────────────────────────────

@admin_bp.route("/")
@login_required
def dashboard():
    db = get_db()
    pastes = db.execute(
        "SELECT * FROM pastes ORDER BY created_at DESC LIMIT 50"
    ).fetchall()
    return render_template("admin.html", pastes=pastes)


# ── Upload ───────────────────────────────────────────────────────────────────

@admin_bp.route("/upload", methods=["POST"])
@login_required
def upload():
    if not validate_csrf(request.form.get("csrf_token")):
        flash("Invalid request.")
        return redirect(url_for("admin.dashboard"))

    paste_type = request.form.get("type", "text")
    title = request.form.get("title", "").strip() or None
    password = request.form.get("password", "").strip() or None
    expires_at = request.form.get("expires_at", "").strip() or None
    is_public = 1 if not password else 0

    password_hash = None
    if password:
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    paste_id = generate_paste_id()
    now = datetime.now(timezone.utc).isoformat()
    db = get_db()

    if paste_type == "text":
        content = request.form.get("content", "")
        max_text = current_app.config["MAX_TEXT_SIZE"]
        if len(content.encode("utf-8")) > max_text:
            flash("Text content exceeds maximum allowed size.")
            return redirect(url_for("admin.dashboard"))

        db.execute(
            """
            INSERT INTO pastes
                (id, type, title, content, mimetype, password_hash, is_public, created_at, expires_at)
            VALUES (?, 'text', ?, ?, 'text/plain', ?, ?, ?, ?)
            """,
            (paste_id, title, content, password_hash, is_public, now, expires_at),
        )
        db.commit()
        log_event(request, "paste_created", paste_id=paste_id, extra={"type": "text"})

    elif paste_type == "file":
        uploaded = request.files.get("file")
        if not uploaded or uploaded.filename == "":
            flash("No file selected.")
            return redirect(url_for("admin.dashboard"))

        original_name = uploaded.filename
        mime = uploaded.mimetype or mimetypes.guess_type(original_name)[0] or "application/octet-stream"

        storage_name = generate_file_uuid()
        save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], storage_name)

        uploaded.save(save_path)
        filesize = os.path.getsize(save_path)

        max_file = current_app.config["MAX_FILE_SIZE"]
        if filesize > max_file:
            os.unlink(save_path)
            flash("File exceeds maximum allowed size.")
            return redirect(url_for("admin.dashboard"))

        db.execute(
            """
            INSERT INTO pastes
                (id, type, title, filename, filepath, filesize, mimetype,
                 password_hash, is_public, created_at, expires_at)
            VALUES (?, 'file', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (paste_id, title, original_name, save_path, filesize, mime,
             password_hash, is_public, now, expires_at),
        )
        db.commit()
        log_event(request, "paste_created", paste_id=paste_id,
                  extra={"type": "file", "filename": original_name, "size": filesize})

    return redirect(url_for("admin.dashboard"))


# ── Delete ───────────────────────────────────────────────────────────────────

@admin_bp.route("/delete/<paste_id>", methods=["POST"])
@login_required
def delete(paste_id):
    if not validate_csrf(request.form.get("csrf_token")):
        flash("Invalid request.")
        return redirect(url_for("admin.dashboard"))

    db = get_db()
    paste = db.execute("SELECT * FROM pastes WHERE id = ?", (paste_id,)).fetchone()
    if paste:
        if paste["filepath"] and os.path.exists(paste["filepath"]):
            os.unlink(paste["filepath"])
        db.execute("DELETE FROM pastes WHERE id = ?", (paste_id,))
        db.commit()
        log_event(request, "paste_deleted", paste_id=paste_id)

    return redirect(url_for("admin.dashboard"))


# ── Logs ─────────────────────────────────────────────────────────────────────

@admin_bp.route("/logs")
@login_required
def logs():
    db = get_db()

    event_type = request.args.get("event_type", "").strip() or None
    ip_filter = request.args.get("ip", "").strip() or None
    paste_filter = request.args.get("paste_id", "").strip() or None
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    page = max(1, int(request.args.get("page", 1)))
    per_page = 50

    conditions = []
    params = []

    if event_type:
        conditions.append("event_type = ?")
        params.append(event_type)
    if ip_filter:
        conditions.append("ip_address LIKE ?")
        params.append(f"%{ip_filter}%")
    if paste_filter:
        conditions.append("paste_id = ?")
        params.append(paste_filter)
    if date_from:
        conditions.append("timestamp >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("timestamp <= ?")
        params.append(date_to + "T23:59:59")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    total = db.execute(f"SELECT COUNT(*) FROM access_log {where}", params).fetchone()[0]
    offset = (page - 1) * per_page
    rows = db.execute(
        f"SELECT * FROM access_log {where} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
        params + [per_page, offset],
    ).fetchall()

    event_types = [
        "paste_created", "paste_viewed", "paste_downloaded",
        "password_attempt_success", "password_attempt_failed",
        "admin_login", "admin_login_failed", "paste_deleted",
    ]

    return render_template(
        "logs.html",
        rows=rows,
        total=total,
        page=page,
        per_page=per_page,
        pages=((total - 1) // per_page + 1) if total else 1,
        event_types=event_types,
        filters=dict(
            event_type=event_type or "",
            ip=ip_filter or "",
            paste_id=paste_filter or "",
            date_from=date_from or "",
            date_to=date_to or "",
        ),
    )
