from datetime import timedelta

from fastapi import Request
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import AuditLog, utcnow


def client_ip(request: Request) -> str:
    """The caller's address. Run uvicorn with --proxy-headers and --forwarded-allow-ips so this is
    the real visitor behind your proxy, and not a header anyone can fake."""
    return request.client.host if request.client else "unknown"


def record(db: Session, request: Request | None, action: str, actor_id: int | None = None, target: str = "") -> None:
    """Add an audit line. The caller commits."""
    db.add(AuditLog(actor_id=actor_id, action=action[:40], target=target[:254], ip=client_ip(request) if request else ""))


def purge_old(db: Session, keep_days: int) -> None:
    db.execute(delete(AuditLog).where(AuditLog.at < utcnow() - timedelta(days=keep_days)))
