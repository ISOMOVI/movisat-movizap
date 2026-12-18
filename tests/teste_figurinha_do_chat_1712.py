"""Salvar na coleção a figurinha que chegou pelo Chat interno (17/12/2026).

Dele: *"quando clica na figurinha para salvar, não tem essa função"*. No chat a
figurinha viaja como ARQUIVO `figurinha.<ext>`; só esse arquivo, de imagem,
entra na coleção, e só de uma sala em que a pessoa está.

SEM BANCO E SEM SUBIR O APP: o banco é duplo na borda (`banco.um` e
`banco.executar`), com a linha no formato que o SELECT devolve.
"""
import sys

sys.path.insert(0, "/home/claude/movizap_painel")

from movizap import banco, conversas, main  # noqa: E402

ROTA = "/api/chat/salas/{sala_id}/mensagens/{mensagem_id}/salvar-figurinha"


def _duplo(monkeypatch, linha):
    gravado = []

    def um(sql, params=()):
        if "FROM chat_mensagem" in sql:
            return linha
        if "FROM figurinha" in sql:
            return {"id": 77}
        raise AssertionError(sql)

    monkeypatch.setattr(banco, "um", um)
    monkeypatch.setattr(banco, "executar", lambda sql, params=(): gravado.append((sql, params)) or 1)
    return gravado


def test_figurinha_do_chat_entra_na_colecao_pela_chave_do_arquivo(monkeypatch):
    gravado = _duplo(monkeypatch, {"midia_id": 9001, "hash": "abc123", "mime": "image/webp",
                                   "nome_original": "figurinha.webp"})
    r = conversas.salvar_figurinha_do_chat(55, 1234, 7)
    assert r == {"ok": True, "id": 77}
    sql, params = gravado[0]
    assert "INSERT INTO figurinha" in sql and "ON CONFLICT (atendente_id, chave)" in sql
    assert params == (7, 9001, "abc123")          # dona, mídia e chave; a origem do WhatsApp fica nula


def test_sem_hash_a_chave_e_a_propria_midia(monkeypatch):
    gravado = _duplo(monkeypatch, {"midia_id": 9001, "hash": None, "mime": "image/png",
                                   "nome_original": "Figurinha.PNG"})
    assert conversas.salvar_figurinha_do_chat(55, 1234, 7)["ok"]
    assert gravado[0][1] == (7, 9001, "midia-9001")


def test_recusa_o_que_nao_e_figurinha(monkeypatch):
    for linha in (None,                                                                  # mensagem de outra sala
                  {"midia_id": None, "hash": None, "mime": None, "nome_original": None},  # só texto
                  {"midia_id": 5, "hash": "h", "mime": "image/png", "nome_original": "print.png"},
                  {"midia_id": 5, "hash": "h", "mime": "application/pdf", "nome_original": "figurinha.pdf"}):
        gravado = _duplo(monkeypatch, linha)
        r = conversas.salvar_figurinha_do_chat(55, 1234, 7)
        assert r["ok"] is False and r["status"] == 422
        assert gravado == []


def test_a_rota_existe_e_e_POST():
    achadas = [r for r in main.app.routes if getattr(r, "path", "") == ROTA]
    assert len(achadas) == 1
    assert achadas[0].methods == {"POST"}
