"""LeakedCheck: monitorización de credenciales comprometidas para pymes."""
import logging
import secrets
from zoneinfo import ZoneInfo

from flask import Flask, abort, request, session
from sqlalchemy import text

from .config import Config
from .models import Administrador, db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    db.init_app(app)

    with app.app_context():
        db.create_all()          # crea las tablas si no existen
        _crear_admin_inicial(app)

    from .routes import web
    app.register_blueprint(web)
    _proteccion_csrf(app)
    _utilidades_plantillas(app)

    from . import scheduler
    scheduler.iniciar(app)

    @app.get("/salud")
    def salud():
        """Comprobación rápida de que la app y la base de datos responden."""
        db.session.execute(text("SELECT 1"))
        return {"estado": "ok", "servicio": "LeakedCheck", "base_de_datos": "ok",
                "modo_hibp": app.config["HIBP_MODE"]}

    return app


def _crear_admin_inicial(app):
    """Crea el administrador definido en el .env si todavía no existe."""
    usuario = app.config["ADMIN_USER"]
    if not Administrador.query.filter_by(usuario=usuario).first():
        admin = Administrador(usuario=usuario)
        admin.set_password(app.config["ADMIN_PASSWORD"])
        db.session.add(admin)
        db.session.commit()


def _proteccion_csrf(app):
    """Token anti-CSRF sencillo: todos los formularios POST deben incluirlo."""
    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    @app.before_request
    def comprobar_csrf():
        if request.method == "POST":
            token = request.form.get("csrf", "")
            if not token or not secrets.compare_digest(token, session.get("csrf", "")):
                abort(400, "Token CSRF no válido")

    app.jinja_env.globals["csrf_token"] = csrf_token


def _utilidades_plantillas(app):
    zona = ZoneInfo(app.config["TIMEZONE"])

    @app.template_filter("fecha_hora")
    def fecha_hora(valor):
        return valor.astimezone(zona).strftime("%d/%m/%Y %H:%M") if valor else "—"

    @app.template_filter("fecha")
    def fecha(valor):
        return valor.strftime("%d/%m/%Y") if valor else "—"

    @app.context_processor
    def datos_comunes():
        from .scheduler import proxima_ejecucion
        return {"modo_hibp": app.config["HIBP_MODE"], "proxima_consulta": proxima_ejecucion(),
                "admin_usuario": session.get("admin_usuario")}
