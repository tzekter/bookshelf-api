import subprocess
from pathlib import Path
from fastapi import APIRouter
from app.config import settings

router = APIRouter(tags=["System (Службові)"])

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def get_git_commit() -> str:
    for git_bin in ("/usr/bin/git", "git"):
        try:
            return (
                subprocess.check_output(
                    [git_bin, "rev-parse", "--short", "HEAD"],
                    cwd=BASE_DIR,
                    stderr=subprocess.DEVNULL,
                )
                .decode("utf-8")
                .strip()
            )
        except Exception:
            continue
    return settings.git_commit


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
        "git_commit": get_git_commit(),
    }