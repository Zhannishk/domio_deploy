import hashlib
from dataclasses import dataclass

from django.conf import settings

from apps.common.exceptions import DomainError

# extension -> (allowed MIME type, magic-byte prefixes)
_SIGNATURES = {
    "pdf": ("application/pdf", (b"%PDF-",)),
    "jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    "webp": ("image/webp", (b"RIFF",)),
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        (b"PK\x03\x04",),
    ),
}


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    extension: str
    content_type: str
    data: bytes
    sha256: str


def validate_upload(*, filename: str, data: bytes, allowed_extensions: set[str], max_bytes: int) -> ValidatedUpload:
    """Check extension, size, and file signature. The client's MIME type is ignored."""
    if not data:
        raise DomainError("Файл пустой.", code="empty_file")
    if len(data) > max_bytes:
        raise DomainError(
            f"Файл слишком большой. Максимум {max_bytes // (1024 * 1024)} МБ.",
            code="file_too_large",
        )

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in allowed_extensions or extension not in _SIGNATURES:
        raise DomainError(
            "Недопустимый тип файла. Разрешены: " + ", ".join(sorted(allowed_extensions)) + ".",
            code="file_type_not_allowed",
        )

    content_type, prefixes = _SIGNATURES[extension]
    if not any(data.startswith(prefix) for prefix in prefixes):
        raise DomainError("Содержимое файла не соответствует расширению.", code="file_signature_mismatch")

    safe_name = filename.replace("\\", "/").split("/")[-1][:200]
    return ValidatedUpload(
        filename=safe_name,
        extension=extension,
        content_type=content_type,
        data=data,
        sha256=hashlib.sha256(data).hexdigest(),
    )


def validate_document_upload(filename: str, data: bytes) -> ValidatedUpload:
    return validate_upload(
        filename=filename,
        data=data,
        allowed_extensions=settings.UPLOAD_ALLOWED_EXTENSIONS,
        max_bytes=settings.UPLOAD_MAX_BYTES,
    )


def validate_photo_upload(filename: str, data: bytes) -> ValidatedUpload:
    return validate_upload(
        filename=filename,
        data=data,
        allowed_extensions=settings.PHOTO_ALLOWED_EXTENSIONS,
        max_bytes=settings.PHOTO_MAX_BYTES,
    )
