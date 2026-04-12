import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")
    ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "")

    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(os.path.dirname(__file__), "uploads"))
    DATA_FOLDER = os.environ.get("DATA_FOLDER", os.path.join(os.path.dirname(__file__), "data"))
    DATABASE = os.path.join(os.environ.get("DATA_FOLDER", os.path.join(os.path.dirname(__file__), "data")), "paste.db")

    MAX_FILE_SIZE = int(os.environ.get("MAX_FILE_SIZE", 100 * 1024 * 1024))  # 100MB
    MAX_TEXT_SIZE = int(os.environ.get("MAX_TEXT_SIZE", 1 * 1024 * 1024))   # 1MB

    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    RATE_LIMIT_GLOBAL = int(os.environ.get("RATE_LIMIT_GLOBAL", 30))        # req/min per IP
    RATE_LIMIT_PASSWORD = int(os.environ.get("RATE_LIMIT_PASSWORD", 5))     # attempts per 10 min
