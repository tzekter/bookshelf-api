from fastapi import APIRouter
from app.config import settings

router = APIRouter(tags=["System (Службові)"])


@router.get("/health", summary="Перевірка стану сервісу")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
    }


@router.get("/version", summary="Версія застосунку та git-коміт")
def get_version():
    return {
        "version": settings.app_version,
        "git_commit": settings.git_commit,
    }