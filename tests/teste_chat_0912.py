"""Chat interno, 09/12: a sala fixa "Anotações" e o hub de anexos.

🔵 Dele: *"possibilidade de ter uma conversa fixa interna chamada 'Anotações'"*
e o hub de anexos *"andar nas mídias, por tipo, para esquerda e direita"*, em
MODAL (decisão de 09/12).

⚠️ A migração 137 (tipo de sala `anotacoes`) é aplicada na publicação. Antes
dela, roda o teste do lado "sem migração" (recusa clara, lista intacta); depois
dela, rodam os da sala. Os do hub não dependem da migração.

Escrito ANTES do código (M17.1). Banco de PRODUÇÃO, logins `zz_teste_chat0912_`.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
pytest.importorskip("psycopg")

from movizap import banco, chat  # noqa: E402

LOGIN = "zz_teste_chat0912_"


def limpar():
    alvo = """(SELECT sala_id FROM chat_membro WHERE atendente_id IN
                 (SELECT id FROM atendente WHERE login LIKE %s)
               UNION
               SELECT sala_id FROM chat_mensagem WHERE atendente_id IN
                 (SELECT id FROM atendente WHERE login LIKE %s))"""
    salas = [r["sala_id"] for r in banco.varios(alvo.strip()[1:-1], (LOGIN + "%", LOGIN + "%"))]
    if salas:
        banco.executar("DELETE FROM chat_mensagem WHERE sala_id = ANY(%s)", (salas,))
        banco.executar("DELETE FROM midia WHERE sala_id = ANY(%s)", (salas,))
        banco.executar("DELETE FROM chat_sala WHERE id = ANY(%s)", (salas,))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def gente():
    limpar()
    ids = []
    for n in ("ana", "bruno"):
        ids.append(banco.um(
            """INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo)
               VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id""",
            (f"Teste {n}", LOGIN + n, f"{LOGIN}{n}@movisat.com.br"))["id"])
    yield {"ana": ids[0], "bruno": ids[1]}
    limpar()


def migrada() -> bool:
    r = banco.um("SELECT pg_get_constraintdef(oid) d FROM pg_constraint "
                 "WHERE conname = 'chat_sala_tipo_check'")
    return bool(r and "anotacoes" in r["d"])


# ============================================================================
# Anotações
# ============================================================================
def test_sem_a_migracao_a_recusa_e_clara_e_a_lista_nao_quebra(gente):
    if migrada():
        pytest.skip("migração 137 já aplicada: vale o lado de cima")
    r = chat.anotacoes(gente["ana"])
    assert r["ok"] is False and "Anotações" in r["motivo"]
    assert isinstance(chat.salas(gente["ana"]), list)


@pytest.mark.skipif("not migrada()", reason="migração 137 ainda não aplicada")
class TestAnotacoes:
    def test_e_uma_por_pessoa_e_so_ela_dentro(self, gente):
        a1 = chat.anotacoes(gente["ana"])
        a2 = chat.anotacoes(gente["ana"])
        assert a1["ok"] and a1["sala_id"] == a2["sala_id"]
        assert [m["atendente_id"] for m in chat.membros(a1["sala_id"])] == [gente["ana"]]
        b = chat.anotacoes(gente["bruno"])
        assert b["sala_id"] != a1["sala_id"]

    def test_fica_no_topo_da_lista_com_o_nome(self, gente):
        d = chat.abrir_direta(gente["ana"], gente["bruno"])["sala_id"]
        chat.escrever(d, gente["bruno"], "oi")
        a = chat.anotacoes(gente["ana"])["sala_id"]
        lista = chat.salas(gente["ana"])
        assert lista[0]["id"] == a
        assert lista[0]["tipo"] == "anotacoes" and lista[0]["nome"] == "Anotações"

    def test_ninguem_entra_e_nao_se_esconde(self, gente):
        a = chat.anotacoes(gente["ana"])["sala_id"]
        assert chat.adicionar_ao_grupo(a, gente["ana"], gente["bruno"])["ok"] is False
        assert chat.esconder(a, gente["ana"])["ok"] is False

    def test_escreve_e_nao_conta_como_nao_lida(self, gente):
        a = chat.anotacoes(gente["ana"])["sala_id"]
        assert chat.escrever(a, gente["ana"], "lembrar dos chips")["ok"]
        sala = next(s for s in chat.salas(gente["ana"]) if s["id"] == a)
        assert sala["nao_lidas"] == 0


# ============================================================================
# Hub de anexos
# ============================================================================
def test_o_hub_lista_os_anexos_por_tipo_do_mais_novo(gente, monkeypatch, tmp_path):
    from movizap import midia
    monkeypatch.setattr(midia, "RAIZ", tmp_path)
    s = chat.abrir_direta(gente["ana"], gente["bruno"])["sala_id"]
    chat.escrever_com_arquivo(s, gente["ana"], b"zz img 1", "image/png", "a.png", "")
    chat.escrever_com_arquivo(s, gente["bruno"], b"zz doc 1", "application/pdf", "b.pdf", "contrato")
    chat.escrever_com_arquivo(s, gente["ana"], b"zz img 2", "image/jpeg", "c.jpg", "")
    chat.escrever(s, gente["ana"], "texto sem anexo")
    r = chat.anexos(s, gente["ana"])
    assert r["ok"] is True
    assert r["contagem"] == {"imagem": 2, "video": 0, "audio": 0, "documento": 1}
    assert [x["nome"] for x in r["itens"] if x["tipo"] == "imagem"] == ["c.jpg", "a.png"]
    doc = next(x for x in r["itens"] if x["tipo"] == "documento")
    assert doc["autor"] == "Teste bruno" and doc["texto"] == "contrato"
    for x in r["itens"]:
        assert x["midia_id"] and x["mensagem_id"] and x["criada_em"]


def test_quem_nao_esta_na_sala_nao_ve_os_anexos(gente):
    s = chat.abrir_direta(gente["ana"], gente["bruno"])["sala_id"]
    intruso = banco.um(
        """INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo)
           VALUES ('Teste intruso', %s, %s, 'x', 'atendimento', true) RETURNING id""",
        (LOGIN + "intruso", LOGIN + "intruso@movisat.com.br"))["id"]
    assert chat.anexos(s, intruso)["ok"] is False


def test_anexo_de_mensagem_apagada_sai_do_hub_para_quem_nao_e_owner(gente, monkeypatch, tmp_path):
    from movizap import midia
    monkeypatch.setattr(midia, "RAIZ", tmp_path)
    s = chat.abrir_direta(gente["ana"], gente["bruno"])["sala_id"]
    r = chat.escrever_com_arquivo(s, gente["bruno"], b"zz apagar", "image/png", "x.png", "")
    chat.apagar_propria(s, r["mensagem_id"], gente["bruno"])
    assert chat.anexos(s, gente["ana"])["contagem"]["imagem"] == 0


def test_a_rota_do_hub_e_a_de_anotacoes_existem():
    from movizap import main
    caminhos = {(m, r.path) for r in main.app.routes for m in getattr(r, "methods", set())}
    assert ("GET", "/api/chat/salas/{sala_id}/anexos") in caminhos
    assert ("POST", "/api/chat/anotacoes") in caminhos
