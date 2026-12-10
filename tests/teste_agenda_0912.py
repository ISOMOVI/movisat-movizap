"""A agenda do Google no Início, sincronizada ao logar (09/12/2026).

🔵 Dele: *"no início já trazer a agenda do google agenda que deve ser
sincronizada ao logar - esse é para fazer mesmo"*.

📏 O que havia: o login pelo Google pedia só `openid email profile` (sem
agenda, sem token guardado) e a rota `/api/agenda/hoje` lia a PRIMEIRA caixa
ativa da casa -- todo atendente via a agenda de quem conectou a caixa.

🚨 Escrito ANTES do código (M17.1). O Google é duplo na BORDA (`httpx` dos
módulos); nunca é chamado de verdade. Pessoas de sentinela, apagadas antes e
depois (a suíte escreve no banco de PRODUÇÃO, que é o desenho da casa).
"""
import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import agenda, auth, banco, google_auth, main  # noqa: E402
from movizap.config import settings  # noqa: E402

LOGIN = "teste_agenda_0912"
CAL = google_auth.ESCOPO_AGENDA


class R:
    def __init__(self, status=200, corpo=None):
        self.status_code = status
        self._corpo = corpo or {}

    def json(self):
        return self._corpo


def limpar():
    banco.abrir()
    ids = [r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE login LIKE %s", (LOGIN + "%",))]
    if ids:
        banco.executar("DELETE FROM agenda_evento WHERE atendente_id = ANY(%s)", (ids,))
        banco.executar("DELETE FROM agenda_conta WHERE atendente_id = ANY(%s)", (ids,))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def duas():
    limpar()
    dom = settings.google_dominio
    ids = [banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
        (f"Teste Agenda {i}", f"{LOGIN}_{i}", f"{LOGIN}_{i}@{dom}"))["id"] for i in (1, 2)]
    yield ids
    limpar()


def evento(titulo, inicio, link=None):
    return {"id": titulo, "summary": titulo,
            "start": {"dateTime": inicio.isoformat()},
            "end": {"dateTime": (inicio + timedelta(hours=1)).isoformat()},
            "location": "Sala 1", "hangoutLink": link}


def google_falso(monkeypatch, itens, status_evento=200):
    pedidos = []

    def post(url, **kw):
        pedidos.append(("POST", url))
        return R(200, {"access_token": "zz-acesso"})

    def get(url, **kw):
        pedidos.append(("GET", url, kw.get("params")))
        return R(status_evento, {"items": itens})

    monkeypatch.setattr(agenda.httpx, "post", post)
    monkeypatch.setattr(agenda.httpx, "get", get)
    return pedidos


# ---------------------------------------------------------------- o login
def test_o_login_pede_a_agenda_com_acesso_offline():
    u = google_auth.url_de_entrada()
    assert "calendar.readonly" in u
    assert "access_type=offline" in u


def test_reconectar_forca_o_consentimento():
    assert "consent" in google_auth.url_de_entrada(consentir=True)
    assert "consent" not in google_auth.url_de_entrada()


def _id_token(email, sub="zz-sub-agenda"):
    corpo = base64.urlsafe_b64encode(json.dumps({
        "aud": settings.google_client_id, "email": email, "email_verified": True,
        "sub": sub}).encode()).decode().rstrip("=")
    return f"x.{corpo}.y"


def test_login_google_guarda_o_token_e_dispara_a_sincronizacao(duas, monkeypatch):
    a, _ = duas
    email = f"{LOGIN}_1@{settings.google_dominio}"
    monkeypatch.setattr(google_auth.httpx, "post", lambda *x, **k: R(200, {
        "id_token": _id_token(email), "refresh_token": "zz-refresh",
        "scope": f"openid email profile {CAL}"}))
    disparos = []
    monkeypatch.setattr(agenda, "ao_logar", lambda i: disparos.append(i))
    google_auth.entrar("codigo", google_auth._novo_state())
    conta = banco.um("SELECT refresh_token FROM agenda_conta WHERE atendente_id = %s", (a,))
    assert conta and conta["refresh_token"] == "zz-refresh"
    assert disparos == [a]


def test_login_sem_o_escopo_da_agenda_nao_guarda_token(duas, monkeypatch):
    a, _ = duas
    email = f"{LOGIN}_1@{settings.google_dominio}"
    monkeypatch.setattr(google_auth.httpx, "post", lambda *x, **k: R(200, {
        "id_token": _id_token(email, "zz-sub-2"), "refresh_token": "zz-refresh",
        "scope": "openid email profile"}))
    monkeypatch.setattr(agenda, "ao_logar", lambda i: None)
    google_auth.entrar("codigo", google_auth._novo_state())
    assert banco.um("SELECT 1 FROM agenda_conta WHERE atendente_id = %s", (a,)) is None


# ---------------------------------------------------------- a sincronização
def test_sincronizar_guarda_hoje_e_os_proximos_7_dias_so_da_pessoa(duas, monkeypatch):
    a, b = duas
    agenda.guardar_autorizacao(a, "x@y", "zz-refresh", CAL)
    agora = datetime.now(timezone.utc)
    pedidos = google_falso(monkeypatch, [evento("Reunião", agora + timedelta(hours=2),
                                                "https://meet.google.com/zz")])
    r = agenda.sincronizar(a)
    assert r["ok"] is True
    params = [p for p in pedidos if p[0] == "GET"][0][2]
    ini = datetime.fromisoformat(params["timeMin"])
    fim = datetime.fromisoformat(params["timeMax"])
    assert timedelta(days=7) <= fim - ini <= timedelta(days=8, hours=1)
    mine = agenda.da_pessoa(a)
    assert mine["estado"] == "conectada"
    assert [e["titulo"] for e in mine["eventos"]] == ["Reunião"]
    assert mine["eventos"][0]["link"] == "https://meet.google.com/zz"
    # 🚨 a outra pessoa NÃO vê o compromisso de quem sincronizou
    outra = agenda.da_pessoa(b)
    assert outra["eventos"] == [] and outra["estado"] == "nao_conectada"


def test_meet_de_conference_data_e_o_link_do_evento(duas, monkeypatch):
    """🔵 Dele: *"trazer os itens do meet ... para abrir em outra aba"*. O Meet
    pode vir só em `conferenceData.entryPoints` (tipo `video`), sem
    `hangoutLink`; e o compromisso abre no Google Agenda pelo `htmlLink`."""
    a, _ = duas
    agenda.guardar_autorizacao(a, "x@y", "zz-refresh", CAL)
    e = evento("Com Meet", datetime.now(timezone.utc) + timedelta(hours=3))
    e["hangoutLink"] = None
    e["conferenceData"] = {"entryPoints": [
        {"entryPointType": "phone", "uri": "tel:+55-11"},
        {"entryPointType": "video", "uri": "https://meet.google.com/zz-video"}]}
    e["htmlLink"] = "https://www.google.com/calendar/event?eid=zz"
    sem = evento("Sem Meet", datetime.now(timezone.utc) + timedelta(hours=4))
    google_falso(monkeypatch, [e, sem])
    agenda.sincronizar(a)
    por = {x["titulo"]: x for x in agenda.da_pessoa(a)["eventos"]}
    assert por["Com Meet"]["link"] == "https://meet.google.com/zz-video"
    assert por["Com Meet"]["url"] == "https://www.google.com/calendar/event?eid=zz"
    assert por["Sem Meet"]["link"] is None


def test_falha_do_google_fica_registrada_e_visivel(duas, monkeypatch):
    a, _ = duas
    agenda.guardar_autorizacao(a, "x@y", "zz-refresh", CAL)
    google_falso(monkeypatch, [], status_evento=500)
    r = agenda.sincronizar(a)
    assert r["ok"] is False
    # ⚠️ sem sincronia boa o cache é "velho" e a leitura dispararia uma thread:
    # neutralizada, para nenhuma chamada sair depois que o duplo sai de cena.
    monkeypatch.setattr(agenda, "ao_logar", lambda *x, **k: None)
    estado = agenda.da_pessoa(a)
    assert estado["erro"]


def test_ao_logar_nunca_derruba_o_login(duas, monkeypatch):
    a, _ = duas

    def explode(_):
        raise RuntimeError("zz quebra")

    monkeypatch.setattr(agenda, "sincronizar", explode)
    agenda.ao_logar(a, esperar=True)        # não levanta


def test_quem_conectou_a_caixa_usa_o_token_dela(duas, monkeypatch):
    """A caixa ("Conectar minha caixa") já concede `calendar.readonly`."""
    a, _ = duas
    banco.executar(
        "INSERT INTO email_conta (atendente_id, endereco, provedor, refresh_token, ativa) "
        "VALUES (%s, %s, 'gmail', 'zz-refresh-caixa', false)", (a, f"{LOGIN}_caixa@x"))
    try:
        assert agenda._refresh_de(a) is None          # caixa INATIVA não conta
        banco.executar("UPDATE email_conta SET ativa = true WHERE endereco = %s",
                       (f"{LOGIN}_caixa@x",))
        assert agenda._refresh_de(a) == "zz-refresh-caixa"
    finally:
        banco.executar("DELETE FROM email_conta WHERE endereco = %s", (f"{LOGIN}_caixa@x",))


# ----------------------------------------------------------------- as rotas
def test_a_rota_entrega_so_a_agenda_de_quem_pede(duas, monkeypatch):
    a, b = duas
    agenda.guardar_autorizacao(a, "x@y", "zz-refresh", CAL)
    google_falso(monkeypatch, [evento("Só da A", datetime.now(timezone.utc) + timedelta(hours=1))])
    agenda.sincronizar(a)
    monkeypatch.setattr(agenda, "ao_logar", lambda *x, **k: None)
    with TestClient(main.app) as c:
        rb = c.get("/api/agenda", headers={
            "Authorization": f"Bearer {auth.criar_token(LOGIN + '_2')}"})
        ra = c.get("/api/agenda", headers={
            "Authorization": f"Bearer {auth.criar_token(LOGIN + '_1')}"})
        rh = c.get("/api/agenda/hoje", headers={
            "Authorization": f"Bearer {auth.criar_token(LOGIN + '_2')}"})
    assert rb.status_code == 200, rb.text
    assert rb.json()["eventos"] == []
    assert [e["titulo"] for e in ra.json()["eventos"]] == ["Só da A"]
    # 🚨 a rota antiga também deixou de mostrar a agenda de outra pessoa
    assert rh.status_code == 200 and rh.json()["eventos"] == []
