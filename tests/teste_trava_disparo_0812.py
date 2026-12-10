"""A trava de disparo -- 08/12/2026. Ver o docstring de `movizap.trava_disparo`.

🔵 Pedidos dele, 08/12: *"bloqueio de disparos como esse"*, *"regra que impede
disparos simultâneos"*, *"nem sempre ausência significa queda, pode ser
demora"*; ao bater o limite, *"bloqueia e avisa"*.

🚨 A PROVA PRINCIPAL É REPRODUZIR O DIA. Os replays rodam a consulta REAL contra
o histórico com o relógio parado, e os números foram medidos por psql em 08/12:

  - Claudia, "Bom dia, tudo bem?": às 10:58:00, 2 iguais e 5 retomadas (passa);
    às 10:58:57, 5 iguais (o 6º é barrado pela MESMA MENSAGEM); às 11:01,
    22 conversas paradas retomadas (barra pela RETOMADA mesmo com texto novo);
  - Aline, 03/12 17:07:59: 8 retomadas, o maior uso normal em 30 dias (passa);
  - Ludmila, 16/11 17:59:57: o recado de fim de expediente para clientes
    ATIVOS -- a isenção de resposta faz ele não contar (passa).

Dado passado não muda, então o teste é estável -- e é o Postgres lendo o SQL de
verdade, não um dublê ([[feedback_duplo_se_poe_na_borda]]).

🚨 ESTA SUÍTE RODA CONTRA A BASE DE PRODUÇÃO. Nenhum teste aqui grava: os de
replay só leem, e os de `conversas` são barrados ANTES de qualquer UPDATE. O
WhatsApp é dublê: `evolution._pedir` explode se for chamado.

⚠️ Os limites são fixados por `monkeypatch` nos replays: o `config` de
produção é decisão dele e pode mudar sem que isto deva quebrar.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, conversas, evolution, trava_disparo  # noqa: E402
from movizap.config import settings  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

BRT = timezone(timedelta(hours=-3))
CLAUDIA, ALINE, LUDMILA = 124, 28684, 28581
BOM_DIA = "Bom dia, tudo bem?"
FIM_DE_EXPEDIENTE = ("Devido ao fim do expediente vou finalizar o chat, mas você "
                     "pode reabrir mandando uma mensagem a qualquer momento. "
                     "Tenha um ótimo fim de tarde.")
TEXTO_UNICO = "Texto que ninguém mandou antes, só para o teste 0812."
# Parada às 11:01 de 08/12 e só tocada pela Claudia às 11:05:02 (medido).
CONVERSA_PARADA = 147139
FRASE = "Envio pausado para proteger o número: teste."
# 09/12: a regra "mesma mensagem" (por caracteres) saiu, por decisão dele.
LIMITES = {"reativacao": 10, "janela_min": 10}


def _as(h: int, m: int, s: int = 0, dia: int = 8, mes: int = 12) -> datetime:
    return datetime(2026, mes, dia, h, m, s, tzinfo=BRT)


@pytest.fixture(scope="module", autouse=True)
def pool():
    # O `conftest` também abre; abrir aqui deixa o arquivo valer sozinho.
    banco.abrir()
    yield


@pytest.fixture(autouse=True)
def whatsapp_explode(monkeypatch):
    chamadas: list[tuple] = []

    def duble(metodo, caminho, corpo=None, params=None):
        chamadas.append((metodo, caminho))
        raise AssertionError(f"a trava deixou sair {metodo} {caminho}")

    monkeypatch.setattr(evolution, "_pedir", duble)
    return chamadas


@pytest.fixture
def limites(monkeypatch):
    monkeypatch.setattr(trava_disparo, "parametros", lambda: dict(LIMITES))


# ------------------------------------------------------------------ a regra

def test_regra_barra_so_alvo_novo_no_limite():
    assert trava_disparo.barra(True, 5, 5) is True     # a 6a
    assert trava_disparo.barra(True, 4, 5) is False    # a 5a passa
    assert trava_disparo.barra(False, 50, 5) is False  # mesma conversa de novo


# ------------------------------------------------ T1, o ritmo (09/12) -------
# 🔵 Dele: *"o problema não é o agente ter conversas, é disparar mensagens mais
# do 4 no mesmo instante"*. 📏 Pico normal em 30 dias: 4 em 5 s por atendente,
# 6 em 10 s na conta. O 5º ESPERA -- nunca recusa.

@pytest.fixture
def ritmo_limpo(monkeypatch):
    import collections
    monkeypatch.setattr(trava_disparo, "_ritmo_atendente",
                        collections.defaultdict(collections.deque))
    monkeypatch.setattr(trava_disparo, "_ritmo_conta", collections.deque())


def test_ritmo_o_quarto_passa_o_quinto_espera(ritmo_limpo):
    fila = trava_disparo._ritmo_atendente[CLAUDIA]
    for s in (0.0, 0.5, 1.0, 1.5):
        assert trava_disparo.espera_do_ritmo(CLAUDIA, s) == 0
        fila.append(s)
        trava_disparo._ritmo_conta.append(s)
    espera = trava_disparo.espera_do_ritmo(CLAUDIA, 2.0)
    assert 2.9 <= espera <= 3.1, espera          # vaga abre aos 5,0 s


def test_ritmo_depois_da_janela_libera(ritmo_limpo):
    fila = trava_disparo._ritmo_atendente[CLAUDIA]
    fila.extend([0.0, 0.1, 0.2, 0.3])
    assert trava_disparo.espera_do_ritmo(CLAUDIA, 5.2) == 0


def test_ritmo_da_conta_inteira(ritmo_limpo):
    # 6 envios de pessoas diferentes em 10 s: o 7º do número espera.
    trava_disparo._ritmo_conta.extend([0, 1, 2, 3, 4, 5])
    assert trava_disparo.espera_do_ritmo(ALINE, 6.0) > 0


def test_ritmo_nunca_recusa_passado_o_teto(ritmo_limpo, monkeypatch):
    monkeypatch.setattr(trava_disparo, "ESPERA_MAXIMA_S", 0.2)
    import time as _t
    agora = _t.monotonic()
    trava_disparo._ritmo_atendente[CLAUDIA].extend([agora] * 4)
    esperou = trava_disparo.esperar_vez(CLAUDIA)
    assert 0.15 <= esperou < 1.5, esperou
    assert len(trava_disparo._ritmo_atendente[CLAUDIA]) == 5, "o envio saiu e foi contado"


def test_a_regra_por_caracteres_saiu():
    assert not hasattr(trava_disparo, "mesmo_texto")
    assert not hasattr(trava_disparo, "_texto_conta")
    assert "mesmo_texto" not in trava_disparo.parametros()


def test_atendente_nulo_nunca_e_conferido():
    # Envio automatico (boas-vindas, fora do expediente, aviso ao dono).
    assert trava_disparo.conferir(CONVERSA_PARADA, None, BOM_DIA) is None


# --------------------------------------------------------- replay de 08/12

def test_replay_as_contagens_batem_com_a_medicao():
    assert len(trava_disparo.retomadas(CLAUDIA, 10, _as(10, 58))) == 5
    assert len(trava_disparo.retomadas(CLAUDIA, 10, _as(11, 1))) == 22


def test_replay_antes_do_limite_passava(limites):
    assert trava_disparo.conferir(CONVERSA_PARADA, CLAUDIA, BOM_DIA,
                                  agora=_as(10, 58), avisar=False) is None


def test_replay_09_12_as_frias_barram_as_10_59_22(limites):
    """📏 Medido em 09/12 com a regra nova: sem a "mesma mensagem", a regra das
    conversas paradas pega 08/12 às 10:59:22 (11 mensagens de 58), e não às
    10:58:58 -- aquele horário era da regra que saiu."""
    assert trava_disparo.conferir(CONVERSA_PARADA, CLAUDIA, BOM_DIA,
                                  agora=_as(10, 59, 21), avisar=False) is None
    frase = trava_disparo.conferir(CONVERSA_PARADA, CLAUDIA, BOM_DIA,
                                   agora=_as(10, 59, 22), avisar=False)
    assert frase and "você retomou 10 conversas que estavam paradas" in frase
    assert "tente de novo em" in frase and " 0 min" not in frase


def test_replay_retomar_paradas_e_barrado_mesmo_com_texto_novo(limites):
    frase = trava_disparo.conferir(CONVERSA_PARADA, CLAUDIA, TEXTO_UNICO,
                                   agora=_as(11, 1), avisar=False)
    assert frase and "você retomou 22 conversas que estavam paradas" in frase


def test_resposta_a_quem_escreveu_nunca_e_barrada(limites):
    quente = banco.um(
        """SELECT m.conversa_id FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
            WHERE m.direcao = 'entrada' AND c.grupo_jid IS NULL
              AND m.criada_em BETWEEN %s AND %s
            ORDER BY m.criada_em DESC LIMIT 1""",
        (_as(10, 50), _as(11, 0)))
    assert quente, "08/12 teve entrada entre 10:50 e 11:00 (medido)"
    # Mesmo texto do disparo, no auge dele: quem escreveu continua atendido.
    assert trava_disparo.conferir(quente["conversa_id"], CLAUDIA, BOM_DIA,
                                  agora=_as(11, 1), avisar=False) is None


def test_demora_do_cliente_nao_e_conversa_parada(limites, monkeypatch):
    """A objeção dele: *"pode ser demora"*. Conversa em que NÓS escrevemos há
    1 a 6 dias e o cliente não respondeu não é retomada -- nem com a retomada
    no limite."""
    agora = _as(11, 1)
    demorando = banco.um(
        """SELECT m.conversa_id FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
            WHERE m.direcao = 'saida' AND c.grupo_jid IS NULL
              AND m.criada_em BETWEEN %s AND %s
              AND NOT EXISTS (SELECT 1 FROM mensagem e WHERE e.conversa_id = m.conversa_id
                               AND e.direcao = 'entrada' AND e.criada_em > %s)
            ORDER BY m.criada_em DESC LIMIT 1""",
        (agora - timedelta(days=6), agora - timedelta(days=1),
         agora - timedelta(days=1)))
    assert demorando, "existe conversa esperando o cliente em 08/12 (medido)"
    assert trava_disparo.esta_parada(demorando["conversa_id"], agora) is False
    monkeypatch.setattr(trava_disparo, "parametros",
                        lambda: {**LIMITES, "reativacao": 1})
    assert trava_disparo.conferir(demorando["conversa_id"], CLAUDIA, TEXTO_UNICO,
                                  agora=agora, avisar=False) is None


def test_pico_normal_de_retomada_passa():
    # Aline, 03/12 17:07: o maior uso normal em 30 dias.
    n = len(trava_disparo.retomadas(ALINE, 10, _as(17, 7, 59, dia=3)))
    assert n == 8
    assert trava_disparo.barra(True, n, trava_disparo.LIMITE_REATIVACAO) is False


def test_recado_de_fim_de_expediente_para_ativos_passa(limites):
    # Ludmila, 16/11 17:59:57: o mesmo texto para clientes que tinham escrito.
    # 09/12: sem a regra por caracteres, o que conta é ela NÃO retomar paradas.
    assert len(trava_disparo.retomadas(LUDMILA, 10, _as(17, 59, 57, dia=16, mes=11))) \
        < trava_disparo.LIMITE_REATIVACAO


# ------------------------------------------------------- falhas da trava

def test_falha_ao_consultar_libera_o_envio(monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("banco engasgou")

    monkeypatch.setattr(trava_disparo, "retomadas", quebra)
    monkeypatch.setattr(trava_disparo, "esta_parada", quebra)
    assert trava_disparo.conferir(CONVERSA_PARADA, CLAUDIA, BOM_DIA,
                                  agora=_as(11, 1), avisar=False) is None


def test_config_invalido_cai_no_padrao(monkeypatch):
    padrao = {"reativacao": trava_disparo.LIMITE_REATIVACAO,
              "janela_min": trava_disparo.JANELA_PADRAO_MIN}
    for valor in ("dez", "0", "-3"):
        monkeypatch.setattr(trava_disparo.banco, "um",
                            lambda sql, params=(), v=valor: {"valor": v})
        assert trava_disparo.parametros() == padrao


def test_aviso_que_falha_nao_derruba_a_recusa(monkeypatch, whatsapp_explode):
    monkeypatch.setattr(settings, "canal_aviso_numero", "+5599944440000")
    gravou: list = []
    monkeypatch.setattr(trava_disparo.banco, "executar",
                        lambda *a, **k: gravou.append(a))
    real_um = banco.um

    def um_sem_aviso_anterior(sql, params=()):
        if "FROM config" in sql:
            return None
        return real_um(sql, params)

    monkeypatch.setattr(trava_disparo.banco, "um", um_sem_aviso_anterior)
    trava_disparo._avisar_dono("reativacao", CLAUDIA, 10, 10, _as(10, 59, 22))
    assert len(whatsapp_explode) == 1, "tentou avisar uma vez"
    assert gravou == [], "aviso que nao saiu nao marca o silencio de 60 min"


# ------------------------------------- as quatro portas de `conversas`

def _conversa_aberta_sem_dono() -> int:
    linha = banco.um(
        """SELECT c.id FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.estado <> 'resolvida' AND c.atendente_id IS NULL
              AND c.grupo_jid IS NULL AND ca.instancia IS NOT NULL
            ORDER BY c.id DESC LIMIT 1""")
    if not linha:
        pytest.skip("nenhuma conversa aberta sem dono para provar o 'nao assume'")
    return linha["id"]


@pytest.fixture
def trava_fechada(monkeypatch):
    recebeu: list = []

    def fechada(*a, **k):
        recebeu.append(a)
        return FRASE

    monkeypatch.setattr(trava_disparo, "conferir", fechada)
    return recebeu


def test_responder_barrado_nao_envia_nem_assume(trava_fechada, whatsapp_explode):
    cid = _conversa_aberta_sem_dono()
    r = conversas.responder(cid, "teste da trava", CLAUDIA)
    assert r == {"ok": False, "motivo": FRASE, "trava_disparo": True}
    assert trava_fechada == [(cid, CLAUDIA, "teste da trava")], \
        "o texto tem de chegar na trava (a assinatura de `conferir` segue com ele)"
    assert whatsapp_explode == []
    dono = banco.um("SELECT atendente_id FROM conversa WHERE id = %s", (cid,))
    assert dono["atendente_id"] is None, "envio barrado tornou a atendente dona"


def test_audio_barrado(trava_fechada, whatsapp_explode):
    cid = _conversa_aberta_sem_dono()
    r = conversas.responder_com_audio(cid, b"ogg", CLAUDIA)
    assert r["ok"] is False and r.get("trava_disparo") is True
    assert whatsapp_explode == []


def test_arquivo_barrado_com_a_legenda(trava_fechada, whatsapp_explode):
    cid = _conversa_aberta_sem_dono()
    r = conversas.responder_com_arquivo(cid, b"oi", "text/plain", "a.txt",
                                        "legenda do teste", CLAUDIA)
    assert r["ok"] is False and r.get("trava_disparo") is True
    assert trava_fechada == [(cid, CLAUDIA, "legenda do teste")]
    assert whatsapp_explode == []


def test_conversa_nova_barrada_antes_de_perguntar_ao_whatsapp(
        trava_fechada, monkeypatch, whatsapp_explode):
    perguntas: list = []
    monkeypatch.setattr(evolution, "tem_whatsapp",
                        lambda *a, **k: perguntas.append(a) or True)
    canal = banco.um("SELECT id FROM canal WHERE ativo AND instancia IS NOT NULL "
                     "ORDER BY id LIMIT 1")
    fone = "+5599944449999"  # ficticio; barrado antes de criar ou enviar
    antes = banco.um("SELECT count(*) AS n FROM conversa WHERE telefone_e164 = %s",
                     (fone,))["n"]
    r = conversas.iniciar_conversa(canal["id"], "(99) 94444-9999", "oi", CLAUDIA)
    assert r["ok"] is False and r.get("trava_disparo") is True
    assert perguntas == [], "perguntou ao WhatsApp mesmo barrado"
    depois = banco.um("SELECT count(*) AS n FROM conversa WHERE telefone_e164 = %s",
                      (fone,))["n"]
    assert depois == antes, "criou conversa mesmo barrado"
    assert whatsapp_explode == []
