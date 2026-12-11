# -*- coding: utf-8 -*-
r"""O card que NASCE na etapa e avisa o cliente 5 s depois (10/12, D21 dele).

🔵 *"os cards já nasçam nas etapas devidas e se tiver disparos automáticos,
5 seg depois do card nascer, já dispara também — isso deve ser em código e não
em rotina"*.

O que se prende:
  · as rotas existem antes do curinga; a da ponte exige a `X-Ponte-Key`, a da
    configuração exige login;
  · o nascimento é UMA passagem por OS (o FPSL repetindo não vira 2 avisos);
  · etapa desligada não agenda nada; etapa ligada agenda o aviso em 5 s;
  · TETO por minuto: acima dele não dispara e o card diz por quê;
  · o aviso sai uma vez só por passagem; falha vira "Não enviei" no card, com
    quem resolve, e causa do Iago chega a ele;
  · o mapa é editável e só aceita etapa que é coluna do painel.

🚨 Nada fala com cliente: `conversas.iniciar_conversa`, o FPSL e o Evolution
são dublês na borda. OS de teste na faixa 99.911.xxx; a etapa 677 (desligada
em produção) é ligada no teste e devolvida como estava.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, disparo_etapa, main, nascimento_card  # noqa: E402
from movizap.config import settings  # noqa: E402

ETAPA = 677                    # coluna do painel, desligada em produção
OS_BASE = 99_911_000
SPA = "/{caminho:path}"
PONTE_MAPA = "/api/ponte-fpsl/etapa-inicial"
PONTE_NASC = "/api/ponte-fpsl/nascimento"
CONFIG = "/api/config/etapa-inicial"


def _limpar():
    banco.executar("DELETE FROM os_passagem WHERE numero_os BETWEEN %s AND %s",
                   (OS_BASE, OS_BASE + 999))
    banco.executar("DELETE FROM os_observacao WHERE numero_os BETWEEN %s AND %s",
                   (OS_BASE, OS_BASE + 999))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    antes = disparo_etapa.da_etapa(ETAPA)
    mapa_antes = banco.um("SELECT situacao_id FROM etapa_inicial WHERE problema_id = 7484")
    _limpar()
    yield
    banco.abrir()
    _limpar()
    if antes:
        banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s "
                       "WHERE situacao_id = %s", (antes["texto"], antes["ativo"], ETAPA))
    if mapa_antes:
        banco.executar("UPDATE etapa_inicial SET situacao_id = %s WHERE problema_id = 7484",
                       (mapa_antes["situacao_id"],))


def _ligar(ligado=True):
    if ligado:
        banco.executar("UPDATE etapa_mensagem SET texto = 'Oi {{Contato: Primeiro nome}}', "
                       "ativo = true WHERE situacao_id = %s", (ETAPA,))
    else:
        banco.executar("UPDATE etapa_mensagem SET ativo = false WHERE situacao_id = %s",
                       (ETAPA,))


@pytest.fixture
def agenda():
    feitos = []
    return feitos, (lambda pid, n, s: feitos.append((pid, n, s)))


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def _nascimentos(n):
    return banco.varios("SELECT * FROM os_passagem WHERE numero_os = %s AND nascimento", (n,))


def _obs(n):
    return [r["texto"] for r in banco.varios(
        "SELECT texto FROM os_observacao WHERE numero_os = %s ORDER BY id", (n,))]


# ── rotas ────────────────────────────────────────────────────────────────────

def test_rotas_antes_do_curinga(cliente):
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    for rota in (PONTE_MAPA, PONTE_NASC, CONFIG, CONFIG + "/{problema_id}"):
        assert rota in caminhos and caminhos.index(rota) < caminhos.index(SPA), rota


def test_ponte_sem_chave_e_401_e_config_sem_login_e_401(cliente):
    assert cliente.get(PONTE_MAPA).status_code == 401
    assert cliente.get(PONTE_MAPA, headers={"X-Ponte-Key": "errada"}).status_code == 401
    assert cliente.post(PONTE_NASC, json={"numero_os": OS_BASE + 1,
                                          "situacao_id": ETAPA}).status_code == 401
    assert cliente.get(CONFIG).status_code == 401
    assert _nascimentos(OS_BASE + 1) == []


def test_ponte_entrega_o_mapa_medido(cliente):
    r = cliente.get(PONTE_MAPA, headers={"X-Ponte-Key": settings.ponte_fpsl_segredo})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["padrao"] == 16487
    assert j["mapa"]["7457"] == 251 and j["mapa"]["7472"] == 890
    assert j["mapa"]["7474"] == 16487


def test_ponte_registra_o_nascimento(cliente):
    _ligar(False)
    r = cliente.post(PONTE_NASC, headers={"X-Ponte-Key": settings.ponte_fpsl_segredo},
                     json={"numero_os": OS_BASE + 2, "situacao_id": ETAPA,
                           "problema_id": 7457, "os_id": 1})
    assert r.status_code == 200, r.text
    assert r.json()["registrado"] is True and r.json()["disparo"] == "desligado"
    linha = _nascimentos(OS_BASE + 2)[0]
    assert linha["de_situacao"] is None and linha["para_situacao"] == ETAPA and linha["ok"]


# ── o nascimento ─────────────────────────────────────────────────────────────

def test_UMA_VEZ_por_OS(agenda):
    _ligar(True)
    feitos, ag = agenda
    a = nascimento_card.registrar(OS_BASE + 10, ETAPA, 7457, agendar=ag)
    b = nascimento_card.registrar(OS_BASE + 10, ETAPA, 7457, agendar=ag)
    assert a["disparo"] == "agendado" and b["repetido"] is True
    assert len(_nascimentos(OS_BASE + 10)) == 1 and len(feitos) == 1


def test_etapa_DESLIGADA_nao_agenda(agenda):
    _ligar(False)
    feitos, ag = agenda
    r = nascimento_card.registrar(OS_BASE + 11, ETAPA, 7457, agendar=ag)
    assert r["disparo"] == "desligado" and feitos == []


def test_etapa_LIGADA_agenda_em_5_segundos(agenda, monkeypatch):
    _ligar(True)
    feitos, ag = agenda
    r = nascimento_card.registrar(OS_BASE + 12, ETAPA, 7457, agendar=ag)
    assert r["disparo"] == "agendado" and r["em_s"] == 5
    assert feitos == [(r["passagem_id"], OS_BASE + 12, ETAPA)]
    # o temporizador de verdade: 5 s, no código (sem cron)
    criados = []

    class Relogio:
        def __init__(self, atraso, alvo, args=()):
            criados.append((atraso, alvo, args))
            self.daemon = False

        def start(self):
            pass
    monkeypatch.setattr(nascimento_card.threading, "Timer", Relogio)
    nascimento_card._agendar(1, 2, 3)
    assert criados == [(5, nascimento_card.disparar, (1, 2, 3))]


def test_etapa_fora_do_painel_nao_e_card(agenda):
    feitos, ag = agenda
    r = nascimento_card.registrar(OS_BASE + 13, 15746, 7457, agendar=ag)
    assert r["registrado"] is False and _nascimentos(OS_BASE + 13) == []


def test_TETO_por_minuto_nao_dispara_e_diz_no_card(agenda):
    _ligar(True)
    feitos, ag = agenda
    banco.executar("DELETE FROM os_passagem WHERE nascimento AND numero_os BETWEEN %s AND %s",
                   (OS_BASE + 100, OS_BASE + 199))
    # quantos nascimentos com aviso já há no último minuto (inclui os de cima)
    for i in range(nascimento_card.TETO_POR_MINUTO + 1):
        nascimento_card.registrar(OS_BASE + 100 + i, ETAPA, 7457, agendar=ag)
    r = nascimento_card.registrar(OS_BASE + 150, ETAPA, 7457, agendar=ag)
    assert r["disparo"] == "teto"
    assert all(x[1] != OS_BASE + 150 for x in feitos)
    obs = _obs(OS_BASE + 150)
    assert obs and obs[0].startswith("[sistema] Não enviei o aviso ao cliente ao nascer")
    assert "Você pode resolver." in obs[0]


# ── o aviso automático ──────────────────────────────────────────────────────

def _dublar(monkeypatch, *, ficha_estoura=False, envio_estoura=False):
    from movizap import conversas, evolution, fpsl_ponte
    envios, iago = [], []

    def iniciar(canal_id, numero, texto, atendente_id):
        envios.append((numero, texto))
        if envio_estoura:
            raise RuntimeError("whatsapp fora")
        return {"ok": True, "conversa_id": 1}  # 10/12: o formato REAL

    def ficha(n):
        if ficha_estoura:
            raise RuntimeError("o Harmonit nao respondeu")
        return {"cliente_telefone": "+5518998116168", "cliente": "João Silva",
                "descricao": "x"}
    monkeypatch.setattr(conversas, "iniciar_conversa", iniciar)
    monkeypatch.setattr(fpsl_ponte, "ficha_da_os", ficha)
    monkeypatch.setattr(evolution, "estado", lambda inst: "open")
    monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
    monkeypatch.setattr(disparo_etapa, "_canal_de_atendimento", lambda: {"id": 1})
    monkeypatch.setattr(disparo_etapa, "avisar_iago",
                        lambda c, m, n, s: iago.append(c) or True)
    disparo_etapa._FALHAS_DE_ENVIO.clear()
    return envios, iago


def _nasce(n, agenda):
    _ligar(True)
    feitos, ag = agenda
    return nascimento_card.registrar(n, ETAPA, 7457, agendar=ag)["passagem_id"]


def test_dispara_UMA_vez_e_grava_na_passagem(monkeypatch, agenda):
    envios, _ = _dublar(monkeypatch)
    pid = _nasce(OS_BASE + 20, agenda)
    r = nascimento_card.disparar(pid, OS_BASE + 20, ETAPA)
    r2 = nascimento_card.disparar(pid, OS_BASE + 20, ETAPA)
    assert r["enviou"] is True and r2["enviou"] is False
    assert len(envios) == 1 and envios[0][1].startswith("Oi João")
    linha = banco.um("SELECT disparo_em, disparo_texto FROM os_passagem WHERE id = %s", (pid,))
    assert linha["disparo_em"] is not None and linha["disparo_texto"].startswith("Oi João")
    assert any("aviso ao cliente foi enviado" in o for o in _obs(OS_BASE + 20))


def test_FICHA_fora_NAO_envia_diz_no_card_e_avisa_o_iago(monkeypatch, agenda):
    envios, iago = _dublar(monkeypatch, ficha_estoura=True)
    pid = _nasce(OS_BASE + 21, agenda)
    r = nascimento_card.disparar(pid, OS_BASE + 21, ETAPA)
    assert r["enviou"] is False and envios == [] and iago == ["ficha"]
    obs = _obs(OS_BASE + 21)
    assert obs and "Precisa do Iago." in obs[-1]
    linha = banco.um("SELECT disparo_em FROM os_passagem WHERE id = %s", (pid,))
    assert linha["disparo_em"] is None


def test_ENVIO_recusado_solta_a_passagem_e_diz_no_card(monkeypatch, agenda):
    envios, iago = _dublar(monkeypatch, envio_estoura=True)
    pid = _nasce(OS_BASE + 22, agenda)
    r = nascimento_card.disparar(pid, OS_BASE + 22, ETAPA)
    assert r["enviou"] is False and len(envios) == 2      # 1 + a nova tentativa
    linha = banco.um("SELECT disparo_em, disparo_texto FROM os_passagem WHERE id = %s", (pid,))
    assert linha["disparo_em"] is None and linha["disparo_texto"] is None
    assert iago == ["envio"] and "Não enviei" in _obs(OS_BASE + 22)[-1]


def test_desligaram_nos_5_segundos_nada_sai(monkeypatch, agenda):
    envios, _ = _dublar(monkeypatch)
    pid = _nasce(OS_BASE + 23, agenda)
    _ligar(False)
    r = nascimento_card.disparar(pid, OS_BASE + 23, ETAPA)
    assert r["enviou"] is False and envios == []


# ── a configuração ──────────────────────────────────────────────────────────

def test_config_le_e_muda_o_mapa(cliente, cab):
    r = cliente.get(CONFIG, headers=cab)
    assert r.status_code == 200, r.text
    j = r.json()
    assert {t["problema_id"] for t in j["tipos"]} >= {7457, 7372, 7384, 7471, 7472, 7502}
    assert j["atraso_s"] == 5 and j["teto_por_minuto"] == 10
    assert any(e["situacao_id"] == 251 for e in j["etapas"])
    p = cliente.put(f"{CONFIG}/7484", headers=cab, json={"situacao_id": 890})
    assert p.status_code == 200, p.text
    assert nascimento_card.mapa_para_o_fpsl()["7484"] == 890


def test_config_RECUSA_etapa_que_nao_e_coluna(cliente, cab):
    p = cliente.put(f"{CONFIG}/7484", headers=cab, json={"situacao_id": 15746})
    assert 400 <= p.status_code < 500
