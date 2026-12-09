"""
Enlace de los desafios con la metadata pedagogica por etiquetas: el banco las
agrega al importar, las metricas las leen aunque el banco no este y se pueden
completar en una instancia que ya tenia los desafios.
"""
from CTFd.models import Challenges, Tags
from CTFd.plugins.banco_desafios.banco import (
    clave_grupo,
    etiquetas_faltantes,
    separar_etiqueta,
)
from CTFd.plugins.metricas.calculo import datos_competencia
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    gen_fail,
    gen_solve,
    gen_tag,
    gen_user,
)

YML = """name: El viaje de Sofi
category: OSINT
value: 20
flags:
- flag{a}
tags:
- 'nivel: fácil'
- 'categoría: osint'
pedagogy:
  concept: Metadatos de imágenes
  challenge_type: Análisis de imagen
  cia_dimension: Confidencialidad
  skill: Observación y búsqueda
"""


def banco(tmpdir):
    tmpdir.mkdir("osint").mkdir("viaje-sofi").join("challenge.yml").write_text(
        YML, encoding="utf-8"
    )
    return str(tmpdir)


def cliente_admin(app):
    client = app.test_client()
    client.get("/login")
    with client.session_transaction() as sess:
        sess["id"] = 1
        nonce = sess.get("nonce")
    return client, nonce


def etiquetas(nombre):
    c = Challenges.query.filter_by(name=nombre).first()
    return sorted(t.value for t in Tags.query.filter_by(challenge_id=c.id))


def test_separar_y_comparar_etiquetas():
    assert separar_etiqueta("nivel: fácil") == ("nivel", "fácil")
    assert separar_etiqueta("Dimensión CIA: Integridad") == ("cia", "Integridad")
    assert separar_etiqueta("habilidad:Observación") == ("habilidad", "Observación")
    assert separar_etiqueta("formativo") == ("", "formativo")
    assert separar_etiqueta("https://example.com") == ("", "https://example.com")
    assert clave_grupo("categoría: ingeniería-social") == clave_grupo(
        "Categoria:Ingenieria social"
    )
    assert etiquetas_faltantes(
        ["nivel:facil", "cia: Confidencialidad"],
        ["nivel: fácil", "cia: confidencialidad", "habilidad: Observación"],
    ) == ["habilidad: Observación"]


def test_importar_agrega_etiquetas_pedagogicas(tmpdir):
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = banco(tmpdir)
    with app.app_context():
        client, nonce = cliente_admin(app)
        r = client.post(
            "/admin/banco", data={"desafio": ["osint/viaje-sofi"], "nonce": nonce}
        )
        assert r.status_code == 200
        assert etiquetas("El viaje de Sofi") == [
            "categoría: osint",
            "cia: Confidencialidad",
            "habilidad: Búsqueda",
            "habilidad: Observación",
            "id: osint/viaje-sofi",
            "nivel: fácil",
        ]
    destroy_ctfd(app)


def test_metricas_usan_etiquetas_sin_banco(tmpdir):
    """Un desafio creado a mano, sin banco, entra en todas las vistas por sus etiquetas."""
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = str(tmpdir.mkdir("vacio"))
    with app.app_context():
        a = gen_challenge(app.db, name="Hecho a mano", category="OSINT")
        for valor in (
            "nivel: medio",
            "cia: Confidencialidad / Integridad",
            "habilidad: Búsqueda",
            "origen: repositorio base",
            "Origen: Repositorio-base",
            "formativo",
        ):
            gen_tag(app.db, a.id, value=valor)
        ana = gen_user(app.db, name="ana", email="ana@examplectf.com")
        gen_fail(app.db, user_id=ana.id, challenge_id=a.id)
        gen_solve(app.db, user_id=ana.id, challenge_id=a.id)

        (d,) = datos_competencia()["desafios"]
        assert d["nivel"] == "Medio"
        assert d["cia"] == ["confidencialidad", "integridad"]
        assert d["habilidad"] == ["Búsqueda"]
        assert d["origen"] == "otros"
        assert d["codigo"] is None
        # Las dos variantes de origen se unen en la forma estandar
        assert d["etiquetas"]["origen"] == ["repositorio base"]
        assert d["etiquetas"][""] == ["formativo"]
        assert "nivel" not in d["etiquetas"]

        client, _ = cliente_admin(app)
        html = client.get("/admin/metricas").get_data(as_text=True)
        assert 'data-tab="etiqueta"' in html
        # Sin banco no hay nada que completar
        assert 'id="completar"' not in html
    destroy_ctfd(app)


def test_etiqueta_id_enlaza_aunque_cambie_el_nombre(tmpdir):
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = banco(tmpdir)
    with app.app_context():
        c = gen_challenge(app.db, name="Otro nombre", category="OSINT")
        gen_tag(app.db, c.id, value="id: osint/viaje-sofi")
        (d,) = [x for x in datos_competencia()["desafios"] if x["id"] == c.id]
        assert d["origen"] == "banco"
        assert d["codigo"] == "osint/viaje-sofi"
        assert d["cia"] == ["confidencialidad"]
        assert d["habilidad"] == ["observación", "Búsqueda"]
    destroy_ctfd(app)


def test_completar_etiquetas_desde_el_banco(tmpdir):
    """Una instancia vieja (desafios cargados sin el banco) se completa con un boton."""
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = banco(tmpdir)
    with app.app_context():
        c = gen_challenge(app.db, name="El viaje de Sofi", category="OSINT")
        gen_tag(app.db, c.id, value="nivel:facil")
        gen_tag(app.db, c.id, value="habilidad: Lectura")
        gen_challenge(app.db, name="Fuera del banco", category="OSINT")

        client, nonce = cliente_admin(app)
        html = client.get("/admin/metricas").get_data(as_text=True)
        assert 'id="completar"' in html
        assert "id: osint/viaje-sofi, cia: Confidencialidad" in html

        r = client.post("/admin/metricas/etiquetas", data={"nonce": nonce})
        assert r.status_code == 302
        assert "completadas=1" in r.location
        # Agrega codigo y CIA; no duplica el nivel ni pisa la habilidad propia
        assert etiquetas("El viaje de Sofi") == [
            "cia: Confidencialidad",
            "habilidad: Lectura",
            "id: osint/viaje-sofi",
            "nivel:facil",
        ]
        assert etiquetas("Fuera del banco") == []

        # La segunda vez no hay nada para agregar
        r = client.post("/admin/metricas/etiquetas", data={"nonce": nonce})
        assert "completadas=0" in r.location
        html = client.get("/admin/metricas").get_data(as_text=True)
        assert 'id="completar"' not in html
    destroy_ctfd(app)


def test_completar_requiere_admin_o_autor(tmpdir):
    from tests.helpers import login_as_user, register_user

    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = banco(tmpdir)
    with app.app_context():
        gen_challenge(app.db, name="El viaje de Sofi", category="OSINT")
        register_user(app)
        client = login_as_user(app)
        with client.session_transaction() as sess:
            nonce = sess.get("nonce")
        r = client.post("/admin/metricas/etiquetas", data={"nonce": nonce})
        assert r.status_code in (302, 403)
        assert etiquetas("El viaje de Sofi") == []
    destroy_ctfd(app)


def test_etiquetas_del_yml_mandan_sobre_pedagogy(tmpdir):
    yml = YML.replace("- 'categoría: osint'", "- 'habilidad: observación'\n- 'tema: huella digital'")
    tmpdir.mkdir("osint").mkdir("viaje-sofi").join("challenge.yml").write_text(
        yml, encoding="utf-8"
    )
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = str(tmpdir)
    with app.app_context():
        client, nonce = cliente_admin(app)
        client.post("/admin/banco", data={"desafio": ["osint/viaje-sofi"], "nonce": nonce})
        assert etiquetas("El viaje de Sofi") == [
            "cia: Confidencialidad",
            "habilidad: observación",
            "id: osint/viaje-sofi",
            "nivel: fácil",
            "tema: huella digital",
        ]
    destroy_ctfd(app)


def test_casi_correctas_y_primer_envio():
    from CTFd.models import Flags
    from CTFd.plugins.metricas.calculo import casi_correcta

    assert casi_correcta("flag{sistop_2025.}", ["flag{SistOp_2025!}"])
    assert casi_correcta("pensamiento_critico", ["flag{p3ns4m13nt0_cr1t1c0}"])
    assert casi_correcta("flag{PRYCT-442}", ["flag{TAILGATING_PRYCT-442}"])
    assert not casi_correcta("flag{China}", ["flag{Macao}"])
    assert not casi_correcta("", ["flag{x}"])

    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        c = gen_challenge(app.db, name="Post-it")
        app.db.session.add(Flags(challenge_id=c.id, type="static", content="flag{SistOp_2025!}"))
        app.db.session.commit()
        ana = gen_user(app.db, name="ana", email="ana@examplectf.com")
        beto = gen_user(app.db, name="beto", email="beto@examplectf.com")
        gen_fail(app.db, user_id=ana.id, challenge_id=c.id, provided="flag{sistop_2025.}")
        gen_fail(app.db, user_id=ana.id, challenge_id=c.id, provided="flag{sistop_2025.}")
        gen_fail(app.db, user_id=ana.id, challenge_id=c.id, provided="flag{otra}")
        gen_solve(app.db, user_id=ana.id, challenge_id=c.id)
        gen_solve(app.db, user_id=beto.id, challenge_id=c.id)
        (d,) = datos_competencia()["desafios"]
        assert d["flag_estatica"] is True
        assert d["por_equipo"]["ana"]["casi"] == 2
        assert d["por_equipo"]["ana"]["al_primero"] is False
        assert d["por_equipo"]["beto"]["al_primero"] is True
        assert d["frecuentes"] == [["flag{sistop_2025.}", 2]]
    destroy_ctfd(app)


def test_variantes_se_muestran_con_la_forma_estandar(tmpdir):
    """Una etiqueta escrita sin tildes o con mayusculas se agrupa con la estandar."""
    app = create_ctfd(enable_plugins=True)
    app.config["BANCO_DESAFIOS_DIR"] = str(tmpdir.mkdir("vacio"))
    with app.app_context():
        a = gen_challenge(app.db, name="De la docente", category="Phishing")
        for valor in (
            "habilidad: Evaluacion de informacion",
            "habilidad: evaluación de información",
            "Tema: Phishing",
            "cia: INTEGRIDAD",
        ):
            gen_tag(app.db, a.id, value=valor)

        (d,) = datos_competencia()["desafios"]
        assert d["habilidad"] == ["evaluación de información"]
        assert d["cia"] == ["integridad"]
        assert d["etiquetas"]["tema"] == ["phishing"]
    destroy_ctfd(app)
