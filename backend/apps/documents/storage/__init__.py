from functools import lru_cache

from django.conf import settings

from apps.documents.storage.base import PrivateStorage


@lru_cache(maxsize=1)
def get_storage() -> PrivateStorage:
    """Select the storage backend from settings. Business code depends only on PrivateStorage."""
    if settings.STORAGE_BACKEND == "s3":
        from apps.documents.storage.s3 import S3PrivateStorage

        return S3PrivateStorage()
    from apps.documents.storage.local import LocalPrivateStorage

    return LocalPrivateStorage()
