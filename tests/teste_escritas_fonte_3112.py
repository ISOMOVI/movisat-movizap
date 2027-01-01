"""Os interruptores `config.os_escrita_<nome>` (31/12/2026): situação e prioridade podem ser gravadas NA OS INTERNA.

Dele, 31/12: "pode começar pelas 8 escritas"; "deixe-os demais desligados".
O que se protege:
  · desligado, a escrita vai ao Harmonit pelo FPSL atual e pede o espelho na hora, como antes;
  · ligado, vai à OS interna com o MESMO corpo, e NÃO pede espelho na hora;
  · falha da interna NUNCA é refeita no Harmonit;
  · a frase que a tela recebe não fala em Harmonit quando a escrita foi para a interna;
  · um interruptor por escrita: ligar a situação não liga a prioridade.
"""
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import fpsl_ponte, ponte_fpsl_interno  # noqa: E402

OK_SIT = {"ok": True, "gravou": True, "numero_os": 17001, "de": 1316, "para": 15694, "mudou": {"situacaoId": {"antes": 1316, "depois": 15694}}, "fora_da_situacao": None}


def _duplos(monkeypatch, ligadas, interna):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "_escrita_na_interna", lambda nome: nome in ligadas)
    monkeypatch.setattr(fpsl_ponte, "_postar", lambda caminho, corpo: (chamadas.append(("harmonit", caminho, dict(corpo))), {"ok": True, "gravou": True, "fonte": "harmonit"})[1])
    monkeypatch.setattr(fpsl_ponte, "espelhar_na_hora", lambda n: chamadas.append(("espelho", n)))

    def na_interna(nome, corpo):
        chamadas.append(("interna", nome, dict(corpo)))
        if isinstance(interna, Exception):
            raise interna
        return dict(interna)
    monkeypatch.setattr(fpsl_ponte, "_postar_na_interna", na_interna)
    return chamadas


def test_desligado_grava_no_harmonit_e_pede_o_espelho_na_hora(monkeypatch):
    chamadas = _duplos(monkeypatch, set(), OK_SIT)
    assert fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=1316)["fonte"] == "harmonit"
    assert fpsl_ponte.gravar_prioridade_da_os(17001, 384, prioridade_esperada=382)["fonte"] == "harmonit"
    assert [c[:2] for c in chamadas] == [("harmonit", "/api/os/situacao"), ("espelho", 17001), ("harmonit", "/api/os/prioridade"), ("espelho", 17001)]


def test_ligado_vai_a_os_interna_com_o_mesmo_corpo_e_sem_espelho_na_hora(monkeypatch):
    chamadas = _duplos(monkeypatch, {"situacao", "prioridade"}, OK_SIT)
    r = fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=1316, conferir_antes=True)
    assert r == OK_SIT
    fpsl_ponte.gravar_prioridade_da_os(17001, 384, prioridade_esperada=382)
    assert chamadas == [("interna", "situacao", {"numero_os": 17001, "situacao_id": 15694, "situacao_esperada": 1316, "conferir_antes": True}),
                        ("interna", "prioridade", {"numero_os": 17001, "prioridade_id": 384, "prioridade_esperada": 382, "conferir_antes": True})]


def test_um_interruptor_por_escrita(monkeypatch):
    chamadas = _duplos(monkeypatch, {"situacao"}, OK_SIT)
    fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=1316)
    fpsl_ponte.gravar_prioridade_da_os(17001, 384, prioridade_esperada=382)
    assert [c[0] for c in chamadas] == ["interna", "harmonit", "espelho"]


def test_recusa_da_interna_ganha_frase_como_a_do_harmonit(monkeypatch):
    conflito = {"ok": False, "gravou": False, "numero_os": 17001, "de": 1316, "para": 15694, "conflito": True, "causa": "conflito_de_situacao",
                "motivo": "a OS 17001 esta em A, e a tela carregou B. Alguem mudou no meio -- recarregue o painel antes de mover"}
    _duplos(monkeypatch, {"situacao"}, conflito)
    r = fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=9)
    assert r["ok"] is False and r["frase"] == conflito["motivo"] and r["pode_retentar"] is False


@pytest.mark.parametrize("causa,incerto,retenta", [("interna_fora_do_ar", False, True), ("os_fora_da_interna", False, False),
                                                    ("interna_recusou", False, False), ("interna_sem_resposta", True, False)])
def test_falha_da_interna_nao_e_refeita_no_harmonit_e_a_frase_nao_fala_em_harmonit(monkeypatch, causa, incerto, retenta):
    chamadas = _duplos(monkeypatch, {"situacao", "prioridade"}, fpsl_ponte._recusa_da_interna("a OS interna falhou assim. Nada foi escrito", causa, incerto))
    r = fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=1316)
    assert r["ok"] is False and r["causa"] == causa and r["gravou"] is (None if incerto else False) and r["incerto"] is incerto
    assert "Harmonit" not in r["frase"] and "OS interna" in r["frase"] and r["pode_retentar"] is retenta
    p = fpsl_ponte.gravar_prioridade_da_os(17001, 384, prioridade_esperada=382)
    assert p["ok"] is False and "Harmonit" not in p["motivo"] and p["gravou"] is (None if incerto else False)
    assert [c[0] for c in chamadas] == ["interna", "interna"]          # nenhuma ida ao Harmonit, nenhum espelho


ENDERECO = {"cep": "13270000", "endereco": "Rua A", "numero": "80", "bairro": "Centro", "cidade": "Valinhos", "uf": "SP", "complemento": None}


def test_endereco_e_valores_desligados_vao_ao_harmonit_com_espelho(monkeypatch):
    chamadas = _duplos(monkeypatch, set(), {"ok": True})
    fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO)
    fpsl_ponte.gravar_valores_de_servico(17001, 70, 31.1, por="Iago", detalhe="orçamento 9")
    assert [c[:2] for c in chamadas] == [("harmonit", "/api/os/endereco"), ("espelho", 17001), ("harmonit", "/api/os/valores-de-servico"), ("espelho", 17001)]


def test_endereco_e_valores_ligados_vao_a_interna_com_o_mesmo_corpo(monkeypatch):
    chamadas = _duplos(monkeypatch, {"endereco", "valores"}, {"ok": True, "gravou": True})
    fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO, conferir=True)
    fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO)
    fpsl_ponte.gravar_valores_de_servico(17001, 70, 31.1, por="Iago", detalhe="orçamento 9")
    fpsl_ponte.gravar_situacao_da_os(17001, 15694, situacao_esperada=1316)          # esta não foi ligada
    assert chamadas[0] == ("interna", "endereco", {"numero_os": 17001, "conferir": True, **ENDERECO})
    assert chamadas[1] == ("interna", "endereco", {"numero_os": 17001, "conferir": False, **ENDERECO})
    assert chamadas[2] == ("interna", "valores", {"numero_os": 17001, "pagamento": 70.0, "km": 31.1, "por": "Iago", "detalhe": "orçamento 9", "conferir": False})
    assert [c[0] for c in chamadas[3:]] == ["harmonit", "espelho"]


def test_endereco_e_valores_falha_da_interna_e_resposta_sem_ida_ao_harmonit(monkeypatch):
    chamadas = _duplos(monkeypatch, {"endereco", "valores"}, fpsl_ponte._recusa_da_interna("não foi possível falar com a OS interna. Nada foi escrito", "interna_fora_do_ar"))
    e = fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO)
    v = fpsl_ponte.gravar_valores_de_servico(17001, 70, 31.1)
    assert e == {"ok": False, "numero_os": 17001, "motivo": "não foi possível falar com a OS interna. Nada foi escrito"}
    assert v["ok"] is False and v["gravou"] is False and "OS interna" in v["motivo"] and "Harmonit" not in v["motivo"]
    assert [c[0] for c in chamadas] == ["interna", "interna"]


def test_endereco_e_valores_cada_um_com_o_seu_interruptor(monkeypatch):
    chamadas = _duplos(monkeypatch, {"valores"}, {"ok": True, "gravou": True})
    fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO)
    fpsl_ponte.gravar_valores_de_servico(17001, 70, 31.1)
    assert [c[:2] for c in chamadas] == [("harmonit", "/api/os/endereco"), ("espelho", 17001), ("interna", "valores")]
    chamadas = _duplos(monkeypatch, {"endereco"}, {"ok": True, "gravou": True})
    fpsl_ponte.gravar_endereco_da_os(17001, ENDERECO)
    fpsl_ponte.gravar_valores_de_servico(17001, 70, 31.1)
    assert [c[:2] for c in chamadas] == [("interna", "endereco"), ("harmonit", "/api/os/valores-de-servico"), ("espelho", 17001)]


import datetime as _dt

INICIO = _dt.datetime(2026, 12, 20, 9, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=-3)))
FIM = _dt.datetime(2026, 12, 20, 11, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=-3)))


def _agenda(monkeypatch, ligadas, interna):
    chamadas = _duplos(monkeypatch, ligadas, interna)
    fpsl_ponte.agendar_tecnico(numero_os=17001, inicio=INICIO, fim=FIM, tecnico_telefone="+5519997394026", tecnico_id=14262, tecnico_nome="Franck")
    fpsl_ponte.cancelar_agendamento(numero_os=17001, agendamento_id=991822, vinculo_id=1195432, vinculo_criado=True)
    fpsl_ponte.reagendar_tecnico(numero_os=17001, inicio=INICIO, fim=None, agendamento_id_antigo=991822, vinculo_id_antigo=1195432, vinculo_criado=True, tecnico_id=14262)
    return chamadas


def test_agenda_desligada_vai_ao_harmonit_com_espelho(monkeypatch):
    chamadas = _agenda(monkeypatch, set(), {"ok": True})
    assert [c[:2] for c in chamadas] == [("harmonit", "/api/os/agendar-tecnico"), ("espelho", 17001), ("harmonit", "/api/os/cancelar-agendamento"), ("espelho", 17001),
                                         ("harmonit", "/api/os/reagendar-tecnico"), ("espelho", 17001)]


def test_agenda_ligada_vai_a_interna_com_o_mesmo_corpo(monkeypatch):
    chamadas = _agenda(monkeypatch, {"agendar", "cancelar", "reagendar"}, {"ok": True})
    assert chamadas == [
        ("interna", "agendar", {"numero_os": 17001, "inicio": "2026-12-20T09:00:00-03:00", "tecnico_telefone": "+5519997394026", "tecnico_id": 14262, "tecnico_nome": "Franck", "fim": "2026-12-20T11:00:00-03:00"}),
        ("interna", "cancelar", {"numero_os": 17001, "agendamento_id": 991822, "vinculo_id": 1195432, "vinculo_criado": True}),
        ("interna", "reagendar", {"numero_os": 17001, "inicio": "2026-12-20T09:00:00-03:00", "agendamento_id_antigo": 991822, "vinculo_id_antigo": 1195432, "vinculo_criado": True,
                                  "tecnico_telefone": None, "tecnico_id": 14262, "tecnico_nome": None})]


def test_agenda_falha_da_interna_e_resposta_sem_ida_ao_harmonit(monkeypatch):
    chamadas = _duplos(monkeypatch, {"agendar", "cancelar", "reagendar"}, fpsl_ponte._recusa_da_interna("não foi possível falar com a OS interna. Nada foi escrito", "interna_fora_do_ar"))
    a = fpsl_ponte.agendar_tecnico(numero_os=17001, inicio=INICIO, tecnico_id=14262)
    c = fpsl_ponte.cancelar_agendamento(numero_os=17001, agendamento_id=1, vinculo_id=1, vinculo_criado=True)
    g = fpsl_ponte.reagendar_tecnico(numero_os=17001, inicio=INICIO, agendamento_id_antigo=1, vinculo_id_antigo=1, vinculo_criado=True)
    assert a["ok"] is False and c == {"ok": False, "apagou": False, "numero_os": 17001, "motivo": "não foi possível falar com a OS interna. Nada foi escrito"}
    assert g["ok"] is False and g["reagendou"] is False and g["apagou_o_antigo"] is False
    assert all("Harmonit" not in x["motivo"] for x in (a, c, g)) and [x[0] for x in chamadas] == ["interna"] * 3


def test_as_tres_da_agenda_tem_um_interruptor_so(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    banco = {"os_escrita_agenda": "interna", "os_escrita_agendar": "harmonit"}
    lidas = []
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda sql, args=None: (lidas.append(args[0]), ({"valor": banco[args[0]]} if args[0] in banco else None))[1])
    assert all(fpsl_ponte._escrita_na_interna(n) for n in ("agendar", "cancelar", "reagendar"))
    assert lidas == ["os_escrita_agenda"] * 3
    assert fpsl_ponte._escrita_na_interna("situacao") is False


def test_as_sete_escritas_prontas_tem_rota_e_criar_nao():
    # o caminho de cada uma, por inteiro: é o que o FPSL interno monta em `/api/ponte-os/...`
    assert fpsl_ponte.ROTAS_DE_ESCRITA_NA_INTERNA == {
        "situacao": "/api/ponte-os/situacao", "prioridade": "/api/ponte-os/prioridade", "endereco": "/api/ponte-os/endereco",
        "valores": "/api/ponte-os/valores-de-servico", "agendar": "/api/ponte-os/agendar-tecnico",
        "cancelar": "/api/ponte-os/cancelar-agendamento", "reagendar": "/api/ponte-os/reagendar-tecnico"}
    assert fpsl_ponte.ROTAS_DE_ESCRITA_NA_INTERNA["valores"] == "/api/ponte-os/valores-de-servico"


def test_dentro_de_teste_e_para_nome_desconhecido_o_interruptor_fica_desligado(monkeypatch):
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda sql, args=None: {"valor": "interna"})
    assert fpsl_ponte._escrita_na_interna("situacao") is False
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert fpsl_ponte._escrita_na_interna("situacao") is True and fpsl_ponte._escrita_na_interna("prioridade") is True
    assert fpsl_ponte._escrita_na_interna("criar") is False            # ainda sem rota do outro lado


def test_o_interruptor_le_a_chave_da_escrita_certa_e_so_liga_com_interna(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    banco = {"os_escrita_situacao": "interna", "os_escrita_prioridade": "harmonit"}
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda sql, args=None: ({"valor": banco[args[0]]} if args[0] in banco else None))
    assert fpsl_ponte._escrita_na_interna("situacao") is True and fpsl_ponte._escrita_na_interna("prioridade") is False

    def cai(sql, args=None):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(fpsl_ponte.banco, "um", cai)
    assert fpsl_ponte._escrita_na_interna("situacao") is False


def _rede(monkeypatch, resposta):
    pedidos = []

    def post(url, **k):
        pedidos.append((url, k))
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(fpsl_ponte.httpx, "post", post)
    monkeypatch.setattr(ponte_fpsl_interno, "_chave", lambda: "chave-do-servico")
    return pedidos


def test_a_chamada_a_interna_leva_a_chave_e_o_cabecalho_da_ponte_de_os(monkeypatch):
    pedidos = _rede(monkeypatch, httpx.Response(200, json=OK_SIT))
    assert fpsl_ponte._postar_na_interna("situacao", {"numero_os": 17001, "situacao_id": 15694}) == OK_SIT
    url, k = pedidos[0]
    assert url == ponte_fpsl_interno.BASE + "/api/ponte-os/situacao" and k["json"] == {"numero_os": 17001, "situacao_id": 15694}
    assert k["headers"] == {"X-Interno-Key": "chave-do-servico", "X-Ponte-Os": "1"} and k["timeout"] == 20.0


@pytest.mark.parametrize("resposta,causa,incerto", [
    (httpx.Response(404, json={"detail": "OS 17001 nao encontrada"}), "os_fora_da_interna", False),
    (httpx.Response(422, json={"detail": "prioridade 999 nao existe"}), "interna_recusou", False),
    (httpx.Response(500, text="erro"), "interna_recusou", False),
    (httpx.Response(200, text="<html>"), "interna_sem_resposta", True),
    (httpx.ReadTimeout("tempo"), "interna_sem_resposta", True),
    (httpx.ConnectError("recusada"), "interna_fora_do_ar", False)])
def test_cada_falha_da_interna_tem_causa_propria(monkeypatch, resposta, causa, incerto):
    _rede(monkeypatch, resposta)
    with pytest.raises(fpsl_ponte.FpslIndisponivel) as e:
        fpsl_ponte._postar_na_interna("situacao", {"numero_os": 17001, "situacao_id": 15694})
    assert e.value.causa == causa and e.value.incerto is incerto and "Harmonit" not in str(e.value)
    if causa == "interna_recusou" and resposta.status_code == 422:
        assert "prioridade 999 nao existe" in str(e.value)
