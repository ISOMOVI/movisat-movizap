# -*- coding: utf-8 -*-
r"""A lista de conversas diz quando a pessoa NÃO tem foto (15/12, UX item 12).

📏 516 respostas 404 de `/api/conversas/N/foto` numa semana: a tela pedia a foto de
quem já se sabia, naquele dia, que não tinha. Agora a lista traz `sem_foto`.

O que se protege:
  · toda linha da lista traz `sem_foto` booleano;
  · é verdadeiro só quando a busca é das últimas 24 h E deu "sem foto";
  · busca velha, foto existente ou número nunca procurado: falso (a tela pede).
O banco é o real: o teste usa UMA conversa da lista, guarda a linha dela em
`foto_perfil` (se houver) e a DEVOLVE como estava no fim. Nada é pedido ao WhatsApp.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from movizap import banco, conversas  # noqa: E402


@pytest.fixture(scope="module")
def alvo():
    """Uma conversa direta da lista padrão; a linha de foto dela volta ao que era."""
    banco.abrir()
    c = next((l for l in conversas.listar() if l.get("tipo") != "grupo" and l.get("telefone_e164")), None)
    if not c:
        pytest.skip("a lista padrão não tem conversa direta")
    antes = banco.um("SELECT e164, arquivo, sem_foto, buscada_em FROM foto_perfil WHERE e164 = %s", (c["telefone_e164"],))
    yield c
    banco.executar("DELETE FROM foto_perfil WHERE e164 = %s", (c["telefone_e164"],))
    if antes:
        banco.executar("INSERT INTO foto_perfil (e164, arquivo, sem_foto, buscada_em) VALUES (%s, %s, %s, %s)",
                       (antes["e164"], antes["arquivo"], antes["sem_foto"], antes["buscada_em"]))


def _linha(alvo):
    return next(l for l in conversas.listar() if l["id"] == alvo["id"])


def _por(alvo, sem_foto, intervalo):
    banco.executar("DELETE FROM foto_perfil WHERE e164 = %s", (alvo["telefone_e164"],))
    if sem_foto is None:
        return
    banco.executar(
        f"INSERT INTO foto_perfil (e164, arquivo, sem_foto, buscada_em) VALUES (%s, %s, %s, now() - interval '{intervalo}')",
        (alvo["telefone_e164"], None if sem_foto else "zz-sentinela.jpg", sem_foto))


def test_toda_linha_traz_sem_foto_booleano():
    banco.abrir()
    linhas = conversas.listar()
    assert linhas and all(isinstance(l.get("sem_foto"), bool) for l in linhas)


def test_numero_nunca_procurado_e_falso(alvo):
    _por(alvo, None, "")
    assert _linha(alvo)["sem_foto"] is False


def test_procurado_hoje_e_sem_foto_e_verdadeiro(alvo):
    _por(alvo, True, "1 hour")
    assert _linha(alvo)["sem_foto"] is True


def test_busca_velha_volta_a_ser_falso(alvo):
    _por(alvo, True, "2 days")
    assert _linha(alvo)["sem_foto"] is False


def test_quem_tem_foto_e_falso(alvo):
    _por(alvo, False, "1 hour")
    assert _linha(alvo)["sem_foto"] is False
