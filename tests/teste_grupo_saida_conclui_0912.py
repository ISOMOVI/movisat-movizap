"""Sair do grupo CONCLUI a conversa (09/12/2026, noite).

🔵 Dele: *"eu sai do grupo EC33/J16 mas ele permanece aparecendo, pq nao sumiu
se sai pelo numero da empresa?"*. 📏 Medido: a conversa 158097 ficou com
`saimos_do_grupo_em` gravado (17:47) e estado `nova` -- a saída marcava e
registrava o evento, mas não concluía, e a lista de abertas continuava a
mostrá-la. 🚨 Escrito ANTES do código (M17.1). Evolution fingida na borda;
conversa de sentinela, apagada antes e depois.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import banco, conversas, evolution  # noqa: E402

JID = "120363999999990912@g.us"


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM mensagem WHERE conversa_id IN "
                   "(SELECT id FROM conversa WHERE grupo_jid = %s)", (JID,))
    banco.executar("DELETE FROM conversa WHERE grupo_jid = %s", (JID,))


@pytest.fixture()
def grupo():
    limpar()
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    try:
        cid = banco.um(
            """INSERT INTO conversa (canal_id, tipo, grupo_jid, grupo_nome, estado)
               VALUES (%s, 'grupo', %s, 'zz grupo que sai 0912', 'nova') RETURNING id""",
            (canal["id"], JID))["id"]
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"esquema sem grupo: {e}")
    yield cid
    limpar()


def test_sair_do_grupo_conclui_e_some_das_abertas(grupo, monkeypatch):
    monkeypatch.setattr(evolution, "sair_do_grupo", lambda i, j: {})
    r = conversas.sair_do_grupo(grupo, None, "SAIR")
    assert r["ok"], r
    linha = banco.um("SELECT estado, saimos_do_grupo_em FROM conversa WHERE id = %s", (grupo,))
    assert linha["saimos_do_grupo_em"] is not None
    assert linha["estado"] == "resolvida"
    abertas = {c["id"] for c in conversas.listar(limite=2000)
               if c.get("estado") != "resolvida"}
    assert grupo not in abertas
