"""Leitura da caixa pelo Gmail — só o que a tela precisa, nada além.

🚨 O GMAIL NÃO É EFÊMERO, e isso decide tudo aqui. Diferente do webhook do
Evolution -- que dispara uma vez e não guarda --, a mensagem continua no
Google e é buscável pelo id. Por isso:

  metadados + texto + html  -> guardados (é o que a tela desenha)
  anexo (bytes)             -> NUNCA guardados; só nome/tamanho/tipo
  bruto (RFC822)            -> só quando a mensagem for atendida

Guardar tudo custaria ~360 MB/ano para duplicar o que o Google já guarda, num
banco que tem 16 MB. Ver `migracoes/015`.

🚨 ESTE CABEÇALHO DIZIA "SÓ LEITURA -- o escopo é `gmail.readonly`", E ESTAVA
ERRADO. O escopo concedido é `gmail.modify` + `gmail.send` (conferido em
`google_auth.ESCOPO_CAIXA`, 25/08). Estrelar, marcar não-lida e arquivar não
pedem consentimento novo -- a frase errada atrasou esses recursos sem motivo,
porque quem lia concluía que faltava autorização.

⚠️ O que este módulo NÃO faz continua valendo: não apaga mensagem. Tudo que
ele escreve é reversível com um clique -- estrela sai, não-lida volta,
arquivada desarquiva.
"""
import base64
import json
import logging
import pathlib
import time
from datetime import datetime, timezone
from email.utils import parseaddr, parsedate_to_datetime

import httpx

from . import banco
from .config import settings

log = logging.getLogger("movizap.gmail")

API = "https://gmail.googleapis.com/gmail/v1/users/me"
TROCAR = "https://oauth2.googleapis.com/token"

# Teto por execução. A primeira carga de uma caixa antiga pode ter milhares de
# mensagens; puxar tudo numa tacada é o que faz o serviço parecer travado e
# estourar a cota da API. O ponto de retomada fica na conta.
TETO_POR_EXECUCAO = 200


class GmailIndisponivel(Exception):
    """Falha de transporte. NUNCA vira 'não há mensagens'."""


CHAVE_SA = pathlib.Path("/home/claude/movizap_painel/.google_sa.json")

ESCOPOS_SA = " ".join([
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.readonly",
])


def _token_delegado(endereco: str, escopos: str | None = None) -> str:
    """Token agindo COMO `endereco`, sem consentimento individual.

    🚨 A conta de serviço assina um JWT dizendo "sou eu, e quero agir como
    fulano" (campo `sub`). É o que permite o time inteiro usar o painel sem
    cada pessoa autorizar -- e o que faz um atendente novo só precisar existir
    no cadastro.

    ⚠️ A chave lê e envia e-mail de QUALQUER pessoa do domínio. Ela mora em
    `.google_sa.json` com permissão 600, fora do git.
    """
    import json
    import time

    from jose import jwt

    if not CHAVE_SA.is_file():
        raise GmailIndisponivel("Chave da conta de serviço não está no servidor.")

    sa = json.loads(CHAVE_SA.read_text(encoding="utf-8"))
    agora = int(time.time())
    assinado = jwt.encode(
        {"iss": sa["client_email"], "sub": endereco, "scope": escopos or ESCOPOS_SA,
         "aud": sa["token_uri"], "iat": agora, "exp": agora + 3600},
        sa["private_key"], algorithm="RS256",
        headers={"kid": sa["private_key_id"]})

    r = httpx.post(sa["token_uri"], timeout=30, data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": assinado,
    })
    if r.status_code != 200:
        # ⚠️ Nunca registrar o corpo: carrega a asserção assinada.
        log.warning("delegação recusada para %s: HTTP %s", endereco, r.status_code)
        raise GmailIndisponivel(
            f"O Google recusou agir como {endereco}. Confira a delegação "
            f"em todo o domínio no Admin Console.")
    return r.json()["access_token"]


def _token_de_acesso(conta: dict) -> str:
    """Troca o refresh token por um token de 1 hora.

    ⚠️ O refresh token é a credencial de longo prazo e não sai daqui. Se o
    Google recusá-lo, a conta é desativada com motivo -- em vez de o serviço
    tentar para sempre e encher o log.
    """
    # 🚨 OS DOIS CAMINHOS CONVIVEM, de propósito. Conta com token próprio
    # segue usando o dela; conta sem token usa a delegação. Trocar tudo de uma
    # vez faria a caixa que JÁ FUNCIONA depender de algo que nunca rodou em
    # produção -- e a falha apareceria como "caixa vazia", não como erro.
    if not conta.get("refresh_token"):
        return _token_delegado(conta["endereco"])

    # 🆕 09/12 (E1): o refresh token é guardado CIFRADO (`cifra.py`); o
    # formato antigo, em texto puro, continua passando até ser cifrado.
    from . import cifra
    resposta = httpx.post(TROCAR, timeout=20, data={
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "refresh_token": cifra.decifrar(conta["refresh_token"]),
        "grant_type": "refresh_token",
    })
    if resposta.status_code != 200:
        log.warning("refresh recusado para conta %s: HTTP %s",
                    conta["id"], resposta.status_code)
        # 🆕 09/12: a caixa recusada não SOME -- fica marcada para reconectar
        # (aba e ficha Interno mostram o estado).
        banco.executar(
            "UPDATE email_conta SET ativa = false, estado = 'reconectar', "
            "       estado_motivo = %s, estado_em = now(), atualizada_em = now() "
            " WHERE id = %s",
            (f"o Google recusou a autorização (HTTP {resposta.status_code})", conta["id"]))
        raise GmailIndisponivel(
            "O Google revogou a autorização desta caixa. Autorize de novo.")
    return resposta.json()["access_token"]


def _pedir(cliente: httpx.Client, caminho: str, **params) -> dict:
    r = cliente.get(f"{API}{caminho}", params=params, timeout=30)
    if r.status_code == 429 or r.status_code >= 500:
        # Cota ou instabilidade: é para tentar de novo depois, não para
        # interpretar como caixa vazia.
        raise GmailIndisponivel(f"Gmail respondeu {r.status_code}.")
    if r.status_code != 200:
        raise GmailIndisponivel(f"Gmail recusou {caminho}: {r.status_code}")
    return r.json()


def _texto(parte: dict, acumulado: dict) -> None:
    """Desce o MIME juntando texto e html, e listando anexos sem baixá-los."""
    mime = parte.get("mimeType") or ""
    corpo = parte.get("body") or {}

    if parte.get("filename"):
        acumulado["anexos"].append({
            "nome": parte["filename"],
            "mime": mime,
            "tamanho": corpo.get("size") or 0,
            "id_externo": corpo.get("attachmentId"),
        })
        return

    dados = corpo.get("data")
    if dados:
        try:
            conteudo = base64.urlsafe_b64decode(dados + "=" * (-len(dados) % 4))
            texto = conteudo.decode("utf-8", errors="replace")
        except Exception:
            texto = ""
        if mime == "text/plain" and not acumulado["texto"]:
            acumulado["texto"] = texto
        elif mime == "text/html" and not acumulado["html"]:
            acumulado["html"] = texto

    for filho in parte.get("parts") or []:
        _texto(filho, acumulado)


def _cabecalho(cabecalhos: list, nome: str) -> str:
    for c in cabecalhos:
        if (c.get("name") or "").lower() == nome.lower():
            return c.get("value") or ""
    return ""


def _quando(valor: str) -> datetime | None:
    try:
        return parsedate_to_datetime(valor)
    except (TypeError, ValueError):
        return None


def _identificar(remetente: str) -> tuple[int | None, int | None]:
    """De quem é este e-mail, quando dá para saber com CERTEZA.

    🚨 Mesma regra da conversa de WhatsApp: um dono ou nenhum, nunca um chute
    entre vários. Dois clientes com o mesmo endereço é caso real (contador,
    matriz) -- e escolher um custa mais que deixar NULL.
    """
    if not remetente:
        return None, None
    achados = banco.varios(
        "SELECT id FROM cliente WHERE lower(email) = lower(%s) AND ativo",
        (remetente,))
    cliente_id = achados[0]["id"] if len(achados) == 1 else None

    contatos = banco.varios(
        "SELECT id FROM contato WHERE lower(email) = lower(%s) AND ativo",
        (remetente,))
    contato_id = contatos[0]["id"] if len(contatos) == 1 else None
    return cliente_id, contato_id


def sincronizar_marcadores(conta: dict, cliente: httpx.Client) -> int:
    """Os marcadores são a navegação da tela. Casam pelo ID do provedor.

    🚨 Nome muda ("Financeiro" vira "Fin"); id não. Casar por nome faria a tela
    perder a caixa inteira numa renomeação.
    """
    dados = _pedir(cliente, "/labels")
    n = 0
    for m in dados.get("labels") or []:
        banco.executar(
            """INSERT INTO email_marcador (conta_id, id_externo, nome, natureza)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (conta_id, id_externo)
               DO UPDATE SET nome = EXCLUDED.nome""",
            (conta["id"], m["id"], m.get("name") or m["id"],
             "sistema" if m.get("type") == "system" else "usuario"))
        n += 1
    return n


def vincular(mensagem_id: int, cliente_id: int) -> dict:
    """Diz de quem é este remetente, e faz o cadastro crescer pelo uso.

    🚨 É O OBJETIVO DECLARADO PELO USUÁRIO. Hoje o painel identifica só quem
    casa sozinho -- 11 de 25. Os outros 14 não têm o que fazer, e é aí que o
    e-mail deixa de somar cadastro e vira só caixa de mensagem.

    ⚠️ O vínculo alcança TODAS as mensagens daquele remetente, passadas e
    futuras: gravar só nesta faria a próxima chegar órfã de novo, e a pessoa
    vincularia a mesma empresa toda semana.

    O endereço entra em `contato.email` com `email_origem = 'atendimento'` --
    separado para sempre do que veio do sync, como o telefone já faz.
    """
    msg = banco.um(
        "SELECT id, remetente, remetente_nome FROM email_mensagem WHERE id = %s",
        (mensagem_id,))
    if not msg or not msg["remetente"]:
        return {"ok": False, "motivo": "Mensagem sem remetente."}

    cliente = banco.um("SELECT id, nome FROM cliente WHERE id = %s", (cliente_id,))
    if not cliente:
        return {"ok": False, "motivo": "Empresa não encontrada."}

    endereco = msg["remetente"].strip().lower()

    # Um contato desta empresa com este e-mail, ou um novo com o nome que veio
    # no cabeçalho -- é o melhor nome disponível sem inventar.
    contato = banco.um(
        "SELECT id FROM contato WHERE cliente_id = %s AND lower(email) = %s",
        (cliente_id, endereco))
    if contato:
        contato_id = contato["id"]
    else:
        contato_id = banco.um(
            """INSERT INTO contato (cliente_id, nome, email, email_origem,
                                    origem, ativo)
               VALUES (%s, %s, %s, 'atendimento', 'movizap', true)
               RETURNING id""",
            (cliente_id, msg["remetente_nome"] or endereco, endereco))["id"]

    # 🚨 TODAS as mensagens deste remetente, não só esta.
    alcancadas = banco.executar(
        """UPDATE email_mensagem SET cliente_id = %s, contato_id = %s
            WHERE lower(remetente) = %s""",
        (cliente_id, contato_id, endereco))

    banco.executar(
        """UPDATE cliente SET ultimo_email_em = (
               SELECT max(enviado_em) FROM email_mensagem WHERE cliente_id = %s)
            WHERE id = %s""", (cliente_id, cliente_id))

    log.info("remetente %s vinculado a %s (%s mensagens)",
             endereco, cliente["nome"], alcancadas)
    return {"ok": True, "cliente": cliente["nome"], "mensagens": alcancadas,
            "contato_id": contato_id}


def marcar_lida(mensagem_id: int) -> dict:
    """Tira o `UNREAD` no Gmail, não só na nossa base.

    🚨 SEM ISTO O PAINEL MENTE. Abrir aqui e continuar não-lida lá faz os dois
    contadores divergirem -- e quem usa os dois desconfia do painel, que é o
    que faz voltar para a ferramenta antiga.

    ⚠️ Escrita REVERSÍVEL de propósito: é a primeira coisa que o painel altera
    na caixa de alguém, e marcar lida se desfaz com um clique.
    """
    linha = banco.um(
        """SELECT m.id, m.id_externo, m.lida, c.id AS conta_id, c.endereco,
                  c.refresh_token
             FROM email_mensagem m JOIN email_conta c ON c.id = m.conta_id
            WHERE m.id = %s""", (mensagem_id,))
    if not linha:
        return {"ok": False, "motivo": "Mensagem não encontrada."}
    if linha["lida"]:
        return {"ok": True, "ja_estava": True}

    token = _token_de_acesso(linha)
    r = httpx.post(
        f"{API}/messages/{linha['id_externo']}/modify",
        headers={"Authorization": f"Bearer {token}"},
        json={"removeLabelIds": ["UNREAD"]}, timeout=30)
    if r.status_code != 200:
        raise GmailIndisponivel(f"O Gmail recusou marcar como lida ({r.status_code}).")

    banco.executar("UPDATE email_mensagem SET lida = true WHERE id = %s",
                   (mensagem_id,))
    banco.executar(
        """DELETE FROM email_mensagem_marcador mm
            USING email_marcador mk
            WHERE mk.id = mm.marcador_id AND mm.mensagem_id = %s
              AND mk.id_externo = 'UNREAD'""", (mensagem_id,))
    return {"ok": True, "ja_estava": False}


def _mexer_rotulo(mensagem_id: int, poe: list[str], tira: list[str],
                  o_que: str) -> dict:
    """Liga e desliga rótulo no Gmail — a base de estrela, lida e arquivar.

    🚨 UMA FUNÇÃO, NÃO TRÊS CÓPIAS. Estrela, não-lida e arquivar são a MESMA
    chamada (`messages/{id}/modify`) com rótulos diferentes. Três cópias
    divergiriam na primeira correção de token ou de erro -- é a lição do
    `_condicao_busca`, que existia em dois lugares e passou a procurar em
    campos diferentes.

    ⚠️ TUDO AQUI É REVERSÍVEL. Nada nesta função apaga mensagem: estrela sai,
    não-lida volta, arquivada desarquiva. É o que permite estas serem as
    primeiras escritas do painel na caixa de alguém.
    """
    linha = banco.um(
        """SELECT m.id, m.id_externo, c.id AS conta_id, c.endereco,
                  c.refresh_token
             FROM email_mensagem m JOIN email_conta c ON c.id = m.conta_id
            WHERE m.id = %s""", (mensagem_id,))
    if not linha:
        return {"ok": False, "motivo": "Mensagem não encontrada."}

    _modificar_no_gmail(linha, poe, tira, o_que)
    _espelhar_rotulos(mensagem_id, linha["conta_id"], poe, tira)
    return {"ok": True}


def _modificar_no_gmail(linha: dict, poe: list[str], tira: list[str],
                        o_que: str) -> None:
    """A CHAMADA DE REDE, e só ela. É aqui que os testes põem o duplo.

    🚨 ESTA FUNÇÃO EXISTE PARA O DUPLO TER ONDE ENCOSTAR. Até 22/10 os testes
    trocavam o `_mexer_rotulo` inteiro, o que cumpria a intenção deles ("nenhum
    teste fala com o Gmail") enquanto aquela função era só rede. Quando o
    espelho local entrou nela, o duplo passou a desligar **regra**, não só
    rede: o teste de restaurar reprovou por causa do duplo, com o código certo.

    Duplo se põe na BORDA. Duplo que cobre regra para de provar a regra, e
    fica verde em produção quebrada ou vermelho em produção boa sem distinguir
    os dois.
    """
    token = _token_de_acesso(linha)
    corpo = {}
    if poe:
        corpo["addLabelIds"] = poe
    if tira:
        corpo["removeLabelIds"] = tira
    r = httpx.post(
        f"{API}/messages/{linha['id_externo']}/modify",
        headers={"Authorization": f"Bearer {token}"},
        json=corpo, timeout=30)
    if r.status_code != 200:
        raise GmailIndisponivel(
            f"O Gmail recusou {o_que} ({r.status_code}).")


def _espelhar_rotulos(mensagem_id: int, conta_id: int,
                      poe: list[str], tira: list[str]) -> None:
    """Repete AQUI o que acabamos de mandar o Gmail fazer com os rótulos.

    🚨 SEM ISTO O ESTADO LOCAL MENTE, e desde 22/10 ele decide em que CAIXA a
    mensagem aparece (a Entrada exige o rótulo `INBOX`). O caso que a suíte
    pegou: `restaurar` punha `INBOX` no Gmail, limpava `na_lixeira_desde`
    aqui, e **não gravava o marcador** -- a mensagem restaurada ia para
    Arquivadas em vez da Entrada.

    É a mesma lição que o corpo da `restaurar` já carregava sobre o lado do
    Gmail (*"o `untrash` sozinho não devolve o `INBOX`"*), agora do lado de
    cá: operação que mexe em rótulo tem de mexer nos DOIS lugares, ou os dois
    divergem e ninguém sabe qual é a verdade.

    ⚠️ Fica num ponto único de propósito -- `_mexer_rotulo` é por onde
    estrela, não-lida, arquivar, excluir e restaurar passam. Espelhar em cada
    chamador é o defeito que o cabeçalho daquela função já proíbe.
    """
    for rotulo in poe or []:
        marcador = banco.um(
            """INSERT INTO email_marcador (conta_id, id_externo, nome, natureza)
               VALUES (%s, %s, %s, 'sistema')
               ON CONFLICT (conta_id, id_externo)
               DO UPDATE SET nome = email_marcador.nome
               RETURNING id""", (conta_id, rotulo, rotulo))["id"]
        banco.executar(
            """INSERT INTO email_mensagem_marcador (mensagem_id, marcador_id)
               VALUES (%s, %s) ON CONFLICT DO NOTHING""",
            (mensagem_id, marcador))
    for rotulo in tira or []:
        banco.executar(
            """DELETE FROM email_mensagem_marcador mm
                USING email_marcador mk
                WHERE mk.id = mm.marcador_id AND mm.mensagem_id = %s
                  AND mk.conta_id = %s AND mk.id_externo = %s""",
            (mensagem_id, conta_id, rotulo))


def estrela(mensagem_id: int, ligada: bool) -> dict:
    """Põe ou tira a estrela.

    ⚠️ NÃO PEDE CONSENTIMENTO NOVO. O escopo concedido é `gmail.modify` --
    conferido em 25/08, e o comentário no topo deste módulo dizia `readonly`,
    que estava errado desde que o escopo mudou.
    """
    r = _mexer_rotulo(mensagem_id,
                      ["STARRED"] if ligada else [],
                      [] if ligada else ["STARRED"],
                      "mexer na estrela")
    if not r.get("ok"):
        return r
    banco.executar("UPDATE email_mensagem SET estrela = %s WHERE id = %s",
                   (ligada, mensagem_id))
    return {"ok": True, "estrela": ligada}


def marcar_nao_lida(mensagem_id: int) -> dict:
    """Devolve a mensagem para não-lida — o "volto nisso depois".

    🚨 É O INVERSO EXATO de `marcar_lida`, e existe porque sem ele abrir uma
    mensagem por engano é irreversível pela tela: a pessoa perde a marca que
    usava para saber o que ainda não tratou.
    """
    r = _mexer_rotulo(mensagem_id, ["UNREAD"], [], "marcar como não lida")
    if not r.get("ok"):
        return r
    banco.executar("UPDATE email_mensagem SET lida = false WHERE id = %s",
                   (mensagem_id,))
    return {"ok": True, "lida": False}


def arquivar(mensagem_id: int, arquivada: bool) -> dict:
    """Tira da caixa de entrada — ou devolve.

    🚨 ARQUIVA NO GMAIL TAMBÉM. Arquivar só aqui faria as duas caixas
    divergirem em uma semana, e ninguém saberia qual é a verdade. No Gmail,
    "arquivar" é remover o rótulo `INBOX` -- a mensagem não some, sai da
    caixa.
    """
    r = _mexer_rotulo(mensagem_id,
                      [] if arquivada else ["INBOX"],
                      ["INBOX"] if arquivada else [],
                      "arquivar")
    if not r.get("ok"):
        return r
    banco.executar("UPDATE email_mensagem SET arquivada = %s WHERE id = %s",
                   (arquivada, mensagem_id))
    return {"ok": True, "arquivada": arquivada}


def excluir(mensagem_id: int) -> dict:
    """Manda para a lixeira -- no Gmail também, mesma razão do arquivar.

    🔵 Pedido dele (17/09): *"não deveria ser espelhado o uso?"*, ao notar
    que arquivar não tinha aba própria e exclusão não era nem detectada.

    🚨 O RÓTULO `TRASH` TIRA O `INBOX` JUNTO -- testado ao vivo em 17/09
    contra a caixa real: `modify` com `addLabelIds:["TRASH"]` some com o
    `INBOX` sozinho. Não precisa (nem pode) tirar os dois na mesma chamada
    do jeito ingênuo -- `removeLabelIds` com `INBOX` aqui seria redundante,
    mas inofensivo, então fica explícito para não depender do efeito colateral.
    """
    r = _mexer_rotulo(mensagem_id, ["TRASH"], ["INBOX"], "excluir")
    if not r.get("ok"):
        return r
    banco.executar(
        "UPDATE email_mensagem SET na_lixeira_desde = now() WHERE id = %s",
        (mensagem_id,))
    return {"ok": True, "na_lixeira": True}


def restaurar(mensagem_id: int) -> dict:
    """Tira da lixeira e devolve para a CAIXA -- decisão dele (17/09).

    🚨 O `untrash` SOZINHO NÃO DEVOLVE O `INBOX`. Testado ao vivo em 17/09:
    depois do `untrash`, os rótulos ficam `SENT, UNREAD` -- sem `TRASH` e
    sem `INBOX`. A mensagem "existe" mas não aparece em lugar nenhum da
    tela do Gmail. Por isso `poe=["INBOX"]` aqui, explícito -- sem ele a
    pessoa clicaria "restaurar" e o e-mail sumiria de vez visualmente,
    mesmo sem ter sido apagado.
    """
    r = _mexer_rotulo(mensagem_id, ["INBOX"], ["TRASH"], "restaurar")
    if not r.get("ok"):
        return r
    banco.executar(
        "UPDATE email_mensagem SET na_lixeira_desde = NULL, arquivada = false "
        " WHERE id = %s", (mensagem_id,))
    return {"ok": True, "na_lixeira": False}


def sincronizar_exclusoes(conta_id: int | None = None) -> dict:
    """A varredura: o que sumiu ou foi parar na lixeira, sem o painel saber.

    🚨 POR QUE VARREDURA, E NÃO `history.list`. Medido em 17/09: das 575
    mensagens de uma conta, 33% já estavam na lixeira e 13% apagadas de vez
    -- 46% da caixa desatualizada, acumulado desde sempre porque `ler()` só
    baixa mensagem NUNCA vista e nunca reconfere o que já importou.
    `history.list` resolveria só daqui para frente; a varredura resolve o
    passado acumulado e o futuro com o mesmo código.

    🚨 O CUSTO É O DE LISTAR, NÃO O DE BAIXAR. Medido ao vivo: listar 539
    ids (com e sem lixeira) custou 2 chamadas -- 500 por página. É a mesma
    lição do `ler()`: listar é barato, o que apertaria a cota seria baixar
    corpo por mensagem, e aqui não se baixa nada.

    ⚠️ TRÊS ESTADOS, LIDOS NA ORDEM CERTA: se o id está nas duas listas
    (sem e com lixeira), está ativo -- limpa os dois campos, e é assim que
    uma restauração feita DIRETO no Gmail chega ao painel. Se está só na
    lista "com lixeira", foi para lá. Se não está em nenhuma, sumiu de vez
    -- e antes de marcar como sumida, a mensagem pode já estar marcada como
    "na lixeira" há dias; isso é normal, o Gmail apaga em definitivo depois
    de um tempo.
    """
    onde = "WHERE ativa" + (" AND id = %s" if conta_id else "")
    contas = banco.varios(
        f"SELECT id, endereco, refresh_token FROM email_conta {onde}",
        (conta_id,) if conta_id else ())
    total = {"contas": len(contas), "foram_para_lixeira": 0,
             "restauradas": 0, "sumidas_de_vez": 0}

    for conta in contas:
        token = _token_de_acesso(conta)
        with httpx.Client(headers={"Authorization": f"Bearer {token}"},
                          timeout=60) as cliente:

            def listar_ids(com_lixeira: bool) -> set[str]:
                ids, pagina = set(), None
                while True:
                    params = {"maxResults": 500}
                    if com_lixeira:
                        params["includeSpamTrash"] = "true"
                    if pagina:
                        params["pageToken"] = pagina
                    r = _pedir(cliente, "/messages", **params)
                    for m in r.get("messages") or []:
                        ids.add(m["id"])
                    pagina = r.get("nextPageToken")
                    if not pagina:
                        return ids

            sem_lixeira = listar_ids(False)
            com_lixeira = listar_ids(True)

        nossas = banco.varios(
            "SELECT id, id_externo, na_lixeira_desde, sumida_do_gmail_em "
            "FROM email_mensagem WHERE conta_id = %s", (conta["id"],))

        for m in nossas:
            if m["id_externo"] in sem_lixeira:
                # Ativa. Se estava marcada (lixeira ou sumida), volta.
                if m["na_lixeira_desde"] or m["sumida_do_gmail_em"]:
                    banco.executar(
                        "UPDATE email_mensagem SET na_lixeira_desde = NULL, "
                        " sumida_do_gmail_em = NULL WHERE id = %s", (m["id"],))
                    total["restauradas"] += 1
            elif m["id_externo"] in com_lixeira:
                if not m["na_lixeira_desde"]:
                    banco.executar(
                        "UPDATE email_mensagem SET na_lixeira_desde = now(), "
                        " sumida_do_gmail_em = NULL WHERE id = %s", (m["id"],))
                    total["foram_para_lixeira"] += 1
            else:
                if not m["sumida_do_gmail_em"]:
                    banco.executar(
                        "UPDATE email_mensagem SET sumida_do_gmail_em = now() "
                        " WHERE id = %s", (m["id"],))
                    total["sumidas_de_vez"] += 1

    log.info("gmail: varredura de exclusão -- %s", total)
    return total


def anexo(mensagem_id: int, indice: int) -> dict:
    """Baixa UM anexo do Gmail na hora do clique. Não guarda nada.

    🚨 OS BYTES FICAM NO GOOGLE, E ISSO É DECISÃO DE PROJETO (ver o cabeçalho
    deste módulo e a migração 015): guardar tudo custaria ~360 MB/ano para
    duplicar o que o Google já guarda. O que faltava não era guardar -- era
    poder ABRIR. Até 12/08 a tela dizia "tem anexo" e não deixava baixar:
    48 dos 226 e-mails, e quem precisava do boleto ia no Gmail.

    ⚠️ `gmail.readonly` BASTA. Não é preciso escopo novo -- conferido antes de
    escrever: `messages.attachments.get` é leitura.

    ⚠️ O ÍNDICE VEM DA LISTA GUARDADA, não do que o cliente mandar por conta
    própria: quem pede escolhe uma POSIÇÃO na lista que nós gravamos, e é
    `attachmentId` de lá que vai ao Google. Assim não existe caminho para
    pedir anexo de outra mensagem passando um id qualquer.
    """
    linha = banco.um(
        """SELECT m.id, m.id_externo, m.anexos, c.id AS conta_id, c.endereco,
                  c.refresh_token
             FROM email_mensagem m JOIN email_conta c ON c.id = m.conta_id
            WHERE m.id = %s""", (mensagem_id,))
    if not linha:
        return {"ok": False, "motivo": "Mensagem não encontrada."}

    lista = linha["anexos"] or []
    if isinstance(lista, str):
        lista = json.loads(lista)
    if indice < 0 or indice >= len(lista):
        return {"ok": False, "motivo": "Anexo não encontrado."}

    item = lista[indice]
    if not item.get("id_externo"):
        # Anexo pequeno vem embutido no corpo da parte e o Gmail não dá
        # `attachmentId`. Não temos os bytes e não há o que buscar.
        return {"ok": False,
                "motivo": "Este anexo não tem id no Gmail — abra pelo Gmail."}

    token = _token_de_acesso(linha)
    with httpx.Client(headers={"Authorization": f"Bearer {token}"}) as cliente:
        corpo = _pedir(
            cliente,
            f"/messages/{linha['id_externo']}/attachments/{item['id_externo']}")

    dados = corpo.get("data") or ""
    try:
        # 🚨 O Gmail devolve base64 URL-SAFE e SEM o padding. Decodificar com
        # o alfabeto padrão devolve bytes corrompidos sem erro nenhum -- o
        # arquivo chega ao atendente parecendo defeito do remetente.
        bruto = base64.urlsafe_b64decode(dados + "=" * (-len(dados) % 4))
    except Exception:
        return {"ok": False, "motivo": "O Gmail devolveu um anexo ilegível."}

    log.info("anexo %s da mensagem %s baixado (%s bytes)",
             indice, mensagem_id, len(bruto))
    return {"ok": True, "dados": bruto,
            "nome": item.get("nome") or f"anexo-{indice}",
            "mime": item.get("mime") or "application/octet-stream"}


# ⚠️ Teto de páginas da LISTAGEM. Cada página traz até 500 ids por uma
# chamada; 40 páginas são 20 mil mensagens, muito além de qualquer caixa desta
# operação. Existe para o dia em que alguém puser `puxar_desde` em 2015.
TETO_PAGINAS = 40


def _listar_tudo(cliente, consulta: str) -> list[dict]:
    """Todos os ids da consulta, seguindo o `nextPageToken`.

    🚨 SEM ISTO O `puxar_desde` NÃO VALE NADA. O Gmail devolve os mais recentes
    primeiro e uma página só; parar nela faz o sistema reler eternamente o
    mesmo topo da caixa, e a data configurada nunca ser alcançada.

    ⚠️ Só ids. O corpo de cada mensagem é buscado depois, e é lá que o teto por
    execução se aplica -- listar é barato, baixar não.
    """
    ids, pagina = [], None
    for _ in range(TETO_PAGINAS):
        extra = {"pageToken": pagina} if pagina else {}
        resposta = _pedir(cliente, "/messages", q=consulta, maxResults=500, **extra)
        ids += resposta.get("messages") or []
        pagina = resposta.get("nextPageToken")
        if not pagina:
            return ids
    log.warning("listagem parou no teto de %s paginas (%s ids) -- "
                "a caixa e maior que o previsto", TETO_PAGINAS, len(ids))
    return ids


def ler(conta_id: int | None = None, limite: int = TETO_POR_EXECUCAO) -> dict:
    """Lê o que ainda não temos. Devolve contadores de FLUXO, não de estoque.

    ⚠️ `novas` é o que ENTROU nesta execução. Contador que devolve o total da
    caixa toda vez não responde "o que mudou desde ontem" -- foi o defeito
    corrigido no sync do Harmonit em 06/08.

    🚨 O `puxar_desde` NÃO VALIA NADA ATÉ 27/08, e o defeito era silencioso.
    A listagem pedia `maxResults=min(limite, 500)` e parava na primeira página:
    o Gmail devolve os mais RECENTES primeiro, então a cada rodada o cron
    relia os mesmos 40 e contava o resto como "repetidas". A conta estava
    configurada para puxar desde 01/01/2026 e nunca passou de 10/08 -- a data
    era uma promessa que o código não cumpria, sem erro nenhum no log.

    🚨 O `limite` CORTA OS DOWNLOADS, NÃO A LISTAGEM. É a distinção que
    conserta: listar ids é uma chamada por 500 mensagens e custa quase nada;
    baixar o corpo é uma chamada POR MENSAGEM e é o que precisa de teto. Antes,
    o teto caía no lugar errado e escondia o resto da caixa.

    ⚠️ TETO DE PÁGINAS mesmo assim. Se alguém puser `puxar_desde` em 2015, a
    listagem sozinha viraria dezenas de chamadas antes de qualquer proveito --
    e o cron roda a cada 2 minutos. Medido em 27/08: 312 mensagens desde
    01/01/2026 cabem em UMA página.
    """
    onde = "WHERE ativa" + (" AND id = %s" if conta_id else "")
    contas = banco.varios(
        f"SELECT id, endereco, refresh_token, puxar_desde, guardar_bruto "
        f"FROM email_conta {onde}",
        (conta_id,) if conta_id else ())
    if not contas:
        return {"contas": 0, "novas": 0, "repetidas": 0, "marcadores": 0}

    total = {"contas": len(contas), "novas": 0, "repetidas": 0, "marcadores": 0}

    for conta in contas:
        token = _token_de_acesso(conta)
        with httpx.Client(headers={"Authorization": f"Bearer {token}"}) as cliente:
            total["marcadores"] += sincronizar_marcadores(conta, cliente)

            consulta = ""
            if conta["puxar_desde"]:
                consulta = f"after:{conta['puxar_desde']:%Y/%m/%d}"

            resumos = _listar_tudo(cliente, consulta)

            # 🚨 QUAIS FALTAM, ANTES DE BAIXAR QUALQUER UMA. Perguntar ao banco
            # de uma vez, em vez de uma consulta por mensagem dentro do laço:
            # com a listagem paginada são centenas de ids, e o `SELECT` por
            # item viraria centenas de idas ao banco só para descobrir que já
            # temos tudo.
            vistos = {linha["id_externo"] for linha in banco.varios(
                "SELECT id_externo FROM email_mensagem WHERE conta_id = %s",
                (conta["id"],))}
            faltam = [r for r in resumos if r["id"] not in vistos]
            total["repetidas"] += len(resumos) - len(faltam)

            # ⚠️ O TETO CAI AQUI, e não na listagem. Baixar o corpo é uma
            # chamada POR MENSAGEM; listar ids é uma por 500. Com o teto na
            # listagem -- como era até 27/08 -- o cron relia eternamente o topo
            # da caixa e o `puxar_desde` nunca era alcançado.
            #
            # ⚠️ DAS MAIS ANTIGAS PARA AS MAIS NOVAS: o Gmail devolve o topo
            # primeiro, e sem inverter cada rodada baixaria de novo a mesma
            # ponta recente e nunca chegaria ao fundo.
            if len(faltam) > limite:
                log.info("conta %s: %s faltando, baixando %s nesta rodada",
                         conta["endereco"], len(faltam), limite)
                faltam = faltam[-limite:]

            for resumo in faltam:
                m = _pedir(cliente, f"/messages/{resumo['id']}", format="full")
                carga = m.get("payload") or {}
                cabecalhos = carga.get("headers") or []
                acumulado = {"texto": "", "html": "", "anexos": []}
                _texto(carga, acumulado)

                de = _cabecalho(cabecalhos, "From")
                nome, endereco = parseaddr(de)
                cliente_id, contato_id = _identificar(endereco)

                # 🚨 É AQUI QUE O E-MAIL SOMA CADASTRO. `ultimo_email_em`
                # responde "por onde essa pessoa responde?", ao lado do
                # `tem_whatsapp`. Só carimba quando houve CERTEZA de quem é --
                # sem certeza, fica NULL, mesma regra da conversa.
                quando = _quando(_cabecalho(cabecalhos, "Date"))
                if cliente_id and quando:
                    banco.executar(
                        "UPDATE cliente SET ultimo_email_em = %s WHERE id = %s "
                        "  AND (ultimo_email_em IS NULL OR ultimo_email_em < %s)",
                        (quando, cliente_id, quando))
                if contato_id and quando:
                    banco.executar(
                        "UPDATE contato SET ultimo_email_em = %s WHERE id = %s "
                        "  AND (ultimo_email_em IS NULL OR ultimo_email_em < %s)",
                        (quando, contato_id, quando))

                import json
                banco.executar(
                    """INSERT INTO email_mensagem
                         (conta_id, id_externo, thread_externa, remetente,
                          remetente_nome, destinatarios, assunto, enviado_em,
                          texto, html, tem_anexo, anexos, cliente_id, contato_id)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (conta_id, id_externo) DO NOTHING""",
                    (conta["id"], m["id"], m.get("threadId"),
                     endereco.lower() or None, nome or None,
                     ", ".join(x for x in (_cabecalho(cabecalhos, "To"),
                                           _cabecalho(cabecalhos, "Cc")) if x)
                     or None,
                     _cabecalho(cabecalhos, "Subject") or None,
                     _quando(_cabecalho(cabecalhos, "Date")),
                     acumulado["texto"] or None, acumulado["html"] or None,
                     bool(acumulado["anexos"]),
                     json.dumps(acumulado["anexos"]),
                     cliente_id, contato_id))

                # 🚨 SEM ISTO O FILTRO DA TELA NÃO TEM COMO FUNCIONAR. O
                # `labelIds` diz em quais pastas a mensagem está -- e uma
                # mensagem está em várias ao mesmo tempo (INBOX + IMPORTANT +
                # UNREAD). Jogar fora deixava a lateral toda zerada.
                nova = banco.um(
                    "SELECT id FROM email_mensagem "
                    " WHERE conta_id = %s AND id_externo = %s",
                    (conta["id"], m["id"]))
                for etiqueta in m.get("labelIds") or []:
                    banco.executar(
                        """INSERT INTO email_mensagem_marcador
                                (mensagem_id, marcador_id)
                           SELECT %s, id FROM email_marcador
                            WHERE conta_id = %s AND id_externo = %s
                           ON CONFLICT DO NOTHING""",
                        (nova["id"], conta["id"], etiqueta))

                # `UNREAD` é marcador no Gmail, não coluna. Traduzir aqui
                # evita a tela ter que conhecer o vocabulário da API.
                if "UNREAD" not in (m.get("labelIds") or []):
                    banco.executar(
                        "UPDATE email_mensagem SET lida = true WHERE id = %s",
                        (nova["id"],))

                total["novas"] += 1

        banco.executar(
            "UPDATE email_conta SET ultima_leitura_em = now(), "
            " atualizada_em = now() WHERE id = %s", (conta["id"],))

    log.info("gmail: %s novas, %s repetidas", total["novas"], total["repetidas"])
    return total
