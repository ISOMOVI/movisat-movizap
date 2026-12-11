"""O aviso só conta como ENVIADO quando o WhatsApp aceitou (10/12/2026).

🚨 Medido: `conversas.iniciar_conversa` recusa SEM levantar (`ok: False` -- sem
WhatsApp, trava de ritmo, número inválido) e `enviar_preparado` não olhava o
`ok`: 4 passagens com "aviso enviado" sem mensagem nenhuma (OS 17189, 17190,
17192 em 03/12; 17192 em 10/12). Os dublês devolviam `{"conversa_id": 1}`, sem
`ok`, e a suíte ficava verde. Escrito ANTES do conserto. NADA ENVIA DE VERDADE.
"""
import sys

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, disparo_etapa  # noqa: E402

ETAPA = 677        # a mesma da suíte (Enviar por correio)
OS_TESTE = 99_906_102


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    antes = disparo_etapa.da_etapa(ETAPA)
    yield
    if antes:
        disparo_etapa.definir(ETAPA, antes["texto"], antes["ativo"])


def _dublar(monkeypatch, resposta):
    from movizap import conversas, evolution, fpsl_ponte
    chamadas = []

    def falso_iniciar(canal_id, numero, texto, atendente_id):
        chamadas.append(numero)
        return resposta

    monkeypatch.setattr(conversas, "iniciar_conversa", falso_iniciar)
    monkeypatch.setattr(evolution, "estado", lambda inst: "open")
    monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
    disparo_etapa._FALHAS_DE_ENVIO.clear()
    monkeypatch.setattr(fpsl_ponte, "ficha_da_os", lambda n: {
        "cliente_telefone": "+5518998116168", "cliente": "Pastelaria Velasco", "descricao": ""})
    disparo_etapa.definir(ETAPA, "Oi", True)
    return chamadas


def test_sem_whatsapp_NAO_conta_como_enviado(monkeypatch):
    _dublar(monkeypatch, {"ok": False, "sem_whatsapp": True, "e164": "+5518998116168",
                          "motivo": "Este número não tem WhatsApp."})
    r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
    assert r["enviou"] is False
    assert r["causa"] == "telefone" and r["quem_resolve"] == "operador"
    assert "WhatsApp" in r["motivo"]


def test_trava_de_ritmo_NAO_conta_como_enviado(monkeypatch):
    _dublar(monkeypatch, {"ok": False, "trava_disparo": True, "motivo": "Muitos envios seguidos."})
    r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
    assert r["enviou"] is False
    assert r["quem_resolve"] == "operador" and "Tentar de novo" in r["como"]


def test_recusa_qualquer_outra_vira_falha_de_envio(monkeypatch):
    _dublar(monkeypatch, {"ok": False, "motivo": "Canal inválido ou sem instância."})
    r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
    assert r["enviou"] is False and r["causa"] == "envio"


def test_aceito_continua_enviado(monkeypatch):
    chamadas = _dublar(monkeypatch, {"ok": True, "conversa_id": 1})
    r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
    assert r["enviou"] is True and chamadas == ["+5518998116168"]
