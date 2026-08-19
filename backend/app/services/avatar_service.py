from pathlib import Path

from app.core.config import settings

ALLOWED_AVATAR_SUFFIXES = {".jpg", ".jpeg", ".png"}


def build_avatar_url(filename: str) -> str:
    return f"/api/v1/users/avatar/{filename}"


def is_valid_avatar_filename(filename: str) -> bool:
    path = Path(filename)
    return (
        filename == path.name
        and path.suffix.lower() in ALLOWED_AVATAR_SUFFIXES
        and bool(path.stem)
    )


def get_upload_dir() -> Path:
    upload_dir = Path(settings.UPLOAD_DIR)
    if not upload_dir.is_absolute():
        upload_dir = Path(__file__).resolve().parent.parent.parent / settings.UPLOAD_DIR
    return upload_dir.resolve()


def get_avatar_dir() -> Path:
    return get_upload_dir() / "avatars"


def get_avatar_path(filename: str) -> Path:
    avatar_dir = get_avatar_dir()
    path = (avatar_dir / filename).resolve()
    if not path.is_relative_to(avatar_dir):
        raise ValueError("invalid avatar path")
    return path
