"""
Calculo de las metricas de aprendizaje a partir de lo que CTFd ya guarda:
envios, pistas desbloqueadas, requisitos de los desafios y fechas de la competencia.

Devuelve un diccionario listo para la vista, que hace el resto del calculo
(filtros, tasas, dificultad observada) en el navegador.
"""
import datetime
import difflib
import json
import re
import unicodedata
from collections import Counter, defaultdict

from CTFd.models import (
    Challenges,
    Flags,
    Hints,
    Submissions,
    Tags,
    Teams,
    Unlocks,
    Users,
    db,
)
from CTFd.utils import get_config
from CTFd.utils.modes import TEAMS_MODE

NOMBRES_NIVEL = {
    "introductorio": "Introductorio",
    "facil": "Fácil",
    "medio": "Medio",
    "avanzado": "Avanzado",
}

UMBRALES = {"uTasa": 30, "uInc": 15, "uFacil": 80, "uMedio": 50, "uMin": 3}
LIMITES = {
    "uTasa": (0, 100),
    "uInc": (0, 999),
    "uFacil": (1, 100),
    "uMedio": (0, 99),
    "uMin": (1, 99),
}
CLAVE_CONFIG = "metricas_umbrales"


def leer_umbrales():
    umbrales = dict(UMBRALES)
    try:
        guardados = json.loads(get_config(CLAVE_CONFIG) or "{}")
    except (TypeError, ValueError):
        guardados = {}
    if isinstance(guardados, dict):
        for clave, (minimo, maximo) in LIMITES.items():
            valor = guardados.get(clave)
            if isinstance(valor, (int, float)) and not isinstance(valor, bool):
                umbrales[clave] = int(min(maximo, max(minimo, valor)))
    if umbrales["uFacil"] <= umbrales["uMedio"]:
        umbrales["uFacil"], umbrales["uMedio"] = UMBRALES["uFacil"], UMBRALES["uMedio"]
    return umbrales


def validar_umbrales(form):
    """Devuelve (umbrales, error). Solo acepta enteros dentro de los limites."""
    umbrales = {}
    for clave, (minimo, maximo) in LIMITES.items():
        try:
            valor = int(form.get(clave, ""))
        except (TypeError, ValueError):
            return None, "Los umbrales tienen que ser números enteros."
        if not minimo <= valor <= maximo:
            return None, "Hay un umbral fuera de rango."
        umbrales[clave] = valor
    if umbrales["uFacil"] <= umbrales["uMedio"]:
        return None, "El umbral de Fácil tiene que ser mayor que el de Medio."
    return umbrales, None


LEET = str.maketrans("3140@5", "eiaoas")


def _nucleo(texto):
    """La respuesta sin flag{...}, tildes, mayusculas, espacios, guiones ni guiones bajos."""
    texto = re.sub(r"^\s*flag\s*\{|\}\s*$", "", str(texto or "").strip(), flags=re.I)
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[\s_\-{}]+", "", texto.lower())


def casi_correcta(respuesta, flags_estaticas):
    """
    True si un envio incorrecto es casi la flag: la misma salvo formato
    (mayusculas, espacios, guiones, flag{}), la misma sin numeros en lugar de
    letras, parecida en un 70 % o mas, o una parte de ella. Solo se puede saber
    con flags estaticas; con regex devuelve False.
    """
    a = _nucleo(respuesta)
    if not a:
        return False
    for flag in flags_estaticas:
        b = _nucleo(flag)
        if not b:
            continue
        if a == b or a.translate(LEET) == b.translate(LEET):
            return True
        if len(a) >= 4 and (a in b or b in a):
            return True
        if difflib.SequenceMatcher(None, a, b).ratio() >= 0.7:
            return True
    return False


def _fecha_config(clave):
    valor = get_config(clave)
    try:
        if not valor:
            return None
        fecha = datetime.datetime.fromtimestamp(int(valor), datetime.timezone.utc)
        return fecha.replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


def _banco():
    """Desafios del banco, si el plugin del banco esta instalado."""
    try:
        from flask import current_app

        from CTFd.plugins.banco_desafios.banco import cargar_banco, directorio_banco
    except ImportError:
        return []
    return [d for d in cargar_banco(directorio_banco(current_app)) if d.nombre]


def _nivel(tags):
    try:
        from CTFd.plugins.banco_desafios.banco import nivel_desde_tags
    except ImportError:
        return None
    return NOMBRES_NIVEL.get(nivel_desde_tags(tags))


def _canonicos():
    """
    Forma estandar de cada valor de etiqueta, segun la lista de la pagina
    Etiquetas. Asi "habilidad: Evaluacion de informacion" y "habilidad:
    evaluación de información" caen en el mismo grupo y se muestran igual.
    """
    try:
        from CTFd.plugins.banco_desafios.banco import clave_grupo, separar_etiqueta
        from CTFd.plugins.etiquetas import leer_estandar
    except ImportError:
        return {}
    canon = {}
    for etiqueta in leer_estandar():
        clave, valor = separar_etiqueta(etiqueta)
        if clave and valor:
            canon[clave_grupo("{}: {}".format(clave, valor))] = valor
    return canon


def _metadata(challenge, tags, banco, por_nombre, canon=None):
    """
    Codigo, dimension CIA, habilidad y etiquetas agrupables de un desafio.

    La fuente principal son las etiquetas del desafio en esta instancia
    ("cia: Confidencialidad", "habilidad: Observación", "id: osint/qr"). Si no
    tiene etiquetas de CIA o habilidad, se usan las del bloque pedagogy del banco,
    buscando el desafio por su etiqueta id o, si no tiene, por el nombre.
    """
    try:
        from CTFd.plugins.banco_desafios.banco import (
            clave_grupo,
            separar,
            separar_etiqueta,
        )
        from CTFd.plugins.banco_desafios.importar import desafio_del_banco
    except ImportError:
        return {"codigo": None, "cia": [], "habilidad": [], "etiquetas": {}, "banco": None}

    canon = canon or {}

    def estandar(clave, valor):
        return canon.get(clave_grupo("{}: {}".format(clave, valor)), valor)

    codigo, cia, habilidad, etiquetas = None, [], [], {}
    for tag in tags:
        clave, valor = separar_etiqueta(tag)
        if not valor:
            continue
        if clave == "id":
            codigo = codigo or valor
        elif clave == "cia":
            cia += [estandar(clave, v) for v in separar(valor)]
        elif clave == "habilidad":
            habilidad += [estandar(clave, v) for v in separar(valor)]
        elif clave != "nivel":
            valor = estandar(clave, valor) if clave else valor
            etiquetas.setdefault(clave, [])
            if valor not in etiquetas[clave]:
                etiquetas[clave].append(valor)
    del_banco = desafio_del_banco(challenge, tags, banco, por_nombre) if banco else None
    if del_banco is not None:
        codigo = codigo or del_banco.id
        cia = cia or [estandar("cia", v) for v in del_banco.dimensiones_cia]
        habilidad = habilidad or [
            estandar("habilidad", v) for v in del_banco.habilidades
        ]
    cia = list(dict.fromkeys(cia))
    habilidad = list(dict.fromkeys(habilidad))
    return {
        "codigo": codigo,
        "cia": cia,
        "habilidad": habilidad,
        "etiquetas": etiquetas,
        "banco": del_banco,
    }


def datos_competencia():
    modo_equipos = get_config("user_mode") == TEAMS_MODE

    # Solo cuentas de estudiantes: fuera administradores, autores y cuentas ocultas o bloqueadas
    estudiantes = {
        u.id
        for u in Users.query.filter_by(
            type="user", hidden=False, banned=False
        ).with_entities(Users.id)
    }
    if modo_equipos:
        cuentas = {
            t.id: t.name for t in Teams.query.filter_by(hidden=False, banned=False)
        }
    else:
        cuentas = {
            u.id: u.name
            for u in Users.query.filter_by(
                type="user", hidden=False, banned=False
            ).with_entities(Users.id, Users.name)
        }

    # Los nombres no son unicos en la base: si se repiten, se agrega el id
    repetidos = {n for n in cuentas.values() if list(cuentas.values()).count(n) > 1}
    cuentas = {
        i: "{} (#{})".format(n, i) if n in repetidos else n for i, n in cuentas.items()
    }

    def cuenta(fila):
        return fila.team_id if modo_equipos else fila.user_id

    envios = [
        s
        for s in db.session.query(
            Submissions.challenge_id,
            Submissions.user_id,
            Submissions.team_id,
            Submissions.type,
            Submissions.date,
            Submissions.provided,
        )
        .filter(Submissions.type.in_(("correct", "incorrect")))
        .order_by(Submissions.date, Submissions.id)
        if s.user_id in estudiantes and cuenta(s) in cuentas
    ]

    inicio_cfg, fin_cfg = _fecha_config("start"), _fecha_config("end")
    inicio = inicio_cfg or (envios[0].date if envios else None)
    fin = fin_cfg or (envios[-1].date if envios else None)
    # Solo cuenta lo que paso durante la competencia
    envios = [
        s
        for s in envios
        if (inicio is None or s.date >= inicio) and (fin is None or s.date <= fin)
    ]

    primer_envio = {}
    for s in envios:
        primer_envio.setdefault(cuenta(s), s.date)
    activos = sorted(primer_envio, key=lambda c: (primer_envio[c], c))

    resuelto_por = defaultdict(set)
    for s in envios:
        if s.type == "correct":
            resuelto_por[s.challenge_id].add(cuenta(s))

    tags = defaultdict(list)
    for t in Tags.query.with_entities(Tags.challenge_id, Tags.value):
        tags[t.challenge_id].append(t.value)
    pista_desafio = {
        h.id: h.challenge_id
        for h in Hints.query.with_entities(Hints.id, Hints.challenge_id)
    }
    pistas = defaultdict(lambda: defaultdict(int))
    for u in db.session.query(
        Unlocks.target, Unlocks.user_id, Unlocks.team_id, Unlocks.date
    ).filter(Unlocks.type == "hints"):
        if (
            u.user_id in estudiantes
            and cuenta(u) in cuentas
            and u.target in pista_desafio
            # Only the configured dates bound the hints: without them, a hint
            # opened before the first or after the last submission still counts
            and (inicio_cfg is None or u.date is None or u.date >= inicio_cfg)
            and (fin_cfg is None or u.date is None or u.date <= fin_cfg)
        ):
            pistas[pista_desafio[u.target]][cuenta(u)] += 1

    flags_estaticas = defaultdict(list)
    for f in Flags.query.with_entities(Flags.challenge_id, Flags.type, Flags.content):
        if f.type == "static":
            flags_estaticas[f.challenge_id].append(f.content)

    por_desafio = defaultdict(
        lambda: defaultdict(
            lambda: {
                "intentos": 0,
                "incorrectos": 0,
                "casi": 0,
                "resuelto": False,
                "al_primero": False,
            }
        )
    )
    incorrectas = defaultdict(Counter)
    for s in envios:
        p = por_desafio[s.challenge_id][cuenta(s)]
        p["intentos"] += 1
        if s.type == "incorrect":
            p["incorrectos"] += 1
            if casi_correcta(s.provided, flags_estaticas[s.challenge_id]):
                p["casi"] += 1
            incorrectas[s.challenge_id][str(s.provided or "").strip()[:60]] += 1
        else:
            p["resuelto"] = True
            p["al_primero"] = p["intentos"] == 1

    banco = _banco()
    canon = _canonicos()
    por_nombre = {}
    for d in banco:
        por_nombre.setdefault(d.nombre, []).append(d)
    retos = Challenges.query.order_by(Challenges.id).all()
    ids = {c.id for c in retos}
    # The category is free text: "criptografia" and "Criptografía" are the
    # same group. Each group shows the spelling most challenges use.
    from CTFd.plugins.banco_desafios.banco import normalizar

    grafias = defaultdict(Counter)
    for c in retos:
        grafias[normalizar(c.category or "")][(c.category or "").strip()] += 1
    categoria = {
        k: max(v.items(), key=lambda kv: (kv[1], kv[0] != kv[0].lower(), kv[0]))[0]
        for k, v in grafias.items()
    }
    desafios = []
    for c in retos:
        # Los ocultos solo entran si los jugaron (por ejemplo, si se ocultaron despues)
        if c.state == "hidden" and not por_desafio[c.id]:
            continue
        # Como CTFd, ignora los requisitos que apuntan a desafios borrados
        requisitos = [
            r for r in (c.requirements or {}).get("prerequisites") or [] if r in ids
        ]
        # Tambien tuvo acceso quien lo intento, por si los requisitos cambiaron durante la jornada
        acceso = [
            a
            for a in activos
            if por_desafio[c.id].get(a) or all(a in resuelto_por[r] for r in requisitos)
        ]
        meta = _metadata(c, tags[c.id], banco, por_nombre, canon)
        por_equipo = {}
        # Tambien entra quien solo desbloqueo pistas, con 0 intentos
        for a in set(por_desafio[c.id]) | set(pistas[c.id]):
            p = por_desafio[c.id].get(a) or {
                "intentos": 0,
                "incorrectos": 0,
                "casi": 0,
                "resuelto": False,
                "al_primero": False,
            }
            por_equipo[cuentas[a]] = dict(p, pistas=pistas[c.id].get(a, 0))
        desafios.append(
            {
                "id": c.id,
                "nombre": c.name,
                "categoria": categoria[normalizar(c.category or "")],
                "nivel": _nivel(tags[c.id]),
                "puntaje": c.value,
                "origen": "banco" if meta["banco"] or meta["codigo"] else "otros",
                "codigo": meta["codigo"],
                "cia": meta["cia"],
                "habilidad": meta["habilidad"],
                "etiquetas": meta["etiquetas"],
                "requisitos": len(requisitos),
                "acceso": [cuentas[a] for a in acceso],
                # Con flags regex no se puede saber si una respuesta es casi correcta
                "flag_estatica": bool(flags_estaticas[c.id]),
                # Las respuestas incorrectas que se repitieron, sin el equipo
                "frecuentes": [
                    [texto, n]
                    for texto, n in incorrectas[c.id].most_common(3)
                    if n > 1
                ],
                "por_equipo": por_equipo,
            }
        )

    resoluciones = []
    if inicio is not None:
        resoluciones = [
            {
                "equipo": cuentas[cuenta(s)],
                "challenge": s.challenge_id,
                "seg": round((s.date - inicio).total_seconds(), 3),
            }
            for s in envios
            if s.type == "correct"
        ]

    return {
        "evento": {
            "inicio": inicio.replace(tzinfo=datetime.timezone.utc).isoformat(
                timespec="seconds"
            )
            if inicio
            else None,
            "duracion_min": int((fin - inicio).total_seconds() // 60)
            if inicio and fin and fin > inicio
            else 0,
            "equipos": [cuentas[a] for a in activos],
            "equipos_registrados": len(cuentas),
            "modo_equipos": modo_equipos,
        },
        "desafios": desafios,
        "resoluciones": resoluciones,
    }
