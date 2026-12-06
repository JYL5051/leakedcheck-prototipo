"""Configuración de LeakedCheck, leída de las variables de entorno (.env)."""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-no-usar-en-produccion")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///leakedcheck.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin")

    HIBP_MODE = os.environ.get("HIBP_MODE", "mock").lower()
    HIBP_API_KEY = os.environ.get("HIBP_API_KEY", "")
    HIBP_MOCK_RATE_LIMIT = float(os.environ.get("HIBP_MOCK_RATE_LIMIT", "0.1"))

    SCAN_HOUR = int(os.environ.get("SCAN_HOUR", "3"))
    TIMEZONE = os.environ.get("TZ", "Europe/Madrid")
