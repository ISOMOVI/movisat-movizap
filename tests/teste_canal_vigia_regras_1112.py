"""O que o vigia do canal avisa e o que só registra (11/12/2026).

🔵 Dele: *"erros de mensagens para grupos, acho que não precisamos -- se o vigia
consegue validar e depois já retorna se for cliente, acho que ambas não precisam
chegar a mim - só quando não for de cliente ... não é eliminar a ação, é ter a
necessidade de me avisar"*.

🚨 Escrito ANTES do código.
🚨 ESTE ARQUIVO NÃO GRAVA NADA NO BANCO. A suíte roda contra a produção, e o
vigia de verdade roda a cada 10 min: uma saída "presa" ou um recibo de mentira
gravados aqui seriam lidos por ele -- um alerta falso no WhatsApp dele, ou,
pior, uma prova falsa de que o canal ouve. Então a regra é exercitada pura, a
consulta do recibo com um banco de mentira, e a das saídas presas só LENDO.
"""
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from movizap import banco  # noqa: E402
from movizap import canal_vigia_regras as regras  # noqa: E402

SILENCIO = ("r2-silencio", "ALERTA: 20 min sem nenhuma mensagem de entrada")
PRESA = ("r3-presa", "ALERTA: 2 saída(s) presas em 'enviada'")
CICLO = ("r1-ciclo", "ALERTA: stream errored out repetido")
ESTADO = ("r4-estado", "ALERTA: o canal está close")
DIVERGE = ("r6-divergencia", "ALERTA: 1 mensagem que o Evolution recebeu e o painel não mostra")


# ------------------------------------------------------------------ a regra
def test_canal_ouvindo_silencio_e_saida_presa_nao_vao_para_ele():
    assert regras.o_que_ainda_avisa([SILENCIO, PRESA], canal_ouvindo=True) == []


def test_canal_que_nao_ouve_avisa_tudo():
    assert regras.o_que_ainda_avisa([SILENCIO, PRESA], canal_ouvindo=False) == [SILENCIO, PRESA]


@pytest.mark.parametrize("outro", [CICLO, ESTADO, DIVERGE, ("r1-cega", "x"), ("r45-cega", "x"),
                                   ("r5-groupsignore", "x"), ("r2-sem-base", "x"), ("r6-cega", "x")])
def test_as_outras_reguas_avisam_mesmo_com_o_canal_ouvindo(outro):
    """🚨 Não é eliminar a ação: só o que a falta de cliente explica fica calado."""
    assert regras.o_que_ainda_avisa([SILENCIO, outro, PRESA], canal_ouvindo=True) == [outro]


def test_so_duas_reguas_sao_explicadas_por_falta_de_cliente():
    """🚨 `r1-ciclo` (o erro de stream repetido) NÃO entra: é a impressão digital
    da surdez de 30/11 e avisa mesmo com recibo voltando."""
    assert regras.EXPLICADAS_POR_FALTA_DE_CLIENTE == {"r2-silencio", "r3-presa"}


# ------------------------------------------------------- a saída para grupo
def test_a_consulta_das_saidas_presas_deixa_grupo_de_fora():
    sql = " ".join(regras.SQL_PRESAS.split())
    assert "JOIN conversa c ON c.id = m.conversa_id" in sql
    assert "c.grupo_jid IS NULL" in sql
    assert "m.direcao = 'saida' AND m.entrega = 'enviada'" in sql


def test_na_base_de_verdade_nenhuma_presa_devolvida_e_de_grupo():
    """Só LEITURA, na janela de hoje inteira (mais larga que a do vigia)."""
    banco.abrir()
    agora = datetime.now(timezone.utc)
    presas = banco.varios(regras.SQL_PRESAS, (agora, agora - timedelta(hours=24)))
    ids = [p["conversa_id"] for p in presas]
    if not ids:
        pytest.skip("nenhuma saída em 'enviada' nas últimas 24 h")
    grupos = banco.varios("SELECT id FROM conversa WHERE id = ANY(%s) AND grupo_jid IS NOT NULL", (ids,))
    assert grupos == []


# ------------------------------------------------------- o recibo que já chegou
class BancoDeMentira:
    def __init__(self, resposta):
        self.resposta, self.pedidos = resposta, []

    def um(self, sql, params=None):
        self.pedidos.append((" ".join(sql.split()), params))
        return self.resposta


def test_recibo_recente_pergunta_pelo_recibo_que_voltou_pelo_caminho_de_entrada():
    falso = BancoDeMentira({"recebido_em": datetime.now(timezone.utc), "st": "DELIVERY_ACK"})
    assert regras.recibo_recente(falso)["st"] == "DELIVERY_ACK"
    sql, params = falso.pedidos[0]
    assert "evento = 'messages.update'" in sql
    assert "recebido_em >= now() - make_interval(mins => %s)" in sql
    assert "ORDER BY recebido_em DESC LIMIT 1" in sql
    # 15 min: pouco mais que o passo do cron; e só recibo do APARELHO de quem
    # recebeu -- 🚨 `SERVER_ACK` não prova que a entrada chega
    assert params == (15, ["DELIVERY_ACK", "READ", "PLAYED"])
    assert "SERVER_ACK" not in regras.ACKS
    assert regras.RECIBO_VALE_MIN == 15


def test_sem_recibo_recente_devolve_None_e_a_janela_e_parametro():
    falso = BancoDeMentira(None)
    assert regras.recibo_recente(falso, minutos=5) is None
    assert falso.pedidos[0][1][0] == 5


def test_a_consulta_do_recibo_roda_na_base_de_verdade_so_lendo():
    banco.abrir()
    achado = regras.recibo_recente(banco, minutos=1)
    assert achado is None or achado["st"] in regras.ACKS


# --------------------------------------------------------- o script usa a regra
def test_o_script_do_vigia_usa_a_regra_e_nao_manda_teste_com_recibo_em_maos():
    src = (RAIZ / "scripts" / "canal_surdo.py").read_text(encoding="utf-8")
    assert "regras.SQL_PRESAS" in src
    assert "regras.recibo_recente(banco)" in src
    assert "regras.o_que_ainda_avisa(achados, canal_ouvindo)" in src
    # o teste ativo (que manda mensagem) só roda SEM o recibo passivo
    assert src.index("regras.recibo_recente(banco)") < src.index("_teste_de_recibo(evo_t, numero)")
    # a consulta antiga, que contava grupo, saiu
    assert "\"WHERE m.direcao = 'saida' AND m.entrega = 'enviada' \"" not in src


# ------------------------------------------- a cópia em alta definição (HD)
def _evento(copia, mae, *, onde="fora"):
    """O evento como o Evolution manda, medido em 11/12 (Raster Company, 17:23)."""
    assoc = {"messageAssociation": {"associationType": 10, "parentMessageKey": {"id": mae}}}
    dentro = {"imageMessage": {"url": "https://mmg.whatsapp.net/zz"}}
    msg = {"associatedChildMessage": {"message": dentro}}
    if onde == "fora":
        msg["messageContextInfo"] = assoc
    else:
        dentro["messageContextInfo"] = assoc
    return {"event": "messages.upsert",
            "data": {"key": {"id": copia, "fromMe": False}, "messageType": "associatedChildMessage",
                     "message": msg}}


class BancoDeListas:
    def __init__(self, eventos, mensagens):
        self.eventos, self.mensagens, self.pedidos = eventos, set(mensagens), []

    def varios(self, sql, params=None):
        self.pedidos.append(" ".join(sql.split()))
        if "FROM webhook_evento" in sql:
            return [{"id_externo": i, "payload": p} for i, p in self.eventos.items() if i in params[0]]
        return [{"id_externo": i} for i in params[0] if i in self.mensagens]


@pytest.mark.parametrize("onde", ["fora", "dentro"])
def test_a_mae_da_copia_e_achada_nos_dois_lugares_em_que_ela_vem(onde):
    assert regras.mae_da_copia(_evento("COPIA", "MAE", onde=onde)) == "MAE"


def test_evento_que_nao_e_copia_ou_veio_torto_nao_tem_mae():
    import json
    assert regras.mae_da_copia({"data": {"message": {"conversation": "oi"}}}) is None
    assert regras.mae_da_copia(None) is None and regras.mae_da_copia("isto nao e json") is None
    assert regras.mae_da_copia(json.dumps(_evento("C", "M"))) == "M"


def test_copia_com_a_original_no_painel_sai_da_divergencia():
    falso = BancoDeListas({"COPIA": _evento("COPIA", "MAE")}, {"MAE"})
    assert regras.copias_com_original(falso, ["COPIA"]) == {"COPIA"}


def test_copia_cuja_original_NAO_esta_no_painel_continua_sendo_perda():
    falso = BancoDeListas({"COPIA": _evento("COPIA", "MAE")}, set())
    assert regras.copias_com_original(falso, ["COPIA"]) == set()


def test_copia_que_o_painel_nem_recebeu_o_evento_continua_avisando():
    """🚨 O caso de 30/11: o Evolution recebeu e não avisou. Sem o evento não há
    como provar a original -- então não se cala."""
    falso = BancoDeListas({}, {"MAE"})
    assert regras.copias_com_original(falso, ["COPIA"]) == set()
    assert regras.copias_com_original(falso, []) == set()


def test_o_script_tira_so_a_copia_com_original_provada():
    src = (RAIZ / "scripts" / "canal_surdo.py").read_text(encoding="utf-8")
    assert "regras.copias_com_original(" in src
    assert "v[1] == regras.TIPO_COPIA" in src
    # 🚨 o tipo NÃO entrou na lista dos que o vigia ignora de saída
    assert "associatedChildMessage" not in src


def test_na_base_de_verdade_a_copia_de_17h23_tem_a_original_no_painel():
    """Só LEITURA. O id é o do aviso de 11/12 17:30; se o evento já foi
    expurgado da fila, o teste pula."""
    banco.abrir()
    copia = "AC2ED89CCA0FC16A21E1C3B63C38477D"
    if not banco.um("SELECT 1 AS x FROM webhook_evento WHERE id_externo = %s", (copia,)):
        pytest.skip("o evento de 11/12 não está mais na fila")
    assert regras.copias_com_original(banco, [copia]) == {copia}
