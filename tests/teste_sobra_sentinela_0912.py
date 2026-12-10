"""M20 (09/12): a trava do `conftest` acha sentinela que sobrou.

Prova que a MEDIÇÃO pega a sobra de verdade (andaime antes da trava): cria uma
sentinela de cada tipo, mede, apaga, mede de novo. Tudo sai no `finally`.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("psycopg")

from movizap import banco  # noqa: E402
import sobra_sentinela  # noqa: E402

LOGIN = "zz_teste_sobra_0912"
FONE = "+559993338" + "9999"


def _limpar():
    banco.executar("DELETE FROM conversa WHERE telefone_e164 = %s", (FONE,))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


@pytest.fixture(autouse=True)
def limpo():
    banco.abrir()
    _limpar()
    yield
    _limpar()


def test_atendente_de_sentinela_e_acusada():
    antes = sobra_sentinela.medir(banco).get("atendente zz_/teste_", 0)
    banco.executar(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('zz sobra', %s, %s, 'x', 'atendimento', false)",
        (LOGIN, LOGIN + "@exemplo.invalid"))
    assert sobra_sentinela.medir(banco).get("atendente zz_/teste_", 0) == antes + 1
    _limpar()
    assert sobra_sentinela.medir(banco).get("atendente zz_/teste_", 0) == antes


def test_conversa_de_teste_so_conta_se_nasceu_na_rodada():
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    inicio = banco.um("SELECT now() AS em")["em"]
    banco.executar("INSERT INTO conversa (canal_id, telefone_e164, estado) VALUES (%s, %s, 'nova')",
                   (canal["id"], FONE))
    nome = "conversa com telefone de teste"
    assert sobra_sentinela.medir(banco, desde=inicio).get(nome, 0) >= 1
    depois = datetime.now(timezone.utc) + timedelta(minutes=1)
    assert sobra_sentinela.medir(banco, desde=depois).get(nome, 0) == 0


def test_nenhuma_pergunta_falha():
    """Pergunta que falha vira -1 e apareceria como sobra falsa: todas rodam."""
    for nome, (sql, params) in sobra_sentinela.consultas().items():
        assert banco.um(sql, params)["n"] >= 0, nome
