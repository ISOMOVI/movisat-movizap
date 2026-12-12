"""Agenda do Google de CADA PESSOA, sincronizada ao logar (09/12/2026).

🔵 Dele, 09/12: *"no início já trazer a agenda do google agenda que deve ser
sincronizada ao logar"*. Hoje e os próximos 7 dias, no Início.

🚨 CADA UM VÊ SÓ A PRÓPRIA AGENDA. Até 09/12 a função `hoje()` lia a PRIMEIRA
caixa ativa da casa (`WHERE ativa LIMIT 1`) e a rota não dizia de quem era:
todo atendente via a agenda de quem tinha conectado a caixa. Agora tudo aqui
recebe `atendente_id` e nada lê "a primeira conta".

DE ONDE VEM A AUTORIZAÇÃO (`_refresh_de`), na ordem:
  1. `agenda_conta` — guardada no LOGIN pelo Google (`google_auth.entrar`),
     que desde 09/12 pede `calendar.readonly` com acesso offline;
  2. a caixa da própria pessoa (`email_conta` ativa) — o "Conectar minha
     caixa" sempre pediu `calendar.readonly` junto.

QUANDO SINCRONIZA: no login (senha ou Google) e, ao ler, se o cache tem mais
de 15 min. Sempre em SEGUNDO PLANO (`ao_logar`): a agenda nunca segura o login
nem a tela. O erro fica gravado (`agenda_sincronia`) e a tela o mostra.

⚠️ SÓ LEITURA (`calendar.readonly`): não cria, não move, não apaga.
⚠️ NÃO USA `gmail._token_de_acesso`: aquela função DESATIVA a caixa quando o
Google recusa o refresh -- uma falha ao buscar compromisso desligaria a
leitura de e-mail.
"""
import logging
import threading
from datetime import datetime, time, timedelta, timezone

import httpx

from . import banco, gmail
from .config import settings

log = logging.getLogger("movizap.agenda")

API = "https://www.googleapis.com/calendar/v3"
ESCOPO = "https://www.googleapis.com/auth/calendar.readonly"
DIAS = 7                 # hoje + os próximos 7 dias
VELHO_MIN = 15           # cache mais velho que isto ressincroniza ao ler
TETO = 100               # eventos por sincronização


def guardar_autorizacao(atendente_id: int, email: str | None,
                        refresh_token: str | None, escopos: str | None) -> bool:
    """Guarda o token do login. Só se o escopo da agenda veio de verdade.

    ⚠️ Com consentimento granular a pessoa pode desmarcar a agenda: aí o login
    vale, e nada é guardado.
    """
    if not refresh_token or ESCOPO not in (escopos or "").split():
        return False
    banco.executar(
        """INSERT INTO agenda_conta (atendente_id, email, refresh_token, escopos)
                VALUES (%s, %s, %s, %s)
           ON CONFLICT (atendente_id) DO UPDATE
              SET email = EXCLUDED.email, refresh_token = EXCLUDED.refresh_token,
                  escopos = EXCLUDED.escopos, conectada_em = now()""",
        (atendente_id, email, refresh_token, escopos))
    return True


def _refresh_de(atendente_id: int) -> str | None:
    linha = banco.um("SELECT refresh_token FROM agenda_conta WHERE atendente_id = %s",
                     (atendente_id,))
    if linha:
        return linha["refresh_token"]
    # 🆕 09/12 (B8): o token da caixa só serve à agenda se o escopo da agenda
    # veio nele. `escopos` NULL é caixa conectada antes da migração 138 -- o
    # pedido da caixa sempre incluiu a agenda, então continua servindo.
    linha = banco.um(
        "SELECT refresh_token FROM email_conta WHERE atendente_id = %s AND ativa "
        "AND refresh_token IS NOT NULL "
        "AND (escopos IS NULL OR position(%s in escopos) > 0) "
        "ORDER BY atualizada_em DESC NULLS LAST LIMIT 1", (atendente_id, ESCOPO))
    # 🆕 09/12 (e-mail E1): o token da caixa passou a ser guardado cifrado.
    from . import cifra
    return cifra.decifrar(linha["refresh_token"]) if linha else None


def _marcar(atendente_id: int, erro: str | None) -> None:
    if erro:
        banco.executar(
            """INSERT INTO agenda_sincronia (atendente_id, ultimo_erro, ultimo_erro_em)
                    VALUES (%s, %s, now())
               ON CONFLICT (atendente_id) DO UPDATE
                  SET ultimo_erro = EXCLUDED.ultimo_erro, ultimo_erro_em = now()""",
            (atendente_id, erro))
    else:
        banco.executar(
            """INSERT INTO agenda_sincronia (atendente_id, sincronizada_em)
                    VALUES (%s, now())
               ON CONFLICT (atendente_id) DO UPDATE
                  SET sincronizada_em = now(), ultimo_erro = NULL, ultimo_erro_em = NULL""",
            (atendente_id,))


def _falhou(atendente_id: int, motivo: str) -> dict:
    log.warning("agenda do atendente %s: %s", atendente_id, motivo)
    _marcar(atendente_id, motivo)
    return {"ok": False, "motivo": motivo}


def _link_do_meet(e: dict) -> str | None:
    """🔵 09/12, dele: *"trazer os itens do meet ... para abrir em outra aba"*.
    ⚠️ O Meet nem sempre vem em `hangoutLink`: evento criado por outro
    calendário traz só `conferenceData.entryPoints` (tipo `video`)."""
    if e.get("hangoutLink"):
        return e["hangoutLink"]
    for p in (e.get("conferenceData") or {}).get("entryPoints") or []:
        if p.get("entryPointType") == "video" and p.get("uri"):
            return p["uri"]
    return None


def _resposta_da_pessoa(e: dict) -> str | None:
    """🆕 11/12 (migração 148): o que a PESSOA respondeu ao convite -- o
    `responseStatus` do participante `self`. Evento sem participantes (criado
    só para si) não tem resposta: None."""
    for p in e.get("attendees") or []:
        if p.get("self"):
            return p.get("responseStatus")
    return None


def sincronizar(atendente_id: int) -> dict:
    """Busca hoje + 7 dias no Google e troca o cache DESTA pessoa."""
    refresh = _refresh_de(atendente_id)
    if not refresh:
        return {"ok": False, "motivo": "agenda não conectada"}
    try:
        r = httpx.post(gmail.TROCAR, timeout=20, data={
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        })
    except httpx.HTTPError:
        return _falhou(atendente_id, "Google fora do ar")
    if r.status_code != 200:
        return _falhou(atendente_id, "autorização da agenda expirada")
    token = r.json().get("access_token")

    agora = datetime.now(timezone.utc).astimezone()
    inicio = datetime.combine(agora.date(), time(0, 0), agora.tzinfo)
    fim = datetime.combine(agora.date() + timedelta(days=DIAS), time(23, 59, 59), agora.tzinfo)
    try:
        r = httpx.get(
            f"{API}/calendars/primary/events",
            headers={"Authorization": f"Bearer {token}"},
            params={"timeMin": inicio.isoformat(), "timeMax": fim.isoformat(),
                    "singleEvents": "true", "orderBy": "startTime", "maxResults": TETO},
            timeout=20)
    except httpx.HTTPError:
        return _falhou(atendente_id, "Google fora do ar")
    if r.status_code == 403:
        return _falhou(atendente_id, "sem permissão de agenda")
    if r.status_code != 200:
        return _falhou(atendente_id, f"Google respondeu {r.status_code}")

    linhas = []
    for e in r.json().get("items") or []:
        ini, fi = e.get("start") or {}, e.get("end") or {}
        # ⚠️ Dia inteiro vem como `date`, não `dateTime`.
        dia_inteiro = "dateTime" not in ini
        linhas.append((
            atendente_id, e.get("id") or f"{e.get('summary')}|{ini}",
            e.get("summary") or "(sem título)",
            ini.get("dateTime"), ini.get("date"), dia_inteiro, fi.get("dateTime"),
            e.get("location"), _link_do_meet(e), e.get("htmlLink"),
            _resposta_da_pessoa(e)))
    with banco.cursor() as cur:
        cur.execute("DELETE FROM agenda_evento WHERE atendente_id = %s", (atendente_id,))
        for l in linhas:
            cur.execute(
                """INSERT INTO agenda_evento (atendente_id, evento_id, titulo, inicio, dia,
                                            dia_inteiro, fim, local, link, url, resposta)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (atendente_id, evento_id) DO NOTHING""", l)
    _marcar(atendente_id, None)
    return {"ok": True, "eventos": len(linhas)}


def ao_logar(atendente_id: int, esperar: bool = False) -> None:
    """Dispara a sincronização em SEGUNDO PLANO. Nunca levanta.

    🚨 O login não espera o Google: se a agenda falhar, a pessoa entra do mesmo
    jeito e o erro fica gravado para a tela mostrar.
    """
    def _rodar():
        try:
            sincronizar(atendente_id)
        except Exception as e:  # noqa: BLE001 -- a agenda nunca derruba o login
            log.exception("agenda do atendente %s quebrou", atendente_id)
            try:
                _marcar(atendente_id, f"falha interna: {e.__class__.__name__}")
            except Exception:  # noqa: BLE001
                pass

    if esperar:
        _rodar()
        return
    threading.Thread(target=_rodar, name=f"agenda-{atendente_id}", daemon=True).start()


def _evento(l: dict) -> dict:
    quando = l["inicio"].isoformat() if l["inicio"] else (l["dia"].isoformat() if l["dia"] else None)
    return {"titulo": l["titulo"], "quando": quando, "dia_inteiro": l["dia_inteiro"],
            "fim": l["fim"].isoformat() if l["fim"] else None,
            "local": l["local"], "link": l["link"], "url": l.get("url")}


def da_pessoa(atendente_id: int, conectar_url: str | None = None) -> dict:
    """O que o cartão do Início desenha: estado + eventos do cache DESTA pessoa.

    `estado`: `conectada` | `nao_conectada`. `erro` é o último erro da
    sincronização (ou None). Cache velho dispara nova sincronização em fundo.
    """
    conectada = bool(atendente_id) and _refresh_de(atendente_id) is not None
    sinc = banco.um("SELECT sincronizada_em, ultimo_erro FROM agenda_sincronia "
                    "WHERE atendente_id = %s", (atendente_id,)) or {}
    if not conectada:
        return {"estado": "nao_conectada", "eventos": [], "erro": None,
                "sincronizada_em": None, "conectar_url": conectar_url}
    quando = sinc.get("sincronizada_em")
    if quando is None or datetime.now(timezone.utc) - quando > timedelta(minutes=VELHO_MIN):
        ao_logar(atendente_id)
    linhas = banco.varios(
        """SELECT titulo, inicio, dia, dia_inteiro, fim, local, link, url FROM agenda_evento
            WHERE atendente_id = %s
              AND coalesce(fim, inicio, dia::timestamptz + interval '1 day') >= now()
         ORDER BY coalesce(inicio, dia::timestamptz), titulo""", (atendente_id,))
    return {"estado": "conectada", "eventos": [_evento(l) for l in linhas],
            "erro": sinc.get("ultimo_erro"),
            "sincronizada_em": quando.isoformat() if quando else None,
            "conectar_url": conectar_url if sinc.get("ultimo_erro") else None}


def hoje_da_pessoa(atendente_id: int) -> dict:
    """A rota antiga (`/api/agenda/hoje`), agora só da própria pessoa."""
    d = da_pessoa(atendente_id)
    hoje = datetime.now(timezone.utc).astimezone().date().isoformat()
    d["eventos"] = [e for e in d["eventos"] if (e["quando"] or "")[:10] <= hoje]
    d["motivo"] = d.get("erro") or (None if d["estado"] == "conectada" else "agenda não conectada")
    return d


# ------------------------------------------------------- os avisos de evento
# 🆕 11/12: a agenda como FONTE de avisos (`avisos.py`). Dele: aviso 30 min e
# 5 min antes de cada compromisso, em qualquer tela.
AVISO_VELHO_MIN = 10     # cache mais velho que isto ressincroniza ao ler os avisos


def _com_meet(link: str | None) -> bool:
    """⚠️ `link` é a entrada de VÍDEO do evento, e nem toda é Meet (um evento
    pode trazer outra chamada). Só o endereço do Meet é chamado de Meet."""
    return bool(link) and link.startswith("https://meet.google.com/")


def avisos_da_pessoa(atendente_id: int, janela_min: int) -> list[dict]:
    """Os compromissos DESTA pessoa que começam nos próximos `janela_min`.

    Fica de fora: dia inteiro (não tem hora para avisar), o que já começou e o
    que a pessoa RECUSOU no Google. Sem agenda conectada, nada -- o cache de
    quem desconectou não vira aviso.

    📏 Por que ressincroniza aqui: até 11/12 o Google só era lido no login e
    quando o Início era aberto com o cache acima de 15 min. Quem passa a tarde
    na Caixa não receberia aviso de reunião marcada durante o dia.
    """
    if _refresh_de(atendente_id) is None:
        return []
    sinc = banco.um("SELECT sincronizada_em FROM agenda_sincronia WHERE atendente_id = %s",
                    (atendente_id,)) or {}
    quando = sinc.get("sincronizada_em")
    if quando is None or datetime.now(timezone.utc) - quando > timedelta(minutes=AVISO_VELHO_MIN):
        ao_logar(atendente_id)
    linhas = banco.varios(
        """SELECT evento_id, titulo, inicio, fim, local, link, url FROM agenda_evento
            WHERE atendente_id = %s AND NOT dia_inteiro
              AND inicio > now() AND inicio <= now() + make_interval(mins => %s)
              AND coalesce(resposta, '') <> 'declined'
         ORDER BY inicio, titulo""", (atendente_id, int(janela_min)))
    avisos = []
    for l in linhas:
        link = l["link"] if (l["link"] or "").startswith("https://") else None
        meet = _com_meet(link)
        avisos.append({
            "id": f"agenda:{l['evento_id']}",
            "tipo": "agenda",
            "origem": "Google Meet" if meet else "Google Agenda",
            "titulo": l["titulo"],
            "inicio": l["inicio"].isoformat(),
            "fim": l["fim"].isoformat() if l["fim"] else None,
            "local": l["local"],
            "acao": ({"rotulo": "Entrar no Meet" if meet else "Entrar na chamada", "url": link}
                     if link else None),
            "abrir": l["url"],
        })
    return avisos
