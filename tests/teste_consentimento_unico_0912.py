"""Consentimento ÚNICO do Google (09/12). 🔵 Dele, B8: "isso" a "faço numa tela
de consentimento só, para cada pessoa reconectar UMA vez?".

- Quem tem caixa PRÓPRIA (via oauth): o "Reconectar caixa" e o "Conectar" da
  agenda levam ao MESMO pedido (Gmail + D3 + agenda), e o token serve à agenda.
- Quem não tem caixa (ou só por delegação): o Conectar da agenda pede só a agenda.
- O token da caixa só serve à agenda se o escopo da agenda veio nele.
Escrito ANTES do código (M17.1). Nada fala com o Google.
"""
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import agenda, banco, cifra, google_auth  # noqa: E402

LOGIN = "teste_consent_0912"
GMAIL = "https://www.googleapis.com/auth/gmail.modify"
AGENDA = "https://www.googleapis.com/auth/calendar.readonly"
D3 = ("https://www.googleapis.com/auth/contacts.readonly",
      "https://www.googleapis.com/auth/contacts.other.readonly",
      "https://www.googleapis.com/auth/gmail.settings.basic")


def q(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM email_conta WHERE atendente_id IN "
                   "(SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM agenda_conta WHERE atendente_id IN "
                   "(SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(autouse=True)
def _limpo():
    limpar()
    yield
    limpar()


def pessoa(sufixo):
    return banco.um("INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
                    "VALUES ('Zz Consent', %s, %s, 'x', 'atendimento', true) RETURNING id",
                    (LOGIN + sufixo, LOGIN + sufixo + "@movisat.com.br"))["id"]


def caixa(aid, via="oauth", escopos=None, token="zz-refresh"):
    banco.executar(
        "INSERT INTO email_conta (endereco, atendente_id, via, escopos, refresh_token, ativa) "
        "VALUES (%s, %s, %s, %s, %s, true)",
        (f"{LOGIN}{aid}@movisat.com.br", aid, via, escopos,
         cifra.cifrar(token) if token else None))


def test_o_pedido_da_caixa_traz_tudo_e_acumula_o_que_ja_foi_dado():
    p = q(google_auth.url_da_caixa(1))
    escopos = p["scope"].split()
    for e in (GMAIL, AGENDA, *D3):
        assert e in escopos, e
    assert p["access_type"] == "offline"
    assert p.get("include_granted_scopes") == "true"


def test_quem_tem_caixa_propria_conecta_a_agenda_pelo_mesmo_pedido():
    aid = pessoa("a")
    caixa(aid, via="oauth", escopos=f"openid email {GMAIL}")
    url = google_auth.url_para_conectar_agenda(aid)
    assert GMAIL in q(url)["scope"].split(), "seria uma segunda tela de consentimento"
    assert AGENDA in q(url)["scope"].split()


def test_quem_nao_tem_caixa_conecta_so_a_agenda():
    aid = pessoa("b")
    s = q(google_auth.url_para_conectar_agenda(aid))["scope"].split()
    assert AGENDA in s and GMAIL not in s


def test_caixa_por_delegacao_nao_pede_o_gmail_a_pessoa():
    aid = pessoa("c")
    caixa(aid, via="delegacao", escopos=None, token=None)
    s = q(google_auth.url_para_conectar_agenda(aid))["scope"].split()
    assert AGENDA in s and GMAIL not in s


def test_token_da_caixa_sem_escopo_de_agenda_nao_serve_a_agenda():
    aid = pessoa("d")
    caixa(aid, via="oauth", escopos=f"openid email {GMAIL}")
    assert agenda._refresh_de(aid) is None


def test_token_da_caixa_com_escopo_de_agenda_serve_a_agenda():
    aid = pessoa("e")
    caixa(aid, via="oauth", escopos=f"openid email {GMAIL} {AGENDA}", token="zz-com-agenda")
    assert agenda._refresh_de(aid) == "zz-com-agenda"


def test_login_sem_consentimento_nao_apaga_o_token_guardado():
    aid = pessoa("f")
    assert agenda.guardar_autorizacao(aid, "x@movisat.com.br", "zz-guardado", f"openid {AGENDA}")
    assert agenda.guardar_autorizacao(aid, "x@movisat.com.br", None, f"openid {AGENDA}") is False
    assert agenda._refresh_de(aid) == "zz-guardado"


def test_caixa_antiga_sem_escopo_registrado_continua_servindo_a_agenda():
    # A coluna `escopos` nasceu em 09/12 (138); a caixa conectada antes ficou
    # com NULL -- e o pedido da caixa sempre incluiu a agenda. Não pode parar.
    aid = pessoa("g")
    caixa(aid, via="oauth", escopos=None, token="zz-antiga")
    assert agenda._refresh_de(aid) == "zz-antiga"
