"""O CARD QUE NASCE NA ETAPA — e o aviso automático 5 s depois (migração 145).

🔵 **DELE, 10/12 (D21):** *"os cards já nasçam nas etapas devidas e se tiver
disparos automáticos, 5 seg depois do card nascer, já dispara também — isso
deve ser em código e não em rotina"*.

Como funciona:
  1. o FPSL, antes de criar a OS, lê o MAPA (`etapa_inicial`: tipo de OS ->
     etapa) pela ponte, e cria a OS já na etapa;
  2. criada, o FPSL avisa aqui (`registrar`). O nascimento vira uma PASSAGEM
     sem etapa de origem, **uma por OS** (índice único da 145);
  3. se a etapa tem o disparo LIGADO, o aviso ao cliente sai **5 s depois**,
     num temporizador do processo -- sem cron, sem rotina.

🚨 **AO NASCER, O AVISO SAI SEM PERGUNTAR**, e é o que ele pediu: no nascimento
não há operador diante do card. Isso NÃO muda o mover: mover continua
perguntando (migração 111). As travas que valem aqui:
  · **uma decisão por passagem** (`passagem.decidir_disparo`, a mesma da 111):
    o FPSL avisando duas vezes não manda duas mensagens;
  · **o envio é o mesmo do operador** (`disparo_etapa.enviar_preparado`):
    interruptor conferido de novo, destinatário derivado da OS, nova tentativa
    só com o canal `open` e sem erro coletivo (preventivo 3);
  · **TETO de `TETO_POR_MINUTO` nascimentos com aviso por minuto**: o FPSL gera
    OS em lote, e um lote grande viraria disparo em massa. Acima do teto o
    aviso NÃO sai, o card registra e o Iago é avisado.

⚠️ FALHA VIRA O MESMO "NÃO ENVIEI" DO MOVER, com quem resolve e como -- só que
no card (observação do sistema), porque ninguém está olhando a caixa de
diálogo. Causa do Iago também chega a ele na hora (`avisar_iago`).

⚠️ O TEMPORIZADOR É DO PROCESSO: reiniciar o serviço nos 5 s entre o nascer e o
disparo perde aquele aviso (a passagem fica sem decisão, e o card diz isso).
"""
import logging
import threading

from . import banco, disparo_etapa, paineis, passagem
from .operacao import DadoInvalido

log = logging.getLogger("movizap.nascimento")

ETAPA_PADRAO = 16487
ATRASO_S = 5
TETO_POR_MINUTO = 10


def _conhecidas() -> dict[int, str]:
    return dict(paineis.SITUACOES)


def _ligadas() -> list[int]:
    return [int(e["situacao_id"]) for e in disparo_etapa.todos() if e["ativo"]]


# ── o mapa ────────────────────────────────────────────────────────────────────

def mapa() -> list[dict]:
    """O mapa para a tela de configuração, com o nome da etapa e se ela avisa."""
    nomes, ligadas = _conhecidas(), set(_ligadas())
    linhas = banco.varios(
        """SELECT e.problema_id, e.tipo, e.situacao_id, e.atualizado_em,
                  a.nome AS atualizado_por_nome
             FROM etapa_inicial e
             LEFT JOIN atendente a ON a.id = e.atualizado_por
            ORDER BY e.tipo""")
    for linha in linhas:
        linha["etapa"] = nomes.get(int(linha["situacao_id"]), "")
        linha["avisa_ao_nascer"] = int(linha["situacao_id"]) in ligadas
    return linhas


def mapa_para_o_fpsl() -> dict[str, int]:
    """`problema_id` -> etapa, só com etapas que são coluna do painel."""
    nomes = _conhecidas()
    return {str(linha["problema_id"]): int(linha["situacao_id"])
            for linha in banco.varios("SELECT problema_id, situacao_id FROM etapa_inicial")
            if int(linha["situacao_id"]) in nomes}


def definir(problema_id: int, situacao_id: int, atendente_id: int | None) -> dict:
    if int(situacao_id) not in _conhecidas():
        raise DadoInvalido(f"A etapa {situacao_id} não é coluna do Painel OP.")
    n = banco.executar(
        """UPDATE etapa_inicial
              SET situacao_id = %s, atualizado_em = now(), atualizado_por = %s
            WHERE problema_id = %s""",
        (int(situacao_id), atendente_id, int(problema_id)))
    if not n:
        raise DadoInvalido(f"O tipo de OS {problema_id} não está no mapa.")
    return {"ok": True, "problema_id": int(problema_id), "situacao_id": int(situacao_id)}


# ── o nascimento ─────────────────────────────────────────────────────────────

def _agendar(passagem_id: int, numero_os: int, situacao_id: int) -> None:
    t = threading.Timer(ATRASO_S, disparar, args=(passagem_id, numero_os, situacao_id))
    t.daemon = True
    t.start()


def registrar(numero_os: int, situacao_id: int, problema_id: int | None = None,
              os_id: int | None = None, *, agendar=None) -> dict:
    """O FPSL criou a OS `numero_os` na etapa `situacao_id`. Registra o
    nascimento (uma vez por OS) e agenda o aviso se a etapa avisa."""
    if int(situacao_id) not in _conhecidas():
        # Financeira, pós-venda...: não é card deste painel.
        return {"registrado": False, "motivo": "a etapa não é coluna do Painel OP"}
    linha = banco.um(
        """INSERT INTO os_passagem
               (numero_os, os_id, de_situacao, para_situacao, atendente_id,
                ok, nascimento)
           VALUES (%s, %s, NULL, %s, NULL, true, true)
           ON CONFLICT (numero_os) WHERE nascimento DO NOTHING
           RETURNING id""",
        (int(numero_os), os_id, int(situacao_id)))
    if not linha:
        return {"registrado": False, "repetido": True,
                "motivo": "esta OS já tinha nascido"}
    pid = linha["id"]
    log.info("OS %s nasceu na etapa %s (tipo %s, passagem %s)",
             numero_os, situacao_id, problema_id, pid)

    ligadas = _ligadas()
    if int(situacao_id) not in ligadas:
        return {"registrado": True, "passagem_id": pid, "disparo": "desligado"}

    n = banco.um(
        """SELECT count(*) AS n FROM os_passagem
            WHERE nascimento AND em > now() - interval '60 seconds'
              AND para_situacao = ANY(%s)""", (ligadas,))["n"]
    if n > TETO_POR_MINUTO:
        motivo = (f"{n} cards nasceram com aviso automático no último minuto "
                  f"(o teto é {TETO_POR_MINUTO}). Para não disparar em massa, "
                  "o aviso deste não saiu.")
        _nao_enviei(numero_os, situacao_id, disparo_etapa._sem_pergunta(
            "teto_nascimento", motivo))
        return {"registrado": True, "passagem_id": pid, "disparo": "teto"}

    (agendar or _agendar)(pid, int(numero_os), int(situacao_id))
    return {"registrado": True, "passagem_id": pid, "disparo": "agendado",
            "em_s": ATRASO_S}


def _nao_enviei(numero_os: int, situacao_id: int, r: dict) -> None:
    """O "Não enviei" do nascimento: no card, com quem resolve e como; e, se é
    do Iago, para ele na hora. Nunca levanta."""
    quem = ("Você pode resolver." if r.get("quem_resolve") == "operador"
            else "Precisa do Iago.")
    texto = (f"[sistema] Não enviei o aviso ao cliente ao nascer o card: "
             f"{r.get('motivo') or 'sem motivo'}. {quem} {r.get('como') or ''}").strip()
    try:
        passagem.observar(numero_os, texto, None)
    except Exception:  # noqa: BLE001
        log.exception("OS %s: nao gravei o 'nao enviei' do nascimento", numero_os)
    if r.get("quem_resolve") == "iago":
        disparo_etapa.avisar_iago(r.get("causa") or "?", r.get("motivo") or "",
                                  numero_os, situacao_id)


def disparar(passagem_id: int, numero_os: int, situacao_id: int) -> dict:
    """O aviso automático do nascimento. Chamado pelo temporizador. Nunca
    levanta: o card já nasceu, e o que falhar fica escrito nele."""
    try:
        prep = disparo_etapa.preparar_da_etapa(numero_os, situacao_id)
        if not prep.get("pergunta"):
            if prep.get("motivo") not in (None, "desligado"):
                _nao_enviei(numero_os, situacao_id, prep)
            return {"enviou": False, **prep}
        # 🚨 RESERVA ANTES DE ENVIAR (a trava da 111): dois disparos da mesma
        # passagem -> um só passa.
        if not passagem.decidir_disparo(passagem_id, enviado=True, texto=None,
                                        atendente_id=None):
            return {"enviou": False, "motivo": "o aviso deste nascimento já foi decidido"}
        r = disparo_etapa.enviar_preparado(numero_os, situacao_id, prep["texto"], None)
        if r.get("enviou"):
            passagem.gravar_texto_do_disparo(passagem_id, r["texto"])
            passagem.observar(numero_os, "[sistema] O card nasceu nesta etapa e o "
                                         "aviso ao cliente foi enviado.", None)
            return r
        passagem.soltar_disparo(passagem_id)
        _nao_enviei(numero_os, situacao_id, r)
        return r
    except Exception:  # noqa: BLE001
        log.exception("OS %s: o aviso do nascimento falhou", numero_os)
        return {"enviou": False, "motivo": "erro inesperado"}
