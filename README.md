# paste.sajx.net

A self-hosted, secure paste and file sharing site. Admin-only uploads, public or password-protected sharing, resumable file downloads, and full activity logging.

## Features

- **Text & file sharing** — upload plaintext pastes or arbitrary files up to 100 MB
- **Password protection** — optional per-paste passwords with bcrypt hashing and rate-limited verification (5 attempts / 10 min per IP)
- **Resumable downloads** — HTTP `Range` / `206 Partial Content` support, streamed in 8 KB chunks
- **Optional expiry** — pastes can be given an expiration datetime
- **Activity logging** — every significant action is recorded with timestamp, IP, User-Agent, referrer, and event-specific metadata
- **Admin panel** — upload, manage, and delete pastes; browse and filter access logs
- **Security hardened** — CSP, HSTS, `X-Frame-Options`, `X-Content-Type-Options`, CSRF tokens on all forms, files served through the app (never as static assets)

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3 + Flask |
| Database | SQLite (WAL mode) |
| Auth | Session-based, bcrypt |
| Frontend | Plain HTML / CSS / JS |
| Server | Gunicorn + nginx |

## Project Structure

```
paste.sajx.net/
├── app.py              # App factory, security headers, blueprints
├── config.py           # Config loaded from environment variables
├── wsgi.py             # Gunicorn entry point
├── init_db.py          # One-time schema + directory initialisation
├── db.py               # get_db / close_db helpers
├── auth.py             # login_required decorator, CSRF helpers
├── logger.py           # Structured event logging
├── utils.py            # ID generation, IP extraction
├── routes/
│   ├── admin.py        # Login, dashboard, upload, delete, logs
│   └── paste.py        # View, password prompt, raw text, download
├── templates/          # Jinja2 templates (dark theme)
├── static/             # style.css, main.js
├── uploads/            # Stored files — gitignored
└── data/               # SQLite database — gitignored
```

## Setup

### 1. Clone and install dependencies

```bash
git clone https://github.com/sajx/paste.sajx.net
cd paste.sajx.net
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Generate a password hash

```bash
python3 -c "import bcrypt; print(bcrypt.hashpw(b'yourpassword', bcrypt.gensalt()).decode())"
```

### 3. Configure environment

Create a `.env` file (never commit this):

```env
SECRET_KEY=<long-random-string>
ADMIN_PASSWORD_HASH=<bcrypt-hash-from-step-2>

# Optional overrides
UPLOAD_FOLDER=/var/data/paste/uploads
DATA_FOLDER=/var/data/paste/db
MAX_FILE_SIZE=104857600   # 100 MB
MAX_TEXT_SIZE=1048576     # 1 MB
```

### 4. Initialise the database

```bash
python3 init_db.py
```

### 5. Run

**Development:**

```bash
flask --app wsgi:app run
```

**Production (Gunicorn):**

```bash
gunicorn --workers 2 --bind 127.0.0.1:8000 wsgi:app
```

## nginx example

```nginx
server {
    listen 443 ssl http2;
    server_name paste.sajx.net;

    client_max_body_size 105M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## Routes

| Method | Path | Description |
|---|---|---|
| `GET/POST` | `/admin/login` | Admin login |
| `GET` | `/admin/logout` | Destroy session |
| `GET` | `/admin/` | Dashboard — upload form + paste list |
| `POST` | `/admin/upload` | Create paste (text or file) |
| `POST` | `/admin/delete/<id>` | Delete paste |
| `GET` | `/admin/logs` | Access log viewer |
| `GET/POST` | `/<paste_id>` | View paste or submit password |
| `GET` | `/raw/<paste_id>` | Raw text content |
| `GET` | `/dl/<paste_id>` | File download (Range-aware) |

## Event log types

`paste_created` · `paste_viewed` · `paste_downloaded` · `password_attempt_success` · `password_attempt_failed` · `admin_login` · `admin_login_failed` · `paste_deleted`

## License

MIT
