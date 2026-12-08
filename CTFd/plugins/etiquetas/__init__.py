"""
Etiquetas: una pagina del panel para estandarizar las etiquetas de los desafios
y un autocompletado en la edicion de cada desafio.

Las metricas agrupan los desafios por etiqueta ("tema: contraseñas",
"habilidad: observación"). Dos desafios con la misma etiqueta comparten
estadisticas, vengan del banco, del script de carga (ctfcli) o se hayan creado a
mano. Esta pagina sirve para que todos usen las mismas: muestra la lista
estandar, las etiquetas en uso, las variantes que se escribieron distinto y
permite asignar una etiqueta a varios desafios a la vez.
"""
import json

from flask import Blueprint, jsonify, redirect, render_template, request, url_for

from CTFd.models import Challenges, Tags, db
from CTFd.plugins import (
    register_admin_plugin_menu_bar,
    register_admin_plugin_script,
    register_plugin_assets_directory,
)
from CTFd.plugins.banco_desafios.banco import (
    LARGO_ETIQUETA,
    clave_grupo,
    separar_etiqueta,
)
from CTFd.utils import get_config, set_config
from CTFd.utils.decorators import admin_or_author

CLAVE_CONFIG = "etiquetas_estandar"

# Lista estandar inicial: la taxonomia propuesta en la tesis. Se puede editar
# desde la pagina.
ESTANDAR = [
    "nivel: introductorio",
    "nivel: fácil",
    "nivel: medio",
    "nivel: avanzado",
    "tema: dinámica ctf",
    "tema: contraseñas",
    "tema: huella digital",
    "tema: geolocalización",
    "tema: búsqueda en fuentes abiertas",
    "tema: suplantación de dominios",
    "tema: mensajes fraudulentos",
    "tema: manipulación psicológica",
    "tema: seguridad física",
    "tema: codificación y hash",
    "tema: cifrado clásico",
    "tema: esteganografía",
    "cia: confidencialidad",
    "cia: integridad",
    "cia: disponibilidad",
    "habilidad: observación",
    "habilidad: búsqueda de información",
    "habilidad: análisis crítico",
    "habilidad: razonamiento lógico",
    "habilidad: decodificación",
    "habilidad: uso de herramientas",
    "origen: tesis",
    "origen: repositorio base",
    "origen: docente",
]

etiquetas = Blueprint("etiquetas", __name__, template_folder="templates")


def limpiar(valor):
    """Saca espacios de mas y deja "clave: valor" con un espacio despues de los dos puntos."""
    texto = " ".join(str(valor or "").split())
    clave, resto = separar_etiqueta(texto)
    if clave and ":" in texto:
        original = texto.split(":", 1)[0].strip()
        return "{}: {}".format(original, resto)[:LARGO_ETIQUETA]
    return texto[:LARGO_ETIQUETA]


def leer_estandar():
    try:
        lista = json.loads(get_config(CLAVE_CONFIG) or "null")
    except (TypeError, ValueError):
        lista = None
    if not isinstance(lista, list):
        return list(ESTANDAR)
    return [str(e) for e in lista if str(e).strip()]


def en_uso():
    """
    Etiquetas en uso agrupadas por su forma normalizada. Devuelve una lista de
    grupos con la forma mas usada, las variantes, la cantidad de desafios y los
    desafios.
    """
    nombres = {
        c.id: c.name for c in Challenges.query.with_entities(Challenges.id, Challenges.name)
    }
    grupos = {}
    for t in Tags.query.with_entities(Tags.challenge_id, Tags.value):
        g = grupos.setdefault(
            clave_grupo(t.value), {"variantes": {}, "desafios": {}}
        )
        g["variantes"][t.value] = g["variantes"].get(t.value, 0) + 1
        g["desafios"][t.challenge_id] = nombres.get(t.challenge_id, "")
    estandar = {clave_grupo(e): e for e in leer_estandar()}
    salida = []
    for clave, g in grupos.items():
        variantes = sorted(g["variantes"].items(), key=lambda v: (-v[1], v[0]))
        salida.append(
            {
                "grupo": clave,
                "valor": estandar.get(clave, variantes[0][0]),
                "clave": separar_etiqueta(variantes[0][0])[0],
                "variantes": [v for v, _n in variantes],
                "n": len(g["desafios"]),
                "desafios": sorted(g["desafios"].values()),
                "estandar": clave in estandar,
            }
        )
    salida.sort(key=lambda g: (g["clave"] == "", g["clave"], -g["n"], g["valor"]))
    return salida


@etiquetas.route("/admin/etiquetas", methods=["GET"])
@admin_or_author
def vista():
    usadas = en_uso()
    con_etiqueta = {
        t.challenge_id for t in Tags.query.with_entities(Tags.challenge_id)
    }
    claves_por_desafio = {}
    for t in Tags.query.with_entities(Tags.challenge_id, Tags.value):
        claves_por_desafio.setdefault(t.challenge_id, set()).add(
            separar_etiqueta(t.value)[0]
        )
    desafios = [
        {
            "id": c.id,
            "nombre": c.name,
            "categoria": c.category,
            "faltan": [
                k
                for k in ("nivel", "tema", "cia", "habilidad")
                if k not in claves_por_desafio.get(c.id, set())
            ],
        }
        for c in Challenges.query.order_by(Challenges.category, Challenges.name)
    ]
    return render_template(
        "etiquetas/etiquetas.html",
        usadas=usadas,
        estandar=leer_estandar(),
        desafios=desafios,
        sin_etiquetas=len(desafios) - len(con_etiqueta),
        mensaje=request.args.get("m"),
    )


@etiquetas.route("/admin/etiquetas/sugerencias", methods=["GET"])
@admin_or_author
def sugerencias():
    """Para el autocompletado: primero la lista estandar, despues las que se usan."""
    usadas = en_uso()
    estandar = leer_estandar()
    vistos = {clave_grupo(e) for e in estandar}
    resto = [g["valor"] for g in usadas if g["grupo"] not in vistos]
    cantidad = {g["grupo"]: g["n"] for g in usadas}
    return jsonify(
        {
            "estandar": [
                {"valor": e, "n": cantidad.get(clave_grupo(e), 0)} for e in estandar
            ],
            "otras": [{"valor": v, "n": cantidad[clave_grupo(v)]} for v in resto],
        }
    )


@etiquetas.route("/admin/etiquetas/estandar", methods=["POST"])
@admin_or_author
def guardar_estandar():
    lista, vistos = [], set()
    for linea in request.form.get("estandar", "").splitlines():
        valor = limpiar(linea)
        if valor and clave_grupo(valor) not in vistos:
            vistos.add(clave_grupo(valor))
            lista.append(valor)
    set_config(CLAVE_CONFIG, json.dumps(lista, ensure_ascii=False))
    return redirect(url_for("etiquetas.vista", m="estandar"))


def asignar_etiqueta(valor, ids):
    """Agrega la etiqueta a los desafios que no la tienen (sin importar tildes). Devuelve cuantos cambiaron."""
    valor = limpiar(valor)
    if not valor:
        return 0
    grupo = clave_grupo(valor)
    tienen = {
        t.challenge_id
        for t in Tags.query.with_entities(Tags.challenge_id, Tags.value)
        if clave_grupo(t.value) == grupo
    }
    existentes = {
        c.id for c in Challenges.query.filter(Challenges.id.in_(ids)).with_entities(Challenges.id)
    }
    nuevos = [i for i in ids if i in existentes and i not in tienen]
    for i in nuevos:
        db.session.add(Tags(challenge_id=i, value=valor))
    db.session.commit()
    return len(nuevos)


@etiquetas.route("/admin/etiquetas/asignar", methods=["POST"])
@admin_or_author
def asignar():
    ids = []
    for i in request.form.getlist("desafio"):
        try:
            ids.append(int(i))
        except ValueError:
            continue
    n = asignar_etiqueta(request.form.get("valor", ""), ids)
    return redirect(url_for("etiquetas.vista", m="asignada", n=n))


def unificar_grupo(grupo, valor):
    """
    Reemplaza todas las variantes de un grupo (por ejemplo "nivel:facil" y
    "Nivel: Fácil") por un unico valor. Si un desafio queda con la etiqueta
    repetida, se deja una sola. Devuelve cuantas etiquetas cambio.
    """
    valor = limpiar(valor)
    if not valor or clave_grupo(valor) != grupo:
        return 0
    cambios, vistos = 0, set()
    for t in Tags.query.order_by(Tags.id).all():
        if clave_grupo(t.value) != grupo:
            continue
        if t.challenge_id in vistos:
            db.session.delete(t)
            cambios += 1
            continue
        vistos.add(t.challenge_id)
        if t.value != valor:
            t.value = valor
            cambios += 1
    db.session.commit()
    return cambios


@etiquetas.route("/admin/etiquetas/unificar", methods=["POST"])
@admin_or_author
def unificar():
    n = unificar_grupo(request.form.get("grupo", ""), request.form.get("valor", ""))
    return redirect(url_for("etiquetas.vista", m="unificada", n=n))


@etiquetas.route("/admin/etiquetas/quitar", methods=["POST"])
@admin_or_author
def quitar():
    """Quita una etiqueta (con todas sus variantes) de todos los desafios."""
    grupo = request.form.get("grupo", "")
    n = 0
    for t in Tags.query.all():
        if grupo and clave_grupo(t.value) == grupo:
            db.session.delete(t)
            n += 1
    db.session.commit()
    return redirect(url_for("etiquetas.vista", m="quitada", n=n))


def load(app):
    app.register_blueprint(etiquetas)
    register_plugin_assets_directory(app, base_path="/plugins/etiquetas/assets/")
    register_admin_plugin_script("/plugins/etiquetas/assets/etiquetas.js")
    register_admin_plugin_menu_bar(title="Etiquetas", route="/admin/etiquetas")
