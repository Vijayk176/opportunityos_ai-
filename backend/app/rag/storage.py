"""Where uploaded PDFs live on disk. Files get random names; the original name is only stored in the DB."""
import uuid
from pathlib import Path

from app.core.config import get_settings


def upload_dir() -> Path:
    path = get_settings().upload_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def new_storage_name() -> str:
    return f"{uuid.uuid4().hex}.pdf"  # never the user's filename: no path tricks, no collisions


def path_for(storage_name: str) -> Path:
    path = (upload_dir() / storage_name).resolve()
    if path.parent != upload_dir().resolve():  # defence in depth against '../' in a stored value
        raise ValueError("Invalid storage path")
    return path
