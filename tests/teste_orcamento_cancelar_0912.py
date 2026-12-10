"""Orçamento ganha "cancelar" (09/12/2026, M9).

🔵 Dele, 09/12: *"3 sim"* a "Orçamento com 'cancelar': marcar como cancelado
com motivo, sem apagar?".

O que se prova:
- cancelar exige MOTIVO e grava quem e quando; NÃO apaga (linha e itens ficam);
- cancelado sai da SOMA e da CONTAGEM de emitidos da aba, mas continua na lista;
- no mapa OS -> orçamento do card, o cancelado sai e o anterior válido volta;
- cancelar duas vezes é recusado; reemitir depois de cancelar funciona;
- a rota exige a mesma tela de quem emite (`ATD_1.2`).

🚨 Escrito ANTES do código (M17.1). 🚨 Depende da migração 140
(`orcamento.cancelado_*`): sem ela este arquivo FALHA de propósito, dizendo
qual migração falta -- pular calado seria verde falso.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")
pytest.importorskip("fpdf")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, fpsl_ponte, main, orcamento, orcamento_consulta  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

CLIENTE = "Zz Teste OrcCancela"
LOGIN = "zz_teste_orccanc_"
ITENS = [{"servico": "PAGAMENTO DE TECNICO", "preco_unit": "100.00",
          "quantidade": "1", "unidade": "un"}]
OS_A = 999_101     # OS fictícia, fora da faixa real
OS_B = 999_102



@pytest.fixture(scope="module", autouse=True)
def _pool_aberto_no_modulo():
    """O shutdown do TestClient fecha o pool no meio do teste; aqui ele fica aberto."""
    fechar_real = banco.fechar
    banco.fechar = lambda: None
    banco.abrir()
    yield
    banco.fechar = fechar_real


def limpar():
    banco.executar(
        """DELETE FROM orcamento_item WHERE orcamento_id IN
            (SELECT o.id FROM orcamento o JOIN atendente a ON a.id = o.criado_por
              WHERE a.login LIKE %s)""", (LOGIN + "%",))
    banco.executar("""DELETE FROM orcamento WHERE criado_por IN
                        (SELECT id FROM atendente WHERE login LIKE %s)""", (LOGIN + "%",))
    banco.executar("""DELETE FROM conversa WHERE contato_id IN
                        (SELECT id FROM contato WHERE nome LIKE %s)""", (CLIENTE + "%",))
    banco.executar("DELETE FROM contato WHERE nome LIKE %s", (CLIENTE + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    tem = banco.um("""SELECT count(*) n FROM information_schema.columns
                       WHERE table_name = 'orcamento' AND column_name = 'cancelado_em'""")["n"]
    if not tem:
        pytest.fail("migração 140 (orcamento.cancelado_*) não aplicada")
    limpar()
    numero_antes = orcamento.proximo_numero()
    with banco.cursor() as cur:
        cur.execute("""INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo)
                       VALUES (%s,%s,%s,'x','atendimento',true) RETURNING id""",
                    ("Zz OrcCancela", LOGIN + "1", LOGIN + "1@teste.invalid"))
        atendente = cur.fetchone()["id"]
        cur.execute("""INSERT INTO contato (nome, relacao, origem, ativo)
                       VALUES (%s,'tecnico','movizap',true) RETURNING id""",
                    (CLIENTE + " Tecnico",))
        tecnico = cur.fetchone()["id"]
        cur.execute("SELECT id FROM canal WHERE instancia = 'atendimento'")
        canal = cur.fetchone()
        if not canal:
            pytest.skip("canal atendimento não cadastrado")
        cur.execute("""INSERT INTO conversa (canal_id, contato_id, telefone_e164, estado,
                                             ultima_atividade_em, criada_em)
                       VALUES (%s,%s,%s,'humano',now(),now()) RETURNING id""",
                    (canal["id"], tecnico, "+5518977770099"))
        conversa = cur.fetchone()["id"]
    yield {"atendente": atendente, "tecnico": tecnico, "conversa": conversa}
    limpar()
    orcamento.definir_proximo_numero(numero_antes)
    assert orcamento.proximo_numero() == numero_antes


def emitir(base, ordens):
    return orcamento.emitir(
        conversa_id=base["conversa"], tecnico_contato_id=base["tecnico"],
        tecnico_nome="Zz Tecnico", ordens=list(ordens), itens=ITENS,
        criado_por=base["atendente"], enviar_na_conversa=lambda *a: {"ok": True})


def test_cancelar_exige_motivo_e_nao_apaga(base):
    o = emitir(base, [OS_A])
    with pytest.raises(ValueError):
        orcamento.cancelar(o["id"], motivo="   ", atendente_id=base["atendente"])
    r = orcamento.cancelar(o["id"], motivo="valor errado", atendente_id=base["atendente"])
    assert r["cancelado_em"] and r["cancelado_por"] == base["atendente"]
    assert r["cancelado_motivo"] == "valor errado"
    guardado = orcamento.por_id(o["id"])
    assert guardado is not None and len(guardado["itens"]) == 1, "cancelar não apaga"


def test_cancelar_duas_vezes_e_recusado(base):
    o = emitir(base, [OS_A])
    orcamento.cancelar(o["id"], motivo="dup", atendente_id=base["atendente"])
    with pytest.raises(orcamento.JaCancelado):
        orcamento.cancelar(o["id"], motivo="de novo", atendente_id=base["atendente"])


def test_cancelado_sai_da_soma_e_da_contagem_mas_aparece(base):
    o1 = emitir(base, [OS_B])
    o2 = emitir(base, [OS_B])
    filtro = {"tecnico_contato_id": base["tecnico"]}
    antes = orcamento_consulta.consultar(**filtro)
    orcamento.cancelar(o2["id"], motivo="errado", atendente_id=base["atendente"])
    depois = orcamento_consulta.consultar(**filtro)
    assert depois["soma_centavos"] == antes["soma_centavos"] - o2["total_centavos"]
    assert depois["total"] == antes["total"] - 1
    ids = {i["id"]: i for i in depois["itens"]}
    assert o2["id"] in ids, "cancelado continua visível na lista"
    assert ids[o2["id"]]["cancelado_motivo"] == "errado"
    assert o1["id"] in ids and not ids[o1["id"]].get("cancelado_em")
    assert depois["cancelados"] >= 1


def test_mapa_do_card_volta_ao_anterior_valido(base):
    os_c = 999_103
    o1 = emitir(base, [os_c])
    o2 = emitir(base, [os_c])
    assert fpsl_ponte._orcamento_por_os()[os_c]["numero"] == o2["numero"]
    orcamento.cancelar(o2["id"], motivo="trocado", atendente_id=base["atendente"])
    assert fpsl_ponte._orcamento_por_os()[os_c]["numero"] == o1["numero"]
    orcamento.cancelar(o1["id"], motivo="trocado", atendente_id=base["atendente"])
    assert os_c not in fpsl_ponte._orcamento_por_os()


def test_reemitir_depois_de_cancelar(base):
    os_d = 999_104
    o1 = emitir(base, [os_d])
    orcamento.cancelar(o1["id"], motivo="refazer", atendente_id=base["atendente"])
    o2 = emitir(base, [os_d])
    assert o2["numero"] > o1["numero"]
    assert fpsl_ponte._orcamento_por_os()[os_d]["numero"] == o2["numero"]


def test_rota_exige_a_tela_de_quem_emite_e_motivo(base):
    o = emitir(base, [OS_A])
    with TestClient(main.app) as c:
        sem = c.post(f"/api/orcamentos/{o['id']}/cancelar", json={"motivo": "x"})
        assert sem.status_code == 401
        cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN + '1')}"}
        vazio = c.post(f"/api/orcamentos/{o['id']}/cancelar", json={"motivo": ""}, headers=cab)
        assert vazio.status_code == 422
        ok = c.post(f"/api/orcamentos/{o['id']}/cancelar", json={"motivo": "errado"}, headers=cab)
        assert ok.status_code == 200, ok.text
        assert ok.json()["cancelado_motivo"] == "errado"
        de_novo = c.post(f"/api/orcamentos/{o['id']}/cancelar", json={"motivo": "x"}, headers=cab)
        assert de_novo.status_code == 409
        nao_existe = c.post("/api/orcamentos/999999999/cancelar", json={"motivo": "x"}, headers=cab)
        assert nao_existe.status_code == 404
