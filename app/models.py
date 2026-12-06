"""Modelo de datos de LeakedCheck (tablas de PostgreSQL).

Corresponde a las entidades de datos de la Ficha de Proyecto:
administradores, dominios, correos monitorizados y exposiciones (brechas detectadas),
más el historial de cambios de estado de cada exposición.
"""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def ahora():
    return datetime.now(timezone.utc)


class Administrador(db.Model):
    """Usuario con acceso al panel web."""
    __tablename__ = "administradores"

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    creado = db.Column(db.DateTime(timezone=True), default=ahora)

    def set_password(self, password):
        # La contraseña nunca se guarda en claro, solo su hash
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Dominio(db.Model):
    """Dominio corporativo de la pyme (p. ej. empresa.com). RF-01."""
    __tablename__ = "dominios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(255), unique=True, nullable=False)
    creado = db.Column(db.DateTime(timezone=True), default=ahora)

    correos = db.relationship("Correo", back_populates="dominio",
                              cascade="all, delete-orphan", order_by="Correo.direccion")


class Correo(db.Model):
    """Cuenta de correo corporativa monitorizada. RF-01."""
    __tablename__ = "correos"

    id = db.Column(db.Integer, primary_key=True)
    direccion = db.Column(db.String(320), unique=True, nullable=False)
    dominio_id = db.Column(db.Integer, db.ForeignKey("dominios.id"), nullable=False)
    creado = db.Column(db.DateTime(timezone=True), default=ahora)
    ultima_consulta = db.Column(db.DateTime(timezone=True))

    dominio = db.relationship("Dominio", back_populates="correos")
    exposiciones = db.relationship("Exposicion", back_populates="correo",
                                   cascade="all, delete-orphan")


class Exposicion(db.Model):
    """Aparición de un correo en una brecha de datos. RF-04.

    La restricción única (correo, brecha) garantiza que una misma brecha
    no se registra (ni se alerta) dos veces para el mismo correo.
    """
    __tablename__ = "exposiciones"
    __table_args__ = (db.UniqueConstraint("correo_id", "brecha", name="uq_correo_brecha"),)

    ESTADOS = ("pendiente", "en_curso", "resuelta")

    id = db.Column(db.Integer, primary_key=True)
    correo_id = db.Column(db.Integer, db.ForeignKey("correos.id"), nullable=False)
    brecha = db.Column(db.String(255), nullable=False)
    fecha_brecha = db.Column(db.Date)
    datos_expuestos = db.Column(db.Text, nullable=False, default="")
    severidad = db.Column(db.String(10), nullable=False)          # alta / media / baja
    detectada = db.Column(db.DateTime(timezone=True), default=ahora)
    estado = db.Column(db.String(20), nullable=False, default="pendiente")
    alertada = db.Column(db.Boolean, nullable=False, default=False)  # se usa en el incremento 2

    correo = db.relationship("Correo", back_populates="exposiciones")
    historial = db.relationship("HistorialEstado", back_populates="exposicion",
                                cascade="all, delete-orphan",
                                order_by="HistorialEstado.fecha.desc()")


class HistorialEstado(db.Model):
    """Registro de cada cambio de estado de una exposición (RF-06).

    Permite auditar quién cambió el estado de una incidencia, cuándo y por qué.
    """
    __tablename__ = "historial_estados"

    id = db.Column(db.Integer, primary_key=True)
    exposicion_id = db.Column(db.Integer, db.ForeignKey("exposiciones.id"), nullable=False)
    estado_anterior = db.Column(db.String(20), nullable=False)
    estado_nuevo = db.Column(db.String(20), nullable=False)
    comentario = db.Column(db.Text, nullable=False, default="")
    administrador = db.Column(db.String(80), nullable=False)
    fecha = db.Column(db.DateTime(timezone=True), default=ahora)

    exposicion = db.relationship("Exposicion", back_populates="historial")
