"""Lógica de la consulta de correos (diagrama de flujo de datos).

Para cada correo: consulta a HIBP -> si hay límite de tasa (429), espera y
reintenta -> por cada brecha, si no estaba registrada para ese correo, se
registra como nueva exposición (RF-04). Al terminar, se envía la alerta
por correo con las exposiciones nuevas (RF-05).
"""
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from flask import current_app

from .hibp import HIBPClient, RateLimitError, calcular_severidad
from .models import Correo, Exposicion, db
from .notifier import enviar_alertas_pendientes

log = logging.getLogger(__name__)
MAX_REINTENTOS = 5


@dataclass
class ResultadoConsulta:
    consultados: int = 0
    nuevas: int = 0
    ya_registradas: int = 0
    reintentos: int = 0
    errores: int = 0
    alertas_enviadas: int = 0
    alerta_fallida: bool = False

    def resumen(self):
        texto = (f"{self.consultados} correo(s) consultado(s): {self.nuevas} exposición(es) nueva(s), "
                 f"{self.ya_registradas} ya registrada(s), {self.reintentos} reintento(s) por límite de tasa, "
                 f"{self.errores} error(es).")
        if self.alerta_fallida:
            texto += " No se ha podido enviar la alerta por correo; se reintentará en la próxima consulta."
        elif self.alertas_enviadas:
            texto += f" Alerta enviada por correo con {self.alertas_enviadas} exposición(es)."
        return texto


def crear_cliente():
    cfg = current_app.config
    return HIBPClient(cfg["HIBP_MODE"], cfg["HIBP_API_KEY"], cfg["HIBP_MOCK_RATE_LIMIT"])


def _consultar_con_reintentos(cliente, direccion, resultado):
    """Consulta HIBP; ante un 429 espera lo indicado y reintenta."""
    for intento in range(MAX_REINTENTOS + 1):
        try:
            return cliente.consultar(direccion)
        except RateLimitError as e:
            if intento == MAX_REINTENTOS:
                raise
            resultado.reintentos += 1
            log.warning("Límite de tasa al consultar %s; reintento en %s s", direccion, e.retry_after)
            time.sleep(e.retry_after)


def consultar_correo(correo, cliente, resultado):
    """Consulta un correo y registra solo las brechas nuevas. Devuelve las exposiciones nuevas."""
    brechas = _consultar_con_reintentos(cliente, correo.direccion, resultado)
    correo.ultima_consulta = datetime.now(timezone.utc)

    registradas = {e.brecha for e in correo.exposiciones}
    nuevas = []
    for b in brechas:
        if b.nombre in registradas:           # ¿brecha ya registrada? -> no se repite
            resultado.ya_registradas += 1
            continue
        exp = Exposicion(correo=correo, brecha=b.nombre, fecha_brecha=b.fecha,
                         datos_expuestos=", ".join(b.datos),
                         severidad=calcular_severidad(b.datos))
        db.session.add(exp)
        registradas.add(b.nombre)
        nuevas.append(exp)
        resultado.nuevas += 1
    db.session.commit()
    return nuevas


def consultar_correos(correos):
    """Consulta una lista de correos (consulta bajo demanda, RF-03)."""
    cliente = crear_cliente()
    resultado = ResultadoConsulta()
    for correo in correos:
        try:
            consultar_correo(correo, cliente, resultado)
            resultado.consultados += 1
        except Exception:                      # un fallo en un correo no detiene el resto
            db.session.rollback()
            resultado.errores += 1
            log.exception("Error al consultar %s", correo.direccion)

    # Alerta por correo con las exposiciones nuevas y las que quedaron pendientes (RF-05)
    enviadas = enviar_alertas_pendientes()
    if enviadas is None:
        resultado.alerta_fallida = True
    else:
        resultado.alertas_enviadas = enviadas
    return resultado


def consultar_todos():
    """Consulta todos los correos monitorizados (consulta diaria, RF-02)."""
    return consultar_correos(Correo.query.order_by(Correo.id).all())
