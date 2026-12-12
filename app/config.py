import subprocess
from pydantic_settings import BaseSettings


def get_git_commit_hash() -> str:
    """Автоматично отримує короткий хеш поточного git-коміту."""
    try:
        commit_hash = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
        )
        return commit_hash.decode("utf-8").strip()
    except Exception:
        return "unknown"


class Settings(BaseSettings):
    app_name: str = "BookShelf API"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./bookshelf.db"
    rate_limit_per_minute: int = 30
    git_commit: str = get_git_commit_hash()

    class Config:
        env_file = ".env"


settings = Settings()