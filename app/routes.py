"""Páginas del panel web de LeakedCheck."""
import re
from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func

from .models import Administrador, Correo, Dominio, Exposicion, HistorialEstado, db
from .notifier import RECOMENDACIONES
from .scanner import consultar_correos, consultar_todos

web = Blueprint("web", __name__)

RE_DOMINIO = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
RE_LOCAL = re.compile(r"^[a-z0-9._%+-]{1,64}$")


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("web.login", siguiente=request.path))
        return vista(*args, **kwargs)
    return envoltura


# --- Acceso -----------------------------------------------------------------
@web.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        admin = Administrador.query.filter_by(usuario=request.form.get("usuario", "")).first()
        if admin and admin.check_password(request.form.get("password", "")):
            session.clear()
            session["admin_id"] = admin.id
            session["admin_usuario"] = admin.usuario
            siguiente = request.args.get("siguiente", "")
            return redirect(siguiente if siguiente.startswith("/") and not siguiente.startswith("//")
                            else url_for("web.panel"))
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html")


@web.post("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "ok")
    return redirect(url_for("web.login"))


# --- Panel de inicio (RF-06) ------------------------------------------------
@web.get("/")
@login_requerido
def panel():
    """Resumen centralizado del estado de la monitorización."""
    por_estado = dict(db.session.query(Exposicion.estado, func.count()).group_by(Exposicion.estado).all())
    abiertas = Exposicion.query.filter(Exposicion.estado != "resuelta")
    resumen = {
        "dominios": Dominio.query.count(),
        "correos": Correo.query.count(),
        "correos_expuestos": db.session.query(func.count(func.distinct(Exposicion.correo_id)))
                               .filter(Exposicion.estado != "resuelta").scalar(),
        "abiertas": abiertas.count(),
        "altas_abiertas": abiertas.filter(Exposicion.severidad == "alta").count(),
        "pendientes": por_estado.get("pendiente", 0),
        "en_curso": por_estado.get("en_curso", 0),
        "resueltas": por_estado.get("resuelta", 0),
        "ultima_consulta": db.session.query(func.max(Correo.ultima_consulta)).scalar(),
    }
    ultimas = Exposicion.query.order_by(Exposicion.detectada.desc(), Exposicion.id.desc()).limit(5).all()
    return render_template("panel.html", r=resumen, ultimas=ultimas)


# --- Dominios (RF-01) -------------------------------------------------------
@web.get("/dominios")
@login_requerido
def dominios():
    return render_template("dominios.html", dominios=Dominio.query.order_by(Dominio.nombre).all())


@web.post("/dominios")
@login_requerido
def crear_dominio():
    nombre = request.form.get("nombre", "").strip().lower()
    if not RE_DOMINIO.match(nombre):
        flash(f"«{nombre}» no es un dominio válido (ejemplo: empresa.com).", "error")
    elif Dominio.query.filter_by(nombre=nombre).first():
        flash(f"El dominio {nombre} ya está registrado.", "error")
    else:
        db.session.add(Dominio(nombre=nombre))
        db.session.commit()
        flash(f"Dominio {nombre} registrado.", "ok")
    return redirect(url_for("web.dominios"))


@web.get("/dominios/<int:dominio_id>")
@login_requerido
def ver_dominio(dominio_id):
    return render_template("dominio.html", dominio=db.get_or_404(Dominio, dominio_id))


@web.post("/dominios/<int:dominio_id>/eliminar")
@login_requerido
def eliminar_dominio(dominio_id):
    dominio = db.get_or_404(Dominio, dominio_id)
    db.session.delete(dominio)
    db.session.commit()
    flash(f"Dominio {dominio.nombre} eliminado junto con sus correos.", "ok")
    return redirect(url_for("web.dominios"))


# --- Correos (RF-01) --------------------------------------------------------
@web.post("/dominios/<int:dominio_id>/correos")
@login_requerido
def crear_correos(dominio_id):
    """Añade uno o varios correos (uno por línea) al dominio."""
    dominio = db.get_or_404(Dominio, dominio_id)
    anadidos, rechazados = 0, []
    for linea in request.form.get("correos", "").splitlines():
        direccion = linea.strip().lower()
        if not direccion:
            continue
        local, _, dom = direccion.partition("@")
        if dom != dominio.nombre or not RE_LOCAL.match(local):
            rechazados.append(direccion)
        elif not Correo.query.filter_by(direccion=direccion).first():
            db.session.add(Correo(direccion=direccion, dominio=dominio))
            anadidos += 1
    db.session.commit()
    if anadidos:
        flash(f"{anadidos} correo(s) añadido(s).", "ok")
    if rechazados:
        flash(f"Correos rechazados (formato no válido o de otro dominio): {', '.join(rechazados)}", "error")
    return redirect(url_for("web.ver_dominio", dominio_id=dominio.id))


@web.post("/correos/<int:correo_id>/eliminar")
@login_requerido
def eliminar_correo(correo_id):
    correo = db.get_or_404(Correo, correo_id)
    dominio_id = correo.dominio_id
    db.session.delete(correo)
    db.session.commit()
    flash(f"Correo {correo.direccion} eliminado.", "ok")
    return redirect(url_for("web.ver_dominio", dominio_id=dominio_id))


# --- Consultas bajo demanda (RF-03) -----------------------------------------
@web.post("/correos/<int:correo_id>/consultar")
@login_requerido
def consultar_correo(correo_id):
    correo = db.get_or_404(Correo, correo_id)
    flash(consultar_correos([correo]).resumen(), "ok")
    return redirect(url_for("web.ver_dominio", dominio_id=correo.dominio_id))


@web.post("/dominios/<int:dominio_id>/consultar")
@login_requerido
def consultar_dominio(dominio_id):
    dominio = db.get_or_404(Dominio, dominio_id)
    flash(consultar_correos(list(dominio.correos)).resumen(), "ok")
    return redirect(url_for("web.ver_dominio", dominio_id=dominio.id))


@web.post("/consultar")
@login_requerido
def consultar_todo():
    flash(consultar_todos().resumen(), "ok")
    return redirect(request.referrer or url_for("web.exposiciones"))


# --- Exposiciones (RF-04) ---------------------------------------------------
@web.get("/exposiciones")
@login_requerido
def exposiciones():
    """Historial de exposiciones con filtros por estado, severidad, dominio y correo."""
    filtros = {k: request.args.get(k, "").strip() for k in ("estado", "severidad", "dominio", "q")}
    consulta = Exposicion.query.join(Correo)
    if filtros["estado"] == "abiertas":
        consulta = consulta.filter(Exposicion.estado != "resuelta")
    elif filtros["estado"] in Exposicion.ESTADOS:
        consulta = consulta.filter(Exposicion.estado == filtros["estado"])
    if filtros["severidad"] in ("alta", "media", "baja"):
        consulta = consulta.filter(Exposicion.severidad == filtros["severidad"])
    if filtros["dominio"].isdigit():
        consulta = consulta.filter(Correo.dominio_id == int(filtros["dominio"]))
    if filtros["q"]:
        consulta = consulta.filter(Correo.direccion.ilike(f"%{filtros['q']}%"))
    lista = consulta.order_by(Exposicion.detectada.desc(), Exposicion.id.desc()).all()
    return render_template("exposiciones.html", exposiciones=lista, filtros=filtros,
                           dominios=Dominio.query.order_by(Dominio.nombre).all())


# --- Gestión de incidencias (RF-06) -----------------------------------------
NOMBRE_ESTADO = {"pendiente": "Pendiente", "en_curso": "En curso", "resuelta": "Resuelta"}


@web.get("/exposiciones/<int:exposicion_id>")
@login_requerido
def ver_exposicion(exposicion_id):
    return render_template("exposicion.html", e=db.get_or_404(Exposicion, exposicion_id),
                           estados=NOMBRE_ESTADO, recomendaciones=RECOMENDACIONES)


@web.post("/exposiciones/<int:exposicion_id>/estado")
@login_requerido
def cambiar_estado(exposicion_id):
    """Cambia el estado de una incidencia y lo registra en el historial."""
    exp = db.get_or_404(Exposicion, exposicion_id)
    nuevo = request.form.get("estado", "")
    comentario = request.form.get("comentario", "").strip()[:500]
    if nuevo not in Exposicion.ESTADOS:
        flash("Estado no válido.", "error")
    elif nuevo == exp.estado and not comentario:
        flash("La incidencia ya estaba en ese estado; no se ha registrado ningún cambio.", "error")
    else:
        db.session.add(HistorialEstado(exposicion=exp, estado_anterior=exp.estado, estado_nuevo=nuevo,
                                       comentario=comentario, administrador=session.get("admin_usuario", "?")))
        exp.estado = nuevo
        db.session.commit()
        flash(f"Incidencia actualizada a «{NOMBRE_ESTADO[nuevo]}».", "ok")
    return redirect(url_for("web.ver_exposicion", exposicion_id=exp.id))
