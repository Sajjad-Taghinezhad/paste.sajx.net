import random
import string
import uuid


_CHARS = string.ascii_letters + string.digits


def generate_paste_id(length=8):
    """Generate a short random alphanumeric paste ID."""
    return "".join(random.SystemRandom().choices(_CHARS, k=length))


def generate_file_uuid():
    """Generate a UUID for storing files on disk."""
    return str(uuid.uuid4())


def get_client_ip(request):
    """Extract real client IP, respecting X-Forwarded-For."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.remote_addr


def truncate(value, max_len=500):
    if value and len(value) > max_len:
        return value[:max_len]
    return value
