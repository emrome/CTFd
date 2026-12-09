"""
Metricas de aprendizaje: una pagina del panel de administracion que muestra,
para cada desafio de la competencia, como les fue a los equipos (acceso,
resolucion, intentos incorrectos, pistas, tiempos y dificultad observada),
agrupado por nivel, categoria y la metadata pedagogica del banco de desafios.

Solo lee lo que CTFd ya guarda. Lo unico que escribe son los umbrales de
"Para revisar", en la configuracion de la competencia.
"""
import json

from flask import Blueprint, redirect, render_template, request, url_for

from CTFd.plugins import register_admin_plugin_menu_bar
from CTFd.plugins.metricas.calculo import (
    CLAVE_CONFIG,
    UMBRALES,
    _banco,
    datos_competencia,
    leer_umbrales,
    validar_umbrales,
)
from CTFd.utils import set_config
from CTFd.utils.decorators import admin_or_author

metricas = Blueprint("metricas", __name__, template_folder="templates")


def _completables():
    """Desafios de la instancia a los que el banco les puede agregar etiquetas."""
    try:
        from CTFd.plugins.banco_desafios.importar import etiquetas_para_completar
    except ImportError:
        return []
    banco = _banco()
    if not banco:
        return []
    return [
        {"nombre": c.name, "etiquetas": faltan}
        for c, _d, faltan in etiquetas_para_completar(banco)
    ]


def _render(valores, error=None, status=200):
    return (
        render_template(
            "metricas/metricas.html",
            datos=datos_competencia(),
            umbrales=leer_umbrales(),
            valores=valores,
            guardado=request.args.get("guardado") == "1",
            completadas=request.args.get("completadas"),
            completables=_completables(),
            error=error,
        ),
        status,
    )


@metricas.route("/admin/metricas", methods=["GET"])
@admin_or_author
def vista():
    return _render(leer_umbrales())


@metricas.route("/admin/metricas/etiquetas", methods=["POST"])
@admin_or_author
def completar():
    """Agrega a los desafios las etiquetas del banco que les faltan."""
    try:
        from CTFd.plugins.banco_desafios.importar import completar_etiquetas
    except ImportError:
        return redirect(url_for("metricas.vista"))
    cambiados = completar_etiquetas(_banco())
    return redirect(url_for("metricas.vista", completadas=len(cambiados)))


@metricas.route("/admin/metricas/umbrales", methods=["POST"])
@admin_or_author
def guardar_umbrales():
    umbrales, error = validar_umbrales(request.form)
    if error:
        # El formulario vuelve con lo que se escribio, para corregirlo
        return _render(
            {clave: request.form.get(clave, "") for clave in UMBRALES}, error, 400
        )
    set_config(CLAVE_CONFIG, json.dumps(umbrales))
    return redirect(url_for("metricas.vista", guardado=1))


def load(app):
    app.register_blueprint(metricas)
    register_admin_plugin_menu_bar(title="Métricas", route="/admin/metricas")
