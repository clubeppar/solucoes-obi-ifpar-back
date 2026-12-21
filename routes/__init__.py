from fastapi import FastAPI

from .admin_routes import router as admin_router
from .navigation_routes import router as navigation_router
from .questions_routes import router as questions_router
from .search_routes import router as search_router

def register_routes(app: FastAPI) -> None:
    app.include_router(questions_router)
    app.include_router(search_router)
    app.include_router(navigation_router)
    app.include_router(admin_router)
