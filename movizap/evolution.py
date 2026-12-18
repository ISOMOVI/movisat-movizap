"""Cliente do Evolution API — o único módulo que fala com o WhatsApp.

Evolution 2.3.7, em `http://localhost:8081` dentro do host.

🚨 A chave sai do `.env` e NUNCA é impressa. O `silenciar_clientes_http()`
do config já cala httpx/httpcore em DEBUG — foi assim que a chave da WESO
apareceu num log em julho.

✅ 07/08: O ENVIO ENTROU, por decisão do usuário, e entrou como estava
previsto — aqui, e só para responder conversa que existe.

⚠️ ESTE CABEÇALHO DIZIA que não existia envio para destinatário arbitrário, e
que isso era "a trava que impede o painel de virar ferramenta de disparo". A
regra caiu por decisão do usuário em 25/08 -- e as duas frases já eram falsas
antes disso, porque `conversas.iniciar_conversa` (o botão `+`) passou a mandar
para número digitado no mesmo dia.

O que vale agora: este módulo entrega mensagem; QUEM decide o destino é o
módulo `conversas`, e cada caminho de lá diz de onde tirou o número --
`responder` da conversa, `iniciar_conversa` do que foi digitado, `encaminhar`
do destino escolhido.
"""
import logging

import httpx

from .config import settings

log = logging.getLogger("movizap.evolution")

TIMEOUT = httpx.Timeout(20.0, connect=5.0)

# Aplicadas no pareamento, decididas no escopo da Fase 1.
SETTINGS_PADRAO = {
    # 🚨 CONTINUA `True` COMO PADRÃO DE PAREAMENTO, e é decisão: instância nova
    # não deve começar recebendo todo grupo de que o número participa. Quem
    # atende grupo é a `atendimento`, e lá o valor foi desligado
    # explicitamente em 12/08 (ver `scripts/ligar_grupo.py`). A `informativos`
    # é disparo e nunca deve receber grupo.
    "groupsIgnore": True,
    "syncFullHistory": False,  # o histórico que importa vem da ficha, não do balão
    "readMessages": False,     # não marcar lido por nós: quem lê é o atendente
    "alwaysOnline": False,
    "readStatus": False,
    "rejectCall": False,
}


class ErroEvolution(Exception):
    """Falha ao falar com o Evolution. Carrega o status para a rota decidir."""

    def __init__(self, mensagem: str, status: int = 0, causa: str = ""):
        super().__init__(mensagem)
        self.status = status
        # 🔵 15/12 (UX, item 2): a CAUSA que o corpo do Evolution traz e a mensagem perdia.
        # 📏 18 recusas de envio numa semana chegaram à tela como "Bad Request" e nada mais.
        # "" = o Evolution não disse (ou não reconheci): ninguém adivinha.
        self.causa = causa


def causa_do_corpo(corpo_erro) -> str:
    """A causa que dá para LER no corpo de erro do Evolution. Só o que o corpo diz.

    · `response.message` com `exists: false` -> o número não tem WhatsApp;
    · `response.message` com "Connection Closed" -> a instância está desconectada.
    """
    resposta = corpo_erro.get("response") if isinstance(corpo_erro, dict) else None
    mensagens = resposta.get("message") if isinstance(resposta, dict) else None
    if not isinstance(mensagens, list):
        mensagens = [mensagens] if mensagens else []
    if any(isinstance(m, dict) and m.get("exists") is False for m in mensagens):
        return "sem_whatsapp"
    if any("connection closed" in str(m).lower() for m in mensagens):
        return "canal_fora"
    return ""


def _cliente() -> httpx.Client:
    if not settings.evolution_api_key:
        raise ErroEvolution("EVOLUTION_API_KEY ausente no .env")
    return httpx.Client(
        base_url=settings.evolution_base_url,
        headers={"apikey": settings.evolution_api_key},
        timeout=TIMEOUT,
    )


def _pedir(metodo: str, caminho: str, corpo: dict | None = None,
           params: dict | None = None) -> dict:
    # ⚠️ `params` entrou em 27/08 para o `GET /group/participants`, que pede o
    # JID do grupo na query. Nenhuma credencial vai por aqui -- a chave viaja
    # no cabeçalho, como sempre.
    try:
        with _cliente() as c:
            r = c.request(metodo, caminho, json=corpo, params=params)
    except httpx.RequestError as e:
        # 🚨 Nunca colocar `e` inteiro na mensagem: a URL do httpx pode
        # carregar credencial em query em outros provedores, e o hábito é o
        # que protege.
        raise ErroEvolution(
            f"Evolution não respondeu ({e.__class__.__name__}).", 0) from None

    if r.status_code >= 400:
        detalhe = ""
        causa = ""
        try:
            corpo_erro = r.json()
            detalhe = str(corpo_erro.get("message") or corpo_erro.get("error") or "")[:200]
            causa = causa_do_corpo(corpo_erro)
        except (ValueError, AttributeError):
            detalhe = r.text[:200]
        log.warning("evolution %s %s -> %s%s", metodo, caminho, r.status_code,
                    f" ({causa})" if causa else "")
        raise ErroEvolution(detalhe or f"Evolution respondeu {r.status_code}.",
                            r.status_code, causa)

    try:
        return r.json()
    except ValueError:
        return {}


def enviar_texto(instancia: str, numero_e164: str, texto: str,
                 citando: dict | None = None,
                 mencionados: list[str] | None = None) -> dict:
    """Manda uma mensagem de texto e devolve a chave que o WhatsApp deu a ela.

    🚨 O `key.id` DA RESPOSTA É O QUE EVITA A MENSAGEM DUPLICADA. O Evolution
    devolve pelo webhook a nossa própria mensagem, com `fromMe: true` e o mesmo
    id. Se ela não for gravada AGORA com esse id, o eco chega depois e vira uma
    segunda mensagem igual na tela do atendente. Com o id gravado, o
    `ux_mensagem_id_externo` transforma o eco em conflito ignorado.

    ⚠️ O número vai sem o `+`: o Evolution quer só dígitos.
    """
    numero = destino_para_evolution(numero_e164)
    if not numero:
        raise ErroEvolution("Sem número para enviar.", 0)
    if not (texto or "").strip():
        raise ErroEvolution("Mensagem vazia.", 0)

    corpo = {"number": numero, "text": texto}
    # 🚨 CITAR É CAMPO, NÃO ROTA. `quoted` entra no MESMO `sendText`, com a
    # chave da mensagem original -- diferente de reagir e de áudio, que têm
    # rota própria. Foi por isso que "responder citando" não deu para provar
    # sondando rotas em 25/08: não há rota para sondar.
    if citando:
        corpo["quoted"] = {"key": citando}

    # 🚨 MENÇÃO É CAMPO, COMO A CITAÇÃO -- não rota. `mentioned` entra no mesmo
    # `sendText` com os JIDs de quem foi chamado (API v2 do Evolution).
    #
    # 🚨 SÓ FAZ EFEITO EM GRUPO. Numa conversa direta o WhatsApp ignora: só há
    # uma pessoa do outro lado e chamá-la pelo nome não notifica nada além do
    # que a própria mensagem já notifica. A tela não oferece fora de grupo.
    #
    # ⚠️ VAI O JID, NÃO O TELEFONE. `5518998116168@s.whatsapp.net`, não
    # `+5518998116168` -- e é por isso que quem monta a lista é quem tem os
    # participantes, não esta função.
    if mencionados:
        corpo["mentioned"] = list(mencionados)

    resposta = _pedir("POST", f"/message/sendText/{instancia}", corpo)

    chave = (resposta or {}).get("key") or {}
    log.info("enviado por %s (id=%s)", instancia, chave.get("id"))
    return {
        "id_externo": chave.get("id"),
        "status": (resposta or {}).get("status"),
        "bruto": resposta,
    }


def participantes_do_grupo(instancia: str, grupo_jid: str) -> list[dict]:
    """Quem está no grupo, com os DOIS jeitos de identificar a pessoa.

    🚨 É A ÚNICA FONTE QUE LIGA `@lid` A TELEFONE. Desde que o WhatsApp passou
    a usar LID nos grupos, `mensagem.remetente_jid` guarda `...@lid` -- medido
    em 27/08: **todos** os remetentes de grupo da base estão nesse formato, e
    `@lid` não é telefone nem dá para virar um por conta própria.

    O Evolution devolve os dois: `id` (`...@lid`) e `phoneNumber`
    (`...@s.whatsapp.net`), mais o nome quando a pessoa tem um no perfil.

    ⚠️ CHAMADA AO VIVO, e por isso ela não entra em caminho de mensagem. Serve
    a tela que monta a lista do `@` -- é uma consulta por vez que alguém abre a
    lista, não uma por mensagem que chega.
    """
    resposta = _pedir("GET", f"/group/participants/{instancia}",
                      params={"groupJid": grupo_jid})
    pessoas = []
    for p in (resposta or {}).get("participants") or []:
        if not isinstance(p, dict):
            continue
        pessoas.append({
            "lid": p.get("id"),
            "jid": p.get("phoneNumber") or p.get("id"),
            "nome": p.get("name"),
            "admin": bool(p.get("admin")),
        })
    return pessoas


def sair_do_grupo(instancia: str, grupo_jid: str) -> dict:
    """🆕 09/12, dele: "Sair do grupo" (só owner e admin, confirmação dupla).

    📏 Medido no código da Evolution 2.3.8 desta VPS: a rota é
    `DELETE /group/leaveGroup/{instância}`, com o grupo em `groupJid` na QUERY.
    🚨 Não se desfaz pelo painel: voltar ao grupo pede alguém de dentro.
    """
    if not grupo_jid:
        raise ErroEvolution("Sem grupo para sair.", 0)
    return _pedir("DELETE", f"/group/leaveGroup/{instancia}", params={"groupJid": grupo_jid})


def enviar_figurinha(instancia: str, numero_e164: str, base64_webp: str) -> dict:
    """🆕 09/12: manda uma figurinha (WebP) e devolve a chave da mensagem.

    📏 Medido na Evolution 2.3.8: `POST /message/sendSticker/{instância}`, corpo
    `{number, sticker}` com `sticker` em texto (base64 ou URL). Mesma regra do
    texto e da mídia: o `key.id` evita o balão duplicado quando o eco chega.
    """
    numero = destino_para_evolution(numero_e164)
    if not numero:
        raise ErroEvolution("Sem número para enviar.", 0)
    if not base64_webp:
        raise ErroEvolution("Figurinha vazia.", 0)
    resposta = _pedir("POST", f"/message/sendSticker/{instancia}",
                      {"number": numero, "sticker": base64_webp})
    chave = (resposta or {}).get("key") or {}
    log.info("figurinha enviada por %s (id=%s)", instancia, chave.get("id"))
    return {"id_externo": chave.get("id"), "status": (resposta or {}).get("status"),
            "bruto": resposta}


def url_da_foto(instancia: str, numero_e164: str) -> str | None:
    """A URL da foto de perfil de um número -- 🟢 pedido da Erika (15/09).

    🚨 ELA EXPIRA. Medido em 15/09 no payload real: a URL do WhatsApp traz
    `oe=` no fim, que é a hora da morte dela. Quem chamar isto tem de BAIXAR
    o arquivo; guardar o link dá uma foto que funciona hoje e vira quadrado
    quebrado semana que vem, sem nada no log dizendo por quê.

    ⚠️ Devolve `None` quando a pessoa não tem foto ou a escondeu na
    privacidade -- o Evolution responde 400 nesse caso, e isso é resposta,
    não falha.
    """
    try:
        r = _pedir("POST", f"/chat/fetchProfilePictureUrl/{instancia}",
                   corpo={"number": destino_para_evolution(numero_e164)})
    except ErroEvolution as e:
        if e.status in (400, 404):
            return None
        raise
    return (r or {}).get("profilePictureUrl") or None


def criar_grupo(instancia: str, nome: str, numeros_e164: list[str],
                descricao: str | None = None) -> dict:
    """🟡 S15, 15/09: até aqui o painel só LIA grupo (participantes e nome).
    Criar era o que faltava atrás do `+` quando ele foi procurar.

    🚨 O GRUPO NASCE COM O NOSSO NÚMERO COMO DONO -- é a instância que cria.
    Não há como criar "em nome de" outra pessoa, e isso não é limitação nossa:
    é do WhatsApp.

    ⚠️ Número que não tem WhatsApp faz o Evolution recusar o LOTE INTEIRO, não
    só aquele participante (mesmo comportamento já medido no envio em lote).
    Quem chama deve conferir antes, com `numeros_com_whatsapp`.
    """
    corpo = {
        "subject": nome,
        "participants": [destino_para_evolution(n) for n in numeros_e164],
    }
    if descricao:
        corpo["description"] = descricao
    resposta = _pedir("POST", f"/group/create/{instancia}", corpo=corpo)
    # O Evolution devolve o objeto do grupo; o que interessa é o JID, que é
    # como a conversa passa a ser identificada aqui dentro.
    jid = (resposta or {}).get("id") or (resposta or {}).get("groupJid")
    return {"jid": jid, "nome": nome, "bruto": resposta}


def enviar_reacao(instancia: str, chave: dict, emoji: str) -> dict:
    """Reage a uma mensagem — o polegar de um clique.

    🚨 A REAÇÃO É SOBRE A CHAVE, NÃO SOBRE O NÚMERO. O Evolution precisa do
    trio `{remoteJid, fromMe, id}` da mensagem original: é ele que diz QUAL
    mensagem recebe o emoji. Mandar só o número reagiria a nada.

    ⚠️ EMOJI VAZIO TIRA A REAÇÃO. É assim que o WhatsApp desfaz -- não existe
    "remover reação", existe reagir com nada. Por isso esta função não recusa
    string vazia.

    ⚠️ Rota conferida na instância real em 25/08 (Evolution 2.3.7).
    """
    return _pedir("POST", f"/message/sendReaction/{instancia}",
                  {"key": chave, "reaction": emoji or ""})


def editar_mensagem(instancia: str, chave: dict, texto: str) -> dict:
    """Edita uma mensagem que NÓS mandamos (23/09).

    ⚠️ Rota conferida na instância real em 23/09 (Evolution 2.3.7): com corpo
    vazio responde 500 "Cannot read properties of undefined (reading
    'replace')" -- a rota existe e tenta ler o `number`.

    🚨 O `number` É O DESTINO DA CONVERSA, e a `key` aponta a mensagem --
    mesmo trio `{remoteJid, fromMe, id}` da reação. O WhatsApp só aceita
    editar mensagem própria, e por um tempo curto (ver `JANELA_EDITAR` em
    `conversas.py`).
    """
    numero = chave.get("remoteJid", "")
    numero = numero if numero.endswith("@g.us") else numero.split("@")[0]
    return _pedir("POST", f"/chat/updateMessage/{instancia}",
                  {"number": numero, "key": chave, "text": texto})


def apagar_para_todos(instancia: str, chave: dict) -> dict:
    """Apaga para todos uma mensagem que NÓS mandamos (23/09).

    ⚠️ Rota conferida na instância real em 23/09: `DELETE` com corpo vazio
    responde 400 pedindo `id`, `fromMe` e `remoteJid`.

    🚨 O QUE NÓS APAGAMOS NÃO VOLTA PELO WEBHOOK (provado em 17/09, ver
    `_aplicar_exclusao`). Quem chama tem de marcar a mensagem ele mesmo.
    """
    return _pedir("DELETE", f"/chat/deleteMessageForEveryone/{instancia}",
                  {"id": chave["id"], "fromMe": chave["fromMe"],
                   "remoteJid": chave["remoteJid"]})


def mudar_bloqueio(instancia: str, numero_e164: str, bloquear: bool) -> dict:
    """Bloqueia ou desbloqueia um número NO WHATSAPP DA INSTÂNCIA (23/09).

    🚨 ISTO MEXE NO APARELHO DE VERDADE: o número bloqueado deixa de conseguir
    mandar mensagem para a empresa. Por isso a tela confirma antes.

    ⚠️ Rota conferida na instância real em 23/09: com corpo vazio responde 400
    pedindo `number` e `status`. E NÃO EXISTE rota que LISTE os bloqueados
    (5 nomes testados, todos 404) nem evento de webhook de bloqueio -- o
    painel só conhece o bloqueio que ELE fez, e é por isso que ele guarda o
    próprio registro (`numero_bloqueado`, migração 050).
    """
    numero = destino_para_evolution(numero_e164)
    if not numero:
        raise ErroEvolution("Sem número para bloquear.", 0)
    return _pedir("POST", f"/chat/updateBlockStatus/{instancia}",
                  {"number": numero, "status": "block" if bloquear else "unblock"})


def enviar_audio(instancia: str, numero_e164: str, base64_dados: str) -> dict:
    """Manda um áudio gravado no navegador, como mensagem de voz.

    🚨 ROTA PRÓPRIA, E NÃO `sendMedia`. `sendWhatsAppAudio` é o que produz a
    mensagem de VOZ -- com onda, velocidade e o comportamento de "tocar
    seguido". Pelo `sendMedia`, o mesmo arquivo chega como anexo de áudio, que
    o destinatário precisa baixar. São coisas diferentes na tela de quem
    recebe.
    """
    numero = destino_para_evolution(numero_e164)
    if not numero:
        raise ErroEvolution("Sem número para enviar.", 0)

    resposta = _pedir("POST", f"/message/sendWhatsAppAudio/{instancia}",
                      {"number": numero, "audio": base64_dados})
    chave = (resposta or {}).get("key") or {}
    return {"id_externo": chave.get("id"),
            "status": (resposta or {}).get("status"), "bruto": resposta}


def nome_do_grupo(instancia: str, jid: str) -> str | None:
    """O nome (subject) de um grupo, perguntado ao Evolution.

    🚨 `pushName` NÃO É O NOME DO GRUPO. Num evento de grupo ele é o perfil de
    QUEM MANDOU -- e para mensagem nossa (`fromMe`) é o nome do nosso próprio
    perfil de negócio. Em 12/08 eu gravei "Movisat Rastreamento e Gestão de
    Frotas" como nome de um grupo que se chama "Suporte Movisat -> Weso".
    Descoberto lendo o estado depois de ligar, não pelo teste: o payload não
    tem o nome do grupo em lugar nenhum.

    ⚠️ Falha em silêncio de propósito: nome de grupo é enfeite comparado a
    receber a mensagem. Sem o nome, a tela mostra o JID e a conversa funciona.
    """
    # ⚠️ A INSTÂNCIA VAI NO CAMINHO, o JID vai na query. Sem a instância o
    # Evolution devolve 404 — testado em 12/08 contra o servidor real, porque
    # a documentação do 2.3.7 mostra a forma curta.
    try:
        dados = _pedir("GET", f"/group/findGroupInfos/{instancia}?groupJid={jid}")
    except ErroEvolution as e:
        log.info("nome do grupo %s não veio: %s", jid, e)
        return None
    if isinstance(dados, list):
        dados = dados[0] if dados else {}
    nome = (dados or {}).get("subject")
    return nome or None


def numeros_com_whatsapp(instancia: str, e164s: list[str]) -> dict[str, bool]:
    """Pergunta ao WhatsApp quais destes números existem lá.

    🚨 SUBIU DO `scripts/verificar_whatsapp.py` PARA CÁ EM 25/08. A chamada
    vivia dentro do script, e o botão de nova conversa precisava da mesma
    pergunta. Copiar teria criado duas versões da mesma regra -- foi
    exatamente o defeito que `_condicao_busca` existe para lembrar: a caixa e
    o histórico procuravam em campos diferentes porque o SQL tinha sido
    copiado. Cópia não fica igual sozinha.

    🚨 O QUE NÃO ESTÁ NA RESPOSTA FICA DE FORA DO DICIONÁRIO, e quem chama
    trata isso como "não verificado". Nunca `False`: `tem_whatsapp = false`
    significa "perguntei e não tem", e silenciaria o cliente para sempre se
    fosse gravado por um silêncio do Evolution.

    ⚠️ Duplicado na lista faz o Evolution recusar o lote inteiro com
    `numbers contains duplicate item` -- medido em 07/08. A remoção é aqui, e
    não na disciplina de quem chama.
    """
    limpos = []
    for e in e164s:
        so_digitos = "".join(c for c in (e or "") if c.isdigit())
        if so_digitos and so_digitos not in limpos:
            limpos.append(so_digitos)
    if not limpos:
        return {}

    resposta = _pedir("POST", f"/chat/whatsappNumbers/{instancia}",
                      {"numbers": limpos})
    return {str(r.get("number") or "").lstrip("+"): bool(r.get("exists"))
            for r in (resposta or [])}


def tem_whatsapp(instancia: str, e164: str) -> bool | None:
    """Um número só. `None` = o Evolution não respondeu sobre ele."""
    return numeros_com_whatsapp(instancia, [e164]).get(
        "".join(c for c in (e164 or "") if c.isdigit()))


def destino_para_evolution(destino: str) -> str:
    """O que vai no campo `number` do Evolution.

    🚨 GRUPO VAI COM O JID INTEIRO; TELEFONE VAI SÓ COM DÍGITOS. Tirar o que
    não é dígito de um `1203...@g.us` deixaria só o número do grupo, sem o
    `@g.us` — e o Evolution trataria como telefone, mandando a resposta do
    grupo para um número que não existe. Falha silenciosa: a API aceita e a
    mensagem some.
    """
    destino = (destino or "").strip()
    if destino.endswith("@g.us"):
        return destino
    return "".join(c for c in destino if c.isdigit())


FAMILIA_PARA_EVOLUTION = {
    "image": "image",
    "video": "video",
    "audio": "audio",
}


def tipo_de_midia(mime: str) -> str:
    """O `mediatype` que o Evolution espera, a partir do MIME do arquivo.

    ⚠️ Vocabulário FECHADO do lado deles: `image`, `video`, `audio` ou
    `document`. Mandar `mediatype` que não existe não dá erro claro -- dá
    mensagem que não chega.
    """
    familia = (mime or "").split("/")[0].strip().lower()
    return FAMILIA_PARA_EVOLUTION.get(familia, "document")


# 🚨 MEDIDO EM 17/12: O EVOLUTION IGNORA O `mimetype` QUE MANDAMOS e deriva o
# tipo pela EXTENSÃO do `fileName` (`lookup(fileName)` no `prepareMediaMessage`
# da 2.3.8). Extensão que ele não conhece vira `mimetype: false`, e a imagem
# sai sem nunca ter recibo de entrega: em 30 dias, `.jfif` (o nome que o Chrome
# e o Edge dão ao salvar imagem no Windows) foi 3 de 3 sem recibo, contra 119
# de 119 entregues em `.png`/`.jpg`/`.jpeg`. O arquivo é JPEG de verdade -- só
# o nome engana. Aqui o nome que VAI PARA O EVOLUTION ganha a extensão do tipo
# real; o nome guardado no painel (`nome_original`) não muda.
#
# ⚠️ Só os tipos de imagem que o WhatsApp mostra como foto. GIF fica de fora
# de propósito. 🔵 17/12, dele, depois de ver os testes no número dele: *"não
# precisa converter Gif para figurinha, Gif é Gif, Figurinha é figurinha"* --
# a conversão de `.gif` em figurinha animada entrou e SAIU no mesmo dia.
EXTENSOES_DE_IMAGEM = {
    "image/jpeg": (".jpg", ".jpeg"),
    "image/png": (".png",),
    "image/webp": (".webp",),
}


def nome_para_evolution(mime: str, nome_arquivo: str) -> str:
    """O `fileName` que o Evolution recebe: o nosso, com extensão que ele lê."""
    nome = nome_arquivo or "arquivo"
    aceitas = EXTENSOES_DE_IMAGEM.get((mime or "").split(";")[0].strip().lower())
    if not aceitas or nome.lower().endswith(aceitas):
        return nome
    base = nome.rsplit(".", 1)[0] if "." in nome else nome
    return (base or "imagem") + aceitas[0]


def enviar_midia(instancia: str, numero_e164: str, base64_dados: str,
                 mime: str, nome_arquivo: str, legenda: str = "") -> dict:
    """Manda um arquivo e devolve a chave que o WhatsApp deu à mensagem.

    🚨 MESMA REGRA DO TEXTO: o `key.id` da resposta é o que evita a mensagem
    duplicada. O Evolution ecoa a nossa própria mensagem pelo webhook com
    `fromMe: true` e o mesmo id; sem gravar o id agora, o eco vira um segundo
    balão igual na tela.

    ⚠️ O número vai sem o `+`: o Evolution quer só dígitos.

    ⚠️ `fileName` importa para documento -- é o nome que o cliente vê e usa
    para abrir. Sem ele o WhatsApp mostra um nome genérico e o PDF chega
    parecendo lixo.
    """
    numero = destino_para_evolution(numero_e164)
    if not numero:
        raise ErroEvolution("Sem número para enviar.", 0)
    if not base64_dados:
        raise ErroEvolution("Arquivo vazio.", 0)

    corpo = {
        "number": numero,
        "mediatype": tipo_de_midia(mime),
        "mimetype": mime,
        "media": base64_dados,
        "fileName": nome_para_evolution(mime, nome_arquivo),
    }
    if legenda:
        corpo["caption"] = legenda

    resposta = _pedir("POST", f"/message/sendMedia/{instancia}", corpo)
    chave = (resposta or {}).get("key") or {}
    log.info("arquivo enviado por %s (id=%s, tipo=%s, %s)",
             instancia, chave.get("id"), corpo["mediatype"], nome_arquivo)
    return {
        "id_externo": chave.get("id"),
        "status": (resposta or {}).get("status"),
        "bruto": resposta,
    }


# --------------------------------------------------------------- consulta

def instancias() -> list[dict]:
    """Todas as instâncias que o Evolution conhece."""
    dados = _pedir("GET", "/instance/fetchInstances")
    if isinstance(dados, list):
        return [i.get("instance", i) if isinstance(i, dict) else {} for i in dados]
    return []


def estado(instancia: str) -> str:
    """`open` (conectado) · `connecting` · `close`.

    🚨 Instância que não existe faz o Evolution responder 404. Isso NÃO é
    "desconectado": é configuração errada, e tratar como desconectado
    esconderia o problema atrás de um botão de reconectar que nunca funciona.
    """
    dados = _pedir("GET", f"/instance/connectionState/{instancia}")
    return ((dados.get("instance") or {}).get("state")
            or dados.get("state") or "desconhecido")


def numero(instancia: str) -> str | None:
    """O número pareado, quando há. `None` enquanto não parear."""
    for i in instancias():
        if (i.get("instanceName") or i.get("name")) == instancia:
            bruto = i.get("owner") or i.get("number") or ""
            return bruto.split("@")[0] or None
    return None


# --------------------------------------------------------------- pareamento

def conectar(instancia: str) -> dict:
    """Pede o QR. Devolve `{base64, code, pairingCode}` conforme a versão.

    ⚠️ O QR do Baileys expira em ~60 s. Quem chama de novo recebe um QR novo
    — é assim que a tela renova sem pedir F5.
    """
    dados = _pedir("GET", f"/instance/connect/{instancia}")
    return {
        "base64": dados.get("base64") or dados.get("qrcode", {}).get("base64"),
        "codigo": dados.get("code") or dados.get("qrcode", {}).get("code"),
        "pareamento": dados.get("pairingCode"),
    }


def desconectar(instancia: str) -> None:
    """Desfaz o pareamento. O número precisa ler o QR de novo para voltar."""
    _pedir("DELETE", f"/instance/logout/{instancia}")


def reiniciar(instancia: str) -> None:
    _pedir("PUT", f"/instance/restart/{instancia}")


def aplicar_settings(instancia: str, valores: dict | None = None) -> dict:
    """Aplica as settings da Fase 1.

    🚨 Roda no pareamento, não no arranque: settings aplicadas antes de a
    instância conectar não pegam, e o silêncio faz parecer que pegaram.
    """
    corpo = dict(SETTINGS_PADRAO)
    if valores:
        corpo.update({k: v for k, v in valores.items() if k in SETTINGS_PADRAO})
    _pedir("POST", f"/settings/set/{instancia}", corpo)
    return corpo


def settings_atuais(instancia: str) -> dict:
    dados = _pedir("GET", f"/settings/find/{instancia}")
    return {k: dados.get(k) for k in SETTINGS_PADRAO} if dados else {}
