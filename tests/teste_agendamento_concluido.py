# -*- coding: utf-8 -*-
r"""O "Concluir" do "Precisa de você" — migração 143, 10/12/2026.

🔵 Dele: *"cada card deve ter um botão de concluir tbm, que dará esse mini card
como concluso, é só uma anotação mesmo"*.

O que se protege:
  · concluir NÃO muda o estado do compromisso (é anotação, não confirmação);
  · é do COMPROMISSO: quem pede vê a marca de quem concluiu, mesmo sendo outro;
  · concluir de novo não reescreve quem nem quando (a primeira vale);
  · desfazer volta ao "não concluído", e responde igual sem marca;
  · a lista do período traz `concluido_em` e `concluido_por_nome`;
  · as rotas por HTTP, antes do curinga da SPA, com 401 e 404.

Roda:  venv/bin/python -m pytest tests/teste_agendamento_concluido.py
"""
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import agendamento, auth, banco, main, operacao  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

MARCA = "Zz Teste Concluido"
LOGIN = "zz_teste_concluido_"
HARMONIT = "97779143"
ROTA = "/api/agendamentos/{}/concluido"
SPA = "/{caminho:path}"


def limpar():
    banco.executar("DELETE FROM agendamento WHERE cliente_harmonit_id = %s",
                   (HARMONIT,))
    banco.executar(
        """DELETE FROM conversa WHERE contato_id IN
            (SELECT id FROM contato WHERE nome LIKE %s)""", (MARCA + "%",))
    banco.executar("DELETE FROM contato WHERE nome LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    limpar()
    eu = operacao.criar_atendente(MARCA + " Eu", LOGIN + "1",
                                  LOGIN + "1@teste.invalid")
    colega = operacao.criar_atendente(MARCA + " Colega", LOGIN + "2",
                                      LOGIN + "2@teste.invalid")
    with banco.cursor() as cur:
        cur.execute("""INSERT INTO contato (nome, relacao, origem, ativo)
                       VALUES (%s, 'tecnico', 'movizap', true) RETURNING id""",
                    (MARCA + " Tecnico",))
        tecnico = cur.fetchone()["id"]
        cur.execute("SELECT id FROM canal WHERE instancia = 'atendimento'")
        canal = cur.fetchone()
        if not canal:
            pytest.skip("canal atendimento não cadastrado")
        cur.execute("""INSERT INTO conversa (canal_id, contato_id, telefone_e164,
                                             estado, ultima_atividade_em, criada_em)
                       VALUES (%s, %s, %s, 'humano', now(), now()) RETURNING id""",
                    (canal["id"], tecnico, "+5518977771430"))
        conversa = cur.fetchone()["id"]
    # Atrasado de propósito: é o caso que ele mostrou na faixa.
    quando = datetime.now(timezone.utc) - timedelta(hours=3)
    with banco.cursor() as cur:
        cur.execute("""INSERT INTO agendamento
                         (conversa_id, tecnico_contato_id, cliente_harmonit_id,
                          cliente_nome, inicio, criado_por)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                    (conversa, tecnico, HARMONIT, MARCA + " Cliente",
                     quando, eu["id"]))
        compromisso = cur.fetchone()["id"]
    yield {"eu": eu, "colega": colega, "compromisso": compromisso,
           "quando": quando}
    banco.abrir()
    limpar()


@pytest.fixture(autouse=True)
def sem_marca(base):
    banco.executar(
        "UPDATE agendamento SET concluido_em = NULL, concluido_por = NULL "
        " WHERE id = %s", (base["compromisso"],))


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


# ============================================================================
# A ORDEM E A PORTA
# ============================================================================
def teste_a_rota_vem_ANTES_do_curinga_da_spa():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    alvo = "/api/agendamentos/{agendamento_id}/concluido"
    assert alvo in caminhos, "a rota do concluir sumiu do app"
    assert SPA in caminhos
    assert caminhos.index(alvo) < caminhos.index(SPA)


def teste_sem_login_nao_responde(cliente, base):
    assert cliente.post(ROTA.format(base["compromisso"])).status_code == 401
    assert cliente.delete(ROTA.format(base["compromisso"])).status_code == 401


# ============================================================================
# A REGRA, na função (o banco de verdade)
# ============================================================================
def teste_concluir_NAO_muda_o_estado(base):
    antes = banco.um("SELECT estado FROM agendamento WHERE id = %s",
                     (base["compromisso"],))["estado"]
    marca = agendamento.concluir(base["compromisso"], base["eu"]["id"])
    assert marca["concluido_em"] is not None
    depois = banco.um("SELECT estado FROM agendamento WHERE id = %s",
                      (base["compromisso"],))["estado"]
    assert depois == antes


def teste_concluir_de_novo_NAO_reescreve_quem_nem_quando(base):
    primeira = agendamento.concluir(base["compromisso"], base["eu"]["id"])
    segunda = agendamento.concluir(base["compromisso"], base["colega"]["id"])
    assert segunda["concluido_em"] == primeira["concluido_em"]
    assert segunda["concluido_por_nome"] == MARCA + " Eu"


def teste_e_do_COMPROMISSO_o_colega_ve_a_marca(base):
    agendamento.concluir(base["compromisso"], base["eu"]["id"])
    # ±1 dia: `inicio::date` é no fuso da sessão do banco, `quando` é UTC.
    dia = base["quando"].date()
    lista = agendamento.do_periodo(dia - timedelta(days=1), dia + timedelta(days=1),
                                   visto_por=base["colega"]["id"])
    meu = next(x for x in lista if x["id"] == base["compromisso"])
    assert meu["concluido_em"] is not None
    assert meu["concluido_por_nome"] == MARCA + " Eu"


def teste_desfazer_volta_e_responde_igual_sem_marca(base):
    agendamento.concluir(base["compromisso"], base["eu"]["id"])
    assert agendamento.desfazer_concluido(base["compromisso"]) is True
    linha = banco.um("SELECT concluido_em, concluido_por FROM agendamento "
                     " WHERE id = %s", (base["compromisso"],))
    assert linha["concluido_em"] is None and linha["concluido_por"] is None
    assert agendamento.desfazer_concluido(base["compromisso"]) is False


def teste_compromisso_que_nao_existe_devolve_None():
    assert agendamento.concluir(99999999, None) is None


# ============================================================================
# POR HTTP
# ============================================================================
def teste_http_concluir_e_desfazer(cliente, base):
    from movizap.config import settings
    cab = {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}
    r = cliente.post(ROTA.format(base["compromisso"]), headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["concluido_em"]
    assert r.json()["concluido_por_nome"]
    r = cliente.delete(ROTA.format(base["compromisso"]), headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["concluido_em"] is None


def teste_http_404(cliente):
    from movizap.config import settings
    cab = {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}
    assert cliente.post(ROTA.format(99999999), headers=cab).status_code == 404
