"""As caixas penduradas em cada pessoa (09/12/2026, blocos E1 e E2).

🔵 Dele, 09/12: *"permitir por abas logar mais contas de google também, que
ficarão fixas e não precisarão de recall, pois ficarão penduradas pelo usuário
- essa info também deve ir à ficha interna de contas logadas"*.
- D1: **owner e admin** penduram caixa em qualquer pessoa.
- D2: só **@movisat.com.br**.

DOIS CAMINHOS, e a linha diz qual (`via`):
- `oauth` -- a própria pessoa autorizou ("Conectar minha caixa"); tem refresh
  token (cifrado, ver `cifra.py`) e pode precisar reconectar se o Google
  revogar;
- `delegacao` -- pendurada por owner/admin; lê e envia pela conta de serviço
  com delegação no domínio (`gmail._token_delegado`) e **nunca pede recall**.

🚨 PENDURAR É DAR A CAIXA DE ALGUÉM A OUTRA PESSOA. Fica registrado quem
pendurou, quando e para quem; despendurar não apaga a linha (ativa = false,
estado `removida`, quem e quando) -- o histórico é o que a ficha mostra.
"""
import logging

from . import banco, gmail
from .config import settings

log = logging.getLogger("movizap.email_contas")

ESTADOS_LEGIVEIS = {
    "ok": "conectada",
    "reconectar": "precisa reconectar",
    "delegacao_recusada": "delegação recusada pelo Google",
    "removida": "removida",
}


class Recusa(Exception):
    """Motivo em português; `status` é o HTTP que a rota devolve."""

    def __init__(self, motivo: str, status: int = 422):
        super().__init__(motivo)
        self.status = status


def pode_pendurar(usuario: dict) -> bool:
    """D1: owner e admin.

    ⚠️ O dicionário do `auth.get_usuario` não traz `perfil` (traz `owner` e as
    permissões): o perfil é lido do cadastro, pelo id de quem pede."""
    if usuario.get("owner"):
        return True
    if not usuario.get("id"):
        return False
    linha = banco.um("SELECT perfil FROM atendente WHERE id = %s AND ativo", (usuario["id"],))
    return bool(linha and linha["perfil"] in ("owner", "admin"))


def escopos_faltando(conta: dict) -> list[str]:
    """Os escopos novos (D3) que a caixa OAuth ainda não concedeu.

    ⚠️ Na delegação não dá para saber sem pedir: quem autoriza é o Admin
    Console do Google, e o recurso responde "autorize" na hora do uso."""
    from .gmail_extra import ESCOPOS_NOVOS
    if conta.get("via") == "delegacao":
        return []
    tem = set((conta.get("escopos") or "").split())
    return [e for e in ESCOPOS_NOVOS if e not in tem]


def abas_do_atendente(atendente_id: int) -> dict:
    """As abas da tela de E-mail: ativas (com estado) e as que pedem reconexão."""
    linhas = banco.varios(
        """SELECT id, endereco, nome_exibicao, via, estado, estado_motivo, escopos,
                  ativa, pendurada_em
             FROM email_conta
            WHERE atendente_id = %s AND estado <> 'removida'
            ORDER BY id""", (atendente_id,))
    ativas, reconectar = [], []
    for l in linhas:
        item = {k: l[k] for k in ("id", "endereco", "nome_exibicao", "via", "estado",
                                  "estado_motivo", "pendurada_em")}
        item["estado_legivel"] = ESTADOS_LEGIVEIS.get(l["estado"], l["estado"])
        item["escopos_faltando"] = escopos_faltando(l)
        (ativas if l["ativa"] else reconectar).append(item)
    return {"caixas": ativas, "precisam_reconectar": reconectar}


def pendurar(usuario: dict, autor_id: int | None, atendente_id: int,
             endereco: str, nome_exibicao: str | None = None) -> dict:
    if not pode_pendurar(usuario):
        raise Recusa("Só owner e admin penduram caixa em outra pessoa.", 403)
    endereco = (endereco or "").strip().lower()
    dominio = "@" + settings.google_dominio.lower()
    if "@" not in endereco or not endereco.endswith(dominio):
        raise Recusa(f"Só caixas {dominio}.", 422)
    alvo = banco.um("SELECT id, ativo FROM atendente WHERE id = %s", (atendente_id,))
    if not alvo or not alvo["ativo"]:
        raise Recusa("Pessoa não encontrada ou inativa.", 404)
    # 🚨 PROVA ANTES DE GRAVAR: pendurar caixa que a delegação não alcança
    # criaria uma aba que nunca lê nada -- "caixa vazia" em vez de erro.
    try:
        gmail._token_delegado(endereco)
    except gmail.GmailIndisponivel as e:
        raise Recusa(f"O Google não deixou agir como {endereco}: {e}", 422) from None
    linha = banco.um(
        """INSERT INTO email_conta (atendente_id, endereco, nome_exibicao, provedor,
                                    refresh_token, puxar_desde, ativa, via, estado,
                                    estado_motivo, pendurada_por, pendurada_em,
                                    removida_por, removida_em)
           VALUES (%s, %s, %s, 'gmail', NULL, DATE '2026-01-01', true, 'delegacao',
                   'ok', NULL, %s, now(), NULL, NULL)
           ON CONFLICT ON CONSTRAINT ux_email_conta_dono DO UPDATE
              SET ativa = true, estado = 'ok', estado_motivo = NULL,
                  via = CASE WHEN email_conta.refresh_token IS NULL
                             THEN 'delegacao' ELSE email_conta.via END,
                  nome_exibicao = COALESCE(EXCLUDED.nome_exibicao, email_conta.nome_exibicao),
                  pendurada_por = EXCLUDED.pendurada_por, pendurada_em = now(),
                  removida_por = NULL, removida_em = NULL, atualizada_em = now()
           RETURNING id""",
        (atendente_id, endereco, (nome_exibicao or "").strip() or None, autor_id))
    log.info("caixa %s pendurada no atendente %s por %s", endereco, atendente_id, autor_id)
    return {"ok": True, "conta_id": linha["id"]}


def despendurar(usuario: dict, autor_id: int | None, conta_id: int) -> dict:
    if not pode_pendurar(usuario):
        raise Recusa("Só owner e admin tiram caixa de outra pessoa.", 403)
    linha = banco.um("SELECT id FROM email_conta WHERE id = %s", (conta_id,))
    if not linha:
        raise Recusa("Caixa não encontrada.", 404)
    banco.executar(
        """UPDATE email_conta
              SET ativa = false, estado = 'removida', removida_por = %s,
                  removida_em = now(), atualizada_em = now()
            WHERE id = %s""", (autor_id, conta_id))
    log.info("caixa %s despendurada por %s", conta_id, autor_id)
    return {"ok": True}


def contas_google_da_ficha(atendente_id: int) -> dict:
    """A seção "Contas Google" da ficha Interno (CAD_3.4). 🚨 Nunca o token."""
    contas = banco.varios(
        """SELECT c.id, c.endereco, c.nome_exibicao, c.via, c.estado, c.estado_motivo,
                  c.escopos, c.ativa, c.pendurada_em, c.ultima_leitura_em,
                  c.removida_em, p.nome AS pendurada_por_nome, r.nome AS removida_por_nome
             FROM email_conta c
             LEFT JOIN atendente p ON p.id = c.pendurada_por
             LEFT JOIN atendente r ON r.id = c.removida_por
            WHERE c.atendente_id = %s
            ORDER BY c.ativa DESC, c.id""", (atendente_id,))
    for c in contas:
        c["estado_legivel"] = ESTADOS_LEGIVEIS.get(c["estado"], c["estado"])
        c["escopos_faltando"] = escopos_faltando(c)
        c["permissoes"] = [e.rsplit("/", 1)[-1] for e in (c.pop("escopos") or "").split()]
    agenda = None
    try:
        agenda = banco.um("SELECT email, escopos, conectada_em FROM agenda_conta "
                          "WHERE atendente_id = %s", (atendente_id,))
    except Exception:  # noqa: BLE001 -- tabela da agenda pode não existir em base de teste
        agenda = None
    if agenda:
        agenda["permissoes"] = [e.rsplit("/", 1)[-1] for e in (agenda.pop("escopos") or "").split()]
    return {"contas": contas, "agenda": agenda}
