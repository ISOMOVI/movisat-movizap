"""A mudança do ERP já aceita FECHA a linha que ficou aberta — 09/12/2026.

📏 O defeito: as linhas das OS 17054 e 17114 nasceram em 18/11, ANTES de o
`fechar=True` existir, e ficaram abertas. Desde então, toda noite, `_ja_aceito`
achava a PRÓPRIA linha aberta como "já aceita" e fazia `continue` antes de
`_registrar` -- ninguém mais a fechava. Eram as 2 únicas linhas abertas da
tabela inteira em 09/12.

🔵 Dele, 09/12: *"Fechar e corrigir o defeito"*.

🚨 Escrito ANTES do conserto (M17.1). Faixa própria `9974xx`, apagada no fim.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import auditoria_os, banco  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

OS = 997401
FAIXA = [OS, OS + 1]


def _limpar():
    banco.executar("DELETE FROM auditoria_os WHERE numero_os = ANY(%s)", (FAIXA,))
    banco.executar("DELETE FROM os_passagem WHERE numero_os = ANY(%s)", (FAIXA,))


@pytest.fixture(autouse=True)
def limpo():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


def _leitor(mapa):
    def ler(numero_os):
        v = mapa.get(numero_os)
        return (v, "") if v is not None else (None, "fora do cenario")
    return ler


def test_linha_antiga_ja_aceita_e_FECHADA_na_rodada():
    # A nossa passagem confirmada (a "coluna nossa") e a linha aberta de 18/11.
    banco.executar(
        "INSERT INTO os_passagem (numero_os, de_situacao, para_situacao, ok, em) "
        "VALUES (%s, 251, 16488, true, now() - interval '2 days')", (OS,))
    banco.executar(
        "INSERT INTO auditoria_os (numero_os, coluna_nossa, situacao_do_erp, "
        "  lido_em, cache_de, veredito) "
        "VALUES (%s, 16488, 16490, now() - interval '20 days', now() - interval '20 days', "
        "        'mudou_no_erp')", (OS,))
    auditoria_os.auditar(ler=_leitor({OS: 16490}))
    abertas = banco.varios(
        "SELECT id FROM auditoria_os WHERE numero_os = %s AND fechada_em IS NULL", (OS,))
    assert abertas == [], "a linha antiga, já aceita, continuou aberta"
    linha = banco.um("SELECT fechada_como FROM auditoria_os WHERE numero_os = %s", (OS,))
    assert linha["fechada_como"] == "ainda_diferente"


def test_fato_NOVO_no_erp_continua_avisando():
    """Fechar a aceita não pode calar a mudança SEGUINTE (outro valor)."""
    banco.executar(
        "INSERT INTO os_passagem (numero_os, de_situacao, para_situacao, ok, em) "
        "VALUES (%s, 251, 16488, true, now() - interval '2 days')", (OS + 1,))
    banco.executar(
        "INSERT INTO auditoria_os (numero_os, coluna_nossa, situacao_do_erp, "
        "  lido_em, cache_de, veredito, fechada_em, fechada_como) "
        "VALUES (%s, 16488, 16490, now() - interval '20 days', now() - interval '20 days', "
        "        'mudou_no_erp', now() - interval '19 days', 'ainda_diferente')", (OS + 1,))
    r = auditoria_os.auditar(ler=_leitor({OS + 1: 15694}))
    assert r["mudou_no_erp"] == 1, r
