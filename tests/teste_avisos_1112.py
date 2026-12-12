"""Avisos de evento: a agenda do Google 30 min e 5 min antes (11/12/2026).

🔵 Dele: *"notificações de eventos ... inicialmente o que está na agenda do
google 30min antes e depois 5min antes"* e *"a fonte (oriundo) deve aparecer
como no caso do 'google meet' - por enquanto suba somente do google agenda"*.

🚨 Escrito ANTES do código (M17.1). O Google é duplo na BORDA (`httpx` do
módulo); nunca é chamado de verdade. Pessoas de sentinela, apagadas antes e
depois (a suíte escreve no banco de PRODUÇÃO, que é o desenho da casa).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import agenda, auth, avisos, banco, google_auth, main  # noqa: E402

LOGIN = "teste_avisos_1112"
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
        banco.executar("DELETE FROM agenda_sincronia WHERE atendente_id = ANY(%s)", (ids,))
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
    ids = [banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
        (f"Teste Avisos {i}", f"{LOGIN}_{i}", f"{LOGIN}_{i}@exemplo.invalid"))["id"]
        for i in (1, 2)]
    yield ids
    limpar()


def em(minutos):
    return datetime.now(timezone.utc) + timedelta(minutes=minutos)


def evento(titulo, inicio, link=None, resposta=None, dia_inteiro=False):
    e = {"id": titulo, "summary": titulo, "location": "Sala 1", "hangoutLink": link,
         "htmlLink": "https://www.google.com/calendar/event?eid=zz"}
    if dia_inteiro:
        e["start"] = {"date": inicio.date().isoformat()}
        e["end"] = {"date": (inicio.date() + timedelta(days=1)).isoformat()}
    else:
        e["start"] = {"dateTime": inicio.isoformat()}
        e["end"] = {"dateTime": (inicio + timedelta(hours=1)).isoformat()}
    if resposta:
        e["attendees"] = [{"email": "outro@exemplo.invalid", "responseStatus": "accepted"},
                          {"email": "eu@exemplo.invalid", "self": True,
                           "responseStatus": resposta}]
    return e


def sincronizar(monkeypatch, atendente_id, itens):
    """Sincroniza com o Google de mentira e CALA a ressincronia de fundo."""
    agenda.guardar_autorizacao(atendente_id, "x@y", "zz-refresh", CAL)
    monkeypatch.setattr(agenda.httpx, "post", lambda *a, **k: R(200, {"access_token": "zz"}))
    monkeypatch.setattr(agenda.httpx, "get", lambda *a, **k: R(200, {"items": itens}))
    assert agenda.sincronizar(atendente_id)["ok"] is True
    disparos = []
    monkeypatch.setattr(agenda, "ao_logar", lambda i, **k: disparos.append(i))
    return disparos


# ------------------------------------------------------------- a migração
def test_a_coluna_da_resposta_existe():
    """M15: ausência e presença se afirmam lendo a definição."""
    assert banco.um(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = 'agenda_evento' AND column_name = 'resposta'")


def test_a_sincronizacao_guarda_a_resposta_da_propria_pessoa(duas, monkeypatch):
    a, _ = duas
    sincronizar(monkeypatch, a, [evento("Recusada", em(20), resposta="declined"),
                                 evento("Aceita", em(21), resposta="accepted"),
                                 evento("Só minha", em(22))])
    por = {l["titulo"]: l["resposta"] for l in banco.varios(
        "SELECT titulo, resposta FROM agenda_evento WHERE atendente_id = %s", (a,))}
    assert por == {"Recusada": "declined", "Aceita": "accepted", "Só minha": None}


# ------------------------------------------------------------ o que avisa
def test_so_avisa_o_que_tem_hora_nao_comecou_nao_foi_recusado_e_esta_na_janela(duas, monkeypatch):
    a, _ = duas
    sincronizar(monkeypatch, a, [
        evento("Daqui a 20", em(20)),
        evento("Sem resposta ainda", em(25), resposta="needsAction"),
        evento("Recusada", em(20), resposta="declined"),
        evento("Dia inteiro", em(20), dia_inteiro=True),
        evento("Já começou", em(-5)),
        evento("Longe", em(avisos.JANELA_MIN + 30)),
    ])
    titulos = [x["titulo"] for x in avisos.da_pessoa(a)]
    assert titulos == ["Daqui a 20", "Sem resposta ainda"]
    # ⚠️ o cartão do Início não mudou: o recusado continua lá
    assert "Recusada" in [e["titulo"] for e in agenda.da_pessoa(a)["eventos"]]


def test_o_formato_e_o_mesmo_para_toda_fonte_e_a_origem_aparece(duas, monkeypatch):
    a, _ = duas
    sincronizar(monkeypatch, a, [
        evento("Com Meet", em(10), link="https://meet.google.com/zz-zz"),
        evento("Outra chamada", em(11), link="https://chamada.exemplo.invalid/zz"),
        evento("Sem link", em(12)),
    ])
    por = {x["titulo"]: x for x in avisos.da_pessoa(a)}
    for x in por.values():
        assert set(x) == set(avisos.CAMPOS)
        assert x["tipo"] == "agenda" and x["id"].startswith("agenda:")
        assert x["abrir"] == "https://www.google.com/calendar/event?eid=zz"
    assert por["Com Meet"]["origem"] == "Google Meet"
    assert por["Com Meet"]["acao"] == {"rotulo": "Entrar no Meet",
                                       "url": "https://meet.google.com/zz-zz"}
    # 🚨 chamada que NÃO é do Meet não é chamada de Meet (M12)
    assert por["Outra chamada"]["origem"] == "Google Agenda"
    assert por["Outra chamada"]["acao"]["rotulo"] == "Entrar na chamada"
    assert por["Sem link"]["origem"] == "Google Agenda"
    assert por["Sem link"]["acao"] is None and por["Sem link"]["local"] == "Sala 1"


def test_link_que_nao_e_https_nao_vira_botao(duas, monkeypatch):
    a, _ = duas
    sincronizar(monkeypatch, a, [evento("Torto", em(10), link="javascript:alert(1)")])
    assert avisos.da_pessoa(a)[0]["acao"] is None


def test_cada_um_recebe_so_o_proprio_aviso_e_sem_agenda_nao_ha_nenhum(duas, monkeypatch):
    a, b = duas
    sincronizar(monkeypatch, a, [evento("Só da A", em(10))])
    assert [x["titulo"] for x in avisos.da_pessoa(a)] == ["Só da A"]
    assert avisos.da_pessoa(b) == []
    assert avisos.da_pessoa(None) == []
    # quem DESCONECTOU a agenda não é avisado pelo cache que ficou
    banco.executar("DELETE FROM agenda_conta WHERE atendente_id = %s", (a,))
    assert avisos.da_pessoa(a) == []


# --------------------------------------------------------- a ressincronia
def test_cache_com_mais_de_10_min_ressincroniza_e_cache_novo_nao(duas, monkeypatch):
    a, _ = duas
    disparos = sincronizar(monkeypatch, a, [evento("X", em(10))])
    avisos.da_pessoa(a)
    assert disparos == []                       # acabou de sincronizar
    banco.executar("UPDATE agenda_sincronia SET sincronizada_em = now() - interval '11 minutes' "
                   "WHERE atendente_id = %s", (a,))
    avisos.da_pessoa(a)
    assert disparos == [a]


def test_uma_fonte_que_quebra_nao_cala_as_outras(duas, monkeypatch):
    a, _ = duas

    def explode(*_):
        raise RuntimeError("zz quebra")

    boa = {"id": "zz:1", "tipo": "zz", "origem": "Zz", "titulo": "Da fonte boa",
           "inicio": em(5).isoformat(), "campo_a_mais": "não sai"}
    monkeypatch.setattr(avisos, "FONTES", {"ruim": explode, "boa": lambda *_: [boa]})
    saida = avisos.da_pessoa(a)
    assert [x["titulo"] for x in saida] == ["Da fonte boa"]
    assert set(saida[0]) == set(avisos.CAMPOS)


def test_hoje_a_unica_fonte_e_a_agenda_do_google():
    """🔵 Dele: *"por enquanto suba somente do google agenda"*."""
    assert list(avisos.FONTES) == ["agenda"]


# ------------------------------------------------------------------ a rota
def _cabecalho(n):
    return {"Authorization": f"Bearer {auth.criar_token(f'{LOGIN}_{n}')}"}


def test_a_rota_recusa_sem_sessao():
    with TestClient(main.app) as c:
        r = c.get("/api/avisos")
    assert r.status_code == 401


def test_a_rota_entrega_so_os_avisos_de_quem_pede_e_o_relogio_do_servidor(duas, monkeypatch):
    a, _ = duas
    sincronizar(monkeypatch, a, [evento("Só da A", em(10),
                                        link="https://meet.google.com/zz-zz")])
    with TestClient(main.app) as c:
        ra = c.get("/api/avisos", headers=_cabecalho(1))
        rb = c.get("/api/avisos", headers=_cabecalho(2))
    assert ra.status_code == 200, ra.text
    assert rb.status_code == 200, rb.text
    assert [x["titulo"] for x in ra.json()["avisos"]] == ["Só da A"]
    assert ra.json()["avisos"][0]["origem"] == "Google Meet"
    assert rb.json()["avisos"] == []
    agora = datetime.fromisoformat(ra.json()["agora"])
    assert abs((agora - datetime.now(timezone.utc)).total_seconds()) < 60


def test_a_rota_nao_e_engolida_por_curinga():
    """A rota literal tem de vir ANTES do `/{caminho:path}` do frontend."""
    caminhos = [getattr(r, "path", "") for r in main.app.routes]
    assert "/api/avisos" in caminhos
    assert caminhos.index("/api/avisos") < caminhos.index("/{caminho:path}")
