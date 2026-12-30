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
import os
import time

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
    # 🆕 29/12/2026, dele: só ele e o Rodrigo administram as caixas ("sim" a
    # "Claudia e Karla deixam de poder pendurar"). A régua deixou de ser o
    # perfil admin e passou a ser a aba `CFG_18.1` (concessão nomeada).
    from . import telas
    return telas.pode_acessar(usuario, TELA_ADMIN)


def escopos_faltando(conta: dict) -> list[str]:
    """Os escopos novos (D3) que a caixa OAuth ainda não concedeu.

    ⚠️ Na delegação não dá para saber sem pedir: quem autoriza é o Admin
    Console do Google, e o recurso responde "autorize" na hora do uso."""
    from .gmail_extra import ESCOPOS_NOVOS
    if conta.get("via") == "delegacao":
        return []
    tem = set((conta.get("escopos") or "").split())
    return [e for e in ESCOPOS_NOVOS if e not in tem]


# 🆕 29/12/2026 (migração 171): QUEM VÊ CADA CAIXA. Dele: "cada usuário terá o
# seu + o que ele [Rodrigo] definir". É A ÚNICA RÉGUA: a tela, as rotas
# (`main._caixas_do_usuario`) e o selo do menu leem daqui.
# - PRÓPRIA: `atendente_id` = a pessoa e `compartilhada` = false (como sempre);
# - COMPARTILHADA: só quem tem linha ATIVA em `email_conta_acesso`. Quem a
#   conectou (`atendente_id`) NÃO a vê por isso.
_VISIVEL = """((c.atendente_id = %s AND NOT c.compartilhada)
               OR EXISTS (SELECT 1 FROM email_conta_acesso x
                           WHERE x.conta_id = c.id AND x.atendente_id = %s AND x.ativo))"""


def caixas_visiveis(atendente_id: int | None) -> list[dict]:
    """As caixas ATIVAS que a pessoa alcança: a própria primeiro, depois as compartilhadas."""
    if not atendente_id:
        return []
    return banco.varios(
        f"""SELECT c.id, c.endereco, c.nome_exibicao, c.compartilhada
              FROM email_conta c
             WHERE c.ativa AND {_VISIVEL}
             ORDER BY c.compartilhada, c.id""", (atendente_id, atendente_id))


def ids_visiveis(atendente_id: int | None) -> list[int]:
    return [c["id"] for c in caixas_visiveis(atendente_id)]


def abas_do_atendente(atendente_id: int) -> dict:
    """As abas da tela de E-mail: ativas (com estado) e as que pedem reconexão."""
    linhas = banco.varios(
        f"""SELECT c.id, c.endereco, c.nome_exibicao, c.via, c.estado, c.estado_motivo,
                   c.escopos, c.ativa, c.pendurada_em, c.compartilhada
              FROM email_conta c
             WHERE {_VISIVEL} AND c.estado <> 'removida'
             ORDER BY c.compartilhada, c.id""", (atendente_id, atendente_id))
    ativas, reconectar = [], []
    for l in linhas:
        item = {k: l[k] for k in ("id", "endereco", "nome_exibicao", "via", "estado",
                                  "estado_motivo", "pendurada_em", "compartilhada")}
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


# ============================================================================
# 🆕 29/12/2026 — CAIXAS COMPARTILHADAS (aba CFG_18.1) e a caixa própria
# ----------------------------------------------------------------------------
# Dele: "o Rodrigo logará em um painel e definirá neste quem verá qual e-mail
# nas abas [...] cada usuário terá o seu - já logado pelo auth google - + o
# que ele definir com máximo de 3 por enquanto". Respostas de 29/12: a própria
# entra sozinha pelo domínio e não conta no teto; quem vê também responde.
# Plano: docs/22_Email_Caixas_Compartilhadas.md.
# ============================================================================
TELA_ADMIN = "CFG_18.1"
CHAVE_TETO = "email_caixas_compartilhadas_teto"
CHAVE_PROPRIA = "email_caixa_propria_automatica"


def teto() -> int:
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_TETO,))
    try:
        return max(0, int(linha["valor"]))
    except (TypeError, ValueError, KeyError):
        return 3


def _dominio() -> str:
    return "@" + settings.google_dominio.lower()


def grade() -> dict:
    """O que a aba desenha: as caixas compartilhadas, as pessoas e quem vê o quê."""
    caixas = banco.varios(
        """SELECT c.id, c.endereco, c.nome_exibicao, c.via, c.estado, c.estado_motivo,
                  c.ativa, c.ultima_leitura_em, c.pendurada_em, p.nome AS conectada_por
             FROM email_conta c LEFT JOIN atendente p ON p.id = c.pendurada_por
            WHERE c.compartilhada AND c.estado <> 'removida'
            ORDER BY c.id""")
    quem = {}
    for l in banco.varios("SELECT conta_id, atendente_id FROM email_conta_acesso WHERE ativo"):
        quem.setdefault(l["conta_id"], []).append(l["atendente_id"])
    for c in caixas:
        c["estado_legivel"] = ESTADOS_LEGIVEIS.get(c["estado"], c["estado"])
        c["pessoas"] = sorted(quem.get(c["id"], []))
    pessoas = banco.varios(
        "SELECT id, nome, lower(email) AS propria FROM atendente WHERE ativo ORDER BY nome")
    adm = banco.varios(
        """SELECT a.nome FROM atendente a
            WHERE a.ativo AND (a.owner OR EXISTS (SELECT 1 FROM tela_concedida t
                                WHERE t.atendente_id = a.id AND t.codigo_tela = %s))
            ORDER BY a.nome""", (TELA_ADMIN,))
    return {"caixas": caixas, "pessoas": pessoas, "teto": teto(),
            "administradores": [a["nome"] for a in adm]}


def _compartilhada(conta_id: int) -> dict:
    linha = banco.um("SELECT id, endereco, via, estado FROM email_conta "
                     "WHERE id = %s AND compartilhada AND estado <> 'removida'", (conta_id,))
    if not linha:
        raise Recusa("Caixa não encontrada.", 404)
    return linha


def conectar_compartilhada(autor_id: int | None, endereco: str,
                           nome_exibicao: str | None = None) -> dict:
    """Conecta uma caixa do domínio para ser compartilhada. Ninguém a vê até ganhar acesso."""
    endereco = (endereco or "").strip().lower()
    if "@" not in endereco or not endereco.endswith(_dominio()) or endereco == _dominio():
        raise Recusa(f"Só caixas {_dominio()}.", 422)
    if not autor_id:
        raise Recusa("Sem cadastro de atendente para registrar quem conectou.", 403)
    dona = banco.um("SELECT nome FROM atendente WHERE lower(email) = %s AND ativo", (endereco,))
    if dona:
        raise Recusa(f"Esta é a caixa própria de {dona['nome']}; ela já aparece para a pessoa.", 422)
    nome = (nome_exibicao or "").strip() or None
    existe = banco.um("SELECT id, estado FROM email_conta WHERE compartilhada AND lower(endereco) = %s "
                      "ORDER BY (estado <> 'removida') DESC, id LIMIT 1", (endereco,))
    if existe and existe["estado"] != "removida":
        raise Recusa("Esta caixa já está conectada.", 409)
    # 🚨 PROVA ANTES DE GRAVAR, como no `pendurar`: caixa que a delegação não
    # alcança viraria uma aba que nunca lê nada.
    try:
        gmail._token_delegado(endereco)
    except gmail.GmailIndisponivel as e:
        raise Recusa(f"O Google não deixou agir como {endereco}: {e}", 422) from None
    if existe:   # foi removida antes: volta, sem acesso de ninguém
        banco.executar(
            """UPDATE email_conta SET ativa = true, estado = 'ok', estado_motivo = NULL,
                      nome_exibicao = COALESCE(%s, nome_exibicao), pendurada_por = %s,
                      pendurada_em = now(), removida_por = NULL, removida_em = NULL,
                      atualizada_em = now() WHERE id = %s""", (nome, autor_id, existe["id"]))
        conta_id = existe["id"]
    else:
        if banco.um("SELECT 1 AS x FROM email_conta WHERE atendente_id = %s AND lower(endereco) = %s",
                    (autor_id, endereco)):
            raise Recusa("Esta caixa já está pendurada em você pela ficha; tire de lá antes.", 409)
        conta_id = banco.um(
            """INSERT INTO email_conta (atendente_id, endereco, nome_exibicao, provedor,
                                        refresh_token, puxar_desde, ativa, via, estado,
                                        pendurada_por, pendurada_em, compartilhada)
               VALUES (%s, %s, %s, 'gmail', NULL, DATE '2026-01-01', true, 'delegacao',
                       'ok', %s, now(), true) RETURNING id""",
            (autor_id, endereco, nome, autor_id))["id"]
    log.info("caixa compartilhada %s conectada por %s", endereco, autor_id)
    return {"ok": True, "conta_id": conta_id}


def reconectar_compartilhada(conta_id: int) -> dict:
    conta = _compartilhada(conta_id)
    if conta["via"] != "delegacao":
        raise Recusa("Esta caixa foi conectada por login; reconecte pelo login do Google.", 422)
    try:
        gmail._token_delegado(conta["endereco"])
    except gmail.GmailIndisponivel as e:
        raise Recusa(f"O Google não deixou agir como {conta['endereco']}: {e}", 422) from None
    banco.executar("UPDATE email_conta SET ativa = true, estado = 'ok', estado_motivo = NULL, "
                   "atualizada_em = now() WHERE id = %s", (conta_id,))
    return {"ok": True}


def remover_compartilhada(autor_id: int | None, conta_id: int) -> dict:
    """Tira a aba de todos e para a leitura. As mensagens e a linha ficam."""
    _compartilhada(conta_id)
    banco.executar("UPDATE email_conta_acesso SET ativo = false, removido_por = %s, "
                   "removido_em = now() WHERE conta_id = %s AND ativo", (autor_id, conta_id))
    banco.executar("UPDATE email_conta SET ativa = false, estado = 'removida', removida_por = %s, "
                   "removida_em = now(), atualizada_em = now() WHERE id = %s", (autor_id, conta_id))
    log.info("caixa compartilhada %s removida por %s", conta_id, autor_id)
    return {"ok": True}


def definir_acessos(autor_id: int | None, acessos: dict) -> dict:
    """Põe "quem vê" de cada caixa enviada exatamente como `acessos` diz.

    🚨 SUBSTITUI por caixa (a tela manda a coluna inteira), grava só o DELTA e
    confere o TETO no servidor: a própria não conta; caixa que não veio no
    pedido conta como está.
    """
    validas = {c["id"] for c in banco.varios(
        "SELECT id FROM email_conta WHERE compartilhada AND estado <> 'removida'")}
    pedido = {}
    for chave, pessoas in (acessos or {}).items():
        cid = int(chave)
        if cid not in validas:
            raise Recusa("Caixa não encontrada.", 404)
        pedido[cid] = {int(p) for p in (pessoas or [])}
    gente = {p["id"]: p["nome"] for p in banco.varios("SELECT id, nome FROM atendente WHERE ativo")}
    atual = {}
    for l in banco.varios("SELECT conta_id, atendente_id FROM email_conta_acesso WHERE ativo"):
        if l["conta_id"] in validas:
            atual.setdefault(l["conta_id"], set()).add(l["atendente_id"])
    final = {cid: pedido.get(cid, atual.get(cid, set())) for cid in validas}
    for cid, pessoas in pedido.items():
        fora = pessoas - set(gente) - atual.get(cid, set())
        if fora:
            raise Recusa("Pessoa não encontrada ou inativa.", 404)
    limite = teto()
    conta_por_pessoa = {}
    for pessoas in final.values():
        for p in pessoas:
            conta_por_pessoa[p] = conta_por_pessoa.get(p, 0) + 1
    ja = {}
    for pessoas in atual.values():
        for p in pessoas:
            ja[p] = ja.get(p, 0) + 1
    for p, n in sorted(conta_por_pessoa.items()):
        # só barra quem o pedido FAZ passar do teto (baixar o teto não trava a tela)
        if n > limite and n > ja.get(p, 0):
            raise Recusa(f"{gente.get(p, 'A pessoa')} ficaria com {n} caixas compartilhadas; "
                         f"o máximo é {limite}.", 422)
    for cid, pessoas in pedido.items():
        antes = atual.get(cid, set())
        for p in sorted(antes - pessoas):
            banco.executar("UPDATE email_conta_acesso SET ativo = false, removido_por = %s, "
                           "removido_em = now() WHERE conta_id = %s AND atendente_id = %s AND ativo",
                           (autor_id, cid, p))
        for p in sorted(pessoas - antes):
            banco.executar("INSERT INTO email_conta_acesso (conta_id, atendente_id, concedido_por) "
                           "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (cid, p, autor_id))
    return grade()


# ---- a caixa PRÓPRIA entra sozinha (resposta 1 dele, 29/12) ------------------
_SEM_PROPRIA: dict[int, float] = {}   # quem a delegação recusou -> até quando não tentar
_ESPERA_S = 600


def _propria_ligada() -> bool:
    # 🚨 Dentro de teste NUNCA: as pessoas de sentinela têm e-mail do domínio e
    # o teste pediria um token de verdade ao Google.
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_PROPRIA,))
    return bool(linha and str(linha["valor"]).strip().lower() == "true")


def garantir_propria(atendente_id: int | None) -> bool:
    """Pendura, pela delegação, a caixa do e-mail do cadastro de quem abriu o E-mail.

    Só age em quem NUNCA teve a própria (linha removida ou "reconectar" conta
    como ter). Nunca estoura: sem delegação a pessoa segue sem caixa, como antes.
    """
    try:
        if not atendente_id or not _propria_ligada():
            return False
        if _SEM_PROPRIA.get(atendente_id, 0) > time.monotonic():
            return False
        pessoa = banco.um("SELECT email FROM atendente WHERE id = %s AND ativo", (atendente_id,))
        endereco = ((pessoa or {}).get("email") or "").strip().lower()
        if not endereco.endswith(_dominio()):
            _SEM_PROPRIA[atendente_id] = time.monotonic() + _ESPERA_S
            return False
        if banco.um("SELECT 1 AS x FROM email_conta WHERE atendente_id = %s AND NOT compartilhada",
                    (atendente_id,)):
            return False
        try:
            gmail._token_delegado(endereco)
        except Exception as e:  # noqa: BLE001 -- recusa do Google ou rede: tenta de novo depois
            _SEM_PROPRIA[atendente_id] = time.monotonic() + _ESPERA_S
            log.warning("caixa propria de %s nao entrou pela delegacao: %s", atendente_id, e)
            return False
        banco.executar(
            """INSERT INTO email_conta (atendente_id, endereco, provedor, refresh_token,
                                        puxar_desde, ativa, via, estado, pendurada_por, pendurada_em)
               VALUES (%s, %s, 'gmail', NULL, CURRENT_DATE - 30, true, 'delegacao', 'ok', %s, now())
               ON CONFLICT ON CONSTRAINT ux_email_conta_dono DO NOTHING""",
            (atendente_id, endereco, atendente_id))
        log.info("caixa propria %s pendurada sozinha no atendente %s", endereco, atendente_id)
        return True
    except Exception:  # noqa: BLE001 -- a tela de E-mail não pode cair por isto
        log.exception("garantir_propria falhou para %s", atendente_id)
        return False
