"""A importação do histórico -- 08/12/2026. Ver o docstring do script.

🚨 NENHUM TESTE AQUI GRAVA. A suíte roda contra a base de produção; o que se
prova é a TRADUÇÃO (linha do Evolution -> evento do webhook), a SELEÇÃO (o que
o painel ainda não tem) e a regra que importa: **a gravação nunca põe conversa
na fila da saudação**.

📏 Medido em 08/12 com a listagem do próprio script: a janela de 30/11
08:20-09:00 tem 34 mensagens no Evolution e 10 de cliente que o painel nunca
mostrou -- as mesmas 10 da perda silenciosa daquele dia.
"""
import contextlib
import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, conversas  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

_spec = importlib.util.spec_from_file_location(
    "importar_historico", "/home/claude/movizap_painel/scripts/importar_historico.py")
imp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(imp)


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    yield


def test_lid_vira_o_telefone_do_remoteJidAlt():
    linha = {"key": {"id": "X1", "fromMe": False, "remoteJid": "1450453573@lid",
                     "remoteJidAlt": "5518998116168@s.whatsapp.net"},
             "message": {"conversation": "oi"}, "messageTimestamp": 1796730000}
    evento, corpo = imp.montar_evento(linha, 86)
    assert evento["telefone"] and evento["telefone"].endswith("18998116168")
    assert evento["id_externo"] == "X1" and evento["instancia"] == "atendimento"
    assert corpo == {"data": linha}


def test_seleciona_so_o_que_o_painel_nao_tem():
    existente = banco.um("SELECT id_externo FROM mensagem WHERE id_externo IS NOT NULL "
                         "ORDER BY id DESC LIMIT 1")["id_externo"]
    linhas = [{"key": {"id": existente}}, {"key": {"id": "NAO-EXISTE-0812"}}, {"key": {}}]
    faltam = imp.faltando_no_painel(linhas)
    assert [x["key"]["id"] for x in faltam] == ["NAO-EXISTE-0812"]


def test_le_o_evolution_na_janela_de_30_11():
    from datetime import datetime
    linhas = imp.ler_do_evolution(datetime.fromisoformat("2026-11-30T08:20:00-03:00"),
                                  datetime.fromisoformat("2026-11-30T09:00:00-03:00"))
    assert len(linhas) == 34
    assert all({"key", "message", "messageTimestamp"} <= set(x) for x in linhas)


def test_gravar_nunca_chama_a_saudacao(monkeypatch):
    """🚨 A regra do script: `_gravar_mensagem` SEM a lista `depois`."""
    chamadas: list = []

    def gravar_falso(*args, **kwargs):
        chamadas.append((args, kwargs))
        return "conversa 1: mensagem texto gravada"

    @contextlib.contextmanager
    def cursor_falso():
        yield None

    monkeypatch.setattr(conversas, "_gravar_mensagem", gravar_falso)
    monkeypatch.setattr(imp.banco, "cursor", cursor_falso)
    contas = imp.gravar([{"key": {"id": "A", "remoteJid": "5518998116168@s.whatsapp.net"}}], 86)
    assert contas["gravadas"] == 1
    (args, kwargs), = chamadas
    assert len(args) == 3 and "depois" not in kwargs, "passou a fila da saudação"
