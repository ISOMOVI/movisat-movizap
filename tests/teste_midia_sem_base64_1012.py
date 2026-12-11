"""Mídia do cliente que chega pelo webhook SEM o arquivo é buscada na hora (10/12/2026).

🔵 Dele: *"as figurinhas recebidas nas conversas do whatsapp estão funcionando
normalmente? arquivos chegando também? bom validar"*. Medido: em 10/12 a
Evolution mandou o `messages.upsert` de um PDF de 1,9 MB (2 vezes) SEM
`message.base64`, e o painel gravou a mensagem sem a mídia, calado; 8 de 08/12
idem. `rebaixar_midia` (só leitura na Evolution) recuperou as 10. Agora o
processamento do webhook anota a mensagem do cliente sem arquivo e, DEPOIS do
lote (fora da transação: é HTTP), busca o arquivo pelo mesmo `rebaixar`.

🚨 Escrito ANTES do código. A Evolution é fingida NA BORDA (`pedir`).
"""
import base64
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

FONE = "+5599933381012"
PREFIXO = "ZZ-SEM-B64-1012-"
BYTES = os.urandom(48) + b"zz-sem-base64-1012"


def limpar():
    for m in banco.varios("""SELECT md.id, md.caminho FROM midia md JOIN conversa c ON c.id = md.conversa_id
                              WHERE c.telefone_e164 = %s""", (FONE,)):
        banco.executar("UPDATE mensagem SET midia_id = NULL WHERE midia_id = %s", (m["id"],))
        banco.executar("DELETE FROM midia WHERE id = %s", (m["id"],))
        if not banco.um("SELECT 1 AS x FROM midia WHERE caminho = %s", (m["caminho"],)):
            try:
                os.remove(m["caminho"])
            except FileNotFoundError:
                pass
    banco.executar("DELETE FROM mensagem WHERE conversa_id IN (SELECT id FROM conversa WHERE telefone_e164 = %s)", (FONE,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 = %s", (FONE,))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def conversa():
    limpar()
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    cid = banco.um("INSERT INTO conversa (canal_id, telefone_e164, estado) VALUES (%s, %s, 'nova') RETURNING id",
                   (canal["id"], FONE))["id"]
    yield cid
    limpar()


def _corpo(id_externo, mensagem, de_mim=False):
    return {"event": "messages.upsert", "instance": "atendimento",
            "data": {"key": {"id": id_externo, "fromMe": de_mim, "remoteJid": "5599933381012@s.whatsapp.net"},
                     "message": mensagem, "messageTimestamp": 1765400000, "pushName": "Sentinela"}}


def _gravar(conversa_id, id_externo, mensagem, de_mim=False):
    from movizap import conversas
    faltando = []
    canal_id = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")["id"]
    evento = {"id": 0, "canal_id": canal_id, "instancia": "atendimento", "evento": "messages.upsert",
              "id_externo": id_externo, "telefone": FONE}
    corpo = _corpo(id_externo, mensagem, de_mim)
    with banco.cursor() as cur:
        cur.execute("SELECT 1")  # mesma transação do processamento
        conversas._gravar_mensagem(cur, evento, corpo, [], faltando)
    return faltando


def test_documento_do_cliente_sem_base64_fica_anotado(conversa):
    falt = _gravar(conversa, PREFIXO + "doc", {"documentMessage": {"fileName": "contrato.pdf",
                                                                 "mimetype": "application/pdf"}})
    assert falt == [PREFIXO + "doc"]


def test_com_base64_nao_anota(conversa):
    falt = _gravar(conversa, PREFIXO + "img", {"imageMessage": {"mimetype": "image/jpeg"},
                                               "base64": base64.b64encode(BYTES).decode()})
    assert falt == []


def test_texto_e_nossa_midia_nao_anotam(conversa):
    assert _gravar(conversa, PREFIXO + "txt", {"conversation": "oi"}) == []
    assert _gravar(conversa, PREFIXO + "nossa", {"stickerMessage": {}}, de_mim=True) == []


def test_buscar_agora_guarda_o_arquivo(conversa):
    from movizap import rebaixar_midia
    _gravar(conversa, PREFIXO + "fig", {"stickerMessage": {"mimetype": "image/webp"}})
    chamadas = []

    def pedir(metodo, caminho, corpo):
        chamadas.append(corpo["message"]["key"]["id"])
        return {"base64": base64.b64encode(BYTES).decode(), "mimetype": "image/webp"}
    contas = rebaixar_midia.buscar_agora([PREFIXO + "fig"], pedir=pedir)
    assert contas["recuperadas"] == 1 and chamadas == [PREFIXO + "fig"]
    mid = banco.um("SELECT midia_id FROM mensagem WHERE id_externo = %s", (PREFIXO + "fig",))["midia_id"]
    assert mid is not None
    assert Path(banco.um("SELECT caminho FROM midia WHERE id = %s", (mid,))["caminho"]).read_bytes() == BYTES
    assert rebaixar_midia.buscar_agora([]) is None


def test_o_lote_busca_depois_da_transacao():
    """`processar_pendentes` chama `buscar_agora` com o que ficou sem arquivo,
    FORA do `with banco.cursor()` (é HTTP), e uma falha não derruba o lote."""
    fonte = (Path(__file__).parent.parent / "movizap" / "conversas.py").read_text(encoding="utf-8")
    corpo = fonte.split("def processar_pendentes", 1)[1].split("\ndef ", 1)[0]
    assert "_gravar_mensagem(cur, evento, corpo, a_olhar, sem_arquivo)" in corpo
    trecho = corpo.split("rebaixar_midia.buscar_agora(sem_arquivo)", 1)
    assert len(trecho) == 2, "o lote não busca as mídias sem arquivo"
    assert "except Exception" in trecho[1][:400]
