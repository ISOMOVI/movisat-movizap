"""Entrada pelo Google — para o time inteiro poder usar o painel.

🚨 POR QUE ISTO EXISTE. Os 4 atendentes importados do Chatwoot nasceram com
`senha_hash` NULL e **nenhum deles consegue entrar**. Decisão do usuário em
07/08: não haveria senha por conta; em 10/08, com o acesso ao Google Cloud,
virou "vamos tentar o auth". Este módulo é o que tira o painel de "só o dono"
para "o time".

AS TRÊS TRAVAS, e por que cada uma existe
-----------------------------------------
1. **Domínio.** Só e-mail `@movisat.com.br` passa. Sem isto, qualquer conta
   Google do mundo que chegue ao callback vira candidata a atendente -- e o
   painel tem dado de cliente.

2. **Conta tem que existir.** Quem não tem linha em `atendente` é RECUSADO,
   não criado. Criar sozinho faria qualquer pessoa do domínio virar atendente
   sem ninguém decidir. Cadastrar é ato de gestão, e mora na CAD_2.1.

3. **`state` assinado.** Sem ele, um terceiro monta a URL de callback e
   dispara a troca de código. O `state` é um JWT de 10 minutos, e a validação
   é o que prova que o retorno veio de um início nosso.

⚠️ O `id_token` vem da resposta do endpoint de token do Google, por TLS, com o
nosso client secret na requisição -- não é algo que o navegador possa forjar.
Por isso o corpo é lido sem reverificar a assinatura, mas `aud` e o domínio
SÃO conferidos: é o que impede um token emitido para outro aplicativo.
"""
import base64
import json
import logging
import time
from urllib.parse import urlencode

import httpx
from jose import JWTError, jwt

from . import auth, banco
from .config import settings

log = logging.getLogger("movizap.google")

AUTORIZAR = "https://accounts.google.com/o/oauth2/v2/auth"
TROCAR = "https://oauth2.googleapis.com/token"
VALIDADE_STATE = 600          # 10 min: tempo de fazer login, não mais

# 🚨 LER E ENVIAR (corrigido em 28/08). O comentário aqui dizia "SÓ LEITURA,
# por decisão do usuário em 10/08" e continuou dizendo isso DEPOIS de o
# `gmail.send` entrar na lista logo abaixo -- comentário que descreve o
# contrário do código é pior que comentário nenhum, porque quem lê confia.
# A decisão de 10/08 era esperar a tela existir; a tela existe e responde.
ESCOPO_CAIXA = " ".join([
    # ler a caixa
    "https://www.googleapis.com/auth/gmail.modify",
    # enviar e responder
    "https://www.googleapis.com/auth/gmail.send",
    # 🆕 09/12 (D3 dele: "Sim, uma vez"): autocompletar destinatário pelos
    # contatos do Google, e filtros + resposta automática (férias). Quem já
    # tinha a caixa conectada reconecta UMA vez; até lá, só esses recursos
    # ficam de fora (`gmail_extra.PrecisaReconectar`), o resto segue.
    "https://www.googleapis.com/auth/contacts.readonly",
    "https://www.googleapis.com/auth/contacts.other.readonly",
    "https://www.googleapis.com/auth/gmail.settings.basic",
])
# gmail.modify cobre ler, marcar lida, mover e arquivar. Fica de fora o
# https://mail.google.com/, que e acesso total inclusive apagar em
# definitivo: "Excluir" no painel move para a Lixeira, como o Gmail faz.

ESCOPO_AGENDA = "https://www.googleapis.com/auth/calendar.readonly"


class GoogleRecusado(Exception):
    """Motivo em português, já pronto para a tela."""


def configurado() -> bool:
    """A tela só mostra o botão se houver credencial. Botão que não funciona
    é pior que botão ausente: rende chamado."""
    return bool(getattr(settings, "google_client_id", "")
                and getattr(settings, "google_client_secret", ""))


def _novo_state() -> str:
    return jwt.encode({"tipo": "movizap_google_state", "exp": int(time.time()) + VALIDADE_STATE},
                      settings.jwt_secret, algorithm=auth.ALGORITMO)


def _state_valido(state: str) -> bool:
    try:
        corpo = jwt.decode(state, settings.jwt_secret, algorithms=[auth.ALGORITMO])
    except JWTError:
        return False
    return corpo.get("tipo") == "movizap_google_state"


def url_da_caixa(atendente_id: int) -> str:
    """Consentimento para LER a caixa -- fluxo à parte do login.

    ⚠️ `access_type=offline` e `prompt=consent` não são enfeite: sem eles o
    Google devolve só um token de uma hora, e a leitura de fundo pararia
    sozinha. O refresh token vem UMA vez, no consentimento -- guardar na hora
    ou perder.

    🚨 O `atendente_id` viaja DENTRO do `state`. Desde a migração 030 a caixa
    pertence a quem a conectou (`UNIQUE (atendente_id, endereco)`), e o
    callback do Google é uma rota pública sem sessão -- não tem outro jeito
    de saber quem clicou "Conectar minha caixa" a não ser o que foi assinado
    aqui na ida.
    """
    return AUTORIZAR + "?" + urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect,
        "response_type": "code",
        "scope": f"openid email {ESCOPO_CAIXA} {ESCOPO_AGENDA}",
        "state": jwt.encode(
            {"tipo": "movizap_caixa_state", "atendente_id": atendente_id,
             "exp": int(time.time()) + VALIDADE_STATE},
            settings.jwt_secret, algorithm=auth.ALGORITMO),
        "hd": settings.google_dominio,
        "access_type": "offline",
        # 🆕 09/12 (B8 dele: uma tela de consentimento só): acumula com o que a
        # pessoa já deu ao login (openid/agenda) em vez de pedir de novo.
        "include_granted_scopes": "true",
        "prompt": "consent",
    })


def url_para_conectar_agenda(atendente_id: int | None) -> str:
    """🆕 09/12 (B8): o "Conectar" do cartão da agenda.

    Quem tem caixa PRÓPRIA (`via = 'oauth'`) vai para o MESMO pedido da caixa,
    que já traz Gmail + contatos/filtros + agenda -- UMA tela de consentimento
    para tudo, e o token serve à agenda (`agenda._refresh_de`). Quem não tem
    caixa, ou só a tem por delegação (que não pede nada à pessoa), conecta só
    a agenda pela entrada com consentimento.
    """
    if atendente_id:
        propria = banco.um(
            "SELECT 1 FROM email_conta WHERE atendente_id = %s AND ativa "
            "AND via = 'oauth' LIMIT 1", (atendente_id,))
        if propria:
            return url_da_caixa(atendente_id)
    return url_de_entrada(consentir=True)


def _e_state_de_caixa(state: str) -> bool:
    try:
        corpo = jwt.decode(state, settings.jwt_secret, algorithms=[auth.ALGORITMO])
    except JWTError:
        return False
    return corpo.get("tipo") == "movizap_caixa_state"


def _atendente_do_state_de_caixa(state: str) -> int:
    corpo = jwt.decode(state, settings.jwt_secret, algorithms=[auth.ALGORITMO])
    atendente_id = corpo.get("atendente_id")
    if not atendente_id:
        raise GoogleRecusado("Pedido de autorização expirado. Tente de novo.")
    return atendente_id


def conectar_caixa(codigo: str, state: str) -> dict:
    """Guarda a autorização da caixa. Não mexe em sessão nem em login.

    🚨 A linha em `email_conta` nasce AQUI, e não num cadastro à mão: a caixa
    que existe é a que foi autorizada. Cadastrar endereço sem consentimento
    criaria conta que nunca vai ler nada.
    """
    from . import banco, cifra

    if not _e_state_de_caixa(state):
        raise GoogleRecusado("Pedido de autorização expirado. Tente de novo.")
    atendente_id = _atendente_do_state_de_caixa(state)

    resposta = httpx.post(TROCAR, timeout=20, data={
        "code": codigo,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "redirect_uri": settings.google_redirect,
        "grant_type": "authorization_code",
    })
    if resposta.status_code != 200:
        # ⚠️ Nunca registrar o corpo: carrega código e pedaços de credencial.
        log.warning("autorização da caixa recusada: HTTP %s", resposta.status_code)
        raise GoogleRecusado(
            "O Google recusou. Confira se a Gmail API está ativa no projeto "
            "e se o escopo gmail.readonly está na tela de consentimento.")

    dados = resposta.json()
    refresh = dados.get("refresh_token")
    corpo = _corpo_do_id_token(dados.get("id_token") or "")
    email = (corpo.get("email") or "").strip().lower()

    if not email.endswith("@" + settings.google_dominio.lower()):
        raise GoogleRecusado(f"Só caixas @{settings.google_dominio}.")

    # ⚠️ Sem refresh token a caixa lê por uma hora e para. Melhor recusar com
    # o motivo do que criar uma conta que morre sozinha depois do almoço.
    if not refresh:
        raise GoogleRecusado(
            "O Google não devolveu autorização de longo prazo. Revogue o "
            "acesso do MoviZap em myaccount.google.com e autorize de novo.")

    # 🚨 Desde a migração 030 o UNIQUE é (atendente_id, endereco), não mais
    # `endereco` sozinho -- duas pessoas podem conectar a mesma caixa. Este
    # INSERT ficou parado no modelo de antes de 25/08 e quebrava com
    # InvalidColumnReference: o ON CONFLICT citava uma constraint que não
    # existe mais.
    banco.executar(
        # 🆕 09/12 (E1): token CIFRADO (`cifra.py`), `via` = oauth, os
        # escopos concedidos (para saber quem ainda precisa reconectar) e
        # estado ok -- reconectar limpa o "precisa reconectar".
        """INSERT INTO email_conta (atendente_id, endereco, provedor,
                                    refresh_token, puxar_desde, ativa,
                                    via, escopos, estado, estado_motivo,
                                    pendurada_por, pendurada_em)
           VALUES (%s, %s, 'gmail', %s, DATE '2026-01-01', true,
                   'oauth', %s, 'ok', NULL, %s, now())
           ON CONFLICT ON CONSTRAINT ux_email_conta_dono DO UPDATE
              SET refresh_token = EXCLUDED.refresh_token,
                  ativa = true, via = 'oauth', escopos = EXCLUDED.escopos,
                  estado = 'ok', estado_motivo = NULL, estado_em = now(),
                  removida_por = NULL, removida_em = NULL,
                  atualizada_em = now()""",
        (atendente_id, email, cifra.cifrar(refresh), dados.get("scope"), atendente_id))

    log.info("caixa autorizada: %s", email)
    return {"endereco": email}


def url_de_entrada(consentir: bool = False) -> str:
    """🆕 09/12: a entrada pede também a AGENDA (`calendar.readonly`), com
    acesso offline -- é o que permite *"sincronizada ao logar"* (dele).

    ⚠️ O Google só devolve o refresh token quando há CONSENTIMENTO: na primeira
    entrada depois desta mudança a tela de consentimento aparece sozinha
    (escopo novo); nas seguintes, não, e o token guardado continua valendo.
    `consentir=True` força a tela -- é o botão "Conectar" do cartão da agenda,
    para quem perdeu o token ou desmarcou a agenda.
    """
    return AUTORIZAR + "?" + urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect,
        "response_type": "code",
        "scope": f"openid email profile {ESCOPO_AGENDA}",
        "state": _novo_state(),
        # `hd` é dica ao Google, NÃO garantia: ele filtra a tela de escolha,
        # mas quem manipular a URL passa por cima. A trava de verdade é a
        # conferência do domínio abaixo.
        "hd": settings.google_dominio,
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent select_account" if consentir else "select_account",
    })


def _corpo_do_id_token(id_token: str) -> dict:
    partes = id_token.split(".")
    if len(partes) != 3:
        raise GoogleRecusado("Resposta do Google em formato inesperado.")
    corpo = partes[1] + "=" * (-len(partes[1]) % 4)
    return json.loads(base64.urlsafe_b64decode(corpo))


def entrar(codigo: str, state: str) -> dict:
    """Troca o código pelo e-mail, confere as travas e devolve o nosso token."""
    if not _state_valido(state):
        raise GoogleRecusado("Pedido de entrada expirado. Tente de novo.")

    try:
        resposta = httpx.post(TROCAR, timeout=20, data={
            "code": codigo,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect,
            "grant_type": "authorization_code",
        })
    except httpx.HTTPError as e:
        log.warning("Google fora do ar: %s", e)
        raise GoogleRecusado("Não consegui falar com o Google. Tente de novo.")

    if resposta.status_code != 200:
        # ⚠️ NUNCA registrar o corpo: ele carrega código e, em erro de
        # configuração, pedaços da credencial.
        log.warning("troca de código recusada: HTTP %s", resposta.status_code)
        raise GoogleRecusado("O Google recusou a entrada.")

    troca = resposta.json()
    dados = _corpo_do_id_token(troca.get("id_token") or "")

    if dados.get("aud") != settings.google_client_id:
        raise GoogleRecusado("Este acesso não é deste aplicativo.")

    email = (dados.get("email") or "").strip().lower()
    if not dados.get("email_verified") or not email:
        raise GoogleRecusado("O Google não confirmou este e-mail.")

    dominio = settings.google_dominio.lower()
    if not email.endswith("@" + dominio):
        raise GoogleRecusado(f"Só contas @{dominio} entram no painel.")

    # 🚨 CONTA TEM QUE EXISTIR. Casa pelo `google_sub` (quem já entrou) ou
    # pelo e-mail (primeira vez). Nunca cria.
    linha = banco.um(
        "SELECT id, login, nome, ativo FROM atendente "
        " WHERE google_sub = %s OR lower(email) = %s "
        # 🚨 24/09 (auditoria): sem ORDER BY, se o `sub` casasse numa linha e
        # o e-mail em outra, a escolha era do acaso -- e gravar o `sub` na
        # linha errada batia no índice único e derrubava a entrada. O e-mail
        # agora é único (053); isto garante que quem já entrou é reconhecido
        # pelo `sub` primeiro.
        " ORDER BY (google_sub = %s) DESC NULLS LAST LIMIT 1",
        (dados.get("sub"), email, dados.get("sub")))
    if not linha:
        raise GoogleRecusado(
            f"{email} não tem conta no painel. Peça para o administrador "
            f"cadastrar em Atendentes.")
    if not linha["ativo"]:
        raise GoogleRecusado("Esta conta está inativa.")

    # Grava o `sub` na primeira entrada: é ele, não o e-mail, que identifica
    # a conta Google para sempre -- e-mail muda, `sub` não.
    banco.executar(
        "UPDATE atendente SET google_sub = %s, atualizado_em = now() "
        " WHERE id = %s AND google_sub IS DISTINCT FROM %s",
        (dados.get("sub"), linha["id"], dados.get("sub")))

    # 🚨 O CARIMBO DO LOGIN TEM DE ESTAR NOS DOIS CAMINHOS. Quem entra pelo
    # Google nunca passa pela rota de senha -- e sem esta linha a fila trataria
    # metade da casa como "não logou hoje". É o mesmo tropeço que a sessão do
    # dia teve em 15/10, quando só a resposta do login sabia a hora do fim.
    from . import presenca
    presenca.registrar_login(linha["id"])

    # 🆕 09/12: a AGENDA, sincronizada ao logar (dele). O token só vem quando
    # houve consentimento -- e só é guardado se o escopo da agenda veio. A
    # sincronização roda em SEGUNDO PLANO: a entrada nunca espera o Google.
    from . import agenda
    try:
        agenda.guardar_autorizacao(linha["id"], email, troca.get("refresh_token"),
                                   troca.get("scope"))
    except Exception:  # noqa: BLE001 -- guardar a agenda nunca derruba a entrada
        log.exception("não guardei a autorização da agenda (atendente %s)", linha["id"])
    agenda.ao_logar(linha["id"])
    log.info("entrada pelo Google: %s (atendente %s)", email, linha["id"])
    return {"token": auth.criar_token(linha["login"]), "nome": linha["nome"]}
