from fastapi import APIRouter

from app.api.v1 import health, platforms, surveys

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(platforms.router)
api_router.include_router(surveys.router)
