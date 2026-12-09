from apps.audit.models import AuditLog


def record(*, action: str, entity_type: str, entity_id="", actor=None, metadata: dict | None = None, ip=None):
    """Write one audit entry. Called inside the same transaction as the business change it describes."""
    return AuditLog.objects.create(
        actor=actor if actor and actor.is_authenticated else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        metadata=metadata or {},
        ip_address=ip,
    )
