from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.notification import NotificationRead, UnreadCount
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


def get_service(db: Annotated[Session, Depends(get_db)]) -> NotificationService:
    return NotificationService(db)


Service = Annotated[NotificationService, Depends(get_service)]


@router.get("", response_model=list[NotificationRead])
def list_notifications(
    service: Service,
    unread: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[NotificationRead]:
    return [NotificationRead.model_validate(n) for n in service.list(unread, limit)]


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(service: Service) -> UnreadCount:
    return UnreadCount(unread=service.unread_count())


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_read(service: Service, notification_id: int) -> NotificationRead:
    return NotificationRead.model_validate(service.mark_read(notification_id))


@router.post("/read-all", response_model=UnreadCount)
def mark_all_read(service: Service) -> UnreadCount:
    service.mark_all_read()
    return UnreadCount(unread=0)
