Here's the full plan:

---

# Secure Paste Website — paste.sajx.net

## Context
Building a secure paste/file sharing website from scratch. The site needs an admin-protected upload panel, public/password-protected paste sharing, download resume support, and comprehensive activity logging.

## Tech Stack
- **Backend**: Python + Flask (server-rendered, simple, fast)
- **Database**: SQLite (no external deps, WAL mode for concurrency)
- **Frontend**: Plain HTML/CSS/JS (no framework)
- **Auth**: Session-based with bcrypt password hashing
- **Server**: Gunicorn behind nginx

## Project Structure
```
paste.sajx.net/
├── app.py                  # Flask app factory, security headers, blueprints
├── config.py               # Config from env vars (secrets, limits, paths)
├── wsgi.py                 # Gunicorn entry point
├── init_db.py              # DB schema init + directory setup
├── db.py                   # DB connection helpers (get_db, close_db)
├── auth.py                 # login_required decorator, session management
├── logger.py               # Structured event logging to access_log table
├── utils.py                # ID generation, helpers
├── requirements.txt        # flask, bcrypt, gunicorn, python-dotenv
├── .gitignore              # uploads/, data/, .env, __pycache__/
├── routes/
│   ├── __init__.py
│   ├── admin.py            # Login, dashboard, upload, delete, logs viewer
│   └── paste.py            # View paste, password prompt, download w/ Range
├── templates/
│   ├── base.html           # Base layout (minimal dark theme)
│   ├── login.html          # Admin login
│   ├── admin.html          # Upload form + paste list
│   ├── logs.html           # Activity log viewer
│   ├── paste_text.html     # Text paste view (with raw/copy)
│   ├── paste_file.html     # File download page
│   ├── password_prompt.html
│   └── 404.html
├── static/
│   ├── style.css           # Minimal clean dark theme
│   └── main.js             # Copy-to-clipboard, UI helpers
├── uploads/                # Stored files (gitignored)
└── data/                   # SQLite DB (gitignored)
```

## Database Schema

### `pastes` table
| Column | Type | Description |
|--------|------|-------------|
| id | TEXT PK | Short unique ID (8 chars, alphanumeric) |
| type | TEXT | 'text' or 'file' |
| title | TEXT | Optional display name |
| content | TEXT | Text content (NULL for files) |
| filename | TEXT | Original filename (NULL for text) |
| filepath | TEXT | Disk path (NULL for text) |
| filesize | INTEGER | Bytes (NULL for text) |
| mimetype | TEXT | MIME type |
| password_hash | TEXT | bcrypt hash (NULL if public) |
| is_public | INTEGER | 1=public, 0=protected |
| created_at | TEXT | ISO 8601 UTC |
| expires_at | TEXT | Optional expiry |
| view_count | INTEGER | Access counter |
| download_count | INTEGER | Download counter |

### `access_log` table
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| timestamp | TEXT | ISO 8601 UTC |
| event_type | TEXT | Event name (see below) |
| paste_id | TEXT | FK to pastes (nullable) |
| ip_address | TEXT | Client IP (X-Forwarded-For aware) |
| user_agent | TEXT | Browser/client UA |
| referrer | TEXT | HTTP Referer header |
| country | TEXT | Optional GeoIP (NULL if unavailable) |
| extra | TEXT | JSON blob for additional metadata |

**Event types**: `paste_created`, `paste_viewed`, `paste_downloaded`, `password_attempt_success`, `password_attempt_failed`, `admin_login`, `admin_login_failed`, `paste_deleted`

## Routes

### Admin (all behind `login_required`)
| Method | Path | Action |
|--------|------|--------|
| GET/POST | `/admin/login` | Login form + auth |
| GET | `/admin/logout` | Destroy session |
| GET | `/admin/` | Dashboard: upload form + recent pastes |
| POST | `/admin/upload` | Create paste (text or file) |
| POST | `/admin/delete/<id>` | Delete paste + file |
| GET | `/admin/logs` | View access logs (filterable, paginated) |

### Public
| Method | Path | Action |
|--------|------|--------|
| GET | `/<paste_id>` | View paste or show password prompt |
| POST | `/<paste_id>` | Submit password for protected paste |
| GET | `/raw/<paste_id>` | Raw text content |
| GET | `/dl/<paste_id>` | File download (Range header support) |
| GET | `/` | Landing/redirect |

## Key Implementation Details

### Admin Auth
- Single admin account, password as bcrypt hash in `ADMIN_PASSWORD_HASH` env var
- Flask session cookie: `httponly=True`, `secure=True`, `samesite=Lax`
- Session timeout: 8 hours via `PERMANENT_SESSION_LIFETIME`
- CSRF token in all POST forms (manual token in session, validated on submit)

### Password-Protected Pastes
- Optional password at creation time, stored as bcrypt hash
- On access: show `password_prompt.html`, verify with `bcrypt.checkpw()`
- On success: set `session[f"unlocked_{paste_id}"]` to skip re-entry
- Rate limit: 5 failed attempts per paste per IP per 10 min (checked via access_log)

### Download Resume (HTTP Range)
- Parse `Range: bytes=start-end` header
- Stream file in 8KB chunks (never load full file in memory)
- Return `206 Partial Content` with `Content-Range` header for range requests
- Return `200 OK` with `Accept-Ranges: bytes` for full downloads
- Return `416 Range Not Satisfiable` for invalid ranges
- Always set `Content-Disposition: attachment`

### Logging
- Every significant action inserts into `access_log` via `logger.log_event()`
- IP extraction: check `X-Forwarded-For` first, fall back to `request.remote_addr`
- User-Agent and Referer captured from headers (truncated to 500 chars)
- Extra metadata as JSON in `extra` column
- Admin logs page: paginated table with filters by event_type, IP, paste_id, date range

### Security
- Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `HSTS`, CSP
- Files stored with UUID names on disk (prevents path traversal)
- File size limit: 100MB default (configurable)
- Text size limit: 1MB default
- Rate limiting: 30 req/min per IP globally, 5 password attempts per 10 min
- Jinja2 auto-escaping enabled (XSS prevention)
- All file downloads streamed through app (never direct static serving)
