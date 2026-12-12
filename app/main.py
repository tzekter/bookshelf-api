from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import system

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API для керування особистою бібліотекою книг, вішлістом та відгуками.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router)