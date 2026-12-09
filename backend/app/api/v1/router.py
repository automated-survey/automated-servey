from fastapi import APIRouter

from app.api.v1 import (
    assistant,
    automation,
    browser,
    earnings,
    health,
    integrations,
    notifications,
    platforms,
    profile,
    settings_privacy,
    surveys,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(platforms.router)
api_router.include_router(surveys.router)
api_router.include_router(profile.router)
api_router.include_router(assistant.router)
api_router.include_router(earnings.router)
api_router.include_router(notifications.router)
api_router.include_router(browser.router)
api_router.include_router(integrations.router)
api_router.include_router(automation.router)
api_router.include_router(settings_privacy.router)
