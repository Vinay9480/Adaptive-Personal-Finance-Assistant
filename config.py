"""Configuration classes for the Adaptive Finance Assistant application."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "fallback-secret-key-change-in-production")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    MODELS_DIR = Path(os.environ.get("MODELS_DIR", "models/"))
    DATA_DIR = Path(os.environ.get("DATA_DIR", "data/synthetic/"))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    REPORTS_DIR = BASE_DIR / "reports"


class DevelopmentConfig(Config):
    """Development configuration — SQLite, debug on."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'finance.db'}"
    )
    TEMPLATES_AUTO_RELOAD = True


class ProductionConfig(Config):
    """Production configuration — PostgreSQL, debug off."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "postgresql://user:password@localhost/financedb")
    WTF_CSRF_ENABLED = True


class TestingConfig(Config):
    """Testing configuration — in-memory SQLite with StaticPool, CSRF off."""

    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"check_same_thread": False},
        "poolclass": __import__("sqlalchemy.pool", fromlist=["StaticPool"]).StaticPool,
    }
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "testing-secret-key"


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
