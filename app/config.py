"""
Centralized configuration for the Flask application.
"""

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).parent.parent.resolve()


class BaseConfig:
    """Base configuration with common settings."""

    # Flask session secret — must be set via SECRET_KEY env var in production.
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY")

    # Flask
    DEBUG = False
    TESTING = False

    # Database
    HOST = os.environ.get("MYSQL_HOST", "db")
    DB = os.environ.get("MYSQL_DATABASE", "repaircafepage")
    USERNAME = os.environ.get("MYSQL_USER", "root")
    PASSWORD = os.environ.get("MYSQL_PASSWORD", "mariadb")
    DBPORT = "3306"

    # SQLAlchemy
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 3600,
    }

    # Configurable storage directory
    # Defaults to <project_root>/data for local development; DATA_DIR=/data in Docker.
    @property
    def DATA_DIR(self) -> Path:
        return Path(os.environ.get("DATA_DIR", str(_PROJECT_ROOT / "data"))).resolve()

    # Public base URL as seen by the browser, e.g. https://reparaturen.repaircafe-hemau.de
    # (behind the TLS-terminating proxy the request scheme is not reliable).
    PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")

    # OIDC login. Enabled when issuer, client id/secret and PUBLIC_URL are set.
    # While enabled, password login is restricted to local admin accounts (break-glass).
    OIDC_ISSUER = os.environ.get("OIDC_ISSUER", "")
    OIDC_CLIENT_ID = os.environ.get("OIDC_CLIENT_ID", "")
    OIDC_CLIENT_SECRET = os.environ.get("OIDC_CLIENT_SECRET", "")
    OIDC_SCOPES = os.environ.get("OIDC_SCOPES", "openid email profile")
    OIDC_PIN_CLAIM = os.environ.get("OIDC_PIN_CLAIM", "pin_code")
    OIDC_ADMIN_CLAIM = os.environ.get("OIDC_ADMIN_CLAIM", "repaircafe_admin")
    OIDC_GROUPS_CLAIM = os.environ.get("OIDC_GROUPS_CLAIM", "groups")
    PIN_MODE = os.environ.get("PIN_MODE", "oidc")
    PIN_MODE_RESET_ACK = os.environ.get("PIN_MODE_RESET_ACK", "")
    OIDC_DENIED_GROUPS = [
        g.strip() for g in os.environ.get("OIDC_DENIED_GROUPS", "").split(",") if g.strip()
    ]

    # Settings an admin changes at runtime (organisation, label printer, limits, ...)
    # live in the database: app/services/runtime_settings.py. Their former
    # environment variables only seed the database once.

    @property
    def SQLALCHEMY_DATABASE_URI(self):
        # Full URL override, e.g. "sqlite://" for the test suite.
        if os.environ.get("DATABASE_URL"):
            return os.environ["DATABASE_URL"]
        return (
            f"mysql+pymysql://{self.USERNAME}:{self.PASSWORD}@{self.HOST}:{self.DBPORT}/{self.DB}"
        )


class DevelopmentConfig(BaseConfig):
    """Development configuration."""

    DEBUG = True
    PORT = os.environ.get("PORT", "5000")
    TEMPLATES_AUTO_RELOAD = True


class ProductionConfig(BaseConfig):
    """Production configuration."""

    PORT = "80"


def get_config():
    """Get configuration based on FLASK_ENV environment variable."""
    flask_env = os.environ.get("FLASK_ENV", "prod").lower()

    if flask_env in ("dev", "development"):
        return DevelopmentConfig()
    elif flask_env in ("prod", "production"):
        return ProductionConfig()
    else:
        print(f"Unknown FLASK_ENV value: {flask_env}. Using production config.")
        return ProductionConfig()
