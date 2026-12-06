"""LeakedCheck: monitorización de credenciales comprometidas para pymes."""
from flask import Flask
from sqlalchemy import text

from .config import Config
from .models import Administrador, db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        db.create_all()          # crea las tablas si no existen
        _crear_admin_inicial(app)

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
