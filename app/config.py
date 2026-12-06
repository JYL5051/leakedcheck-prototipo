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

    SMTP_HOST = os.environ.get("SMTP_HOST", "mailpit")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_STARTTLS = os.environ.get("SMTP_STARTTLS", "false").lower() in ("1", "true", "si", "sí", "yes")
    ALERT_FROM = os.environ.get("ALERT_FROM", "leakedcheck@localhost")
    ALERT_TO = os.environ.get("ALERT_TO", "admin@localhost")
    PANEL_URL = os.environ.get("PANEL_URL", "http://localhost:5000")

    SCAN_HOUR = int(os.environ.get("SCAN_HOUR", "3"))
    TIMEZONE = os.environ.get("TZ", "Europe/Madrid")
