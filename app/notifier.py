"""Envío de alertas por correo electrónico (RF-05).

Se envía un único correo por consulta con todas las exposiciones pendientes de
alertar, ordenadas por severidad. Si el servidor SMTP falla, las exposiciones
siguen marcadas como no alertadas y se reintenta en la siguiente consulta,
de modo que ninguna alerta se pierde.
"""
import logging
import smtplib
from email.message import EmailMessage
from html import escape

from flask import current_app

from .models import Exposicion, db

log = logging.getLogger(__name__)
ORDEN_SEVERIDAD = {"alta": 0, "media": 1, "baja": 2}
COLOR_SEVERIDAD = {"alta": "#b3261e", "media": "#c46a00", "baja": "#6b7a8f"}
RECOMENDACIONES = [
    "Cambiar la contraseña de la cuenta afectada y de cualquier otro servicio donde se reutilice.",
    "Activar la verificación en dos pasos (doble factor) en la cuenta.",
    "Revisar los accesos recientes a la cuenta en busca de actividad sospechosa.",
    "Actualizar el estado de la incidencia en el panel de LeakedCheck una vez resuelta.",
]


def _construir_mensaje(exposiciones, cfg):
    exposiciones = sorted(exposiciones, key=lambda e: (ORDEN_SEVERIDAD.get(e.severidad, 9), e.correo.direccion))
    total = len(exposiciones)
    altas = sum(1 for e in exposiciones if e.severidad == "alta")

    asunto = f"[LeakedCheck] {total} nueva(s) exposición(es) de credenciales detectada(s)"
    if altas:
        asunto += f" · {altas} de severidad ALTA"

    # Versión en texto plano
    lineas = [f"LeakedCheck ha detectado {total} nueva(s) exposición(es) de correos corporativos en filtraciones de datos.", ""]
    for e in exposiciones:
        fecha = e.fecha_brecha.strftime("%d/%m/%Y") if e.fecha_brecha else "desconocida"
        lineas.append(f"- [{e.severidad.upper()}] {e.correo.direccion} - {e.brecha} ({fecha}). Datos expuestos: {e.datos_expuestos}")
    lineas += ["", "Acciones recomendadas:"] + [f"  * {r}" for r in RECOMENDACIONES]
    lineas += ["", f"Panel de LeakedCheck: {cfg['PANEL_URL']}/exposiciones"]

    # Versión HTML
    filas = "".join(
        f"<tr><td style='padding:6px;border-bottom:1px solid #ddd'>{escape(e.correo.direccion)}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd'>{escape(e.brecha)}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd'>{e.fecha_brecha.strftime('%d/%m/%Y') if e.fecha_brecha else '—'}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd'>{escape(e.datos_expuestos)}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd'><span style='background:{COLOR_SEVERIDAD.get(e.severidad, '#666')};"
        f"color:#fff;border-radius:10px;padding:2px 8px;font-weight:bold'>{escape(e.severidad)}</span></td></tr>"
        for e in exposiciones
    )
    recomendaciones = "".join(f"<li>{escape(r)}</li>" for r in RECOMENDACIONES)
    html = f"""<html><body style="font-family:Arial,sans-serif;color:#1d2433">
<h2 style="color:#1f4e8c">🔒 LeakedCheck: nuevas exposiciones detectadas</h2>
<p>Se han detectado <strong>{total}</strong> nueva(s) exposición(es) de correos corporativos en filtraciones de datos.</p>
<table style="border-collapse:collapse;width:100%">
<tr style="background:#eef2f7"><th align="left" style="padding:6px">Correo</th><th align="left" style="padding:6px">Brecha</th>
<th align="left" style="padding:6px">Fecha</th><th align="left" style="padding:6px">Datos expuestos</th><th align="left" style="padding:6px">Severidad</th></tr>
{filas}
</table>
<h3>Acciones recomendadas</h3>
<ul>{recomendaciones}</ul>
<p><a href="{escape(cfg['PANEL_URL'])}/exposiciones">Abrir el panel de LeakedCheck</a></p>
</body></html>"""

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = cfg["ALERT_FROM"]
    msg["To"] = cfg["ALERT_TO"]
    msg.set_content("\n".join(lineas))
    msg.add_alternative(html, subtype="html")
    return msg


def _enviar(msg, cfg):
    with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=15) as smtp:
        if cfg["SMTP_STARTTLS"]:
            smtp.starttls()
        if cfg["SMTP_USER"]:
            smtp.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
        smtp.send_message(msg)


def enviar_alertas_pendientes():
    """Envía en un único correo todas las exposiciones aún no alertadas.

    Devuelve el número de exposiciones alertadas, o None si el envío ha fallado
    (en ese caso quedan pendientes para la siguiente consulta).
    """
    pendientes = Exposicion.query.filter_by(alertada=False).all()
    if not pendientes:
        return 0
    cfg = current_app.config
    try:
        _enviar(_construir_mensaje(pendientes, cfg), cfg)
    except (smtplib.SMTPException, OSError):
        log.exception("No se ha podido enviar la alerta; se reintentará en la siguiente consulta")
        return None
    for e in pendientes:
        e.alertada = True
    db.session.commit()
    log.info("Alerta enviada a %s con %d exposición(es)", cfg["ALERT_TO"], len(pendientes))
    return len(pendientes)
