import uuid

from django.db import models


class UUIDTimestampedModel(models.Model):
    """Base for all domain models: UUID primary key and timezone-aware timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
