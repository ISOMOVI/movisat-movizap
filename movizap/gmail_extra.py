"""Os recursos do Gmail que faltavam no painel (09/12/2026, blocos E3 e E4).

🔵 Dele, 09/12: *"e-mail faltando recursos, deve ser 100% aderente ao Gmail"*.
O levantamento (`Desktop\\email_gmail_091226.md`) mediu o que faltava; aqui
entra o que a API do Gmail dá:
- busca com os operadores do Gmail (`from:`, `has:attachment`, `before:`...);
- criar marcador (aplicar e tirar usa o `gmail._mexer_rotulo` de sempre);
- rascunhos SINCRONIZADOS com o Gmail (antes viviam só na tela);
- e, com os ESCOPOS NOVOS (D3, *"Sim, uma vez"*): autocompletar destinatário
  pelos contatos do Google, filtros e resposta automática (férias).

🚨 ESCOPO NOVO NUNCA QUEBRA O QUE JÁ FUNCIONA:
- caixa OAuth sem o escopo novo -> `PrecisaReconectar` ANTES de chamar o
  Google (a rota responde 409 e a tela oferece "Reconectar");
- caixa da delegação -> o escopo novo vai SÓ no pedido do recurso. 🚨 Pedir no
  token de sempre um escopo que o Admin Console não autorizou faz o Google
  recusar a delegação INTEIRA (`unauthorized_client`) e a caixa pararia de ler.

⚠️ Toda chamada à API passa por `_api`, que usa `httpx.request` -- é ali que
os testes põem o duplo (a borda), nunca na regra.
"""
import base64
import logging
from urllib.parse import urlencode

import httpx

from . import banco, gmail
from .gmail import API, GmailIndisponivel

log = logging.getLogger("movizap.gmail_extra")

ESCOPO_CONTATOS = "https://www.googleapis.com/auth/contacts.readonly"
ESCOPO_OUTROS_CONTATOS = "https://www.googleapis.com/auth/contacts.other.readonly"
ESCOPO_CONFIG = "https://www.googleapis.com/auth/gmail.settings.basic"
ESCOPOS_NOVOS = (ESCOPO_CONTATOS, ESCOPO_OUTROS_CONTATOS, ESCOPO_CONFIG)
PEOPLE = "https://people.googleapis.com/v1"


class PrecisaReconectar(Exception):
    """O recurso pede um escopo que esta caixa ainda não concedeu (409)."""


def conta_por_id(conta_id: int) -> dict:
    conta = banco.um(
        "SELECT id, endereco, refresh_token, via, escopos, ativa FROM email_conta WHERE id = %s",
        (conta_id,))
    if not conta or not conta["ativa"]:
        raise GmailIndisponivel("Caixa não conectada.")
    return conta


def token_para(conta: dict, escopo: str | None = None) -> str:
    if conta.get("refresh_token"):
        if escopo and escopo not in (conta.get("escopos") or "").split():
            raise PrecisaReconectar(
                "Reconecte esta caixa para liberar este recurso (uma vez só).")
        return gmail._token_de_acesso(conta)
    if escopo:
        try:
            return gmail._token_delegado(conta["endereco"], escopos=f"{gmail.ESCOPOS_SA} {escopo}")
        except GmailIndisponivel:
            raise PrecisaReconectar(
                "Autorize este recurso na delegação do domínio (Admin Console do Google).") from None
    return gmail._token_delegado(conta["endereco"])


def _api(metodo: str, url: str, token: str, **kw) -> dict:
    r = httpx.request(metodo, url, headers={"Authorization": f"Bearer {token}"},
                      timeout=30, **kw)
    if r.status_code >= 400:
        # ⚠️ Nunca registrar o corpo: pode carregar conteúdo de e-mail.
        log.warning("Google respondeu %s em %s %s", r.status_code, metodo, url.split("?")[0])
        if r.status_code in (401, 403):
            raise PrecisaReconectar("O Google recusou o acesso a este recurso. Reconecte a caixa.")
        raise GmailIndisponivel(f"O Gmail respondeu {r.status_code}.")
    try:
        return r.json() if r.content else {}
    except ValueError:
        return {}


def _cab(cabecalhos: list, nome: str) -> str:
    for c in cabecalhos or []:
        if (c.get("name") or "").lower() == nome.lower():
            return c.get("value") or ""
    return ""


# ---------------------------------------------------------------- busca
def busca(conta: dict, q: str, pagina: str | None = None, por_pagina: int = 50) -> dict:
    """A busca do Gmail, com os operadores dele. O que já está no espelho volta
    como a lista de sempre; o que não está volta em `fora_do_espelho`, só com
    o cabeçalho (o espelho guarda desde `puxar_desde`)."""
    token = token_para(conta)
    params = {"q": q, "maxResults": por_pagina}
    if pagina:
        params["pageToken"] = pagina
    d = _api("GET", f"{API}/messages?" + urlencode(params), token)
    ids = [m["id"] for m in d.get("messages") or []]
    locais = banco.varios(
        """SELECT e.id, e.id_externo, e.remetente, e.remetente_nome, e.assunto, e.enviado_em,
                  e.tem_anexo, e.lida, e.estrela, e.conta_id, e.na_lixeira_desde,
                  e.sumida_do_gmail_em, c.nome AS cliente_nome
             FROM email_mensagem e LEFT JOIN cliente c ON c.id = e.cliente_id
            WHERE e.conta_id = %s AND e.id_externo = ANY(%s)
            ORDER BY e.enviado_em DESC NULLS LAST""", (conta["id"], ids))
    no_espelho = {l["id_externo"] for l in locais}
    fora = []
    for gid in [i for i in ids if i not in no_espelho][:20]:
        m = _api("GET", f"{API}/messages/{gid}?" + urlencode(
            [("format", "metadata"), ("metadataHeaders", "From"),
             ("metadataHeaders", "Subject"), ("metadataHeaders", "Date")]), token)
        cab = (m.get("payload") or {}).get("headers") or []
        fora.append({"id_externo": gid, "remetente": _cab(cab, "From"),
                     "assunto": _cab(cab, "Subject"), "data": _cab(cab, "Date"),
                     "trecho": m.get("snippet") or ""})
    return {"mensagens": locais, "fora_do_espelho": fora,
            "proxima": d.get("nextPageToken"), "total_estimado": d.get("resultSizeEstimate")}


# ---------------------------------------------------------------- marcadores
def criar_marcador(conta: dict, nome: str) -> dict:
    nome = (nome or "").strip()
    if not nome or len(nome) > 225:
        raise ValueError("Nome do marcador inválido.")
    d = _api("POST", f"{API}/labels", token_para(conta), json={
        "name": nome, "labelListVisibility": "labelShow", "messageListVisibility": "show"})
    banco.executar(
        """INSERT INTO email_marcador (conta_id, id_externo, nome, natureza)
           VALUES (%s, %s, %s, 'usuario')
           ON CONFLICT (conta_id, id_externo) DO UPDATE SET nome = EXCLUDED.nome""",
        (conta["id"], d["id"], d.get("name") or nome))
    return {"id_externo": d["id"], "nome": d.get("name") or nome}


# ---------------------------------------------------------------- rascunhos
def _raw(msg) -> str:
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def salvar_rascunho(conta: dict, dados: dict, atendente_id: int | None) -> dict:
    """Cria ou atualiza o rascunho NO GMAIL -- some da tela, não some do Gmail."""
    from . import enviar
    msg = enviar.montar(conta, para=dados.get("para") or "", assunto=dados.get("assunto") or "",
                        corpo=dados.get("corpo") or "", atendente_id=atendente_id,
                        responder_a=dados.get("responder_a"), cc=dados.get("cc"),
                        cco=dados.get("cco"), html=dados.get("html"),
                        anexos=dados.get("anexos"), inline=dados.get("inline"),
                        exigir_destino=False)
    mensagem = {"raw": _raw(msg)}
    thread = enviar.thread_de(dados.get("responder_a"))
    if thread:
        mensagem["threadId"] = thread
    token = token_para(conta)
    if dados.get("id"):
        d = _api("PUT", f"{API}/drafts/{dados['id']}", token, json={"id": dados["id"], "message": mensagem})
    else:
        d = _api("POST", f"{API}/drafts", token, json={"message": mensagem})
    return {"id": d.get("id"), "mensagem_id": (d.get("message") or {}).get("id")}


def listar_rascunhos(conta: dict) -> list[dict]:
    token = token_para(conta)
    d = _api("GET", f"{API}/drafts?" + urlencode({"maxResults": 50}), token)
    saida = []
    for r in (d.get("drafts") or [])[:50]:
        det = _api("GET", f"{API}/drafts/{r['id']}?" + urlencode({"format": "metadata"}), token)
        cab = ((det.get("message") or {}).get("payload") or {}).get("headers") or []
        saida.append({"id": r["id"], "para": _cab(cab, "To"), "assunto": _cab(cab, "Subject"),
                      "data": _cab(cab, "Date"), "trecho": (det.get("message") or {}).get("snippet") or ""})
    return saida


def ler_rascunho(conta: dict, rascunho_id: str) -> dict:
    """O rascunho inteiro, para reabrir no compositor."""
    d = _api("GET", f"{API}/drafts/{rascunho_id}?" + urlencode({"format": "full"}), token_para(conta))
    payload = (d.get("message") or {}).get("payload") or {}
    partes = {"texto": "", "html": "", "anexos": []}
    gmail._texto(payload, partes)
    cab = payload.get("headers") or []
    return {"id": d.get("id"), "para": _cab(cab, "To"), "cc": _cab(cab, "Cc"),
            "cco": _cab(cab, "Bcc"), "assunto": _cab(cab, "Subject"),
            "corpo": partes.get("texto") or "", "html": partes.get("html") or ""}


def apagar_rascunho(conta: dict, rascunho_id: str) -> dict:
    _api("DELETE", f"{API}/drafts/{rascunho_id}", token_para(conta))
    return {"ok": True}


# ---------------------------------------------------------------- contatos
def contatos(conta: dict, contas_permitidas: list[int], q: str) -> dict:
    """Autocompletar: primeiro o que o painel já sabe (quem escreveu para as
    minhas caixas e o cadastro de contatos); com o escopo novo, os contatos do
    Google também."""
    q = (q or "").strip()
    achados: dict[str, dict] = {}
    if len(q) >= 2:
        termo = f"%{q}%"
        for l in banco.varios(
                """SELECT DISTINCT ON (lower(remetente)) remetente AS email, remetente_nome AS nome
                     FROM email_mensagem
                    WHERE conta_id = ANY(%s) AND remetente IS NOT NULL
                      AND (remetente ILIKE %s OR remetente_nome ILIKE %s)
                    ORDER BY lower(remetente) LIMIT 15""", (contas_permitidas, termo, termo)):
            achados.setdefault(l["email"].lower(), {"email": l["email"], "nome": l["nome"], "fonte": "caixa"})
        for l in banco.varios(
                """SELECT email, nome FROM contato
                    WHERE ativo AND email IS NOT NULL AND (email ILIKE %s OR nome ILIKE %s)
                    LIMIT 15""", (termo, termo)):
            achados.setdefault(l["email"].lower(), {"email": l["email"], "nome": l["nome"], "fonte": "cadastro"})
    reconectar = False
    if len(q) >= 2:
        try:
            token = token_para(conta, ESCOPO_CONTATOS)
            for caminho in ("people:searchContacts", "otherContacts:search"):
                d = _api("GET", f"{PEOPLE}/{caminho}?" + urlencode(
                    {"query": q, "readMask": "names,emailAddresses", "pageSize": 10}), token)
                for res in d.get("results") or []:
                    p = res.get("person") or {}
                    nome = ((p.get("names") or [{}])[0]).get("displayName")
                    for e in p.get("emailAddresses") or []:
                        v = e.get("value")
                        if v:
                            achados.setdefault(v.lower(), {"email": v, "nome": nome, "fonte": "google"})
        except PrecisaReconectar:
            reconectar = True
        except GmailIndisponivel:
            pass  # o autocompletar degrada para o que já temos; não é erro da tela
    return {"contatos": list(achados.values())[:20], "reconectar_para_mais": reconectar}


# ---------------------------------------------------------------- filtros e férias
def listar_filtros(conta: dict) -> list[dict]:
    d = _api("GET", f"{API}/settings/filters", token_para(conta, ESCOPO_CONFIG))
    return d.get("filter") or []


def criar_filtro(conta: dict, criterio: dict, acao: dict) -> dict:
    crit = {k: v for k, v in (criterio or {}).items()
            if k in ("from", "to", "subject", "query", "negatedQuery", "hasAttachment") and v not in (None, "")}
    ac = {k: v for k, v in (acao or {}).items()
          if k in ("addLabelIds", "removeLabelIds", "forward") and v}
    if not crit or not ac:
        raise ValueError("Filtro precisa de um critério e uma ação.")
    return _api("POST", f"{API}/settings/filters", token_para(conta, ESCOPO_CONFIG),
                json={"criteria": crit, "action": ac})


def apagar_filtro(conta: dict, filtro_id: str) -> dict:
    _api("DELETE", f"{API}/settings/filters/{filtro_id}", token_para(conta, ESCOPO_CONFIG))
    return {"ok": True}


def ler_ferias(conta: dict) -> dict:
    d = _api("GET", f"{API}/settings/vacation", token_para(conta, ESCOPO_CONFIG))
    return {"ligada": bool(d.get("enableAutoReply")), "assunto": d.get("responseSubject") or "",
            "mensagem": d.get("responseBodyPlainText") or "", "inicio": d.get("startTime"),
            "fim": d.get("endTime"), "so_contatos": bool(d.get("restrictToContacts")),
            "so_dominio": bool(d.get("restrictToDomain"))}


def gravar_ferias(conta: dict, dados: dict) -> dict:
    corpo = {"enableAutoReply": bool(dados.get("ligada")),
             "responseSubject": (dados.get("assunto") or "").strip(),
             "responseBodyPlainText": (dados.get("mensagem") or "").strip(),
             "restrictToContacts": bool(dados.get("so_contatos")),
             "restrictToDomain": bool(dados.get("so_dominio"))}
    for campo, chave in (("inicio", "startTime"), ("fim", "endTime")):
        if dados.get(campo):
            corpo[chave] = int(dados[campo])
    d = _api("PUT", f"{API}/settings/vacation", token_para(conta, ESCOPO_CONFIG), json=corpo)
    return {"ok": True, "ligada": bool(d.get("enableAutoReply", corpo["enableAutoReply"]))}


