"""LeakedCheck: monitorización de credenciales comprometidas para pymes."""
from flask import Flask

from .config import Config


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    @app.get("/salud")
    def salud():
        """Comprobación rápida de que el contenedor está en marcha."""
        return {"estado": "ok", "servicio": "LeakedCheck"}

    return app
