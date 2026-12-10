"""O recado "Como você está hoje?" de cada atendente (09/12/2026).

🔵 Dele: *"uma mensagem de 'como se sente hoje?' igual tem no whatsapp e tinha
no MSN - mesma regra do whatsapp"*.

A REGRA DO WHATSAPP, aqui:
  - até **139** caracteres (o teto do recado do WhatsApp; o banco também
    barra, migração 135);
  - VALIDADE escolhida: 24 horas, 7 dias, ou até a pessoa mudar;
  - texto vazio apaga.

Quem vê: os colegas, onde o nome da pessoa aparece no chat interno (lista de
conversas e membros da sala) e a própria pessoa no Início.
⚠️ Recado vencido não é apagado do banco: simplesmente deixa de aparecer
(`recado_ate <= now()`), como no WhatsApp.
"""
from datetime import datetime, timedelta, timezone

from . import banco

MAXIMO = 139
VALIDADES = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "sempre": None}


class RecadoInvalido(ValueError):
    """Motivo em português, pronto para a tela."""


def definir(atendente_id: int, texto: str | None, validade: str = "sempre") -> dict | None:
    """🔵 09/12, decisão dele: *"até ela trocar, igual whatsapp"* -- o padrão
    é NÃO expirar. 24 h e 7 dias ficam como opção secundária."""
    if validade not in VALIDADES:
        raise RecadoInvalido("Validade inválida: use 24 horas, 7 dias ou até mudar.")
    texto = (texto or "").strip()
    if len(texto) > MAXIMO:
        raise RecadoInvalido(f"O recado tem no máximo {MAXIMO} caracteres.")
    if not texto:
        banco.executar("UPDATE atendente SET recado = NULL, recado_ate = NULL, "
                       "recado_em = now() WHERE id = %s", (atendente_id,))
        return None
    duracao = VALIDADES[validade]
    ate = datetime.now(timezone.utc) + duracao if duracao else None
    banco.executar("UPDATE atendente SET recado = %s, recado_ate = %s, recado_em = now() "
                   "WHERE id = %s", (texto, ate, atendente_id))
    return do_atendente(atendente_id)


_VIVO = "recado IS NOT NULL AND (recado_ate IS NULL OR recado_ate > now())"


def do_atendente(atendente_id: int | None) -> dict | None:
    if not atendente_id:
        return None
    linha = banco.um(f"SELECT recado, recado_ate, recado_em FROM atendente "
                     f"WHERE id = %s AND {_VIVO}", (atendente_id,))
    if not linha:
        return None
    return {"texto": linha["recado"], "ate": linha["recado_ate"], "em": linha["recado_em"]}


def de_varios(ids) -> dict[int, str]:
    ids = [i for i in set(ids or []) if i]
    if not ids:
        return {}
    return {r["id"]: r["recado"] for r in banco.varios(
        f"SELECT id, recado FROM atendente WHERE id = ANY(%s) AND {_VIVO}", (ids,))}
