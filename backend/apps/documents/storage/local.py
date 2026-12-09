import time
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.urls import reverse

from apps.common.exceptions import DomainError
from apps.documents.storage.base import PrivateStorage

SIGNING_SALT = "domio.private-file"


class LocalPrivateStorage(PrivateStorage):
    """Development storage on disk, outside any static or media path.

    Downloads go through a signed endpoint. The expiry is inside the signed payload, so a client
    cannot extend it by editing the URL.
    """

    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.PRIVATE_MEDIA_ROOT)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not str(path).startswith(str(self.root.resolve()) + "/"):
            raise ValueError("Недопустимый ключ хранилища.")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def signed_url(self, key: str, filename: str, ttl_seconds: int) -> str:
        payload = {"k": key, "f": filename, "exp": int(time.time()) + ttl_seconds}
        token = signing.dumps(payload, salt=SIGNING_SALT)
        return f"{reverse('files-signed-download')}?token={token}"

    @staticmethod
    def resolve_token(token: str) -> dict:
        try:
            payload = signing.loads(token, salt=SIGNING_SALT, max_age=60 * 60 * 24)
        except signing.BadSignature as exc:
            raise DomainError("Ссылка недействительна.", code="invalid_link") from exc
        if payload.get("exp", 0) < int(time.time()):
            raise DomainError("Срок действия ссылки истёк.", code="link_expired")
        return payload
