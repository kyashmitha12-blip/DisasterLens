from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.config import Settings
from app.services.media import validate_media

CHUNK_SIZE = 1024 * 1024
SIGNATURES = {
    ".jpg": ("image/jpeg", lambda header: header.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image/jpeg", lambda header: header.startswith(b"\xff\xd8\xff")),
    ".png": ("image/png", lambda header: header.startswith(b"\x89PNG\r\n\x1a\n")),
    ".mp4": ("video/mp4", lambda header: len(header) >= 8 and header[4:8] == b"ftyp"),
}
ALLOWED_EXTENSIONS = sorted(SIGNATURES)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
PUBLIC_FRONTEND_DIR = (PROJECT_ROOT / "frontend" / "public").resolve()


@dataclass(frozen=True)
class StoredUpload:
    file_id: str
    filename: str
    media_type: str
    size_bytes: int
    storage_path: str
    media_width: int
    media_height: int
    media_duration_seconds: float | None
    video_codec: str | None


def _safe_display_name(filename: str | None) -> str:
    name = (filename or "").replace("\\", "/").split("/")[-1]
    name = "".join(character for character in name if character >= " " and character != "\x7f").strip()
    if not name or name in {".", ".."}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a file with a valid name.")
    if len(name) > 255:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File names must be 255 characters or fewer.")
    return name


def _upload_root(settings: Settings) -> Path:
    root = Path(settings.upload_dir).expanduser().resolve()
    if root == PUBLIC_FRONTEND_DIR or PUBLIC_FRONTEND_DIR in root.parents:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Upload storage must be outside the public frontend directory.",
        )
    return root


async def store_upload(upload: UploadFile, settings: Settings) -> StoredUpload:
    filename = _safe_display_name(upload.filename)
    extension = Path(filename).suffix.lower()
    signature = SIGNATURES.get(extension)
    if signature is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported formats are JPG, JPEG, PNG, and MP4.",
        )

    media_type, matches_signature = signature
    max_bytes = settings.max_upload_mb * 1024 * 1024
    header = await upload.read(min(CHUNK_SIZE, max_bytes + 1))
    if not header:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The selected file is empty.")
    if len(header) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="The file exceeds the upload size limit.")
    if not matches_signature(header):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The file content does not match its JPG, PNG, or MP4 extension.",
        )

    root = _upload_root(settings)
    root.mkdir(parents=True, exist_ok=True)
    file_id = str(uuid4())
    destination = (root / f"{file_id}{extension}").resolve()
    if destination.parent != root:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload destination.")

    size_bytes = 0
    try:
        with destination.open("xb") as stored_file:
            stored_file.write(header)
            size_bytes = len(header)
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="The file exceeds the upload size limit.",
                    )
                stored_file.write(chunk)
        media = validate_media(destination, extension, settings)
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return StoredUpload(
        file_id=file_id,
        filename=filename,
        media_type=media_type,
        size_bytes=size_bytes,
        storage_path=str(destination),
        media_width=media.width,
        media_height=media.height,
        media_duration_seconds=media.duration_seconds,
        video_codec=media.video_codec,
    )
