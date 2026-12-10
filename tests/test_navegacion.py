import time

from CTFd.models import Authors, Users, db
from CTFd.plugins import register_admin_plugin_menu_bar
from CTFd.utils import set_config
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    gen_solve,
    login_as_user,
    register_user,
)

MENU_DESAFIOS = 'href="/challenges" class="menu-link"'
MENU_RANKING = 'href="/scoreboard" class="menu-link"'
BOTON_DESAFIOS = 'href="/challenges" class="btn'


def html(client, url):
    return client.get(url).get_data(as_text=True)


def test_menu_sin_sesion_no_muestra_desafios():
    """Without logging in, the challenges are private, so the menu leaves them out."""
    app = create_ctfd()
    with app.app_context():
        set_config("challenge_visibility", "private")
        with app.test_client() as client:
            inicio = html(client, "/")
            assert MENU_DESAFIOS not in inicio
            assert MENU_RANKING in inicio
            # The 404 page does not offer a link that would fail too
            assert BOTON_DESAFIOS not in html(client, "/no-existe")

        set_config("challenge_visibility", "public")
        with app.test_client() as client:
            assert MENU_DESAFIOS in html(client, "/")
    destroy_ctfd(app)


def test_menu_con_sesion_sigue_las_fechas():
    app = create_ctfd()
    with app.app_context():
        register_user(app)
        client = login_as_user(app)
        inicio = html(client, "/")
        assert MENU_DESAFIOS in inicio
        assert BOTON_DESAFIOS in inicio

        # Once the competition is over the challenges page answers 403
        set_config("end", int(time.time()) - 60)
        assert client.get("/challenges").status_code == 403
        inicio = html(client, "/")
        assert MENU_DESAFIOS not in inicio
        assert BOTON_DESAFIOS not in inicio
        # The main button leads to the scoreboard instead
        assert 'href="/scoreboard" class="btn btn-primary btn-grande"' in inicio
        assert BOTON_DESAFIOS not in html(client, "/challenges")

        # Unless the challenges stay open after the end
        set_config("view_after_ctf", True)
        assert MENU_DESAFIOS in html(client, "/")
        set_config("view_after_ctf", False)

        # Before the start they cannot be opened either
        set_config("end", None)
        set_config("start", int(time.time()) + 3600)
        assert MENU_DESAFIOS not in html(client, "/")

        # With the scoreboard hidden, neither the link nor the button show up
        set_config("score_visibility", "hidden")
        inicio = html(client, "/")
        assert MENU_RANKING not in inicio
        assert "btn-primary btn-grande" not in inicio
    destroy_ctfd(app)


def test_menu_admin_siempre_ve_desafios():
    app = create_ctfd()
    with app.app_context():
        set_config("end", int(time.time()) - 60)
        client = login_as_user(app, name="admin", password="password")
        assert MENU_DESAFIOS in html(client, "/")
    destroy_ctfd(app)


def test_ranking_sigue_la_visibilidad_de_cuentas():
    """The scoreboard also needs the accounts to be visible."""
    app = create_ctfd()
    with app.app_context():
        set_config("account_visibility", "admins")
        register_user(app)
        client = login_as_user(app)
        assert client.get("/scoreboard").status_code == 404
        assert MENU_RANKING not in html(client, "/")

        # An admin can always open it, even with the scoreboard hidden
        set_config("score_visibility", "hidden")
        admin = login_as_user(app, name="admin", password="password")
        assert admin.get("/scoreboard").status_code == 200
        assert MENU_RANKING in html(admin, "/")
    destroy_ctfd(app)


def test_resueltos_sin_enlace_cuando_cerro():
    app = create_ctfd()
    with app.app_context():
        reto_id = gen_challenge(app.db, name="Reto").id
        register_user(app)
        gen_solve(app.db, user_id=2, challenge_id=reto_id)
        client = login_as_user(app)
        enlace = 'href="/challenges#Reto-{}"'.format(reto_id)
        assert enlace in html(client, "/user")

        set_config("end", int(time.time()) - 60)
        perfil = html(client, "/user")
        assert enlace not in perfil and "Reto" in perfil
    destroy_ctfd(app)


def test_ingreso_tambien_le_habla_al_docente():
    app = create_ctfd()
    with app.app_context():
        with app.test_client() as client:
            ingreso = html(client, "/login")
            assert "Are you a teacher? Log in with your own account" in ingreso
            assert "The one your teacher gave you" not in ingreso
            assert "It is case sensitive." in ingreso
    destroy_ctfd(app)


def destino_tras_ingresar(app, name, url="/login"):
    with app.test_client() as client:
        client.get("/login")
        with client.session_transaction() as sess:
            data = {"name": name, "password": "password", "nonce": sess.get("nonce")}
        respuesta = client.post(url, data=data)
        assert respuesta.status_code == 302
        return respuesta.headers["Location"]


def test_admin_y_autor_van_al_panel_al_ingresar():
    """In teams mode the challenges page would ask an admin to join a team."""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        register_user(app)
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()

        assert destino_tras_ingresar(app, "admin").endswith("/admin")
        assert destino_tras_ingresar(app, "autora").endswith("/admin")
        assert destino_tras_ingresar(app, "user").endswith("/challenges")
        # A page asked for before logging in still wins
        url = "/login?next=%2Fscoreboard"
        assert destino_tras_ingresar(app, "admin", url).endswith("/scoreboard")
    destroy_ctfd(app)


def test_chip_de_admin_corto_en_castellano():
    """The account chip says "Admin" so the name fits; the rest keeps "Administrador"."""
    app = create_ctfd()
    with app.app_context():
        admin = Users.query.filter_by(name="admin").first()
        admin.language = "es"
        db.session.commit()
        client = login_as_user(app, name="admin")
        assert '<span class="chip-dato">Admin</span>' in html(client, "/")
        assert "Administrador" in html(client, "/admin/users")
    destroy_ctfd(app)


def test_menu_admin_de_plugins_en_un_renglon():
    """Plugin entries such as "Banco de desafíos" do not wrap in the admin menu."""
    app = create_ctfd()
    with app.app_context():
        register_admin_plugin_menu_bar(title="Banco de desafíos", route="/admin/banco")
        client = login_as_user(app, name="admin")
        panel = html(client, "/admin/challenges")
        assert (
            '<a class="nav-link" style="white-space: nowrap;" href="/admin/banco">'
            "Banco de desafíos</a>"
        ) in panel
    destroy_ctfd(app)


def test_autora_gestiona_etiquetas_y_no_se_le_pide_equipo():
    """Una autora pone etiquetas y temas, ve la lista completa para elegir
    requisitos, y Desafíos la lleva a su panel en vez de pedirle un equipo."""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        c_id = gen_challenge(app.db).id
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()
        client = login_as_user(app, name="autora")
        r = client.post("/api/v1/tags", json={"challenge": c_id, "value": "tema: x"})
        assert r.status_code == 200
        r = client.post("/api/v1/topics", json={"challenge": c_id, "value": "y", "type": "challenge"})
        assert r.status_code == 200
        assert client.get("/api/v1/challenges?view=admin").status_code == 200
        r = client.get("/challenges")
        assert r.status_code == 302 and r.location.endswith("/admin/challenges")
        assert "/team" not in html(client, "/acerca").split("dropdown-menu")[1].split("</ul>")[0]
        # Los comentarios siguen siendo solo de administración
        assert client.get("/api/v1/comments?challenge_id=1").status_code == 403
    destroy_ctfd(app)


def test_autora_puede_leer_equipos_y_usuarios_por_la_api():
    """La API elegía la vista del esquema por el tipo de cuenta y "author" no
    existía: listar equipos o ver un usuario daba error 500."""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()
        client = login_as_user(app, name="autora")
        assert client.get("/api/v1/teams").status_code == 200
        r = client.get("/api/v1/users/1")
        assert r.status_code in (200, 404)
        assert "email" not in (r.get_json().get("data") or {})
    destroy_ctfd(app)


def test_consigna_de_una_autora_no_ejecuta_codigo():
    """Lo que escribe una autora se muestra a admins y estudiantes: la
    consigna y las pistas se sanean, pero conservan los estilos."""
    app = create_ctfd()
    with app.app_context():
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()
        autora = login_as_user(app, name="autora")
        malo = '<h4 style="text-align:center">Hola</h4><img src=x onerror="alert(1)"><script>alert(2)</script>'
        c = autora.post(
            "/api/v1/challenges",
            json={"name": "x", "category": "y", "description": malo, "value": 1, "state": "visible", "type": "standard"},
        ).get_json()["data"]
        autora.post("/api/v1/hints", json={"challenge": c["id"], "content": malo, "cost": 0})

        admin = login_as_user(app, name="admin")
        for html_pagina in (
            admin.get("/admin/challenges/preview/{}".format(c["id"])).get_data(as_text=True),
            admin.get("/api/v1/challenges/{}".format(c["id"])).get_json()["data"]["view"],
        ):
            assert "onerror" not in html_pagina and "alert(2)" not in html_pagina
            assert 'style="text-align:center"' in html_pagina
        pista = admin.get("/api/v1/hints/1").get_json()["data"]
        assert "onerror" not in pista["html"] and "<script" not in pista["html"]
    destroy_ctfd(app)


def test_docente_sin_equipo_no_ve_la_inscripcion():
    """/team le pedía a la docente que se sumara a un equipo."""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()
        r = login_as_user(app, name="autora").get("/team")
        assert r.status_code == 302 and r.location.endswith("/admin/challenges")
        register_user(app)
        assert login_as_user(app).get("/team").status_code == 200
    destroy_ctfd(app)


def test_estudiante_sumada_por_la_docente_ve_los_desafios():
    """Si la docente suma a una estudiante a un equipo desde el panel, la
    estudiante ve los desafíos sin volver a entrar."""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        gen_challenge(app.db)
        register_user(app)
        alumna = login_as_user(app)
        assert alumna.get("/api/v1/challenges").status_code == 403
        admin = login_as_user(app, name="admin")
        t = admin.post("/api/v1/teams", json={"name": "Uno", "password": "x"}).get_json()["data"]
        admin.post("/api/v1/teams/{}/members".format(t["id"]), json={"user_id": 2})
        assert alumna.get("/api/v1/challenges").status_code == 200
    destroy_ctfd(app)


def test_unirse_ignora_mayusculas_y_espacios():
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        admin = login_as_user(app, name="admin")
        admin.post("/api/v1/teams", json={"name": "Los Cifradores", "password": "clave"})
        register_user(app)
        alumna = login_as_user(app)
        with alumna.session_transaction() as sess:
            nonce = sess.get("nonce")
        r = alumna.post("/teams/join", data={"name": "  los cifradores ", "password": "clave", "nonce": nonce})
        assert r.status_code == 302
        assert Users.query.filter_by(name="user").first().team_id is not None
    destroy_ctfd(app)


def test_autoras_no_figuran_como_participantes():
    app = create_ctfd()
    with app.app_context():
        db.session.add(
            Authors(name="autora", email="autora@examplectf.com", password="password")
        )
        db.session.commit()
        register_user(app)
        client = login_as_user(app)
        assert "autora" not in html(client, "/users")
        nombres = [u["name"] for u in client.get("/api/v1/users").get_json()["data"]]
        assert "autora" not in nombres and "user" in nombres
    destroy_ctfd(app)
