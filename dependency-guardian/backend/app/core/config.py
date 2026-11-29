from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DEPENDENSEE_", env_file=".env", extra="ignore")

    app_name: str = "DependenSee"
    version: str = "1.0.0"
    # SQLite for local development; any SQLAlchemy URL works (e.g. postgresql+psycopg://...)
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'dependensee.db').as_posix()}"
    cors_origins: List[str] = Field(default_factory=lambda: [
        "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173", "http://localhost:8000",
        "http://127.0.0.1:8000"])
    samples_dir: Path = REPO_DIR / "sample-projects"
    frontend_dist: Path = REPO_DIR / "frontend" / "dist"
    data_dir: Path = BACKEND_DIR / "data"

    osv_url: str = "https://api.osv.dev"
    osv_timeout_seconds: float = 12.0
    osv_cache_ttl_hours: int = 24
    offline_mode: bool = False           # global default; requests may also pass ?offline=true

    request_timeout_seconds: float = 120.0
    rate_limit_per_minute: int = 600
    upload_rate_limit_per_minute: int = 30
    max_projects: int = 200

    critical_threshold: float = 50.0     # criticality score at/above which a package is "critical"


@lru_cache
def get_settings() -> Settings:
    return Settings()
