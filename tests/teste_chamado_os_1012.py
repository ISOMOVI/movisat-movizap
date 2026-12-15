# -*- coding: utf-8 -*-
r"""O chamado da Operação gera OS de manutenção pelo MoviZap (10/12, F14).

🔵 Dele: *"os itens da aba 'Chamados' depois de clicar no botão Finalizar, ao
invés de perguntar se virou OS, trazer [...] 'Gerar OS' [...] 'Manutenção com
troca de tecnologia', 'Manutenção com troca' e 'Manutenção no local' do FPSL
[...] ao gerar a OS, as regras são as mesmas e validações também"*.

O que se protege (escrito ANTES do código):
  · a conversão do chamado (documento, placas, contato, descrição);
  · a LISTA FECHADA: só as rotas das 4 etapas, e "os/gerar" só pela rota própria;
  · só os 3 perfis de manutenção passam -- no lote, na prévia, na geração, e
    pela rodada (lote aberto com outro perfil não serve);
  · gerar com OS nascida finaliza o chamado como "Virou OS"; sem OS nascida, não;
  · chamado de outra aba, ou já finalizado, não gera;
  · as rotas existem antes do curinga da SPA; sem login é 401.

🚨 O FPSL é fingido NA BORDA (`chamado_os._fpsl`): nenhum teste cria OS no
Harmonit, placa na WESO ou fala com o FPSL. O card é de sentinela e sai.
"""
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, chamado_gera_os as chamado_os, main  # noqa: E402
from movizap.config import settings  # noqa: E402

TITULO = "ZZ-F14-chamado-sentinela"
BASE = "/api/paineis/operacao/chamado/{}/gerar-os"
SPA = "/{caminho:path}"


class Resp:
    def __init__(self, status, corpo):
        self.status_code = status
        self._corpo = corpo
        self.content = json.dumps(corpo).encode()
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._corpo


def _limpar():
    banco.executar("DELETE FROM pipeline_card WHERE titulo = %s", (TITULO,))
    # 15/12: a OS nascida (fingida, 99901) ganha a linha de origem do chamado
    banco.executar("DELETE FROM os_observacao WHERE numero_os = 99901 "
                   "AND texto LIKE '[sistema] OS gerada do chamado #%%'")


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


def _card(codigo_tela="PNL_1.1"):
    aba = banco.um("SELECT id FROM painel_aba WHERE codigo_tela = %s", (codigo_tela,))
    etapa = banco.um("SELECT id FROM pipeline_etapa WHERE aba_id = %s ORDER BY ordem LIMIT 1",
                     (aba["id"],))
    return banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo) VALUES (%s, %s, %s) "
                    "RETURNING id", (aba["id"], etapa["id"], TITULO))["id"]


@pytest.fixture
def card():
    cid = _card()
    yield cid
    _limpar()


def _fpsl_fingido(monkeypatch, perfil_do_lote="manutencao_local", gerar=None):
    chamadas = []

    def falso(usuario, metodo, sub, query, corpo, tipo):
        chamadas.append((metodo, sub, json.loads(corpo) if corpo else None))
        if sub.startswith("lote/"):
            return Resp(200, {"lote": {"lote": sub[5:], "perfil": perfil_do_lote}})
        if sub == "perfis":
            return Resp(200, {"perfis": [{"id": i, "label": i} for i in (
                "contrato_novo", "manutencao_local", "aditivo", "manutencao_troca",
                "manutencao_upgrade", "venda")]})
        if sub == "os/gerar":
            return Resp(200, gerar or {"criadas": [{"ok": True, "numero_ordem": 99901,
                                                     "os_id": 1, "semaforo": "verde"}]})
        return Resp(200, {"ok": True})
    monkeypatch.setattr(chamado_os, "_fpsl", falso)
    return chamadas


USUARIO = {"id": None, "nome": "Teste F14", "login": "teste"}


# ── conversão ──────────────────────────────────────────────────────────────
def test_converte_documento_placas_contato_e_descricao():
    respostas = [
        {"nosso_nome": "cnpj", "valor": "12.345.678/0001-90"},
        {"nosso_nome": "nome-do-responsavel-pela-empresa", "valor": "Ana"},
        {"nosso_nome": "sobrenome-do-responsavel-pela-empresa", "valor": "Souza"},
        {"nosso_nome": "telefone-celular-whatsapp", "valor": ["+5518999990000"]},
        {"nosso_nome": "placa-do-veiculo", "valor": "abc-1d23"},
        {"nosso_nome": "descreva-o-problema", "valor": "Rastreador parou; a XYZ9876 também"},
    ]
    d = chamado_os.converter({"id": 7, "titulo": "Suporte"}, None, respostas)
    assert d["documento"] == "12345678000190"
    assert d["placas"] == ["ABC1D23", "XYZ9876"]
    assert "Ana Souza" in d["observacao"] and "+5518999990000" in d["observacao"]
    assert "Rastreador parou" in d["observacao"] and d["observacao"].startswith("Chamado #7")
    assert d["perfis"] == ["manutencao_upgrade", "manutencao_troca", "manutencao_local"]


def test_o_cadastro_do_cliente_vence_o_formulario():
    d = chamado_os.converter({"id": 8, "titulo": None},
                             {"nome": "Velasco", "documento": "11.222.333/0001-44", "harmonit_id": 55},
                             [{"nosso_nome": "cnpj", "valor": "99999999000199"}])
    assert d["documento"] == "11222333000144" and d["harmonit_id"] == 55
    assert d["cliente_nome"] == "Velasco" and d["placas"] == []


# ── lista fechada ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("metodo,sub", [
    ("GET", "perfis"), ("GET", "cliente"), ("GET", "placas/do-cliente"),
    ("GET", "modelos"), ("GET", "prioridades"), ("GET", "servicos/buscar"),
    ("GET", "lote/a1b2c3d4e5f6"), ("POST", "lote"), ("POST", "placas/uma"),
    ("POST", "os/previa")])
def test_as_rotas_das_etapas_passam(metodo, sub):
    assert chamado_os.conferir_rota(metodo, sub) == sub


@pytest.mark.parametrize("metodo,sub", [
    ("POST", "os/gerar"), ("POST", "cliente/criar-na-weso"), ("POST", "extrair"),
    ("POST", "rotina/rodar"), ("GET", "historico"), ("GET", "../usuarios"),
    ("DELETE", "lote"), ("GET", "lote/../../x")])
def test_o_resto_fica_fora(metodo, sub):
    with pytest.raises(chamado_os.Fechado):
        chamado_os.conferir_rota(metodo, sub)


def test_perfil_de_contrato_nao_abre_rodada(monkeypatch):
    chamadas = _fpsl_fingido(monkeypatch)
    with pytest.raises(chamado_os.Recusado):
        chamado_os.repassar(USUARIO, "POST", "lote", "",
                            json.dumps({"perfil": "contrato_novo"}).encode(), "application/json")
    assert chamadas == []
    st, _ = chamado_os.repassar(USUARIO, "POST", "lote", "",
                                json.dumps({"perfil": "manutencao_troca"}).encode(), "application/json")
    assert st == 200 and chamadas[-1][1] == "lote"


def test_rodada_de_outro_perfil_nao_cadastra_placa(monkeypatch):
    _fpsl_fingido(monkeypatch, perfil_do_lote="aditivo")
    with pytest.raises(chamado_os.Recusado):
        chamado_os.repassar(USUARIO, "POST", "placas/uma", "",
                            json.dumps({"lote": "a1b2c3d4e5f6", "placa": "ABC1D23"}).encode(),
                            "application/json")


def test_previa_de_outro_perfil_recusada(monkeypatch):
    _fpsl_fingido(monkeypatch)
    with pytest.raises(chamado_os.Recusado):
        chamado_os.repassar(USUARIO, "POST", "os/previa", "",
                            json.dumps({"perfil": "rescisao", "cliente_id": 1}).encode(),
                            "application/json")


def test_perfis_volta_so_os_tres(monkeypatch):
    _fpsl_fingido(monkeypatch)
    st, d = chamado_os.repassar(USUARIO, "GET", "perfis", "", b"", None)
    assert st == 200
    assert [p["id"] for p in d["perfis"]] == ["manutencao_local", "manutencao_troca",
                                               "manutencao_upgrade"]


# ── gerar ─────────────────────────────────────────────────────────────────
def _corpo(perfil="manutencao_local"):
    return json.dumps({"perfil": perfil, "lote": "a1b2c3d4e5f6", "cliente_id": 1,
                       "confirmar": True, "placas": []}).encode()


def test_os_nascida_finaliza_o_chamado_como_virou_os(monkeypatch, card):
    _fpsl_fingido(monkeypatch)
    st, d = chamado_os.gerar(card, USUARIO, _corpo())
    assert st == 200 and d["chamado_finalizado"] is True and d["os_geradas"] == [99901]
    assert banco.um("SELECT desfecho FROM pipeline_card WHERE id = %s", (card,))["desfecho"] == "virou_os"


def test_sem_os_nascida_o_chamado_fica_aberto(monkeypatch, card):
    _fpsl_fingido(monkeypatch, gerar={"criadas": [{"ok": False, "erro": "Harmonit recusou",
                                                   "semaforo": "vermelho"}]})
    st, d = chamado_os.gerar(card, USUARIO, _corpo())
    assert st == 200 and d["chamado_finalizado"] is False
    assert banco.um("SELECT desfecho FROM pipeline_card WHERE id = %s", (card,))["desfecho"] is None


def test_gerar_com_perfil_de_contrato_nem_chama_o_fpsl(monkeypatch, card):
    chamadas = _fpsl_fingido(monkeypatch)
    with pytest.raises(chamado_os.Recusado):
        chamado_os.gerar(card, USUARIO, _corpo("contrato_novo"))
    assert not [c for c in chamadas if c[1] == "os/gerar"]


def test_chamado_de_outra_aba_ou_finalizado_nao_gera(monkeypatch, card):
    _fpsl_fingido(monkeypatch)
    outro = _card("PNL_1.5")
    with pytest.raises(chamado_os.Recusado):
        chamado_os.gerar(outro, USUARIO, _corpo())
    banco.executar("UPDATE pipeline_card SET desfecho = 'resolvido', desfecho_em = now() "
                   "WHERE id = %s", (card,))
    with pytest.raises(chamado_os.Recusado):
        chamado_os.gerar(card, USUARIO, _corpo())


# ── HTTP ──────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def test_as_rotas_vem_antes_do_curinga_da_spa():
    caminhos = [getattr(r, "path", "") for r in main.app.routes]
    spa = caminhos.index(SPA)
    for p in (BASE.format("{card_id}"), BASE.format("{card_id}") + "/gerar",
              BASE.format("{card_id}") + "/fpsl/{sub:path}"):
        assert p in caminhos and caminhos.index(p) < spa, p


def test_sem_login_e_401(cliente, card):
    assert cliente.get(BASE.format(card)).status_code == 401
    assert cliente.post(BASE.format(card) + "/gerar", json={}).status_code == 401


def test_http_gerar_pela_passagem_generica_e_404(cliente, cab, card, monkeypatch):
    _fpsl_fingido(monkeypatch)
    r = cliente.post(BASE.format(card) + "/fpsl/os/gerar", headers=cab,
                     json={"perfil": "manutencao_local"})
    assert r.status_code == 404


def test_http_lote_de_contrato_e_422(cliente, cab, card, monkeypatch):
    _fpsl_fingido(monkeypatch)
    r = cliente.post(BASE.format(card) + "/fpsl/lote", headers=cab,
                     json={"perfil": "contrato_novo"})
    assert r.status_code == 422


def test_http_dados_do_chamado(cliente, cab, card):
    r = cliente.get(BASE.format(card), headers=cab)
    assert r.status_code == 200
    d = r.json()
    assert d["card_id"] == card and d["perfis"][-1] == "manutencao_local"
