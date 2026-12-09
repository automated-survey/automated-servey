from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Notification, NotificationKind
from app.services.errors import NotFoundError


def add_notification(
    db: Session,
    kind: NotificationKind,
    title: str,
    body: str | None = None,
    link: str | None = None,
) -> Notification:
    """Queue a notification in the caller's transaction (caller commits)."""
    n = Notification(kind=kind.value, title=title[:200], body=body, link=link)
    db.add(n)
    return n


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, unread_only: bool, limit: int) -> list[Notification]:
        stmt = select(Notification).order_by(Notification.created_at.desc(), Notification.id.desc())
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        return list(self.db.scalars(stmt.limit(limit)))

    def unread_count(self) -> int:
        stmt = select(func.count()).select_from(Notification).where(Notification.read_at.is_(None))
        return self.db.scalar(stmt) or 0

    def mark_read(self, notification_id: int) -> Notification:
        n = self.db.get(Notification, notification_id)
        if n is None:
            raise NotFoundError("Notification not found")
        if n.read_at is None:
            n.read_at = datetime.now(UTC)
            self.db.commit()
            self.db.refresh(n)
        return n

    def mark_all_read(self) -> int:
        res = self.db.execute(
            update(Notification)
            .where(Notification.read_at.is_(None))
            .values(read_at=datetime.now(UTC))
        )
        self.db.commit()
        return int(getattr(res, "rowcount", 0) or 0)
