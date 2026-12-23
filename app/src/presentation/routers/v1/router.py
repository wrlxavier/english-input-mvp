"""Version 1 API router aggregation."""

from fastapi import APIRouter

from presentation.routers.v1.export import router as export_router
from presentation.routers.v1.sessions import router as sessions_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(sessions_router)
v1_router.include_router(export_router)
