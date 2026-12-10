from CTFd.models import Challenges, Tags
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    gen_tag,
    login_as_user,
    register_user,
)


def cliente_admin(app):
    client = app.test_client()
    client.get("/login")
    with client.session_transaction() as sess:
        sess["id"] = 1
        nonce = sess.get("nonce")
    return client, nonce


def valores(nombre):
    c = Challenges.query.filter_by(name=nombre).first()
    return sorted(t.value for t in Tags.query.filter_by(challenge_id=c.id))


def test_pagina_y_sugerencias():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        a = gen_challenge(app.db, name="Uno")
        gen_tag(app.db, a.id, value="tema:Contrasenas")
        gen_tag(app.db, a.id, value="formativo")
        b = gen_challenge(app.db, name="Dos")
        gen_tag(app.db, b.id, value="Tema: contraseñas")
        gen_challenge(app.db, name="Tres")
        client, _ = cliente_admin(app)
        html = client.get("/admin/etiquetas").get_data(as_text=True)
        assert "Asignar una etiqueta a varios desafíos" in html
        assert "1 desafío(s) no tienen ninguna etiqueta" in html
        # Las dos variantes se muestran juntas, con la forma estandar
        assert "tema: contraseñas" in html and "Tema: contraseñas · tema:Contrasenas" in html

        d = client.get("/admin/etiquetas/sugerencias").get_json()
        estandar = {e["valor"]: e["n"] for e in d["estandar"]}
        assert estandar["tema: contraseñas"] == 2
        assert estandar["habilidad: observación"] == 0
        assert [o["valor"] for o in d["otras"]] == ["formativo"]
        # El script del autocompletado se carga en el panel
        assert "/plugins/etiquetas/assets/etiquetas.js" in client.get(
            "/admin/challenges"
        ).get_data(as_text=True)
        assert client.get("/plugins/etiquetas/assets/etiquetas.js").status_code == 200
    destroy_ctfd(app)


def test_asignar_unificar_y_quitar():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        a = gen_challenge(app.db, name="Uno")
        gen_tag(app.db, a.id, value="tema:Contrasenas")
        gen_tag(app.db, a.id, value="formativo")
        b = gen_challenge(app.db, name="Dos")
        c = gen_challenge(app.db, name="Tres")
        ids = [a.id, b.id, c.id]
        client, nonce = cliente_admin(app)

        r = client.post(
            "/admin/etiquetas/asignar",
            data={"valor": "  tema:contraseñas ", "desafio": ids, "nonce": nonce},
        )
        assert "n=2" in r.location
        assert valores("Uno") == ["formativo", "tema:Contrasenas"]
        assert valores("Dos") == ["tema: contraseñas"]

        client.post(
            "/admin/etiquetas/unificar",
            data={"grupo": "tema:contrasenas", "valor": "tema: contraseñas", "nonce": nonce},
        )
        assert valores("Uno") == ["formativo", "tema: contraseñas"]
        assert valores("Tres") == ["tema: contraseñas"]

        client.post("/admin/etiquetas/quitar", data={"grupo": "formativo", "nonce": nonce})
        assert valores("Uno") == ["tema: contraseñas"]

        client.post(
            "/admin/etiquetas/estandar",
            data={"estandar": "tema:  redes\nTema: Redes\n\nnivel: fácil", "nonce": nonce},
        )
        d = client.get("/admin/etiquetas/sugerencias").get_json()
        assert [e["valor"] for e in d["estandar"]] == ["tema: redes", "nivel: fácil"]
    destroy_ctfd(app)


def test_solo_admin_o_autor():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        a_id = gen_challenge(app.db, name="Uno").id
        register_user(app)
        client = login_as_user(app)
        with client.session_transaction() as sess:
            nonce = sess.get("nonce")
        assert client.get("/admin/etiquetas").status_code == 403
        client.post(
            "/admin/etiquetas/asignar",
            data={"valor": "tema: x", "desafio": [a_id], "nonce": nonce},
        )
        assert valores("Uno") == []
    destroy_ctfd(app)


def test_no_se_repiten_ni_quedan_vacias():
    """La API no guarda una etiqueta vacía ni una que el desafío ya tiene,
    aunque cambien las mayúsculas"""
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        a_id = gen_challenge(app.db, name="Uno").id
        client = login_as_user(app, name="admin", password="password")
        ok = client.post("/api/v1/tags", json={"challenge": a_id, "value": " tema: contraseñas "})
        assert ok.status_code == 200
        assert ok.get_json()["data"]["value"] == "tema: contraseñas"
        assert client.post("/api/v1/tags", json={"challenge": a_id, "value": "Tema: Contraseñas"}).status_code == 400
        assert client.post("/api/v1/tags", json={"challenge": a_id, "value": "   "}).status_code == 400
        assert Tags.query.filter_by(challenge_id=a_id).count() == 1
    destroy_ctfd(app)
