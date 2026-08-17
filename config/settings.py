"""Environment-only application configuration."""

from __future__ import annotations

import os
from pathlib import Path


def env_bool(name: str, default: bool) -> bool:
    """Parse a conventional environment boolean."""
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Default production configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "")
    SQLALCHEMY_DATABASE_URI = os.getenv("FLEET_DATABASE_URL", "")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 300}
    INVENTORY_DATABASE_URL = os.getenv("INVENTORY_DATABASE_URL", "")
    INVENTORY_TABLE = os.getenv("INVENTORY_TABLE", "hostlist")
    INVENTORY_COLUMNS = {
        "id": os.getenv("INVENTORY_ID_COLUMN", "id"),
        "owner": os.getenv("INVENTORY_OWNER_COLUMN", "owner"),
        "hostname": os.getenv("INVENTORY_HOSTNAME_COLUMN", "hostname"),
        "ip": os.getenv("INVENTORY_IP_COLUMN", "ip_address"),
        "username": os.getenv("INVENTORY_USERNAME_COLUMN", "username"),
        "password": os.getenv("INVENTORY_PASSWORD_COLUMN", "password"),
    }
    WORKER_POLL_SECONDS = float(os.getenv("WORKER_POLL_SECONDS", "2"))
    WORKER_STALE_SECONDS = int(os.getenv("WORKER_STALE_SECONDS", "900"))
    SSH_HOST_KEY_POLICY = os.getenv("SSH_HOST_KEY_POLICY", "reject")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR = Path(os.getenv("LOG_DIR", "/var/log/routeros-fleet-runner"))
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    APPLICATION_ROOT = os.getenv("APPLICATION_ROOT", "/")
    WTF_CSRF_TIME_LIMIT = 3600
    TRUSTED_HOSTS = [h.strip() for h in os.getenv("TRUSTED_HOSTS", "").split(",") if h.strip()]

    @classmethod
    def validate(cls) -> None:
        """Reject unsafe or incomplete production configuration."""
        missing = [
            name
            for name, value in (
                ("SECRET_KEY", cls.SECRET_KEY),
                ("FLEET_DATABASE_URL", cls.SQLALCHEMY_DATABASE_URI),
                ("INVENTORY_DATABASE_URL", cls.INVENTORY_DATABASE_URL),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
