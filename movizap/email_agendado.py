"""Desfazer envio e agendar envio (09/12/2026, bloco E5).

🔵 Dele: *"deve ser 100% aderente ao Gmail"*. A API do Gmail não tem nenhum
dos dois; aqui os dois são o mesmo mecanismo -- o envio espera numa fila
(`email_envio_agendado`) até `enviar_em`:
- **desfazer**: `enviar_em` = agora + `settings.email_desfazer_s` (10 s,
  configurável). "Desfazer" na tela cancela antes de sair.
- **agendado**: a data/hora escolhida; a tela lista, edita e cancela.

QUEM DISPARA:
- um `threading.Timer` no próprio serviço, para os 10 s do desfazer;
- `scripts/enviar_agendados.py`, no cron a cada minuto: os agendados e
  qualquer envio que um restart tenha interrompido no meio da janela.

🚨 E-MAIL ENVIADO NÃO VOLTA: `_tomar` passa a linha de `pendente` a
`enviando` num UPDATE só, condicionado ao estado. Timer e cron disputando a
mesma linha -> um ganha, o outro não acha nada. Nunca sai em dobro.
"""
import json
import logging
import threading
from datetime import datetime, timedelta, timezone

from . import banco
from . import enviar as enviar_email
from .config import settings

log = logging.getLogger("movizap.email_agendado")

CAMPOS = ("para", "assunto", "corpo", "cc", "cco", "html", "anexos", "inline", "responder_a")
TETO_AGENDAR = timedelta(days=366)


class Recusa(Exception):
    """Motivo em português; `status` é o HTTP."""

    def __init__(self, motivo: str, status: int = 422):
        super().__init__(motivo)
        self.status = status


def janela_desfazer() -> int:
    try:
        return max(0, min(int(getattr(settings, "email_desfazer_s", 10)), 120))
    except (TypeError, ValueError):
        return 10


def criar(conta_id: int, atendente_id: int | None, dados: dict, tipo: str,
          enviar_em: datetime | None = None) -> dict:
    agora = datetime.now(timezone.utc)
    if tipo == "desfazer":
        quando = agora + timedelta(seconds=janela_desfazer())
    else:
        if enviar_em is None:
            raise Recusa("Escolha a data e a hora do envio.")
        quando = enviar_em if enviar_em.tzinfo else enviar_em.replace(tzinfo=timezone.utc)
        if quando <= agora + timedelta(seconds=30):
            raise Recusa("A hora do envio precisa estar no futuro.")
        if quando > agora + TETO_AGENDAR:
            raise Recusa("Agendamento acima de um ano.")
    limpo = {k: dados.get(k) for k in CAMPOS}
    linha = banco.um(
        """INSERT INTO email_envio_agendado (conta_id, atendente_id, tipo, dados, enviar_em)
           VALUES (%s, %s, %s, %s::jsonb, %s) RETURNING id, enviar_em""",
        (conta_id, atendente_id, tipo, json.dumps(limpo), quando))
    return {"ok": True, "agendado_id": linha["id"], "enviar_em": linha["enviar_em"], "tipo": tipo}


def _tomar(agendado_id: int) -> dict | None:
    return banco.um(
        """UPDATE email_envio_agendado
              SET estado = 'enviando', atualizado_em = now()
            WHERE id = %s AND estado = 'pendente' AND enviar_em <= now()
        RETURNING id, conta_id, atendente_id, dados""", (agendado_id,))


def despachar(agendado_id: int) -> dict:
    """Manda UM envio da fila, se ainda estiver pendente e vencido."""
    linha = _tomar(agendado_id)
    if not linha:
        return {"ok": False, "motivo": "não estava pendente (cancelado, já enviado ou ainda não venceu)"}
    dados = linha["dados"] if isinstance(linha["dados"], dict) else json.loads(linha["dados"])
    try:
        enviado = enviar_email.enviar(conta_id=linha["conta_id"], atendente_id=linha["atendente_id"],
                                      **{k: dados.get(k) for k in CAMPOS})
    except Exception as e:  # noqa: BLE001 -- qualquer falha fica escrita na linha, nunca calada
        banco.executar(
            "UPDATE email_envio_agendado SET estado = 'falhou', motivo = %s, atualizado_em = now() "
            " WHERE id = %s", (str(e)[:500], agendado_id))
        log.warning("envio agendado %s falhou: %s", agendado_id, e)
        return {"ok": False, "motivo": str(e)}
    banco.executar(
        """UPDATE email_envio_agendado
              SET estado = 'enviado', id_externo = %s, enviado_em = now(), atualizado_em = now()
            WHERE id = %s""", (enviado.get("id_externo"), agendado_id))
    try:
        from . import presenca
        if linha["atendente_id"]:
            presenca.registrar_acao(linha["atendente_id"])
    except Exception:  # noqa: BLE001 -- presença é acessória ao envio
        pass
    return {"ok": True, "id_externo": enviado.get("id_externo")}


def despachar_vencidos(limite: int = 50) -> dict:
    ids = [r["id"] for r in banco.varios(
        """SELECT id FROM email_envio_agendado
            WHERE estado = 'pendente' AND enviar_em <= now()
            ORDER BY enviar_em LIMIT %s""", (limite,))]
    feitos = [despachar(i) for i in ids]
    return {"vencidos": len(ids), "enviados": sum(1 for f in feitos if f.get("ok"))}


def armar_timer(agendado_id: int, segundos: float) -> None:
    """O desfazer sai sozinho em `segundos`. ⚠️ Restart no meio da janela: o
    cron do minuto seguinte pega (a linha continua pendente)."""
    t = threading.Timer(max(0.0, segundos) + 0.5, _disparar_no_timer, args=(agendado_id,))
    t.daemon = True
    t.start()


def _disparar_no_timer(agendado_id: int) -> None:
    try:
        despachar(agendado_id)
    except Exception:  # noqa: BLE001
        log.exception("timer do envio %s", agendado_id)


def listar(contas: list[int]) -> list[dict]:
    """Os da tela "Agendados": pendentes e os que falharam nos últimos 7 dias."""
    linhas = banco.varios(
        """SELECT id, conta_id, tipo, dados, enviar_em, estado, motivo, criado_em
             FROM email_envio_agendado
            WHERE conta_id = ANY(%s)
              AND (estado IN ('pendente', 'enviando')
                   OR (estado = 'falhou' AND atualizado_em > now() - interval '7 days'))
            ORDER BY enviar_em""", (contas,))
    for l in linhas:
        d = l.pop("dados") or {}
        d = d if isinstance(d, dict) else json.loads(d)
        l.update({k: d.get(k) for k in CAMPOS})
    return linhas


def _minha(agendado_id: int, contas: list[int]) -> dict:
    linha = banco.um("SELECT id, estado, tipo FROM email_envio_agendado "
                     "WHERE id = %s AND conta_id = ANY(%s)", (agendado_id, contas))
    if not linha:
        raise Recusa("Envio não encontrado.", 404)
    return linha


def cancelar(agendado_id: int, contas: list[int]) -> dict:
    _minha(agendado_id, contas)
    feito = banco.um(
        """UPDATE email_envio_agendado SET estado = 'cancelado', atualizado_em = now()
            WHERE id = %s AND estado = 'pendente' RETURNING id""", (agendado_id,))
    if not feito:
        raise Recusa("Já saiu ou já estava cancelado -- não dá mais para desfazer.", 409)
    return {"ok": True}


def editar(agendado_id: int, contas: list[int], dados: dict, enviar_em: datetime | None) -> dict:
    atual = _minha(agendado_id, contas)
    if atual["tipo"] != "agendado":
        raise Recusa("Só envio agendado se edita.", 409)
    agora = datetime.now(timezone.utc)
    sets, params = ["atualizado_em = now()"], []
    if dados:
        sets.append("dados = %s::jsonb")
        params.append(json.dumps({k: dados.get(k) for k in CAMPOS}))
    if enviar_em is not None:
        quando = enviar_em if enviar_em.tzinfo else enviar_em.replace(tzinfo=timezone.utc)
        if quando <= agora + timedelta(seconds=30) or quando > agora + TETO_AGENDAR:
            raise Recusa("A hora do envio precisa estar no futuro (até um ano).")
        sets.append("enviar_em = %s")
        params.append(quando)
    feito = banco.um(
        f"UPDATE email_envio_agendado SET {', '.join(sets)} "
        f" WHERE id = %s AND estado = 'pendente' RETURNING id", tuple(params) + (agendado_id,))
    if not feito:
        raise Recusa("Já saiu ou foi cancelado.", 409)
    return {"ok": True}
