"""
Input validation for uploaded image and audio payloads plus safe temp-file handling.
"""

from __future__ import annotations

import io
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import librosa
import soundfile as sf
from PIL import Image, UnidentifiedImageError

from config import (
    ALLOWED_AUDIO_EXTENSIONS,
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_AUDIO_BYTES,
    MAX_IMAGE_BYTES,
)


class FileValidationError(Exception):
    """Structured file validation error mapped cleanly to HTTP error responses."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def validate_image_bytes(filename: str | None, data: bytes) -> tuple[int, int, str]:
    """Validate extension, size, and readability of an uploaded image."""
    if not data:
        raise FileValidationError(400, "EMPTY_FILE", "Uploaded image file is empty.")

    if len(data) > MAX_IMAGE_BYTES:
        raise FileValidationError(
            413,
            "FILE_TOO_LARGE",
            f"Image exceeds maximum allowed size of {MAX_IMAGE_BYTES} bytes.",
        )

    ext = Path(filename or "").suffix.lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise FileValidationError(
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}",
        )

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            fmt = img.format or "UNKNOWN"
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise FileValidationError(
            400, "INVALID_IMAGE", f"Corrupt or unreadable image file: {exc}"
        ) from exc

    return width, height, fmt


@contextmanager
def temporary_file_from_bytes(suffix: str, data: bytes) -> Iterator[Path]:
    """Write bytes to a temporary file and guarantee deletion on exit."""
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp_path = Path(tmp.name)
    try:
        tmp.write(data)
        tmp.flush()
        tmp.close()
        yield tmp_path
    finally:
        if not tmp.closed:
            tmp.close()
        tmp_path.unlink(missing_ok=True)


def validate_audio_bytes(filename: str | None, data: bytes) -> tuple[int, float]:
    """Validate extension, size, and decodability of an uploaded audio file."""
    if not data:
        raise FileValidationError(400, "EMPTY_FILE", "Uploaded audio file is empty.")

    if len(data) > MAX_AUDIO_BYTES:
        raise FileValidationError(
            413,
            "FILE_TOO_LARGE",
            f"Audio file exceeds maximum allowed size of {MAX_AUDIO_BYTES} bytes.",
        )

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise FileValidationError(
            415,
            "UNSUPPORTED_AUDIO_FORMAT",
            f"Unsupported audio extension '{ext or 'none'}'. Allowed: {sorted(ALLOWED_AUDIO_EXTENSIONS)}",
        )

    with temporary_file_from_bytes(ext, data) as tmp_path:
        try:
            info = sf.info(str(tmp_path))
            if info.frames <= 0 or info.samplerate <= 0:
                raise ValueError("Audio stream has zero frames or invalid sample rate.")
            return int(info.samplerate), round(float(info.duration), 3)
        except Exception:
            try:
                signal, sr = librosa.load(str(tmp_path), sr=None, mono=True, duration=1.0)
                if len(signal) == 0 or sr <= 0:
                    raise ValueError("Decoded audio signal is empty.")
                return int(sr), round(float(len(signal) / sr), 3)
            except Exception as exc:
                raise FileValidationError(
                    400,
                    "INVALID_AUDIO",
                    f"Corrupt or unreadable audio file: {exc}",
                ) from exc
