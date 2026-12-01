from dataclasses import dataclass
from pathlib import Path
import math
import warnings

import cv2
from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

from app.config import Settings

MAX_IMAGE_PIXELS = 50_000_000


@dataclass(frozen=True)
class MediaMetadata:
    width: int
    height: int
    duration_seconds: float | None = None
    video_codec: str | None = None


def _validate_image(path: Path, extension: str) -> MediaMetadata:
    expected_format = "PNG" if extension == ".png" else "JPEG"
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                if image.format != expected_format:
                    raise ValueError("Image format does not match its filename.")
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions exceed the supported limit.")
                image.load()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The image is damaged, incomplete, or does not match its file type.",
        ) from error
    return MediaMetadata(width=width, height=height)


def _validate_video(path: Path, settings: Settings) -> MediaMetadata:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        if not capture.isOpened():
            raise ValueError("The MP4 container could not be opened.")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps if fps > 0 and frame_count > 0 else 0.0
        if not (math.isfinite(duration) and duration > 0 and width > 0 and height > 0):
            raise ValueError("The video has no usable frames or duration metadata.")
        if duration > settings.max_video_duration_seconds:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Video duration exceeds the {settings.max_video_duration_seconds}-second limit.",
            )
        ok, frame = capture.read()
        if not ok or frame is None or frame.size == 0:
            raise ValueError("The video contains no decodable frames.")
        fourcc = int(capture.get(cv2.CAP_PROP_FOURCC))
        codec = "".join(chr((fourcc >> (8 * index)) & 0xFF) for index in range(4)).strip("\x00 ")
        return MediaMetadata(width=width, height=height, duration_seconds=round(duration, 3), video_codec=codec or None)
    except HTTPException:
        raise
    except (cv2.error, ValueError, OverflowError) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The MP4 is corrupted, unsupported, or has no decodable video frames.",
        ) from error
    finally:
        capture.release()


def validate_media(path: Path, extension: str, settings: Settings) -> MediaMetadata:
    if extension in {".jpg", ".jpeg", ".png"}:
        return _validate_image(path, extension)
    return _validate_video(path, settings)
