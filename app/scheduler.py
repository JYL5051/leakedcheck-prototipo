"""Planificador de la consulta diaria automática (RF-02)."""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .scanner import consultar_todos

log = logging.getLogger(__name__)
_scheduler = None


def iniciar(app):
    """Programa la consulta de todos los correos una vez al día a la hora SCAN_HOUR."""
    global _scheduler
    if _scheduler is not None:
        return

    def tarea_diaria():
        with app.app_context():
            resultado = consultar_todos()
            log.info("Consulta diaria completada. %s", resultado.resumen())

    _scheduler = BackgroundScheduler(timezone=app.config["TIMEZONE"])
    _scheduler.add_job(tarea_diaria, CronTrigger(hour=app.config["SCAN_HOUR"], minute=0),
                       id="consulta_diaria", replace_existing=True)
    _scheduler.start()


def proxima_ejecucion():
    job = _scheduler.get_job("consulta_diaria") if _scheduler else None
    return job.next_run_time if job else None
