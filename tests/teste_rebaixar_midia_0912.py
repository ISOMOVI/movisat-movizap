"""A importação do histórico busca os ARQUIVOS das mídias sozinha (09/12/2026).

Antes era o passo 5b manual do `docs/17` (`scripts/rebaixar_midia_0912.py`).
Ver o docstring de `movizap/rebaixar_midia.py`.

🚨 Escrito ANTES do código (M17.1). A Evolution é fingida NA BORDA (a função
`pedir`, que é a chamada HTTP); o resto -- `midia.extrair`, `midia.guardar`, o
UPDATE da mensagem -- roda de verdade. Conversa, mensagens, linhas de `midia` e
o ARQUIVO no disco são de sentinela e saem antes e depois (a suíte roda contra
a base de PRODUÇÃO).
"""
import base64
import importlib.util
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

FONE = "+5599933380000"
PREFIXO_ID = "ZZ-REBAIXAR-0912-"


def limpar():
    for m in banco.varios(
            """SELECT md.id, md.caminho FROM midia md
                JOIN conversa c ON c.id = md.conversa_id
               WHERE c.telefone_e164 = %s""", (FONE,)):
        banco.executar("UPDATE mensagem SET midia_id = NULL WHERE midia_id = %s", (m["id"],))
        banco.executar("DELETE FROM midia WHERE id = %s", (m["id"],))
        # o arquivo é por hash; só sai se nenhuma outra linha aponta para ele
        if not banco.um("SELECT 1 AS x FROM midia WHERE caminho = %s", (m["caminho"],)):
            try:
                os.remove(m["caminho"])
            except FileNotFoundError:
                pass
    banco.executar(
        """DELETE FROM mensagem WHERE conversa_id IN
           (SELECT id FROM conversa WHERE telefone_e164 = %s)""", (FONE,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 = %s", (FONE,))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def cena():
    limpar()
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    conversa = banco.um(
        "INSERT INTO conversa (canal_id, telefone_e164, estado) VALUES (%s, %s, 'nova') RETURNING id",
        (canal["id"], FONE))["id"]
    ids = {}
    for nome, direcao, tipo in (("imagem", "entrada", "imagem"),
                                ("nossa", "saida", "imagem"),
                                ("texto", "entrada", "texto"),
                                ("sem_na_evolution", "entrada", "audio")):
        ids[nome] = banco.um(
            """INSERT INTO mensagem (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                                    criada_em)
               VALUES (%s, %s, %s, %s, %s, NULL, now()) RETURNING id""",
            (conversa, PREFIXO_ID + nome, direcao,
             "cliente" if direcao == "entrada" else "atendente", tipo))["id"]
    yield ids
    limpar()


def _midia_de(mensagem_id):
    return banco.um("SELECT midia_id FROM mensagem WHERE id = %s", (mensagem_id,))["midia_id"]


BYTES = os.urandom(64) + b"zz-rebaixar-0912"


def evolution_fingida(chamadas):
    def pedir(metodo, caminho, corpo):
        chamadas.append((metodo, caminho, corpo["message"]["key"]["id"]))
        if corpo["message"]["key"]["id"].endswith("sem_na_evolution"):
            return {}
        return {"base64": base64.b64encode(BYTES).decode(), "mimetype": "image/jpeg"}
    return pedir


def test_so_as_midias_do_cliente_sem_arquivo_entre_as_pedidas(cena):
    from movizap import rebaixar_midia
    ids = [PREFIXO_ID + n for n in ("imagem", "nossa", "texto", "sem_na_evolution")]
    alvo = {a["id"] for a in rebaixar_midia.sem_arquivo(ids + [None, ""])}
    assert alvo == {cena["imagem"], cena["sem_na_evolution"]}
    assert rebaixar_midia.sem_arquivo([]) == []


def test_busca_guarda_e_liga_a_mensagem_ao_arquivo(cena):
    from movizap import rebaixar_midia
    chamadas = []
    linhas = rebaixar_midia.sem_arquivo([PREFIXO_ID + "imagem", PREFIXO_ID + "sem_na_evolution"])
    contas = rebaixar_midia.rebaixar(linhas, pedir=evolution_fingida(chamadas))
    assert contas == {"pedidas": 2, "recuperadas": 1, "sem_arquivo_na_evolution": 1,
                      "ilegiveis": 0, "erros": 0}
    assert all(c[0] == "POST" and c[1] == "/chat/getBase64FromMediaMessage/atendimento"
               for c in chamadas)
    mid = _midia_de(cena["imagem"])
    assert mid is not None
    linha = banco.um("SELECT caminho, mime, tamanho FROM midia WHERE id = %s", (mid,))
    assert Path(linha["caminho"]).read_bytes() == BYTES
    assert linha["mime"] == "image/jpeg" and linha["tamanho"] == len(BYTES)
    assert _midia_de(cena["sem_na_evolution"]) is None
    # rodar de novo não pede de novo o que já tem arquivo
    assert [a["id"] for a in rebaixar_midia.sem_arquivo([PREFIXO_ID + "imagem"])] == []


def test_uma_que_falha_nao_para_as_outras(cena):
    from movizap import rebaixar_midia

    def pedir(metodo, caminho, corpo):
        if corpo["message"]["key"]["id"].endswith("sem_na_evolution"):
            raise RuntimeError("Evolution fora")
        return {"base64": base64.b64encode(BYTES).decode(), "mimetype": "image/jpeg"}
    linhas = rebaixar_midia.sem_arquivo([PREFIXO_ID + "sem_na_evolution", PREFIXO_ID + "imagem"])
    contas = rebaixar_midia.rebaixar(linhas, pedir=pedir)
    assert contas["erros"] == 1 and contas["recuperadas"] == 1


def test_a_importacao_chama_a_recuperacao_no_fim_do_gravar(monkeypatch):
    """A ligação: `--gravar` passa os ids que importou para `rebaixar_midia`.
    Leitura do Evolution e gravação fingidas -- nada toca o banco aqui."""
    spec = importlib.util.spec_from_file_location(
        "importar_historico_rebaixar", "/home/claude/movizap_painel/scripts/importar_historico.py")
    imp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(imp)
    from movizap import rebaixar_midia
    linhas = [{"key": {"id": "ZZ-A"}, "messageTimestamp": 1796730000},
              {"key": {"id": "ZZ-B"}, "messageTimestamp": 1796730001}]
    monkeypatch.setattr(imp, "ler_do_evolution", lambda de, ate: linhas)
    monkeypatch.setattr(imp, "faltando_no_painel", lambda ls: ls)
    monkeypatch.setattr(imp, "gravar", lambda ls, canal_id: {"gravadas": len(ls)})
    pedidos = {}
    monkeypatch.setattr(rebaixar_midia, "sem_arquivo",
                        lambda ids: pedidos.setdefault("ids", ids) and [])
    monkeypatch.setattr(rebaixar_midia, "rebaixar", lambda ls: {"pedidas": len(ls)})
    assert imp.main(["--gravar"]) == 0
    assert pedidos["ids"] == ["ZZ-A", "ZZ-B"]
    # sem --gravar, nada é buscado
    pedidos.clear()
    assert imp.main([]) == 0
    assert pedidos == {}
