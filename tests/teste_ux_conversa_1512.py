# -*- coding: utf-8 -*-
r"""Bloco C de UX — a recusa do envio diz a causa, e o assumir recusado leva à conversa aberta (15/12).

📏 Em 7 dias, 18 envios chegaram à tela como "O WhatsApp recusou: Bad Request". Apurado: 10 eram
conversas cujo "telefone" não tem WhatsApp (o `@lid` da importação de 09/12) e 8 eram números com
WhatsApp, numa recusa que o Evolution não explicou. A causa estava no CORPO do erro e era jogada fora.

O que se protege:
  · `evolution.causa_do_corpo` só lê o que o corpo diz (exists:false, Connection Closed);
  · `_pedir` leva a causa na exceção, com o status;
  · `conversas.responder` devolve motivo em português, `causa` e `tentar_de_novo`, e NÃO grava nada;
  · a rota `/responder` entrega o corpo estruturado (409) e as recusas de regra seguem em texto;
  · a rota `/assumir` entrega `conversa_aberta_id` quando o número já tem conversa aberta.

🚨 NENHUM TESTE FALA COM O WHATSAPP: o duplo fica na borda (`evolution.enviar_texto` e o cliente
HTTP do Evolution). Telefone de DDD inexistente (+55 99 …); tudo que o teste cria sai no fim.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, conversas, evolution, main  # noqa: E402
from movizap.config import settings  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

FONE = "+5599933331512"


def limpar():
    banco.executar("DELETE FROM mensagem WHERE conversa_id IN (SELECT id FROM conversa WHERE telefone_e164 = %s)", (FONE,))
    banco.executar("DELETE FROM conversa_participante WHERE conversa_id IN (SELECT id FROM conversa WHERE telefone_e164 = %s)", (FONE,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 = %s", (FONE,))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    banco.abrir()
    limpar()


@pytest.fixture(autouse=True)
def sem_enviar(monkeypatch):
    """🚨 Nenhum teste fala com o WhatsApp de verdade. `erro` = o que o Evolution "responde"."""
    cena = {"erro": None, "enviadas": 0}

    def falso(instancia, numero, texto, citando=None, mencionados=None):
        if cena["erro"]:
            raise cena["erro"]
        cena["enviadas"] += 1
        return {"id_externo": "zz_teste_ux_conversa_1512", "status": "PENDING", "bruto": {}}

    monkeypatch.setattr(evolution, "enviar_texto", falso)
    yield cena
    limpar()


@pytest.fixture
def conversa():
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    with banco.cursor() as cur:
        return conversas.garantir_conversa(cur, canal["id"], FONE)


# ── o corpo do Evolution ───────────────────────────────────────────────────
@pytest.mark.parametrize("corpo,causa", [
    ({"status": 400, "error": "Bad Request", "response": {"message": [{"exists": False, "jid": "x@s.whatsapp.net", "number": "1"}]}}, "sem_whatsapp"),
    ({"status": 400, "error": "Bad Request", "response": {"message": ["Error: Connection Closed"]}}, "canal_fora"),
    ({"status": 400, "error": "Bad Request", "response": {"message": "Connection Closed"}}, "canal_fora"),
    ({"status": 400, "error": "Bad Request", "response": {"message": [{"exists": True}]}}, ""),
    ({"status": 400, "error": "Bad Request"}, ""),
    ({"message": "qualquer coisa"}, ""),
    (["lista"], ""),
    (None, ""),
])
def test_a_causa_so_sai_do_que_o_corpo_diz(corpo, causa):
    assert evolution.causa_do_corpo(corpo) == causa


def test_o_pedido_ao_evolution_leva_a_causa_e_o_status_na_excecao(monkeypatch):
    class Resposta:
        status_code = 400
        text = ""

        def json(self):
            return {"status": 400, "error": "Bad Request", "response": {"message": [{"exists": False, "number": "1"}]}}

    class Cliente:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def request(self, *a, **k): return Resposta()

    monkeypatch.setattr(evolution, "_cliente", lambda: Cliente())
    with pytest.raises(evolution.ErroEvolution) as e:
        evolution._pedir("POST", "/message/sendText/atendimento", {"number": "1", "text": "x"})
    assert e.value.status == 400 and e.value.causa == "sem_whatsapp" and str(e.value) == "Bad Request"


# ── a frase ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("erro,causa,tentar,trecho", [
    (evolution.ErroEvolution("Bad Request", 400, "sem_whatsapp"), "sem_whatsapp", False, "não tem WhatsApp"),
    (evolution.ErroEvolution("Bad Request", 400, "canal_fora"), "canal_fora", True, "desconectado"),
    (evolution.ErroEvolution("Evolution não respondeu (ConnectTimeout).", 0), "sem_resposta", True, "não respondeu"),
    (evolution.ErroEvolution("Internal Server Error", 500), "falha_do_canal", True, "falhou ao enviar"),
    (evolution.ErroEvolution("Bad Request", 400), "nao_informada", True, "não disse o motivo"),
])
def test_responder_devolve_a_causa_em_portugues_e_nada_e_gravado(conversa, sem_enviar, erro, causa, tentar, trecho):
    sem_enviar["erro"] = erro
    r = conversas.responder(conversa, "bom dia", None)
    assert r["ok"] is False and r["causa"] == causa and r["tentar_de_novo"] is tentar
    assert trecho in r["motivo"] and "A mensagem não saiu" in r["motivo"]
    assert "Bad Request" not in r["motivo"] and "Internal Server Error" not in r["motivo"]
    assert banco.um("SELECT count(*) n FROM mensagem WHERE conversa_id = %s", (conversa,))["n"] == 0


def test_envio_que_da_certo_continua_igual(conversa, sem_enviar):
    r = conversas.responder(conversa, "bom dia", None)
    assert r["ok"] is True and sem_enviar["enviadas"] == 1


# ── as rotas ───────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def eu_e_cab(conversa):
    """A conta do teste como DONA da conversa de sentinela (senão a rota recusa antes do envio)."""
    cab = {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}
    eu = banco.um("SELECT id FROM atendente WHERE login = %s", (settings.admin_login,))
    if not eu:
        pytest.skip("a conta de teste não tem linha em atendente")
    banco.executar("UPDATE conversa SET atendente_id = %s, estado = 'humano' WHERE id = %s", (eu["id"], conversa))
    return eu["id"], cab


def test_a_rota_responder_entrega_causa_e_tentar_de_novo(cliente, conversa, eu_e_cab, sem_enviar):
    _, cab = eu_e_cab
    sem_enviar["erro"] = evolution.ErroEvolution("Internal Server Error", 500)
    r = cliente.post(f"/api/conversas/{conversa}/responder", json={"texto": "oi"}, headers=cab)
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == {"motivo": "O canal do WhatsApp falhou ao enviar. A mensagem não saiu.",
                                  "causa": "falha_do_canal", "tentar_de_novo": True}
    sem_enviar["erro"] = evolution.ErroEvolution("Bad Request", 400, "sem_whatsapp")
    d = cliente.post(f"/api/conversas/{conversa}/responder", json={"texto": "oi"}, headers=cab).json()["detail"]
    assert d["causa"] == "sem_whatsapp" and d["tentar_de_novo"] is False


def test_recusa_de_regra_segue_em_texto(cliente, conversa, eu_e_cab, sem_enviar):
    _, cab = eu_e_cab
    outra = banco.um("SELECT id FROM mensagem WHERE conversa_id <> %s ORDER BY id DESC LIMIT 1", (conversa,))
    if not outra:
        pytest.skip("sem mensagem de outra conversa para citar")
    r = cliente.post(f"/api/conversas/{conversa}/responder", json={"texto": "oi", "citando_id": outra["id"]}, headers=cab)
    assert r.status_code == 409 and r.json()["detail"] == "Só dá para citar mensagem desta conversa."
    assert sem_enviar["enviadas"] == 0


def test_a_rota_assumir_entrega_a_conversa_aberta(cliente, conversa, eu_e_cab):
    eu, cab = eu_e_cab
    conversas.encerrar(conversa)
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    with banco.cursor() as cur:
        viva = conversas.garantir_conversa(cur, canal["id"], FONE)
    assert viva != conversa, "a encerrada não pode ser reaproveitada como a aberta"
    r = cliente.post(f"/api/conversas/{conversa}/assumir", headers=cab)
    assert r.status_code == 409, r.text
    d = r.json()["detail"]
    assert d["conversa_aberta_id"] == viva and f"(#{viva})" in d["motivo"] and "já tem uma conversa aberta" in d["motivo"]
