"""Jornada: "Iniciar turno" e "Pausa" (09/12/2026).

🔵 Dele (pergunta 5, Desktop\\propostas_091226.md): ninguém recebe conversa pela
FILA antes de apertar "Iniciar turno"; *"botão de pausa que impede novas
conversas também e muda o status para Ausente"*. 🆕 09/12, dele: a pausa
NÃO tem limite -- *"até que o usuário volte e dê o play novamente"*; sem o
play, o painel só abre o Início (guarda em `frontend/src/router/index.js`).

🚨 A PAUSA É MARCA PRÓPRIA (`atendente.pausa_desde`), não só `estado='ausente'`:
a régua de presença põe ausente sozinha depois de minutos sem escrever, e quem
está lendo não pode sair da fila por isso. A pausa põe o estado em `ausente`
(manual) E a marca; "Voltar" tira os dois.

⚠️ AS CONVERSAS QUE JÁ SÃO DA PESSOA FICAM COM ELA na pausa: a regra é "não
recebe NOVAS". Transferência à mão continua sendo escolha de quem transfere
(o aviso "está em pausa" já existe em `presenca.MENSAGEM_AUSENTE`).

🆕 10/12, dele: *"o primeiro login do dia já inicia o turno"* -- o play deixa
de ser obrigatório para COMEÇAR o dia (`iniciar_turno_no_login`); continua
sendo o caminho de volta da pausa.

⚠️ DEGRADA SEM A MIGRAÇÃO 142: `disponivel()` falso → ninguém é barrado pela
jornada (fica como era), e as ações respondem que a jornada não está ativa.

"""
import logging

from . import banco
from .operacao import DadoInvalido

log = logging.getLogger("movizap.jornada")

_HOJE = "(now() AT TIME ZONE COALESCE(a.fuso, 'America/Sao_Paulo'))::date"


def disponivel() -> bool:
    """A migração 142 está aplicada? (as duas colunas existem)"""
    try:
        n = banco.um(
            """SELECT count(*) AS n FROM information_schema.columns
                WHERE (table_name = 'atendente_dia' AND column_name = 'turno_iniciado_em')
                   OR (table_name = 'atendente' AND column_name = 'pausa_desde')""")
        return bool(n and n["n"] == 2)
    except Exception:  # noqa: BLE001 -- sem banco não há jornada
        return False


def turno_iniciado_hoje(ids) -> set[int]:
    """Quem apertou "Iniciar turno" HOJE (no fuso de cada um)."""
    ids = [int(i) for i in ids if i]
    if not ids or not disponivel():
        return set()
    return {r["id"] for r in banco.varios(
        f"""SELECT a.id FROM atendente a
              JOIN atendente_dia d ON d.atendente_id = a.id AND d.dia = {_HOJE}
             WHERE a.id = ANY(%s) AND d.turno_iniciado_em IS NOT NULL""", (ids,))}


def em_pausa(ids) -> set[int]:
    ids = [int(i) for i in ids if i]
    if not ids or not disponivel():
        return set()
    return {r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE id = ANY(%s) AND pausa_desde IS NOT NULL", (ids,))}


def _exigir():
    if not disponivel():
        raise DadoInvalido("A jornada (iniciar turno e pausa) ainda não está ativa neste servidor.")


def iniciar_turno(atendente_id: int) -> dict:
    """Marca o turno de hoje, tira de uma pausa esquecida e põe disponível."""
    _exigir()
    from . import presenca
    with banco.cursor() as cur:
        cur.execute(
            f"""INSERT INTO atendente_dia (atendente_id, dia, turno_iniciado_em)
                SELECT a.id, {_HOJE}, now() FROM atendente a WHERE a.id = %s
                ON CONFLICT (atendente_id, dia)
                DO UPDATE SET turno_iniciado_em =
                    COALESCE(atendente_dia.turno_iniciado_em, now())""", (atendente_id,))
        cur.execute("UPDATE atendente SET pausa_desde = NULL WHERE id = %s", (atendente_id,))
    presenca.definir_estado_manual(atendente_id, "disponivel")
    log.info("jornada: %s iniciou o turno", atendente_id)
    return situacao(atendente_id)


def iniciar_turno_no_login(atendente_id: int) -> bool:
    """🆕 10/12, dele: *"o primeiro login do dia já inicia o turno"*.

    Chamado por `presenca.registrar_login` (senha e Google). Só o PRIMEIRO
    login do dia conta: o `UPDATE ... WHERE turno_iniciado_em IS NULL` não
    devolve linha quando o turno já começou, e aí nada muda -- um 2º login
    não tira ninguém da pausa (a pausa dura até o play).

    🚨 NÃO MEXE NO ESTADO. Quem põe disponível é o próprio `registrar_login`,
    e só dentro da jornada (decisão dele, 13/11). Afastado continua fora da
    fila pelo afastamento, não pela jornada.

    No 1º login tira a pausa esquecida de ontem: o dia começa limpo.
    Devolve True se iniciou o turno agora.
    """
    if not disponivel():
        return False
    with banco.cursor() as cur:
        cur.execute(
            f"""INSERT INTO atendente_dia (atendente_id, dia, turno_iniciado_em)
                SELECT a.id, {_HOJE}, now() FROM atendente a WHERE a.id = %s
                ON CONFLICT (atendente_id, dia)
                DO UPDATE SET turno_iniciado_em = now()
                 WHERE atendente_dia.turno_iniciado_em IS NULL
                RETURNING atendente_id""", (atendente_id,))
        iniciou = cur.fetchone() is not None
        if iniciou:
            cur.execute("UPDATE atendente SET pausa_desde = NULL WHERE id = %s",
                        (atendente_id,))
    if iniciou:
        log.info("jornada: %s iniciou o turno pelo 1º login do dia", atendente_id)
    return iniciou


def pausar(atendente_id: int) -> dict:
    """Ausente + fora da fila. As conversas que já são dela continuam com ela."""
    _exigir()
    from . import presenca
    presenca.definir_estado_manual(atendente_id, "ausente")
    banco.executar(
        "UPDATE atendente SET pausa_desde = COALESCE(pausa_desde, now()) WHERE id = %s",
        (atendente_id,))
    log.info("jornada: %s em pausa", atendente_id)
    return situacao(atendente_id)


def voltar(atendente_id: int) -> dict:
    _exigir()
    from . import presenca
    banco.executar("UPDATE atendente SET pausa_desde = NULL WHERE id = %s", (atendente_id,))
    presenca.definir_estado_manual(atendente_id, "disponivel")
    log.info("jornada: %s voltou da pausa", atendente_id)
    return situacao(atendente_id)


def situacao(atendente_id: int) -> dict:
    """O que o Início e o Notificador precisam."""
    if not disponivel():
        return {"disponivel": False, "turno_iniciado": True, "turno_iniciado_em": None,
                "em_pausa": False, "pausa_desde": None, "minutos_em_pausa": 0}
    linha = banco.um(
        f"""SELECT a.pausa_desde,
                   d.turno_iniciado_em,
                   CASE WHEN a.pausa_desde IS NULL THEN 0
                        ELSE floor(extract(epoch FROM now() - a.pausa_desde) / 60)::int END AS min_pausa
              FROM atendente a
              LEFT JOIN atendente_dia d ON d.atendente_id = a.id AND d.dia = {_HOJE}
             WHERE a.id = %s""", (atendente_id,))
    if not linha:
        raise DadoInvalido("Atendente inexistente.")
    em = linha["pausa_desde"] is not None
    return {
        "disponivel": True,
        "turno_iniciado": linha["turno_iniciado_em"] is not None,
        "turno_iniciado_em": linha["turno_iniciado_em"],
        "em_pausa": em,
        "pausa_desde": linha["pausa_desde"],
        "minutos_em_pausa": linha["min_pausa"],
    }
