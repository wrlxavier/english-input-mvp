"""Version 1 API router aggregation."""

from fastapi import APIRouter

from presentation.routers.v1.history import router as history_router
from presentation.routers.v1.materials import router as materials_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(materials_router)
v1_router.include_router(history_router)
