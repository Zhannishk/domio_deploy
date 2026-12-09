from abc import ABC, abstractmethod


class PrivateStorage(ABC):
    """Private object storage. Keys are opaque strings stored in PostgreSQL; no public URLs are ever returned."""

    @abstractmethod
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    @abstractmethod
    def get(self, key: str) -> bytes: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def signed_url(self, key: str, filename: str, ttl_seconds: int) -> str:
        """Return a URL that works only for ttl_seconds and only for this key."""
