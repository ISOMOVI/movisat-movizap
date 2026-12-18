"""Máquina de estados: transforma `webhook_evento` cru em conversa e mensagem.

É a segunda metade do passo 4. O webhook grava e responde 200 rápido; quem
interpreta é este módulo, lendo a tabela depois. Separar as duas coisas é o que
impede que uma falha de interpretação vire mensagem perdida — o payload cru
continua lá e o evento pode ser reprocessado.

🚨 IDEMPOTÊNCIA É DO BANCO, NÃO DA DISCIPLINA.
  `ux_mensagem_id_externo`  -> a mesma mensagem não entra duas vezes;
  `ux_conversa_aberta`      -> um telefone tem UMA conversa aberta por canal.
Reprocessar o mesmo evento não duplica nada, e é isso que torna seguro rodar
de novo depois de corrigir um parser.

🚨 NÚMERO AMBÍGUO NÃO GANHA DONO. `cadastro.por_telefone` devolve LISTA: dez
números da base estão em mais de um contato (um deles em oito, centrais de
empresa). Com mais de um candidato, `contato_id` fica NULL e a conversa
aparece como não identificada. Chutar aqui produziria ficha errada na tela do
atendente — que é pior que ficha nenhuma (regra de identidade, 06/08).

⚠️ NÃO EXISTE ENVIO AQUI. Fase 1 é receber; `evolution.py` não tem rota de
envio de propósito. Mensagem com `fromMe` é gravada como saída porque ela
aconteceu de verdade — foi digitada no celular —, não porque o painel mandou.
"""
import asyncio
import base64
import logging
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from . import (automacao, banco, bitrix, cadastro, ia, midia as midia_mod,
               rebaixar_midia, telefone as tel)

log = logging.getLogger("movizap.conversas")


def motivo_do_envio(e) -> dict:
    """O que a tela diz quando o WhatsApp não aceitou o envio: a CAUSA e se vale tentar de novo.

    🔵 15/12 (UX, item 2). 📏 Em 7 dias, 23 dos 30 erros de botão foram `enviar_mensagem`, e 18
    deles chegaram como "O WhatsApp recusou: Bad Request" -- a pessoa não sabia se era o número,
    o canal ou ela. Apurado: 10 dos 18 eram conversas cujo "telefone" não tem WhatsApp (o
    identificador `@lid` da importação de 09/12); os outros 8 eram números com WhatsApp, numa
    recusa que o Evolution não explicou e que passou sozinha (as mesmas conversas enviaram antes
    e depois, no mesmo dia).

    🚨 NADA SE ADIVINHA: só vira causa o que o corpo do Evolution diz (`e.causa`) ou o que o
    status prova (0 = não respondeu; 5xx = falhou do lado de lá). O resto é a frase honesta.
    `tentar_de_novo` = a falha pode ser passageira; a tela oferece o botão e MANTÉM o texto.
    """
    causa = getattr(e, "causa", "") or ""
    status = getattr(e, "status", 0) or 0
    if causa == "sem_whatsapp":
        return {"causa": causa, "tentar_de_novo": False,
                "motivo": "Este número não tem WhatsApp. A mensagem não saiu: confira o telefone do contato."}
    if causa == "canal_fora":
        return {"causa": causa, "tentar_de_novo": True,
                "motivo": "O canal do WhatsApp está desconectado. A mensagem não saiu."}
    if status == 0:
        return {"causa": "sem_resposta", "tentar_de_novo": True,
                "motivo": "O canal do WhatsApp não respondeu. A mensagem não saiu."}
    if status >= 500:
        return {"causa": "falha_do_canal", "tentar_de_novo": True,
                "motivo": "O canal do WhatsApp falhou ao enviar. A mensagem não saiu."}
    return {"causa": "nao_informada", "tentar_de_novo": True,
            "motivo": "O WhatsApp recusou o envio e não disse o motivo. A mensagem não saiu."}

# 5s: a caixa de entrada precisa parecer "ao vivo" sem que ninguém dependa de
# apertar F5. O custo é um SELECT em índice quando não há nada pendente.
INTERVALO_SEG = 5

# 🟡 S16, 15/09. O webhook levanta isto ao gravar um evento; o laço acorda na
# hora em vez de esperar o resto dos 5 s.
#
# 🚨 A ROTA DO WEBHOOK É `async def`, então `set()` é chamado DE DENTRO do
# event loop -- seguro. Se um dia ela virar `def` (threadpool), isto passa a
# precisar de `loop.call_soon_threadsafe`, e a falha seria silenciosa: o laço
# simplesmente voltaria a esperar os 5 s.
_cutucar = asyncio.Event()


def cutucar() -> None:
    """Avisa o laço que chegou evento novo. Nunca estoura: se o processador
    ainda não subiu, o próximo tique pega o mesmo trabalho."""
    try:
        _cutucar.set()
    except RuntimeError:          # sem event loop (script de linha de comando)
        pass

# Eventos que este módulo sabe interpretar. O resto é marcado como processado
# sem virar nada: `connection.update` e `qrcode.updated` são assunto do vigia,
# que já grava em `canal_evento`.
EVENTOS_TRATADOS = {"messages.upsert", "messages.update", "send.message",
                    # 🚨 ENTROU EM 17/09. Antes disso o evento nem era
                    # assinado no Evolution -- e sem este nome aqui, ele
                    # chegaria, seria gravado e ficaria eternamente pendente.
                    "messages.delete",
                    # 🚨 ENTROU EM 06/10. Edicao do cliente chega como evento
                    # separado (MESSAGES_EDITED), nao embutido no update.
                    "messages.edited"}

# `data.message` traz UMA destas chaves. A ordem importa: `extendedTextMessage`
# é texto com citação/link, e precisa ser visto antes do genérico.
TIPOS = [
    ("conversation", "texto"),
    ("extendedTextMessage", "texto"),
    ("imageMessage", "imagem"),
    ("audioMessage", "audio"),
    ("videoMessage", "video"),
    ("documentMessage", "documento"),
    ("documentWithCaptionMessage", "documento"),
    ("stickerMessage", "figurinha"),
    ("locationMessage", "localizacao"),
    ("contactMessage", "contato"),
    ("contactsArrayMessage", "contato"),
]

# 🚨 O QUE NÃO É MENSAGEM. Medido em 27/08: 84 linhas falsas em 28 conversas,
# e CRESCENDO -- duas entraram no próprio dia da medição, às 09:13 e às 09:59.
#
# Cada uma destas chaves é ruído de protocolo que o ramo de "tipo desconhecido"
# transformava em fala do cliente, com a mesma cara de uma mensagem escrita por
# gente. É o mesmo defeito que a reação teve até 26/08, quando eram 161.
#
# ⚠️ NADA SE PERDE. O `webhook_evento` guarda o payload cru de tudo, e foi ele
# que permitiu recuperar 57 mídias, 30 nomes e 32 citações em 10/08. O que sai
# é a EXIBIÇÃO, não o dado.
DESCARTADOS = {
    # Voto em enquete, criptografado (`encIv`/`encPayload`). Não é mensagem:
    # é atualização de uma enquete que já existe -- igual à reação.
    "pollUpdateMessage": "voto em enquete: muda uma enquete, não é mensagem",
    # Só o cabeçalho de um álbum: `{"expectedImageCount": 4}`. Conferido nas 4
    # ocorrências -- as imagens chegam como mensagens próprias e JÁ estão no
    # painel, com arquivo no disco.
    "albumMessage": "cabeçalho de álbum: as imagens chegam à parte",
    # O WhatsApp não conseguiu carregar o conteúdo. Payload inteiro: {"type":0}
    # -- nenhum texto, nenhum motivo legível.
    "placeholderMessage": "conteúdo não entregue pelo WhatsApp",
    # Metadados de sincronização de histórico entre aparelhos.
    "messageHistoryNotice": "aviso de sincronização de histórico",
}

# Aviso legível no lugar do nome cru da chave. NÃO é descarte: o atendente
# precisa saber que o cliente mandou algo, mesmo sem poder ler.
#
# ⚠️ `secretEncryptedMessage` chega CRIPTOGRAFADO e não temos a chave -- não há
# caminho para ler o conteúdo, nem hoje nem depois. 34 ocorrências até 27/08.
# 🚨 O RÓTULO ESTAVA ERRADO DESDE 27/08, e o próprio commit que o criou
# (`adefc9e`) descrevia outra coisa: *"aviso (secretEncryptedMessage, que chega
# criptografado)"*. O `docs/02` diz o mesmo -- *"chega criptografado e não temos
# a chave; o atendente precisa saber que veio algo"*. Mas o texto que ia para a
# tela dizia **"[mensagem de visualização única]"**, que é OUTRO recurso do
# WhatsApp: a foto que some depois de aberta. Ninguém decidiu chamar assim; o
# rótulo simplesmente não seguiu a razão escrita ao lado dele.
#
# 🚨 CUSTO MEDIDO EM 17/09: **92 linhas em 60 conversas**, de 07/08 até hoje,
# dizendo ao atendente que chegou uma foto que some -- quando chegou outra
# coisa, que nem sabemos qual é.
#
# ⚠️ O QUE O TEXTO NOVO PROMETE, ele cumpre: alguma coisa chegou, veio cifrada,
# e o painel não consegue abrir. Não afirma O QUE é, porque não sabemos -- em
# 17/09 um destes apareceu no lugar exato de uma edição de mensagem, e mesmo
# assim não dá para provar que era ela.
# ✅ 06/10: DÁ PARA PROVAR, e não chega mais aqui. Com `targetMessageKey` e
# `secretEncType` 2 é edição -- ver `_marcar_edicao_cifrada`. Este aviso fica
# só para o cifrado SEM alvo.
AVISOS = {
    "secretEncryptedMessage": "[mensagem cifrada que o painel não consegue abrir]",
}

# O que o WhatsApp chama de status, no vocabulário do nosso CHECK.
ENTREGA = {
    "PENDING": "pendente",
    "SERVER_ACK": "enviada",
    "DELIVERY_ACK": "entregue",
    "READ": "lida",
    "PLAYED": "lida",
    "ERROR": "falhou",
}

# 🚨 A ENTREGA SÓ AVANÇA, NUNCA VOLTA (05/10). O `messages.update` do Evolution
# chega FORA DE ORDEM: um `SERVER_ACK` atrasado depois do `READ` rebaixava "lida"
# para "enviada" num UPDATE cego, e foi o que deixou 14.840 mensagens travadas em
# 1 risquinho com o tique de leitura já recebido. A régua é a ordem do WhatsApp:
# pendente < enviada < entregue < lida. `falhou` só entra enquanto não houver
# entrega confirmada (não rebaixa uma já entregue/lida).
RANK_ENTREGA = {"pendente": 0, "enviada": 1, "entregue": 2, "lida": 3}


def _cavar(corpo, *caminho, padrao=None):
    atual = corpo
    for chave in caminho:
        if not isinstance(atual, dict):
            return padrao
        atual = atual.get(chave)
    return padrao if atual is None else atual


def _quando(data: dict) -> datetime:
    """`messageTimestamp` vem em segundos, às vezes como texto.

    ⚠️ Sem hora do provedor a ordenação da tela passaria a ser a ordem de
    chegada — e fora de ordem é normal no WhatsApp. Cair para "agora" é o
    último recurso, e é melhor que recusar a mensagem.
    """
    bruto = data.get("messageTimestamp")
    try:
        return datetime.fromtimestamp(int(bruto), tz=timezone.utc)
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)


def _chaves_uteis(mensagem: dict) -> list[str]:
    """As chaves do envelope que dizem QUE mensagem é esta.

    `messageContextInfo` acompanha várias mensagens e não é tipo nenhum:
    olhá-lo como se fosse faz o parser classificar pela companhia.
    """
    return [k for k in mensagem if not k.startswith("messageContextInfo")]


def motivo_de_descarte(mensagem: dict) -> str | None:
    """Por que este evento NÃO vira mensagem -- ou `None` se vira.

    🚨 CHAMADA ANTES DE `garantir_conversa`, no mesmo ponto da reação. Depois
    dela, um voto de enquete criaria CONVERSA a partir de ruído de protocolo.

    🚨 TIPO DESCONHECIDO PASSA A SER DESCARTE, e esta é a mudança de fundo de
    27/08. O ramo antigo devolvia `[<chave> — tipo ainda não tratado]`, que ia
    para `mensagem.conteudo` e aparecia no balão e na lista de conversas com a
    mesma cara de uma fala do cliente. A intenção era não perder informação; o
    resultado eram 84 linhas falsas em 28 conversas, e o WhatsApp inventa tipo
    novo o tempo todo -- então isso se repunha sozinho.

    ⚠️ O NOME DA CHAVE NÃO SE PERDE: vai no motivo, que o webhook grava em
    `webhook_evento.motivo_ignorado`. Contar por lá custou 0,035 s na medição
    de 27/08, contra 1,10 s POR CHAVE de uma varredura no payload.
    """
    if not isinstance(mensagem, dict):
        return None
    chaves = _chaves_uteis(mensagem)
    for chave in chaves:
        if chave in DESCARTADOS:
            return f"{chave}: {DESCARTADOS[chave]}"
    if any(_e_tratado(c) for c in chaves):
        return None
    if chaves:
        log.info("tipo de mensagem não tratado: %s", chaves[0])
        return f"{chaves[0]}: tipo não tratado, não vira mensagem"
    return None


def _e_tratado(chave: str) -> bool:
    """Esta chave tem tratamento em `_tipo_e_texto`?

    🚨 UMA LISTA SÓ. A primeira versão desta função repetia a condição em duas
    linhas diferentes e ESQUECEU o `templateMessage` numa delas -- o template
    ia para o descarte, e com ele o texto real de entrega e de fornecedor. A
    trava pegou na primeira rodada, que é o que ela existe para fazer.
    """
    return (any(chave == c for c, _ in TIPOS)
            or chave in ("templateMessage", "listMessage", "listResponseMessage")
            or _e_enquete(chave)
            or chave in AVISOS)


def _e_enquete(chave: str) -> bool:
    """`pollCreationMessage`, `...V2`, `...V3`, `...V4` -- o WhatsApp versiona.

    Casar pelo prefixo evita que a próxima versão volte a cair no ramo de tipo
    não tratado, que é o defeito que esta rodada existe para fechar.
    """
    return chave.startswith("pollCreationMessage")


def _texto_do_template(valor: dict) -> str | None:
    """O texto de um template do WhatsApp Business.

    🚨 CARREGA TEXTO REAL, e era o oposto do resto: eu o tinha jogado no mesmo
    balde de ruído. Conferido nos 8 eventos da base em 27/08 -- TODOS têm
    `hydratedContentText`, e o conteúdo importa: entrega chegando ("cheguei!
    Estamos na porta"), Service Desk da Harmonit, PABX Telecom.
    """
    h = valor.get("hydratedTemplate") or valor.get("hydratedFourRowTemplate") or {}
    if not isinstance(h, dict):
        return None
    titulo = h.get("hydratedTitleText")
    corpo = h.get("hydratedContentText")
    if titulo and corpo:
        return f"{titulo} — {corpo}"
    return corpo or titulo or None


def _texto_da_enquete(valor: dict) -> str | None:
    """A pergunta e as opções, que chegam legíveis.

    ⚠️ Só a CRIAÇÃO é legível. O voto (`pollUpdateMessage`) vem criptografado e
    está em DESCARTADOS -- saber que houve enquete é útil, saber que alguém
    votou sem poder dizer em quê não é.
    """
    nome = (valor.get("name") or "").strip()
    opcoes = [o.get("optionName") for o in (valor.get("options") or [])
              if isinstance(o, dict) and o.get("optionName")]
    if not nome and not opcoes:
        return None
    if opcoes:
        return f"[enquete] {nome}\n" + "\n".join(f"- {o}" for o in opcoes)
    return f"[enquete] {nome}"


def _texto_da_lista(valor: dict) -> str | None:
    """O menu interativo que o outro lado mandou.

    🚨 ACHADO EXERCITANDO CONTRA OS 14.206 EVENTOS REAIS, não pela fixture: os
    oito tipos que eu tinha levantado por consulta não incluíam `listMessage`
    nem `listResponseMessage`, porque nenhum dos dois chegou a virar mensagem
    -- eles se perdem antes, num defeito separado (número 0800 sem telefone).
    Descartá-los teria criado um defeito NOVO no dia em que aquele for
    corrigido: são menus de fornecedor, com texto legível.
    """
    partes = []
    for campo in ("title", "description"):
        if valor.get(campo):
            partes.append(str(valor[campo]).strip())
    opcoes = []
    for secao in valor.get("sections") or []:
        if not isinstance(secao, dict):
            continue
        for linha in secao.get("rows") or []:
            if isinstance(linha, dict) and linha.get("title"):
                opcoes.append(str(linha["title"]).strip())
    if opcoes:
        partes.append("\n".join(f"- {o}" for o in opcoes))
    return "\n".join(partes) if partes else None


def _texto_da_escolha(valor: dict) -> str | None:
    """A opção que a pessoa escolheu no menu.

    ⚠️ ISTO É FALA, não protocolo. `{"title": "Outros Assuntos"}` é a resposta
    de alguém a um menu -- descartar seria apagar o que a pessoa respondeu.
    """
    titulo = (valor.get("title") or "").strip()
    return f"[escolheu] {titulo}" if titulo else None


def _texto_do_local(valor: dict) -> str | None:
    """Coordenada (e nome do lugar, quando o WhatsApp manda).

    🚨 Medido em 15/09 no payload real: vem `degreesLatitude`/`degreesLongitude`
    e, em geral, NADA MAIS -- `name`/`address` só aparecem quando a pessoa
    escolhe um lugar nomeado em vez de soltar o pino. Antes disto o balão
    mostrava só o ícone de mapa e a palavra "localizacao": o dado chegava
    inteiro e era jogado fora na exibição, igual ao vCard antes de 15/09.

    ⚠️ A COORDENADA VEM PRIMEIRO e separada por ' · ': é dela que a tela monta
    o link do mapa, e o formato tem de ser estável para isso.
    """
    lat = valor.get("degreesLatitude")
    lon = valor.get("degreesLongitude")
    if lat is None or lon is None:
        return None
    coords = f"{float(lat):.6f},{float(lon):.6f}"
    nome = (valor.get("name") or valor.get("address") or "").strip()
    return f"{coords} · {nome}" if nome else coords


# Categorias Unicode que saem do nome: emoji (So), modificador de tom de pele
# (Sk) e juntor invisível (Cf). Símbolo de matemática/moeda FICA -- tirar o
# "+" estragaria nome que é telefone escrito à mão.
_CATEGORIAS_FORA_DO_NOME = {"So", "Sk", "Cf"}


def _nome_para_cadastro(nome_whatsapp: str | None, telefone: str) -> str:
    """O nome com que o contato NASCE, a partir do apelido do WhatsApp.

    🚨 ANTES DISTO O APELIDO ENTRAVA CRU, e o cadastro herdava o que a pessoa
    usa de nome no WhatsApp. Medido em 15/09, a pedido da Claudia ("verificar
    se ao vincular o nome está puxando certinho"): dos 23 contatos criados
    pelo atendimento, **três se chamavam `🙏🏼`** -- só o emoji --, um tinha
    emoji colado no nome com espaço duplo, e um ficou com o próprio telefone.
    Ler o código dizia que estava certo; o DADO dizia que não.

    ⚠️ SOBRAR SÓ SÍMBOLO É O MESMO QUE NÃO TER NOME: aí vale o telefone, que
    ao menos identifica. Melhor telefone do que uma ficha chamada "🙏🏼".
    """
    bruto = (nome_whatsapp or "").strip()
    limpo = "".join(
        ch for ch in bruto
        if unicodedata.category(ch) not in _CATEGORIAS_FORA_DO_NOME
        and ch != "️"          # seletor de variação, o que faz virar emoji
    )
    limpo = " ".join(limpo.split())  # espaço duplo vira simples
    return limpo if any(ch.isalnum() for ch in limpo) else telefone


# 🚨 O PREFIXO DE GRUPO É OPCIONAL E NÃO SE PODE TIRAR DAQUI.
# O vCard 3.0 permite agrupar propriedades por um nome seguido de ponto
# (RFC 2426 §3): o WhatsApp usa isso para parear telefone com rótulo, e
# manda `item1.TEL;waid=...:+55 11 92144-6374` junto de
# `item1.X-ABLabel:Celular`. Telefone SEM rótulo vem como `TEL;...`, sem
# prefixo nenhum. Os dois formatos são reais e os dois têm de casar.
_LINHA_TEL = re.compile(r"^(?:[A-Za-z0-9-]+\.)?TEL[^:\n]*:(.+)$", re.MULTILINE)


def _telefones_do_vcard(vcard: str) -> list[str]:
    """TODOS os telefones do vCard, sem o resto do protocolo em volta.

    Formatos reais, os dois medidos em produção:
    - sem rótulo (15/09): `TEL;type=CELL;type=VOICE;waid=...:+55 11 94716-3809`
    - com rótulo (03/12): `item1.TEL;waid=...:+55 11 92144-6374`

    O que interessa vem depois do PRIMEIRO `:` que fecha os parâmetros.

    🚨 ACHADO PELO RELATO DA CLAUDIA (03/12): a regex de 15/09 era
    `^TEL[^:\n]*:(.+)$`, ancorada no início da linha, e o contato encaminhado
    chegava SEM número na tela. O payload tinha o telefone -- o `item1.` na
    frente é que derrubava a busca. 📏 Dos 27 payloads de contato vivos no
    `webhook_evento` naquele dia, **17 usavam `itemN.TEL`** e 10 `TEL` direto:
    a regex antiga via 37%. Nenhum tinha vCard sem `TEL`, então "contato sem
    número" nunca foi caso real -- era sempre isto.

    🚨 DEVOLVE LISTA, NÃO O PRIMEIRO. Contato com dois números dá duas linhas
    (`item1.TEL` e `item2.TEL`) e mostrar só uma faz a tela afirmar um número
    onde há dois. Omissão também é tela que mente, a mesma regra de
    `contatos_da_empresa`. 📏 2 dos 27 payloads tinham `item2.TEL`.
    """
    if not vcard:
        return []
    return [achado.strip() for achado in _LINHA_TEL.findall(vcard) if achado.strip()]


def _texto_do_contato(valor: dict) -> str | None:
    """Nome + telefone de quem foi compartilhado.

    🚨 ACHADO PELO RELATO DA ERIKA (15/09): o parser já lia `displayName` e
    descartava o `vcard` inteiro -- o número nunca chegava a aparecer.
    🚨 SÓ FUNCIONA ENQUANTO O `webhook_evento` AINDA TEM O PAYLOAD. O vCard
    não é gravado em nenhum outro lugar: mensagem de contato mais velha que a
    retenção de 30 dias (expurgo de 31/08) já perdeu o número pra sempre, só
    sobra o nome que ficou gravado aqui.
    """
    nome = (valor.get("displayName") or "").strip() or "Contato"
    # `contactMessage` é UM contato (o próprio `valor` tem o `vcard`);
    # `contactsArrayMessage` é VÁRIOS, em `contacts`.
    itens = valor.get("contacts") if isinstance(valor.get("contacts"), list) else [valor]
    telefones = []
    for item in itens:
        if isinstance(item, dict):
            # `extend`, não `append`: um vCard pode trazer mais de um número.
            telefones.extend(_telefones_do_vcard(item.get("vcard") or ""))
    return f"{nome} — {', '.join(telefones)}" if telefones else nome


def _tipo_e_texto(mensagem: dict) -> tuple[str, str | None]:
    """O tipo da mensagem e o texto que dá para mostrar na lista.

    ⚠️ O que NÃO é mensagem já saiu em `motivo_de_descarte`, antes daqui. O
    ramo final continua existindo como rede: se algum caminho novo chegar até
    aqui sem passar por lá, a mensagem entra SEM texto -- nunca mais com o
    nome cru da chave, que é o que o atendente vinha lendo.
    """
    if not isinstance(mensagem, dict):
        return "texto", None

    for chave, tipo in TIPOS:
        if chave not in mensagem:
            continue
        valor = mensagem[chave]
        if chave == "conversation":
            return tipo, valor if isinstance(valor, str) else None
        if chave in ("contactMessage", "contactsArrayMessage") and isinstance(valor, dict):
            return tipo, _texto_do_contato(valor)
        if chave == "locationMessage" and isinstance(valor, dict):
            return tipo, _texto_do_local(valor)
        if isinstance(valor, dict):
            # legenda da imagem/vídeo, texto do extendedText, nome do arquivo
            texto = (valor.get("text") or valor.get("caption")
                     or valor.get("fileName") or valor.get("displayName"))
            return tipo, texto
        return tipo, None

    for chave in _chaves_uteis(mensagem):
        valor = mensagem[chave]
        if chave in AVISOS:
            return "texto", AVISOS[chave]
        if not isinstance(valor, dict):
            continue
        if chave == "templateMessage":
            return "texto", _texto_do_template(valor)
        if _e_enquete(chave):
            return "texto", _texto_da_enquete(valor)
        if chave == "listMessage":
            return "texto", _texto_da_lista(valor)
        if chave == "listResponseMessage":
            return "texto", _texto_da_escolha(valor)

    conhecidas = _chaves_uteis(mensagem)
    if conhecidas:
        log.info("tipo de mensagem chegou ao parser sem descarte: %s", conhecidas[0])
    return "texto", None


def _aplicar_reacao(cur, data: dict, e_grupo: bool, e164: str | None) -> str:
    """Uma reação NÃO é uma mensagem. Ela muda uma mensagem que já existe.

    🚨 ATÉ 26/08 ELA VIRAVA MENSAGEM, e o custo estava medido: **161 linhas**
    `[reactionMessage — tipo ainda não tratado]` no meio de conversas reais,
    para o atendente ler. O defeito não era a reação faltar: era ela virar
    lixo visível.

    ⚠️ EMOJI VAZIO É REMOÇÃO, não erro. No WhatsApp não existe "desreagir":
    existe reagir com nada. Por isso o caminho normal aqui apaga a linha.

    ⚠️ ALVO QUE NÃO TEMOS NÃO VIRA NADA. A pessoa pode reagir a uma mensagem
    anterior ao painel. Antes isso virava mensagem falsa; agora a reação
    simplesmente não aparece -- que é o que o atendente veria de qualquer
    jeito, já que a mensagem reagida também não está lá. Medido: 159 das 161
    apontam para mensagem que temos.
    """
    r = data.get("message", {}).get("reactionMessage") or {}
    alvo = (r.get("key") or {}).get("id")
    emoji = (r.get("text") or "").strip()
    if not alvo:
        return "reação sem alvo"

    cur.execute("SELECT id FROM mensagem WHERE id_externo = %s", (alvo,))
    linha = cur.fetchone()
    if not linha:
        return f"reação a mensagem que não temos ({alvo})"

    # 🚨 QUEM REAGIU, e é o `key` DE FORA. O `reactionMessage.key` aponta para
    # a mensagem REAGIDA -- usar o `fromMe` dele diria de quem é a mensagem, não
    # de quem é a reação, e toda reação nossa a uma mensagem do cliente ficaria
    # marcada como dele.
    chave = data.get("key") or {}
    if chave.get("fromMe"):
        quem, quem_nome = "nos", None
    elif e_grupo:
        quem = chave.get("participant") or "desconhecido"
        quem_nome = _nome_whatsapp(data)
    else:
        quem, quem_nome = (e164 or chave.get("remoteJid") or "desconhecido"), None

    if not emoji:
        cur.execute(
            "DELETE FROM mensagem_reacao WHERE mensagem_id = %s AND quem = %s",
            (linha["id"], quem))
        return f"reação removida da mensagem {linha['id']}"

    cur.execute(
        """INSERT INTO mensagem_reacao (mensagem_id, quem, quem_nome, emoji)
           VALUES (%s, %s, %s, %s)
           ON CONFLICT (mensagem_id, quem)
           DO UPDATE SET emoji = EXCLUDED.emoji,
                         quem_nome = COALESCE(EXCLUDED.quem_nome,
                                              mensagem_reacao.quem_nome),
                         em = now()""",
        (linha["id"], quem, quem_nome, emoji[:16]))
    return f"reação {emoji} na mensagem {linha['id']}"


def _nome_whatsapp(data: dict) -> str | None:
    """O apelido que a pessoa escolheu no WhatsApp.

    🚨 MEDIDO EM 10/08: `pushName` chega em 721 dos 722 eventos guardados e era
    descartado inteiro. Ao mesmo tempo 35 das 37 conversas não têm vínculo com
    o cadastro -- o atendente via um número cru numa tela em que o nome da
    pessoa já tinha chegado.

    ⚠️ ISTO NÃO IDENTIFICA NINGUÉM. É apelido: a pessoa troca quando quiser e
    dois desconhecidos podem usar o mesmo. Quem diz de quem é a conversa
    continua sendo `contato_id`. Guardar os dois separados é o que impede um
    apelido de virar cadastro.

    Só vale quando NÃO é mensagem nossa: em `fromMe` o `pushName` é o nome do
    nosso próprio número, e gravá-lo renomearia o cliente com o nome da
    Movisat.
    """
    nome = data.get("pushName")
    if not isinstance(nome, str):
        return None
    nome = nome.strip()
    return nome[:120] if nome else None


def _citada_id(cur, data: dict) -> int | None:
    """A mensagem que esta está respondendo, se nós a temos.

    🚨 MEDIDO EM 10/08, e o número é MENOR do que parecia: `contextInfo` chega
    em 392 eventos, mas em 359 deles é `mentionedJid`/`groupMentions`, que não
    é citação nenhuma. Citação de verdade -- com `stanzaId` -- são **33**.
    Desses, 32 apontam para mensagem que já está no banco.

    ⚠️ O `stanzaId` pode apontar para mensagem anterior ao painel. Nesse caso
    fica NULL e a mensagem aparece sem a citação, em vez de sumir.
    """
    ctx = data.get("contextInfo")
    if not isinstance(ctx, dict):
        return None
    stanza = ctx.get("stanzaId")
    if not stanza:
        return None
    cur.execute("SELECT id FROM mensagem WHERE id_externo = %s", (stanza,))
    achada = cur.fetchone()
    return achada["id"] if achada else None


def _contato_do_numero(e164: str) -> int | None:
    """Um dono, ou nenhum. Nunca um chute entre vários."""
    candidatos = cadastro.por_telefone(e164)
    if len(candidatos) == 1:
        return candidatos[0]["id"]
    if len(candidatos) > 1:
        log.info("telefone %s responde por %d contatos: conversa fica sem dono",
                 e164, len(candidatos))
    return None


def _nome_do_grupo(instancia: str, jid: str) -> str | None:
    """Pergunta o nome do grupo ao Evolution. Import tardio, como o `responder`."""
    from . import evolution
    try:
        return evolution.nome_do_grupo(instancia, jid)
    except Exception as e:
        # ⚠️ Nome de grupo é enfeite comparado a receber a mensagem: nunca
        # pode derrubar o processamento do webhook.
        log.info("nome do grupo %s não veio (%s)", jid, e.__class__.__name__)
        return None


def garantir_conversa(cur, canal_id: int, e164: str | None,
                      grupo_jid: str | None = None,
                      grupo_nome: str | None = None,
                      instancia: str | None = None) -> int:
    """A conversa aberta desta IDENTIDADE neste canal, criando se não houver.

    Identidade é o telefone, para conversa direta, ou o JID `…@g.us`, para
    grupo. Exatamente uma das duas — o CHECK `ck_conversa_identidade` garante.

    🚨 O `ON CONFLICT` usa o índice parcial `ux_conversa_aberta`. Sem ele, duas
    mensagens chegando juntas criariam duas conversas para a mesma pessoa e o
    atendente veria a fala dela partida em duas telas. Desde a migração 027 o
    índice é por `COALESCE(grupo_jid, telefone_e164)`, então a mesma garantia
    vale para grupo.

    ⚠️ GRUPO ENTRA NA MESMA LISTA da conversa direta, como no WhatsApp. Não há
    importação em massa: a conversa só nasce quando CHEGA MENSAGEM, então
    grupo parado nunca aparece. Medido em 12/08: o número participa de 62
    grupos, e só os que falam viram conversa.
    """
    if grupo_jid:
        cur.execute(
            """SELECT id, grupo_nome FROM conversa
                WHERE canal_id = %s AND grupo_jid = %s AND estado <> 'resolvida'""",
            (canal_id, grupo_jid))
        achada = cur.fetchone()
        if achada:
            # ⚠️ SÓ PERGUNTA O NOME SE AINDA NÃO TIVER. Perguntar a cada
            # mensagem seria uma chamada HTTP por mensagem de grupo, dentro do
            # processamento do webhook -- que tem de ser rápido.
            if not achada["grupo_nome"] and instancia:
                novo_nome = _nome_do_grupo(instancia, grupo_jid)
                if novo_nome:
                    cur.execute(
                        "UPDATE conversa SET grupo_nome = %s WHERE id = %s",
                        (novo_nome, achada["id"]))
            elif grupo_nome and achada["grupo_nome"] != grupo_nome:
                cur.execute(
                    "UPDATE conversa SET grupo_nome = %s WHERE id = %s",
                    (grupo_nome, achada["id"]))
            return achada["id"]

        cur.execute(
            """INSERT INTO conversa (canal_id, tipo, grupo_jid, grupo_nome,
                                     estado)
               VALUES (%s, 'grupo', %s, %s, 'nova')
               ON CONFLICT (canal_id, COALESCE(grupo_jid, telefone_e164))
                    WHERE estado <> 'resolvida'
               DO UPDATE SET atualizada_em = now()
               RETURNING id""",
            (canal_id, grupo_jid,
             grupo_nome or (_nome_do_grupo(instancia, grupo_jid)
                            if instancia else None)))
        return cur.fetchone()["id"]

    cur.execute(
        """SELECT id FROM conversa
            WHERE canal_id = %s AND telefone_e164 = %s AND estado <> 'resolvida'""",
        (canal_id, e164))
    achada = cur.fetchone()
    if achada:
        return achada["id"]

    cur.execute(
        """INSERT INTO conversa (canal_id, contato_id, telefone_e164, estado)
           VALUES (%s, %s, %s, 'nova')
           ON CONFLICT (canal_id, COALESCE(grupo_jid, telefone_e164))
                WHERE estado <> 'resolvida'
           DO UPDATE SET atualizada_em = now()
           RETURNING id""",
        (canal_id, _contato_do_numero(e164), e164))
    return cur.fetchone()["id"]


def _marcar_edicao_cifrada(cur, id_alvo: str, quando) -> str:
    """O cliente editou uma mensagem e a versão nova chegou cifrada.

    🚨 MEDIDO EM 06/10: a edição de CLIENTE nunca chega legível. A Evolution
    entrega um `messages.upsert` com `secretEncryptedMessage`
    (`secretEncType` 2 = MESSAGE_EDIT no protocolo do WhatsApp) e o
    `targetMessageKey.id` da mensagem editada. Os 94 eventos desde 07/08 eram
    TODOS assim, com o original no banco nos 94 -- e viravam mensagem-lixo
    "[mensagem cifrada...]" logo abaixo do texto editado.

    ⚠️ SÓ A MARCA, NÃO O TEXTO: `conteudo` fica como estava e
    `conteudo_original` fica NULL. É esse NULL que diz à tela "editada, mas a
    versão nova não pôde ser lida" -- sem ele o atendente leria o texto
    antigo como se fosse o novo. Decifrar é o nível 2, não feito.

    ⚠️ ALVO QUE NÃO TEMOS NÃO VIRA NADA, como na reação.
    """
    cur.execute(
        "UPDATE mensagem SET editada_em = COALESCE(%s::timestamptz, now()) WHERE id_externo = %s",
        (quando, id_alvo))
    if cur.rowcount:
        return f"edição cifrada -> mensagem {id_alvo} marcada como editada"
    return f"edição cifrada sem original no banco ({id_alvo})"


def _gravar_mensagem(cur, evento: dict, corpo: dict,
                     depois: list | None = None,
                     sem_arquivo: list | None = None) -> str:
    """`depois` recolhe as conversas que devem ser olhadas pela automação.

    🚨 ERA UMA LISTA DE MÓDULO, E ISSO ERA UMA CORRIDA (achado na auditoria de
    25/08). `processar_pendentes` roda no laço de 5 s E na rota
    `/api/conversas/processar`: com as duas ao mesmo tempo, o `clear()` de uma
    apagava os ids que a outra tinha acabado de enfileirar -- e o cliente
    simplesmente não receberia a saudação, sem nada acusar. Estado mutável de
    módulo compartilhado entre threads é o defeito, não o sintoma.
    """
    data = _cavar(corpo, "data", padrao={})
    chave = _cavar(data, "key", padrao={})
    de_mim = bool(chave.get("fromMe"))

    # 🚨 GRUPO NÃO TEM TELEFONE. O `remoteJid` termina em `@g.us` e a
    # identidade da conversa passa a ser ele. Quem FALOU vem à parte, em
    # `key.participant` -- numa conversa direta o remetente é a própria
    # conversa, num grupo de quinze não é.
    jid_bruto = (chave.get("remoteJid") or "")
    e_grupo = jid_bruto.endswith("@g.us")

    e164 = evento["telefone"]
    if not e_grupo and not e164:
        return "sem telefone: nada a ligar"
    if not evento["canal_id"]:
        return "evento de instância sem canal cadastrado"

    # 🚨 O NOME DO GRUPO NÃO VEM NO PAYLOAD. `pushName` é o perfil de QUEM
    # MANDOU -- para mensagem nossa, o nosso próprio nome de negócio. Gravá-lo
    # como nome do grupo rotulou "Suporte Movisat -> Weso" de "Movisat
    # Rastreamento e Gestão de Frotas" em 12/08. O nome se pergunta ao
    # Evolution, e só quando a conversa AINDA NÃO TEM nome -- uma chamada por
    # grupo, não por mensagem.
    # 🚨 REAÇÃO SAI ANTES DE QUALQUER GRAVAÇÃO. Ela não é mensagem: muda uma
    # que já existe. Tratá-la depois de `garantir_conversa` criaria conversa
    # nova a partir de um emoji -- e antes de 26/08 ela criava MENSAGEM,
    # 161 vezes.
    if isinstance(data.get("message"), dict) and "reactionMessage" in data["message"]:
        return _aplicar_reacao(cur, data, e_grupo, e164)

    # 🚨 EDIÇÃO CIFRADA SAI AQUI, pela mesma razão da reação: não é mensagem,
    # muda uma que já existe (ver `_marcar_edicao_cifrada`).
    cifrada = (data.get("message") or {}).get("secretEncryptedMessage") \
        if isinstance(data.get("message"), dict) else None
    if (isinstance(cifrada, dict)
            and str(cifrada.get("secretEncType")) == "2"
            and _cavar(cifrada, "targetMessageKey", "id")):
        return _marcar_edicao_cifrada(
            cur, cifrada["targetMessageKey"]["id"], _quando(data))

    # 🚨 PELA MESMA RAZÃO DA REAÇÃO, e no mesmo ponto: o que não é mensagem sai
    # ANTES de `garantir_conversa`. Depois dela, um voto de enquete ou um aviso
    # de sincronização abriria conversa nova a partir de ruído de protocolo.
    descarte = motivo_de_descarte(data.get("message") or {})
    if descarte:
        return descarte

    conversa_id = garantir_conversa(
        cur, evento["canal_id"],
        None if e_grupo else e164,
        grupo_jid=jid_bruto if e_grupo else None,
        instancia=evento.get("instancia") if e_grupo else None)
    tipo, texto = _tipo_e_texto(data.get("message") or {})

    # ⚠️ EM GRUPO, `pushName` É DE QUEM FALOU, NÃO DO GRUPO. Guardá-lo em
    # `nome_whatsapp` da conversa faria o nome da conversa mudar a cada
    # mensagem, virando o último que falou.
    if not de_mim and not e_grupo:
        nome = _nome_whatsapp(data)
        if nome:
            cur.execute(
                """UPDATE conversa
                      SET nome_whatsapp = %s, nome_whatsapp_em = now()
                    WHERE id = %s AND nome_whatsapp IS DISTINCT FROM %s""",
                (nome, conversa_id, nome))

    cur.execute(
        """INSERT INTO mensagem
               (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                entrega, criada_em, citada_id,
                remetente_jid, remetente_nome)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
           RETURNING id""",
        (conversa_id, evento["id_externo"],
         "saida" if de_mim else "entrada",
         "atendente" if de_mim else "cliente",
         tipo, texto,
         ENTREGA.get(str(data.get("status") or "").upper()) if de_mim else None,
         _quando(data),
         _citada_id(cur, data),
         # Só em grupo: numa conversa direta o remetente é a conversa, e
         # repetir o mesmo telefone em toda linha não diz nada.
         (chave.get("participant") or None) if e_grupo else None,
         _nome_whatsapp(data) if (e_grupo and not de_mim) else None))
    nova = cur.fetchone()

    # 🚨 A MÍDIA VEM NO PRÓPRIO WEBHOOK, em `message.base64`. Só é guardada
    # quando a mensagem é NOVA: em reentrega o arquivo já está no disco, e
    # reescrever seria trabalho por nada em cada repetição do Evolution.
    if nova is not None:
        achado = midia_mod.extrair(data.get("message") or {})
        if achado:
            midia_id = midia_mod.guardar(cur, achado, conversa_id=conversa_id)
            if midia_id:
                cur.execute("UPDATE mensagem SET midia_id = %s WHERE id = %s",
                            (midia_id, nova["id"]))
        elif (not de_mim and sem_arquivo is not None
              and tipo in ("imagem", "audio", "video", "documento", "figurinha")):
            # 🆕 10/12: a Evolution às vezes manda a mídia SEM `base64` (um PDF
            # de 1,9 MB, duas vezes). Anota; o lote busca depois, fora daqui.
            sem_arquivo.append(evento["id_externo"])

    # A atividade avança mesmo em reentrega: a conversa continua viva.
    cur.execute(
        "UPDATE conversa SET ultima_atividade_em = %s, atualizada_em = now() "
        "WHERE id = %s AND ultima_atividade_em < %s",
        (_quando(data), conversa_id, _quando(data)))

    if nova is None:
        return f"conversa {conversa_id}: mensagem repetida, ignorada"

    # 🚨 A AUTOMAÇÃO SÓ OLHA MENSAGEM DE ENTRADA. O Evolution ecoa o que NÓS
    # mandamos com `fromMe: true`, e responder ao próprio eco faria o painel
    # conversar sozinho.
    #
    # ⚠️ FORA DO `cur`, DEPOIS DA GRAVAÇÃO. A saudação faz uma chamada HTTP ao
    # Evolution; segurá-la dentro da transação do webhook prenderia a conexão
    # do banco pelo tempo de uma rede alheia -- e o processamento do webhook
    # tem de ser rápido, senão o Evolution considera falha e reentrega.
    if not de_mim and depois is not None:
        depois.append(conversa_id)

    return f"conversa {conversa_id}: mensagem {tipo} gravada"


def _aplicar_edicao(cur, corpo: dict) -> str | None:
    """A pessoa editou uma mensagem que já está na tela do atendente.

    Devolve `None` quando o evento não é edição -- é o sinal para o chamador
    seguir tratando entrega.

    🚨 A EDIÇÃO VEM PELO MESMO EVENTO DA ENTREGA (`messages.update`), e era
    descartada: o `_atualizar_entrega` olhava só `data.status`. Medido em
    17/09 nos 54.544 eventos crus desde 18/08: `editedMessage` chegou 5 vezes
    e as 5 casam com uma mensagem nossa pelo `keyId` -- 5 de 5. Nenhuma virou
    correção na tela.

    🚨 O TEXTO NOVO MORA EM DOIS LUGARES, e ler só um apagaria o conteúdo de
    quase metade das edições. Medido nas 5: `conversation` em 2 delas (texto
    simples) e `extendedTextMessage.text` nas outras 3 (texto com citação,
    menção ou prévia de link). É a mesma dobra que o `_texto_da_mensagem`
    enfrenta no upsert -- o WhatsApp escolhe o formato pelo que a mensagem
    carrega, não pelo que ela é.

    🚨 NÃO TOCA EM `entrega`, de propósito. O `status` que vem junto é o ack
    da EDIÇÃO (`SERVER_ACK` -> "enviada"), não o da mensagem: gravá-lo
    rebaixaria para "enviada" um tique que já estava "lida", e o atendente
    veria a leitura desaparecer porque o cliente corrigiu uma vírgula.

    ⚠️ ALVO QUE NÃO TEMOS NÃO VIRA NADA -- mesma regra da reação. A edição
    pode ser de mensagem anterior ao painel; inventar linha para ela poria na
    conversa um texto sem contexto nenhum.
    """
    # messages.update: data.message.editedMessage.message
    # messages.edited: data.editedMessage (sem wrapper)
    editada = _cavar(corpo, "data", "message", "editedMessage", "message")
    if not isinstance(editada, dict):
        editada = _cavar(corpo, "data", "editedMessage")
    if not isinstance(editada, dict):
        return None

    novo = editada.get("conversation")
    if not novo:
        novo = _cavar(editada, "extendedTextMessage", "text")
    novo = (novo or "").strip()

    id_msg = _cavar(corpo, "data", "keyId") or _cavar(corpo, "data", "key", "id")
    if not id_msg:
        return "edição sem id de alvo"
    if not novo:
        # Edição de mídia (legenda) ou formato ainda não visto: melhor não
        # gravar nada do que esvaziar a mensagem que está na tela.
        return f"edição sem texto reconhecido ({id_msg})"

    # `COALESCE` guarda só a PRIMEIRA versão: na segunda edição o original
    # continua sendo o de origem, não a penúltima.
    cur.execute(
        """UPDATE mensagem
              SET conteudo_original = COALESCE(conteudo_original, conteudo),
                  conteudo = %s,
                  editada_em = now()
            WHERE id_externo = %s""",
        (novo, id_msg))
    if not cur.rowcount:
        return f"edição de mensagem que não temos ({id_msg})"
    return f"edição aplicada ({id_msg})"


def _aplicar_exclusao(cur, corpo: dict) -> str:
    """O cliente apagou para todos uma mensagem que já está na tela.

    🚨 PROVADO EM 17/09, e só depois de três medições que diziam o contrário.
    O evento não chegava por DOIS motivos somados: `MESSAGES_DELETE` não
    estava assinado no webhook, e -- mesmo depois de assinar -- o que NÓS
    apagamos não volta. Exercitado duas vezes: o REVOKE acontece (ele
    confirmou no celular) e o webhook não recebe nada. O que destravou foi o
    teste dele do próprio celular para o número do painel.

    🚨 O ID DO ALVO VEM EM `data.id`, e é o TERCEIRO lugar do mesmo provedor:
    o upsert usa `data.key.id`, o update usa `data.keyId`, o delete usa
    `data.id`. Quem escrever isto olhando só o que já conhecia erra o alvo e
    não apaga nada -- calado, porque `UPDATE` sem linha não é erro.

    ⚠️ O TEXTO NÃO É DESTRUÍDO. O atendente AGIU sobre o que leu; apagar o
    registro faria a conversa mentir sobre o que foi dito. Muda a EXIBIÇÃO: o
    balão diz que foi apagada e o texto fica atrás de um clique.

    ⚠️ ALVO QUE NÃO TEMOS NÃO VIRA NADA -- mesma regra da reação e da edição.
    """
    id_msg = (_cavar(corpo, "data", "id")
              or _cavar(corpo, "data", "key", "id")
              or _cavar(corpo, "data", "keyId"))
    if not id_msg:
        return "exclusão sem id de alvo"

    cur.execute(
        """UPDATE mensagem SET apagada_em = now()
            WHERE id_externo = %s AND apagada_em IS NULL""",
        (id_msg,))
    if not cur.rowcount:
        return f"exclusão de mensagem que não temos ou já marcada ({id_msg})"
    return f"exclusão aplicada ({id_msg})"


def _atualizar_entrega(cur, evento: dict, corpo: dict) -> str:
    """`messages.update` normalmente só diz que mudou o status de entrega.

    🚨 NÃO USAR `evento["id_externo"]` AQUI -- a coluna fica sempre NULL para
    este evento, de propósito: o Evolution manda o id em `data.keyId` (chave
    solta), não em `data.key.id` (formato do upsert), e preenchê-la na
    ingestão colidiria com a trava de reentrega `ux_webhook_externo
    (instancia, id_externo)`, que a mensagem original já ocupa -- o update
    inteiro seria descartado em silêncio antes de chegar aqui, e um segundo
    update da mesma mensagem colidiria com o primeiro.
    🚨 Medido em 15/09: por isso 31.573 eventos de entrega/leitura chegaram e
    NENHUM tique de leitura foi gravado -- a tela já sabe desenhar ✓✓ azul
    (`m.entrega === 'lida'`), só nunca recebeu o dado.
    O id da mensagem-alvo vem direto do payload cru deste evento.
    """
    from . import informativos

    # A edição entra por aqui e sai por aqui: se este evento for edição, ele
    # NÃO é evento de entrega, e tratar os dois no mesmo update rebaixaria o
    # tique (ver `_aplicar_edicao`).
    nota_edicao = _aplicar_edicao(cur, corpo)
    if nota_edicao is not None:
        return nota_edicao

    bruto = str(_cavar(corpo, "data", "status") or "").upper()
    estado = ENTREGA.get(bruto)
    id_msg = _cavar(corpo, "data", "keyId") or _cavar(corpo, "data", "key", "id")
    if not estado or not id_msg:
        return f"update sem status utilizável ({bruto or 'vazio'})"

    # 🚨 O mesmo status serve ao informativo. É AQUI que "a confirmação é o
    # estado de entrega, não o retorno do POST" acontece: o envio devolve
    # PENDING, e quem diz que chegou é este DELIVERY_ACK -- que pode vir
    # minutos depois, se o aparelho estiver desligado.
    if informativos.registrar_entrega(id_msg, bruto):
        return f"entrega de informativo -> {estado}"
    # 🚨 SÓ AVANÇA (ver RANK_ENTREGA): um ack atrasado não rebaixa o tique.
    cur.execute(
        """UPDATE mensagem SET entrega = %(novo)s
            WHERE id_externo = %(id)s
              AND CASE
                    WHEN %(novo)s = 'falhou'
                      THEN entrega IS DISTINCT FROM 'lida'
                       AND entrega IS DISTINCT FROM 'entregue'
                    ELSE %(rank)s > CASE entrega
                           WHEN 'lida' THEN 3 WHEN 'entregue' THEN 2
                           WHEN 'enviada' THEN 1 WHEN 'pendente' THEN 0
                           ELSE -1 END
                  END""",
        {"novo": estado, "id": id_msg, "rank": RANK_ENTREGA.get(estado, -1)})
    return f"entrega -> {estado} ({cur.rowcount} mensagem)"


def processar_pendentes(limite: int = 500) -> dict:
    """Consome a fila de `webhook_evento`. É `def`, não `async def`.

    🚨 Quem chama de dentro do loop usa `asyncio.to_thread`, e `to_thread` com
    `async def` NÃO EXECUTA NADA: roda a corrotina na thread, ninguém a aguarda,
    e o único sinal é um RuntimeWarning invisível em produção.
    """
    pendentes = banco.varios(
        """SELECT id, canal_id, instancia, evento, id_externo, telefone, payload
             FROM webhook_evento
            WHERE NOT processado
            ORDER BY id
            LIMIT %s""", (limite,))

    contas = {"lidos": len(pendentes), "mensagens": 0, "entregas": 0,
              "exclusoes": 0, "ignorados": 0, "erros": 0, "boas_vindas": 0}
    # Local, por execução: duas execuções simultâneas não se atrapalham.
    a_olhar: list[int] = []
    sem_arquivo: list[str] = []   # 🆕 10/12: mídia do cliente sem `base64`

    for evento in pendentes:
        corpo = evento["payload"] or {}
        try:
            with banco.cursor() as cur:
                if evento["evento"] in ("messages.upsert", "send.message"):
                    nota = _gravar_mensagem(cur, evento, corpo, a_olhar, sem_arquivo)
                    contas["mensagens"] += 1
                elif evento["evento"] == "messages.update":
                    nota = _atualizar_entrega(cur, evento, corpo)
                    contas["entregas"] += 1
                elif evento["evento"] == "messages.edited":
                    nota = _aplicar_edicao(cur, corpo) or "messages.edited sem editedMessage"
                    contas["entregas"] += 1
                elif evento["evento"] == "messages.delete":
                    nota = _aplicar_exclusao(cur, corpo)
                    contas["exclusoes"] += 1
                else:
                    nota = "evento sem conversa (conexão/QR): assunto do vigia"
                    contas["ignorados"] += 1

                # ⚠️ `erro` fica NULL no caminho feliz. A nota é para o log:
                # gravá-la aqui inflaria o contador de erros do resumo e
                # faria a tela acusar problema onde não houve.
                log.debug("evento %s: %s", evento["id"], nota)
                cur.execute(
                    "UPDATE webhook_evento SET processado = true, "
                    "processado_em = now(), erro = NULL WHERE id = %s",
                    (evento["id"],))

            # ⚠️ FORA DO `with`: a transação do evento já fechou. A saudação
            # fala com o Evolution pela rede, e falha dela NÃO pode desfazer a
            # gravação da mensagem do cliente nem marcar o evento como erro --
            # a mensagem chegou, e é isso que importa guardar.
            while a_olhar:
                alvo = a_olhar.pop(0)
                try:
                    if automacao.boas_vindas(alvo).get("enviou"):
                        contas["boas_vindas"] += 1
                except Exception:                             # noqa: BLE001
                    log.exception("boas-vindas falhou na conversa %s", alvo)
                # 🔵 24/09: fim de expediente. Separada da saudação para a
                # falha de uma não calar a outra.
                try:
                    automacao.fora_do_expediente(alvo)
                except Exception:                             # noqa: BLE001
                    log.exception("fim de expediente falhou na conversa %s", alvo)
        except Exception as e:   # noqa: BLE001 - um evento ruim não para a fila
            contas["erros"] += 1
            log.exception("evento %s falhou ao processar", evento["id"])
            # ⚠️ NÃO marca processado: fica para reprocessar depois de corrigir.
            banco.executar(
                "UPDATE webhook_evento SET erro = %s WHERE id = %s",
                (f"{e.__class__.__name__}: {e}"[:500], evento["id"]))

    # 🆕 10/12: mídia do cliente que chegou sem arquivo -> busca na Evolution
    # (só leitura), FORA da transação: é HTTP. Uma falha não derruba o lote.
    if sem_arquivo:
        try:
            contas["midia_buscada"] = rebaixar_midia.buscar_agora(sem_arquivo)
        except Exception:                                     # noqa: BLE001
            log.exception("busca das mídias sem arquivo falhou: %s", sem_arquivo)
    if contas["lidos"]:
        log.info("processados %(lidos)s eventos: %(mensagens)s mensagens, "
                 "%(entregas)s entregas, %(ignorados)s ignorados, %(erros)s erros",
                 contas)

    # 🚨 A IA NÃO É CHAMADA PELA FILA, E ISSO É O DESENHO. A saudação sai por
    # evento (`a_olhar`); a IA sai por ESTADO -- "existe pergunta que ela ainda
    # não atendeu, e o cliente parou de digitar há 5 segundos". É o que faz o
    # agrupamento de entrada funcionar: três mensagens seguidas viram UMA
    # resposta, porque quando a terceira chega a conversa continua pendente e
    # nada saiu ainda. Chamar por evento responderia três vezes -- e responder
    # cada mensagem isoladamente é a coisa que mais denuncia um robô
    # (`docs/04_Contrato_IA.md`).
    #
    # ⚠️ FORA DO LAÇO DOS EVENTOS, e com try próprio: uma falha da IA não pode
    # deixar evento por processar. A mensagem do cliente chegou, e é isso que
    # importa guardar.
    try:
        contas["ia"] = ia.atender_pendentes()
    except Exception:                                         # noqa: BLE001
        log.exception("varredura da IA falhou")
        contas["ia"] = {"olhadas": 0, "respondidas": 0, "falhas": 1}
    return contas


async def rodar(parar: asyncio.Event) -> None:
    """Laço que consome a fila. Espelha o `vigia.rodar`, e pela mesma razão:
    a mensagem tem que virar conversa mesmo com ninguém olhando a tela.

    🚨 `asyncio.to_thread` recebe `processar_pendentes`, que é `def`. Com
    `async def` ele rodaria a corrotina na thread sem ninguém aguardá-la, e o
    único sinal seria um RuntimeWarning invisível em produção.
    """
    log.info("processador de conversas ativo (a cada %ds, ou quando cutucado)",
             INTERVALO_SEG)
    while not parar.is_set():
        try:
            await asyncio.to_thread(processar_pendentes)
        except Exception:
            # Parar em silêncio seria pior que não existir: as mensagens
            # continuariam chegando e nada apareceria na tela.
            log.exception("processamento falhou -- segue tentando")
        # 🟡 S16, 15/09: em vez de dormir os 5 s cheios, acorda no que vier
        # primeiro -- o tempo, o pedido de parada, OU um evento novo chegando
        # pelo webhook.
        #
        # 🚨 ISTO NÃO MUDA NENHUM TETO. O intervalo continua 5 s e a carga
        # CAI, não sobe: antes o laço acordava a cada 5 s mesmo sem nada para
        # fazer; agora ele acorda porque HÁ trabalho. Dos ~7 s medidos em
        # 28/08 (0,80 s do WhatsApp + até 5 s aqui + até 8 s na tela), esta
        # perna do meio passa a ser quase zero na maioria dos casos.
        _cutucar.clear()
        tarefas = [asyncio.create_task(parar.wait()),
                   asyncio.create_task(_cutucar.wait())]
        _, pendentes = await asyncio.wait(
            tarefas, timeout=INTERVALO_SEG,
            return_when=asyncio.FIRST_COMPLETED)
        # ⚠️ Cancelar o que sobrou: sem isto cada volta deixa uma tarefa viva
        # esperando um evento que nunca vem, e elas se acumulam pelo dia.
        for t in pendentes:
            t.cancel()
    log.info("processador de conversas encerrado")


# ============================================================================
# LEITURA — o que a ATD_1.1 e a ATD_1.2 mostram
# ============================================================================

def _condicao_busca(termo: str, em_nome: bool = True,
                    em_mensagens: bool = True) -> tuple[str, list]:
    """O `WHERE` da busca de conversa — UM só, para a caixa e o Histórico.

    🚨 EXISTIA COMO DOIS TRECHOS COPIADOS, E ELES DIVERGIRAM. A caixa procurava
    só em `contato.nome`; o Histórico procurava em `contato.nome OR
    cliente.nome`. Mesma caixinha na tela, duas regras. Cópia não fica igual
    sozinha -- por isso agora é função, e quem quiser mudar muda nos dois de
    uma vez ou em nenhum.

    🚨 É `OR` EM TUDO, NÃO `if/else`. A versão antiga escolhia telefone OU
    nome: `tel.normalizar` devolvia `None` para "998116168" (falta DDD) e a
    busca caía no ramo de nome, procurando dígitos em `contato.nome` e
    devolvendo VAZIO -- sem dizer que faltava o DDD. Escolher o campo pelo
    formato do que foi digitado é adivinhar; procurar em todos é responder.

    🚨 PROCURA ONDE A TELA MOSTRA. A lista exibe `nome_whatsapp ||
    contato_nome || telefone`, mas o SQL só olhava `contato.nome` -- e 85 das
    131 conversas (65%) não têm `contato_id`. Elas apareciam na tela com nome
    e eram inencontráveis por ele.

    ⚠️ A NOTA INTERNA ENTRA NA BUSCA, por decisão do usuário em 12/08: "a
    nota, uma vez dentro da conversa, faz parte da conversa". Buscar "boleto"
    acha a conversa mesmo que só a anotação diga isso.

    ⚠️ O `%` VAI COMO PARÂMETRO. Montar `ILIKE '%IAGO%'` dentro da string SQL
    faz o psycopg ler `%I` como placeholder -- aconteceu duas vezes em 11/08.

    🚨 `grupo_nome` FALTAVA, E NENHUM GRUPO ERA ENCONTRÁVEL PELO PRÓPRIO NOME.
    Medido em 30/09: das 15 conversas de grupo, **14 têm `grupo_nome` e ZERO
    têm `nome_whatsapp`** -- e só `nome_whatsapp` era olhado. Buscar
    "Tecnofrota" devolvia **0** existindo 2 grupos com esse nome, e buscar
    "x3tech" devolvia 3 linhas que vinham TODAS de conteúdo de mensagem,
    nenhuma sendo o grupo. É a mesma família do defeito do `assumir`, corrigido
    no mesmo dia: coluna de grupo esquecida em código escrito para conversa
    direta.

    🔵 30/09: ONDE PROCURAR É ESCOLHA DE QUEM BUSCA (*"Se é na conversa ou
    nome"*). Antes o conteúdo das mensagens entrava SEMPRE, num `OR` achatado
    com os nomes -- e era ele que trazia o volume: "weso" devolvia 9, sendo 4
    os grupos e 5 conversas diretas que só mencionavam a palavra.

    ⚠️ O PADRÃO DAQUI CONTINUA `em_mensagens=True`, porque esta função é
    COMPARTILHADA com o Histórico e mudar o padrão mudaria aquela tela em
    silêncio. Quem nasce com mensagens desligado é a Caixa, em `listar`.
    """
    termo = (termo or "").strip()
    if not termo:
        return "", []

    # 🚨 OS DOIS DESLIGADOS NÃO PODEM DEVOLVER `""`. String vazia aqui quer
    # dizer "sem condição de busca", e a lista voltaria INTEIRA para quem
    # digitou um termo -- o pior resultado possível, e calado. Sem lugar onde
    # procurar, procura no nome.
    if not em_nome and not em_mensagens:
        em_nome = True

    curinga = f"%{termo}%"
    partes: list[str] = []
    params: list = []

    if em_nome:
        # 🚨 PROCURA ONDE A TELA MOSTRA, e a lista mostra `grupo_nome` nas
        # conversas de grupo. Ver a nota do cabeçalho: sem ele, grupo nenhum
        # se acha pelo nome.
        partes += ["c.nome_whatsapp ILIKE %s", "c.grupo_nome ILIKE %s",
                   "ct.nome ILIKE %s", "cl.nome ILIKE %s"]
        params += [curinga, curinga, curinga, curinga]

        # ---- telefone -------------------------------------------------------
        # Dois caminhos, somados: o número inteiro (com as variantes do nono
        # dígito, como manda a metodologia §2) e o PEDAÇO -- "6168" tem de achar
        # o celular, e para isso não existe normalização possível.
        #
        # ⚠️ TELEFONE VAI COM O NOME, não com o conteúdo: ele é como se
        # IDENTIFICA a linha, não o que foi dito nela.
        #
        # 🚨 O PEDAÇO SÓ VALE QUANDO O TERMO É UM NÚMERO, e não valia: qualquer
        # dígito perdido no meio de letras virava `telefone_e164 LIKE '%d%'`,
        # que casa com quase toda a base. Medido em 30/09: **"x3tech" devolvia
        # 100 conversas** -- o teto da lista -- porque o "3" casava com quase
        # todo telefone. Era isto que fazia a busca parecer que não fazia nada:
        # ela respondia com a base inteira cortada no limite, e não com o que
        # se procurou. Telefone não tem letra, então a presença de letra é o
        # que decide; e 3 dígitos é o piso para "1" não arrastar tudo de novo.
        digitos = "".join(ch for ch in termo if ch.isdigit())
        tem_letra = any(ch.isalpha() for ch in termo)
        if digitos and not tem_letra and len(digitos) >= 3:
            analise = tel.normalizar(termo)
            if analise:
                partes.append("c.telefone_e164 = ANY(%s)")
                params.append(sorted(tel.variantes(analise)))
            partes.append("c.telefone_e164 LIKE %s")
            params.append(f"%{digitos}%")

    if em_mensagens:
        # ---- conteúdo -------------------------------------------------------
        # 🚨 `EXISTS`, não JOIN: com JOIN, a conversa em que o termo aparece em
        # oito mensagens voltaria oito vezes na lista, e o DISTINCT não
        # resolveria -- as linhas seriam diferentes por causa das colunas da
        # mensagem.
        partes.append(
            "EXISTS (SELECT 1 FROM mensagem m "
            "         WHERE m.conversa_id = c.id AND m.conteudo ILIKE %s)")
        params.append(curinga)

    return "(" + " OR ".join(partes) + ")", params


def _nome_explica(linha: dict, termo: str) -> bool:
    """O que a lista JÁ MOSTRA contém o termo? Então o acerto está à vista.

    ⚠️ Compara em minúscula porque o SQL casou com `ILIKE`. Usar comparação
    sensível a caixa aqui faria "IAGO" parecer inexplicado e a linha ganharia
    um trecho desnecessário -- discordando do próprio filtro que a trouxe.
    """
    termo = (termo or "").strip().casefold()
    if not termo:
        return True
    visiveis = [linha.get("nome_whatsapp"), linha.get("contato_nome"),
                linha.get("cliente_nome"), linha.get("telefone_e164")]
    digitos = "".join(ch for ch in termo if ch.isdigit())
    for valor in visiveis:
        if valor and termo in valor.casefold():
            return True
    # O telefone aparece na tela sem pontuação nenhuma, então o pedaço de
    # dígitos também conta como "à vista".
    fone = linha.get("telefone_e164") or ""
    return bool(digitos and digitos in fone)


def _trechos_achados(ids: list[int], termo: str) -> dict[int, str]:
    """O trecho que fez cada conversa casar, para a lista dizer POR QUÊ.

    ⚠️ Sem isto, a conversa que casou pelo CONTEÚDO aparece na lista com uma
    prévia sem o termo em lugar nenhum, e quem buscou conclui que a busca está
    quebrada.

    🚨 UMA CONSULTA PARA TODAS, NÃO UMA POR LINHA. Com 100 conversas na lista,
    perguntar de uma em uma são 100 idas ao banco a cada tecla digitada.

    ⚠️ E NÃO POR `LATERAL` DENTRO DO `listar`. O parâmetro do LATERAL cairia
    entre os `%s` do SELECT e os do WHERE, e errar essa ordem não dá erro de
    sintaxe -- dá resultado errado, que é o pior tipo. A própria `listar` já
    tem um aviso sobre isso.
    """
    termo = (termo or "").strip()
    if not termo or not ids:
        return {}
    linhas = banco.varios(
        """SELECT DISTINCT ON (conversa_id) conversa_id, conteudo
             FROM mensagem
            WHERE conversa_id = ANY(%s) AND conteudo ILIKE %s
            ORDER BY conversa_id, criada_em DESC, id DESC""",
        (ids, f"%{termo}%"))
    return {l["conversa_id"]: l["conteudo"] for l in linhas}


# 🔵 13/11, DELE: *"uma forma de compactar as conversas mais antigas ja
# encerradas, para que nao tenhamos uma rolagem infinita"*.
#
# 📏 MEDIDO NO DIA: 1.177 conversas, 646 delas RESOLVIDAS (55%). Encerrar nao
# toca em `ultima_atividade_em`, entao a conversa morta continua intercalada
# por data no meio das vivas -- e e isso que faz a lista nao acabar nunca.
#
# 🚨 E JANELA DE VISTA, NAO ARQUIVO MORTO. Nada e apagado, nada muda de tabela,
# e a BUSCA IGNORA a janela (ver `_janela_das_encerradas`): procurar um cliente
# de agosto e achar "nada" seria a tela mentindo sobre o que existe.
CHAVE_JANELA_ENCERRADAS = "caixa_dias_encerradas"
PADRAO_DIAS_ENCERRADAS = 30


def dias_de_encerradas() -> int:
    """Quantos dias de conversa ENCERRADA a lista mostra por padrao.

    ⚠️ Zero ou negativo DESLIGA a janela (mostra tudo), e e assim que ele
    desfaz isto sem mexer em codigo.
    """
    linha = banco.um("SELECT valor FROM config WHERE chave = %s",
                     (CHAVE_JANELA_ENCERRADAS,))
    try:
        return int((linha or {}).get("valor") or PADRAO_DIAS_ENCERRADAS)
    except (TypeError, ValueError):
        return PADRAO_DIAS_ENCERRADAS


# 🚨 A MESMA SUBCONSULTA EM UM LUGAR SO. Ela ja existia escrita a mao no filtro
# "Sem dono"; repetir o texto e como as duas contas do selo de e-mail de 22/10,
# que discordaram no mesmo dia em que a segunda nasceu.
#
# ⚠️ `direcao <> 'interna'`: NOTA NAO E RESPOSTA AO CLIENTE. Medido em 13/11:
# 81 conversas tem nota como ultima linha; sem este corte, 71 delas sumiriam do
# filtro novo como se alguem tivesse respondido.
_ULTIMA_FALA = """
    (SELECT m.direcao FROM mensagem m
      WHERE m.conversa_id = c.id AND m.evento IS NULL
        AND m.direcao <> 'interna'
      ORDER BY m.criada_em DESC, m.id DESC
      LIMIT 1)
"""


def listar(estado: str | None = None, atendente_id: int | None = None,
           sem_dono: bool = False, busca: str = "", limite: int = 100,
           relacoes: list[str] | None = None,
           visualizador_id: int | None = None,
           do_meu_time: int | None = None,
           bloqueados: bool = False,
           do_meu_time_id: int | None = None,
           so_nao_lidas: bool = False,
           em_nome: bool = True,
           em_mensagens: bool = False,
           ultima_do_cliente: bool = False,
           todas_encerradas: bool = False,
           escopo: str = "tudo") -> list[dict]:
    """As conversas para a lista da caixa de entrada.

    Cada linha traz o que o doc pede: nome (ou telefone, quando não
    identificado), última mensagem, há quanto tempo, quem atende e o time.

    🚨 `atendente_id` E `visualizador_id` SÃO PERGUNTAS DIFERENTES, e até
    16/09 uma respondia pela outra por acidente. `atendente_id` é o FILTRO
    "minhas conversas" (só entra no WHERE, e só quando a tela pede); ele vem
    `None` em toda visão que não seja essa. `visualizador_id` é "quem está
    olhando", e alimenta SÓ `acompanho` e `nao_lidas` -- precisa valer SEMPRE,
    filtro nenhum ligado ou não, senão a bolinha de não lida nunca aparece
    fora da aba "minhas". Foi exatamente isso que aconteceu: `main.py` só
    passava `atendente_id` quando `minhas=True`, e a Caixa de Entrada -- a
    visão padrão, sem esse filtro -- sempre recebia `None` nos dois usos,
    saindo com `nao_lidas = 0` em toda conversa, sempre, silenciosamente.
    """
    # ⚠️ GRUPO E CONVERSA DIRETA NA MESMA LISTA, como no WhatsApp. A 027 tinha
    # criado uma aba separada; a 028 desfez. O painel não importa grupo --
    # conversa só nasce quando CHEGA MENSAGEM --, então grupo parado nunca
    # aparece e a ordem por atividade faz o resto.
    condicoes, params = ["1=1"], []
    if estado:
        condicoes.append("c.estado = %s")
        params.append(estado)
    if atendente_id:
        # 🚨 "minhas conversas" passou a incluir as que eu ACOMPANHO. Quem foi
        # convidado precisa ver a conversa na lista dele -- era exatamente
        # disso que o convite servia (migração 021).
        condicoes.append(
            """(c.atendente_id = %s
                OR EXISTS (SELECT 1 FROM conversa_participante p
                            WHERE p.conversa_id = c.id
                              AND p.atendente_id = %s
                              AND p.saiu_em IS NULL))""")
        params.extend([atendente_id, atendente_id])
    if sem_dono:
        # 🔵 02/10: "sem dono" é cliente ESPERANDO, não só conversa sem
        # atendente. Pedido dele: *"Sem dono é quando tem mensagem do cliente
        # nova não lida"* e *"conversas respondidas, ou sem agente + sem
        # mensagem não lida, não é sem dono"*. Então, além de não ter dono, a
        # ÚLTIMA mensagem tem de ser de `entrada` -- se nós respondemos, a
        # conversa já foi atendida e cai em "Todas", não aqui. A subconsulta
        # espelha o LATERAL `u` (mesma ordem), para não depender do alias.
        condicoes.append(
            """c.atendente_id IS NULL
               AND c.estado <> 'resolvida'
               AND (SELECT m.direcao FROM mensagem m
                     WHERE m.conversa_id = c.id AND m.evento IS NULL
                     ORDER BY m.criada_em DESC, m.id DESC
                     LIMIT 1) = 'entrada'""")
    # 🔵 A ABA "TIME" (pedido dele, 23/09: *"uma nova aba de tipo de conversa
    # além das 3: 'Time', onde poderemos transferir para times"*). Transferir
    # para um time tira o dono e grava `time_id` -- e até aqui a conversa caía
    # em "Sem dono" para TODO MUNDO, sem filtro nenhum por time. Esta aba é a
    # fila de quem é MEMBRO do time (`atendente_time`): sem dono, time meu.
    #
    # ⚠️ É FILTRO DE VISTA, NÃO PERMISSÃO. Quem não é do time continua vendo a
    # conversa em "Sem dono" e "Todas" -- a permissão de dado por time é outra
    # tabela (`atendente_time_permissao`), e não foi tocada.
    # 🔵 BLOQUEADO SAI DA LISTA (23/09) e vai para o filtro "Bloqueados", onde
    # se lê quem está bloqueado e se desbloqueia. ⚠️ NA BUSCA, NÃO: quem digita
    # procura UMA conversa -- a mesma regra da concluída no fim da fila --, e a
    # linha vem marcada (`bloqueado`) para a tela dizer.
    _bloq = ("""EXISTS (SELECT 1 FROM numero_bloqueado nb
                         WHERE nb.canal_id = c.canal_id
                           AND nb.telefone_e164 = c.telefone_e164
                           AND nb.desbloqueado_em IS NULL)""")
    if bloqueados:
        condicoes.append(_bloq)
    elif not busca.strip():
        condicoes.append("NOT " + _bloq)
    if do_meu_time:
        condicoes.append(
            """c.atendente_id IS NULL
               AND c.time_id IN (SELECT at.time_id FROM atendente_time at
                                  WHERE at.atendente_id = %s)""")
        params.append(do_meu_time)
        # 🔵 25/09: *"o filtro dele pode ter filtro por times que a pessoa
        # estiver inserida"*. Um time só, DENTRO dos meus: o IN de cima
        # continua valendo, então time de que não sou membro devolve vazio.
        if do_meu_time_id:
            condicoes.append("c.time_id = %s")
            params.append(do_meu_time_id)

    # ---- filtro por tipo de cadastro (pedido do usuário em 25/08) ----------
    # 🚨 "SEM CADASTRO" E "SEM IDENTIFICAÇÃO" SÃO COISAS DIFERENTES, e o
    # usuário fez questão da distinção em 25/08:
    #
    #   sem_cadastro       -> a conversa não tem linha em `contato` nenhuma.
    #                         É o caso COMUM: 211 de 332 conversas (64%).
    #   sem_identificacao  -> o contato EXISTE e o flag da ficha dele ainda não
    #                         foi marcado por ninguém.
    #
    # Colapsar os dois num chip só esconderia justamente o caso majoritário --
    # e é o `sem_cadastro` que o botão `+` e a gaveta existem para resolver.
    if relacoes:
        pedidos = [r for r in relacoes if r]
        partes, params_rel = [], []
        if "sem_cadastro" in pedidos:
            partes.append("c.contato_id IS NULL")
            pedidos = [r for r in pedidos if r != "sem_cadastro"]
        if pedidos:
            partes.append("ct.relacao = ANY(%s)")
            params_rel.append(pedidos)
        if partes:
            condicoes.append("(" + " OR ".join(partes) + ")")
            params.extend(params_rel)
    # 🔵 30/09: O ESCOPO -- *"pode ter abas de opção como Contato; Grupos"*.
    # É CHIP DE FILTRO, NÃO ABA, de propósito: a migração 027 criou uma aba
    # separada de grupo e a 028 desfez, e a decisão registrada logo acima é
    # "grupo e conversa direta na mesma lista, como no WhatsApp". Um chip
    # estreita quando se pede e não divide a lista por padrão -- uma aba
    # reabriria aquilo.
    if escopo == "grupos":
        condicoes.append("c.grupo_jid IS NOT NULL")
    elif escopo == "contatos":
        condicoes.append("c.grupo_jid IS NULL")

    # 🔵 13/11, PEDIDO DELE: *"um flag de 'ultima do cliente' e so vai exibir as
    # conversas em que a ultima mensagem foi do cliente e nao houve resposta
    # nossa"*.
    #
    # 🚨 E DA ABA "TODOS", E E AI QUE ELE TEM VALOR. Dele: *"em todos, mesmo que
    # tenham donos, podem nao estar respondendo"* -- o "Sem dono" responde outra
    # pergunta e NAO FOI TOCADO, por decisao dele no mesmo dia.
    #
    # 🔵 SO AS NAO ENCERRADAS, tambem decisao dele: sao 31 hoje. Sem o corte
    # seriam 207, e as 106 resolvidas a mais sao quase sempre um "obrigado"
    # depois do fim -- ninguem deve resposta a elas.
    if ultima_do_cliente:
        condicoes.append(f"c.estado <> 'resolvida' AND {_ULTIMA_FALA} = 'entrada'")

    # A JANELA DAS ENCERRADAS (13/11). ⚠️ So vale na lista parada: com busca
    # digitada, a varredura e a base inteira.
    # 🚨 O CAMINHO DE VOLTA É PARTE DO RECURSO. Esconder sem oferecer como ver
    # seria perder conversa de vista -- o chip "Encerradas antigas" manda
    # `todas_encerradas` e a janela sai do caminho.
    dias = dias_de_encerradas()
    if dias > 0 and not todas_encerradas and not busca.strip():
        condicoes.append(
            "(c.estado <> 'resolvida'"
            " OR c.ultima_atividade_em >= now() - make_interval(days => %s))")
        params.append(dias)

    onde_busca, params_busca = _condicao_busca(
        busca, em_nome=em_nome, em_mensagens=em_mensagens)
    if onde_busca:
        condicoes.append(onde_busca)
        params.extend(params_busca)
    # 🟡 25/09 (Plano 2): SÓ AS QUE TÊM NÃO LIDA, pela MESMA régua da bolinha
    # (`nl.tem`, o LATERAL de baixo). É o que o Notificador pergunta a cada 8 s
    # -- antes ele trazia a lista inteira (até 500) e contava na mão, e o que
    # passasse de 500 sumia calado. Sem parâmetro aqui: `nl` já usa os seus.
    if so_nao_lidas and visualizador_id:
        condicoes.append("nl.tem")

    # ---- a ordem ------------------------------------------------------------
    # 🚨 CONCLUÍDA VAI PARA O FIM DA FILA. A lista é a fila de quem espera, e
    # ordenar só por `ultima_atividade_em` punha a conversa concluída LOGO
    # APÓS a última mensagem do cliente no TOPO de "Sem dono" -- acima de quem
    # ainda espera resposta. Concluir não toca em `ultima_atividade_em` (nem
    # deve: esse campo mede atividade do cliente, não do atendente), então a
    # posição vinha da data da mensagem e não do desfecho.
    #
    # O usuário descreveu o comportamento esperado em 25/08: a conversa
    # concluída "volta a ficar sem dono, mas vai para o fim da fila".
    #
    # ⚠️ NA BUSCA, NÃO. Quem digita um termo está procurando UMA conversa, e
    # empurrar a concluída para depois de 300 abertas é escondê-la de quem
    # sabe que ela existe. Buscar é outra pergunta que listar.
    #
    # 🔵 NÃO LIDAS PRIMEIRO (decisão dele, 23/09): *"o que precisamos é que
    # seja ordenado por mensagens não lidas e depois ordem da mensagem mais
    # recente, pois acabam se perdendo"*. Medido antes: na aba Todas, para uma
    # atendente real, a 1ª da lista estava LIDA e a última não lida na posição
    # 98 de 100. A concluída continua no fim -- ela vem antes na chave.
    #
    # 🚨 ISTO TEM DE SER NO BANCO, NÃO NA TELA. A lista tem LIMITE; ordenar
    # depois dele deixaria de fora justamente a não lida antiga que caiu além
    # da centésima. Por isso `nao_lidas` saiu do SELECT para um LATERAL (`nl`):
    # o ORDER BY não enxerga apelido de coluna dentro de expressão.
    #
    # ⚠️ Sem visualizador, `nl.tem` é falso para todas e a ordem é a de antes.
    ordem = ("c.ultima_atividade_em DESC" if busca.strip()
             else "(c.estado = 'resolvida'), nl.tem DESC, "
                  "c.ultima_atividade_em DESC")

    # 🚨 ORDEM POSICIONAL: os %s do SELECT são os PRIMEIROS da query, então
    # entram na frente de tudo que o WHERE já empilhou. Errar isso não dá erro
    # de sintaxe -- dá resultado errado, que é pior.
    #
    # ⚠️ PASSARAM DE DOIS PARA QUATRO em 15/09, com a contagem de não lidas:
    # dois do `acompanho` e dois do `nao_lidas`, nessa ordem, que é a ordem em
    # que aparecem no texto do SELECT. Os quatro usam `visualizador_id`, NUNCA
    # `atendente_id` -- ver o comentário no topo da função.
    # 🔵 23/09: SEIS, não quatro -- os dois do LATERAL `nl` (a ordem por não
    # lida) entram depois dos quatro do SELECT e antes dos do WHERE.
    params = ([visualizador_id] * 6) + params
    params.append(limite)
    linhas = banco.varios(
        f"""
        SELECT c.id, c.estado, c.telefone_e164, c.contato_id, c.canal_id,
               c.tipo, c.grupo_jid, c.grupo_nome,
               c.ultima_atividade_em, c.criada_em, c.atendente_id,
               -- 🔵 15/12 (UX, item 12): 📏 516 respostas 404 de
               -- `/api/conversas/N/foto` numa semana. `sem_foto` = a foto de
               -- perfil deste número foi procurada nas últimas 24 h (a mesma
               -- validade do `foto.VALIDADE`) e a pessoa NÃO tem. A tela usa
               -- isso para nem pedir. Falso também quando nunca se procurou:
               -- aí a tela pede, como sempre pediu. ⚠️ Não leva parâmetro: a
               -- ordem posicional dos parâmetros desta consulta não muda.
               EXISTS (SELECT 1 FROM foto_perfil fp
                        WHERE fp.e164 = c.telefone_e164 AND fp.sem_foto
                          AND fp.buscada_em > now() - interval '1 day') AS sem_foto,
               -- 🔵 30/09: quando esta linha está ENCERRADA mas o mesmo grupo
               -- (ou número) tem outra conversa ABERTA, devolve o id dela --
               -- a tela marca a encerrada com um selo que leva à viva. Mesma
               -- comparação do índice `ux_conversa_aberta` e do `assumir`
               -- (`COALESCE(grupo_jid, telefone_e164)`), sem consulta nova na
               -- tela. Só para resolvida: na aberta não há "outra viva" a
               -- apontar. `NULL` quando não há -- a tela não mostra selo.
               CASE WHEN c.estado = 'resolvida' THEN (
                      SELECT v.id FROM conversa v
                       WHERE v.canal_id = c.canal_id
                         AND COALESCE(v.grupo_jid, v.telefone_e164)
                             = COALESCE(c.grupo_jid, c.telefone_e164)
                         AND v.estado <> 'resolvida'
                       LIMIT 1) END AS conversa_viva_id,
               -- ⚠️ A tela precisa separar "sou o dono" de "fui convidado":
               -- as duas aparecem na mesma lista, e só o dono responde por ela.
               CASE WHEN %s::bigint IS NULL THEN false
                    ELSE EXISTS (SELECT 1 FROM conversa_participante p2
                                  WHERE p2.conversa_id = c.id
                                    AND p2.atendente_id = %s::bigint
                                    AND p2.saiu_em IS NULL) END AS acompanho,
               ct.nome AS contato_nome,
               cl.nome AS cliente_nome,
               a.nome  AS atendente_nome,
               -- 🔵 23/09: o estado de quem responde (disponível, em pausa,
               -- fora do expediente) -- a bolinha da lista. O "não perturbe"
               -- saiu em 19/10 (068).
               -- 🔵 05/10: `estado_automatico` + `em_jornada` (anexado depois)
               -- deixam a tela escolher o rótulo do offline: "Ausente" dentro
               -- do turno, "fora do expediente" fora dele.
               a.estado AS atendente_estado,
               a.estado_automatico AS atendente_estado_auto,
               EXISTS (SELECT 1 FROM numero_bloqueado nb
                        WHERE nb.canal_id = c.canal_id
                          AND nb.telefone_e164 = c.telefone_e164
                          AND nb.desbloqueado_em IS NULL) AS bloqueado,
               t.nome  AS time_nome,
               ca.nome AS canal_nome,
               u.conteudo AS ultima_mensagem,
               u.direcao  AS ultima_direcao,
               c.nome_whatsapp,
               u.tipo     AS ultimo_tipo,
               (SELECT COUNT(*) FROM mensagem m2
                 WHERE m2.conversa_id = c.id AND m2.direcao = 'entrada') AS qtd_entrada,
               -- 🟢 Erika (15/09): quantas mensagens do CLIENTE esta pessoa
               -- ainda não viu. Espelha o `chat_membro.lido_ate` do chat
               -- interno, que já responde a mesma pergunta do outro lado.
               --
               -- 🚨 SÓ `direcao = 'entrada'`: o que nós mesmos mandamos nunca
               -- é "não lido". E sem linha em `conversa_leitura` o COALESCE
               -- vale 0, ou seja, tudo por ler -- que é o certo para a
               -- conversa que ninguém desta equipe abriu ainda.
               CASE WHEN %s::bigint IS NULL THEN 0 ELSE (
                    SELECT COUNT(*) FROM mensagem m3
                     WHERE m3.conversa_id = c.id
                       AND m3.direcao = 'entrada'
                       AND m3.id > COALESCE(
                             (SELECT lr.lido_ate FROM conversa_leitura lr
                               WHERE lr.conversa_id = c.id
                                 AND lr.atendente_id = %s::bigint), 0)
               ) END AS nao_lidas
          FROM conversa c
          LEFT JOIN contato ct ON ct.id = c.contato_id
          LEFT JOIN cliente cl ON cl.id = ct.cliente_id
          LEFT JOIN atendente a ON a.id = c.atendente_id
          LEFT JOIN time t ON t.id = c.time_id
          LEFT JOIN canal ca ON ca.id = c.canal_id
          LEFT JOIN LATERAL (
                -- 🚨 15/10: `evento IS NULL` -- o log de ações (Bloco 11) NÃO
                -- é a última mensagem da conversa. Sem isto, toda conversa
                -- passaria a mostrar "assumiu a conversa" na prévia, no lugar
                -- da última fala do cliente, na tela mais usada do painel.
                -- ⚠️ NOTA DE GENTE CONTINUA VALENDO: ela é informação ("fulano
                -- anotou X"); evento é contabilidade do sistema.
                SELECT conteudo, direcao, tipo FROM mensagem m
                 WHERE m.conversa_id = c.id AND m.evento IS NULL
                 ORDER BY m.criada_em DESC, m.id DESC LIMIT 1
          ) u ON true
          -- 🔵 23/09: SÓ PARA A ORDEM -- "tem não lida?", e não "quantas".
          -- O ORDER BY roda sobre TODAS as candidatas, antes do LIMIT; contar
          -- em cada uma levou a listagem de 25 para 117 ms (medido). O EXISTS
          -- para na primeira mensagem não lida, e a contagem exata continua
          -- no SELECT, onde só roda para as linhas que saem. A regra é a
          -- mesma da contagem: só `entrada`, acima do `lido_ate` da pessoa.
          -- (Nada de marcador de parâmetro em comentário SQL: o driver conta
          -- e desalinha a lista -- aconteceu aqui, 23/09.)
          LEFT JOIN LATERAL (
                SELECT CASE WHEN %s::bigint IS NULL THEN false ELSE EXISTS (
                    SELECT 1 FROM mensagem m4
                     WHERE m4.conversa_id = c.id
                       AND m4.direcao = 'entrada'
                       AND m4.id > COALESCE(
                             (SELECT lr.lido_ate FROM conversa_leitura lr
                               WHERE lr.conversa_id = c.id
                                 AND lr.atendente_id = %s::bigint), 0)
                ) END AS tem
          ) nl ON true
         WHERE {' AND '.join(condicoes)}
         ORDER BY {ordem}
         LIMIT %s
        """, tuple(params))

    # ⚠️ O TRECHO SÓ APARECE QUANDO O NOME NÃO EXPLICA O ACERTO. Buscar "iago"
    # e ver a linha da conversa do Iago trocar a prévia por um pedaço de
    # mensagem é ruído: o motivo do acerto já está à vista, no nome. O trecho
    # existe para o caso oposto -- a conversa que casou por algo invisível.
    alvo = [l["id"] for l in linhas if not _nome_explica(l, busca)]
    trechos = _trechos_achados(alvo, busca)
    for l in linhas:
        l["trecho"] = trechos.get(l["id"])
    # 🔵 05/10: quem dos donos está DENTRO do turno agora -- a tela usa isto
    # para o offline automático virar "Ausente" (inativo, mas em horário) em
    # vez de "fora do expediente". Uma consulta só para o conjunto exibido.
    from .operacao import em_jornada_agora
    donos = {l["atendente_id"] for l in linhas if l.get("atendente_id")}
    em_turno = em_jornada_agora(donos) if donos else set()
    for l in linhas:
        l["atendente_em_jornada"] = l.get("atendente_id") in em_turno
    return linhas


def conversa(conversa_id: int) -> dict | None:
    linha = banco.um(
        """SELECT c.*, ct.nome AS contato_nome, cl.nome AS cliente_nome,
                  cl.id AS cliente_id, a.nome AS atendente_nome,
                  a.estado AS atendente_estado,
                  a.estado_automatico AS atendente_estado_auto,
                  t.nome AS time_nome, ca.nome AS canal_nome
             FROM conversa c
             LEFT JOIN contato ct ON ct.id = c.contato_id
             LEFT JOIN cliente cl ON cl.id = ct.cliente_id
             LEFT JOIN atendente a ON a.id = c.atendente_id
             LEFT JOIN time t ON t.id = c.time_id
             LEFT JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha:
        return None
    # 🔵 05/10: dono dentro do turno agora -> a tela mostra "Ausente" em vez de
    # "fora do expediente" para o offline automático.
    from .operacao import em_jornada_agora
    linha["atendente_em_jornada"] = bool(
        linha.get("atendente_id") and em_jornada_agora([linha["atendente_id"]]))
    linha["mensagens"] = mensagens(conversa_id)
    # 🔵 23/09: o bloqueio feito pelo painel -- a tela trava o compositor e
    # oferece "Desbloquear" em vez de deixar escrever para quem não recebe.
    linha["bloqueio"] = bloqueio_ativo(conversa_id)
    # 🚨 "TRUNCADA" SAIU, E ISSO É A MUDANÇA DE FUNDO. Ela avisava que a
    # conversa passava do teto e que a busca não alcançava o resto -- um aviso
    # que existia porque não havia como buscar o resto. Agora há: a busca roda
    # no servidor e vê a conversa inteira, e o que a tela precisa saber é só
    # se ainda há mensagem ACIMA do topo, para oferecer "carregar anteriores".
    primeira = linha["mensagens"][0]["id"] if linha["mensagens"] else None
    linha["tem_anteriores"] = tem_anteriores(conversa_id, primeira)
    linha["janela"] = JANELA_ANTERIORES
    # Os dados da empresa, quando há vínculo. É o conteúdo do painel lateral:
    # o mesmo que se vê ao clicar no contato dentro do WhatsApp.
    linha["empresa"] = _empresa_da_conversa(linha)
    # ⚠️ Só quando NÃO há vínculo: com cliente identificado, mostrar o que o
    # Bitrix acha seria ruído -- e poderia contradizer o cadastro na cara do
    # atendente.
    # ⚠️ Pelo mesmo motivo dos candidatos: o selo do Bitrix serve para ACHAR a
    # empresa, então ele vale enquanto não há empresa -- não enquanto não há
    # contato. Com empresa vinculada ele sai, que era a regra original.
    linha["bitrix"] = (None if (linha["empresa"] and linha["empresa"].get("cliente"))
                       else bitrix.observacao(telefone_e164=linha["telefone_e164"]))
    # 🚨 Quem NÃO foi identificado precisa dizer por quê: "não é cliente" e
    # "o número responde por 8 cadastros" pedem ações diferentes de quem atende.
    #
    # 🚨 O CRITÉRIO É "SEM EMPRESA", NÃO "SEM CONTATO" (28/08). Desde que o
    # tipo pode ser marcado sem vincular empresa, marcar o tipo CRIA um contato
    # -- e com o critério antigo (`contato_id IS NULL`) os candidatos sumiriam
    # no instante em que a pessoa marcasse "cliente". Ela perderia justamente o
    # atalho que leva à empresa certa, como castigo por ter classificado.
    # Achado na validação, antes de escrever a tela.
    sem_empresa = not (linha["empresa"] and linha["empresa"].get("cliente"))
    if sem_empresa:
        candidatos = cadastro.por_telefone(linha["telefone_e164"])
        linha["candidatos"] = [{"id": c["id"], "nome": c["nome"]} for c in candidatos]
    else:
        linha["candidatos"] = []
    return linha


def empresas_do_telefone(conversa_id: int) -> dict:
    """Todas as empresas que este telefone alcança — o grupo da pessoa.

    🚨 Um telefone em vários cadastros NÃO é ambiguidade. Medido na base: são
    grupos empresariais com o mesmo responsável -- a pessoa é uma só, as
    empresas é que são várias. Por isso aqui não se escolhe uma vencedora:
    devolve-se todas, com CNPJ, para o atendente conferir.

    ⚠️ Empresa inativa não aparece: foram removidas da base em 10/08. Se
    voltar a existir, o campo `ativo` já vem junto para a tela marcar.
    """
    conversa_linha = banco.um(
        "SELECT telefone_e164 FROM conversa WHERE id = %s", (conversa_id,))
    if not conversa_linha:
        return {"empresas": []}

    return {"empresas": banco.varios(
        """SELECT DISTINCT cl.id, cl.nome, cl.nome_fantasia, cl.documento,
                  cl.ativo, ct.nome AS contato_nome, ct.id AS contato_id
             FROM contato_telefone tel
             JOIN contato ct ON ct.id = tel.contato_id
             JOIN cliente cl ON cl.id = ct.cliente_id
            WHERE tel.e164 = %s
            ORDER BY cl.nome""",
        (conversa_linha["telefone_e164"],))}


def contatos_da_empresa(conversa_id: int) -> dict:
    """Os outros contatos da empresa desta conversa (Bloco 6, 15/10).

    🔵 15/10: na ficha, poder ver os outros contatos da empresa vinculada e
    pular para a conversa de um deles.

    🚨 ROTA IRMÃ, NÃO `/api/clientes/{id}`. A consulta sai sob `ATD_1.2`
    porque é da CONVERSA; `/api/clientes/{id}` é `CAD_1.1`, que o perfil
    `atendimento` não tem desde 10/08 -- a gaveta tomaria 403. É o mesmo
    motivo de `buscar_empresa_para_vincular` existir.

    🚨 CADA TELEFONE É UMA LINHA, não cada contato: contato com dois números
    dá duas linhas, e contato SEM número nenhum aparece mesmo assim, com
    `e164` nulo. Esconder quem não tem número faria a lista afirmar "a empresa
    tem 3 contatos" onde ela tem 5 -- omissão também é tela que mente.

    ⚠️ `tem_whatsapp` tem TRÊS valores, e eles não se confundem: `true` é
    conferido e tem, `false` é conferido e NÃO tem, `None` é nunca conferido.
    O valor vai cru; quem decide o que mostrar é a tela.

    ⚠️ `motivo` existe para a tela não precisar adivinhar por que a lista veio
    vazia: número sem cadastro é diferente de empresa sem outro contato.
    """
    conversa = banco.um(
        "SELECT contato_id, telefone_e164 FROM conversa WHERE id = %s",
        (conversa_id,))
    if not conversa:
        return {"cliente": None, "contatos": [], "motivo": "conversa_inexistente"}
    if not conversa["contato_id"]:
        return {"cliente": None, "contatos": [], "motivo": "sem_cadastro"}

    pessoa = cadastro.contato(conversa["contato_id"])
    if not pessoa or not pessoa.get("cliente_id"):
        return {"cliente": None, "contatos": [], "motivo": "contato_sem_empresa"}

    empresa = cadastro.cliente(pessoa["cliente_id"])
    if not empresa:
        return {"cliente": None, "contatos": [], "motivo": "contato_sem_empresa"}

    atual = conversa["contato_id"]
    linhas = []
    for c in empresa.get("contatos") or []:
        base = {"contato_id": c["id"], "nome": c["nome"],
                "papeis": c.get("papeis") or [],
                "este_contato": c["id"] == atual}
        telefones = c.get("telefones") or []
        if not telefones:
            linhas.append({**base, "telefone_id": None, "e164": None,
                           "bruto": None, "principal": False,
                           "tem_whatsapp": None, "esta_conversa": False})
            continue
        for t in telefones:
            linhas.append({**base, "telefone_id": t["id"], "e164": t["e164"],
                           "bruto": t.get("bruto"),
                           "principal": bool(t.get("principal")),
                           "tem_whatsapp": t.get("tem_whatsapp"),
                           "esta_conversa": bool(conversa["telefone_e164"]
                                                 and t["e164"] == conversa["telefone_e164"])})

    # O contato DESTA conversa primeiro, depois por nome: quem abre o modal
    # está perguntando "quem mais existe além de quem eu estou atendendo".
    linhas.sort(key=lambda l: (not l["este_contato"], (l["nome"] or "").lower(),
                               not l["principal"], l["e164"] or ""))

    return {"cliente": {"id": empresa["id"], "nome": empresa["nome"],
                        "nome_fantasia": empresa.get("nome_fantasia"),
                        "ativo": empresa.get("ativo")},
            "contatos": linhas, "motivo": None}


def _empresa_da_conversa(conversa: dict) -> dict | None:
    """Os dados da empresa por trás desta conversa, ou None se não há vínculo.

    ⚠️ SÓ DADO DE EMPRESA. Veículo, contrato e fatura ficam de fora por decisão
    do usuário em 10/08 -- e quando faltar informação de empresa, ela entra
    pela planilha, não por endpoint novo. Manter o escopo aqui é o que impede
    a gaveta de virar um segundo sistema de consulta.
    """
    if not conversa.get("contato_id"):
        return None

    contato = cadastro.contato(conversa["contato_id"])
    if not contato:
        return None

    empresa = {"contato": contato, "cliente": None}
    if contato.get("cliente_id"):
        empresa["cliente"] = cadastro.cliente(contato["cliente_id"])
    return empresa


def _e_meu_atendimento(conversa_id: int, atendente_id: int) -> bool:
    """Esta pessoa é DONA ou PARTICIPANTE desta conversa -- o mesmo critério
    do filtro "minhas conversas" em `listar()` (mantido idêntico de propósito:
    são a mesma pergunta, em dois lugares diferentes).
    """
    linha = banco.um(
        """SELECT 1 FROM conversa c
            WHERE c.id = %s
              AND (c.atendente_id = %s
                   OR EXISTS (SELECT 1 FROM conversa_participante p
                               WHERE p.conversa_id = c.id
                                 AND p.atendente_id = %s
                                 AND p.saiu_em IS NULL))""",
        (conversa_id, atendente_id, atendente_id))
    return linha is not None


def marcar_lida(conversa_id: int, atendente_id: int | None) -> int:
    """Esta pessoa leu esta conversa até a última mensagem. 🟢 Erika, 15/09.

    🚨 ATÉ A ÚLTIMA QUE EXISTE AGORA, não "tudo". Se uma mensagem chegar entre
    a leitura e a gravação, ela fica como não lida -- que é o certo: a pessoa
    não a viu.

    ⚠️ Silenciosa quando não há atendente vinculado: ler conversa não exige
    vínculo (a régua de LER é a tela, não o vínculo), e estourar aqui
    quebraria a abertura da conversa por causa de um contador.

    🚨 SÓ CONTA PARA QUEM É DONO OU PARTICIPANTE (usuário, 16/09). Abrir uma
    conversa vindo de "Todas" ou "Sem dono" é ESPIAR a fila, não atender --
    e não pode consumir a bolinha de ninguém. Sem esta trava, qualquer pessoa
    passando o olho na fila geral marcava como lida a conversa de OUTRO
    atendente, que nunca chegou a ver a mensagem.
    """
    if not atendente_id or not _e_meu_atendimento(conversa_id, atendente_id):
        return 0
    linha = banco.um(
        "SELECT COALESCE(max(id), 0) AS ultima FROM mensagem "
        "WHERE conversa_id = %s", (conversa_id,))
    ultima = (linha or {}).get("ultima", 0)
    banco.executar(
        """INSERT INTO conversa_leitura (conversa_id, atendente_id, lido_ate)
           VALUES (%s, %s, %s)
           ON CONFLICT (conversa_id, atendente_id) DO UPDATE
              SET lido_ate = GREATEST(conversa_leitura.lido_ate, EXCLUDED.lido_ate),
                  atualizado_em = now()""",
        (conversa_id, atendente_id, ultima))
    return ultima


def vincular(conversa_id: int, cliente_id: int | None = None,
             contato_id: int | None = None, nome: str | None = None) -> dict:
    """Liga esta conversa a um cadastro, à mão, de dentro do atendimento.

    🚨 É AQUI QUE O CADASTRO SE CONSERTA PELO USO. Medido em 07/08: 483 dos 944
    clientes ativos (51%) estão fora do alcance por CADASTRO INCOMPLETO, não
    por recusarem WhatsApp. Cada vínculo feito aqui é um telefone que passa a
    existir -- no lugar onde a informação aparece, por quem está falando com a
    pessoa.

    O telefone é gravado com `origem_campo = 'atendimento'`, que o separa para
    sempre do que veio do sync. Sem essa marca não daria para saber, depois, o
    que o Harmonit trouxe e o que nós afirmamos.

    ⚠️ Vincular por CLIENTE quando ele tem exatamente um contato usa esse
    contato. Com nenhum ou vários, cria um contato novo com o nome do WhatsApp
    -- escolher entre vários seria chute, e é a mesma regra que o
    `_contato_do_numero` já segue do outro lado.
    """
    with banco.cursor() as cur:
        cur.execute("SELECT * FROM conversa WHERE id = %s", (conversa_id,))
        conversa_linha = cur.fetchone()
        if not conversa_linha:
            return {"ok": False, "motivo": "Conversa não encontrada."}

        alvo = contato_id
        criou_contato = False
        if alvo is None:
            if cliente_id is None:
                return {"ok": False, "motivo": "Informe o cliente ou o contato."}
            cur.execute(
                "SELECT id FROM contato WHERE cliente_id = %s AND ativo",
                (cliente_id,))
            existentes = cur.fetchall()
            if len(existentes) == 1:
                alvo = existentes[0]["id"]
            else:
                # 🚨 O NOME DIGITADO GANHA DO APELIDO DO WHATSAPP. Quem está
                # falando com a pessoa sabe o nome dela; o apelido é chute --
                # e às vezes é só um emoji (ver `_nome_para_cadastro`).
                nome_novo = (nome or "").strip() or _nome_para_cadastro(
                    conversa_linha.get("nome_whatsapp"),
                    conversa_linha["telefone_e164"])
                cur.execute(
                    """INSERT INTO contato (cliente_id, nome, origem, ativo)
                       VALUES (%s, %s, 'movizap', true) RETURNING id""",
                    (cliente_id, nome_novo))
                alvo = cur.fetchone()["id"]
                criou_contato = True

        cur.execute("SELECT id, cliente_id FROM contato WHERE id = %s", (alvo,))
        if not cur.fetchone():
            return {"ok": False, "motivo": "Contato não encontrado."}

        # O telefone passa a existir no cadastro. `ON CONFLICT` porque o número
        # pode já estar lá por outro caminho -- vincular duas vezes não é erro.
        cur.execute(
            """INSERT INTO contato_telefone
                   (contato_id, e164, bruto, origem_campo, tem_whatsapp,
                    verificado_em, principal)
               VALUES (%s, %s, %s, 'atendimento', true, now(), false)
               ON CONFLICT DO NOTHING""",
            (alvo, conversa_linha["telefone_e164"], conversa_linha["telefone_e164"]))

        cur.execute(
            "UPDATE conversa SET contato_id = %s, atualizada_em = now() WHERE id = %s",
            (alvo, conversa_id))

    log.info("conversa %s vinculada ao contato %s", conversa_id, alvo)
    # 🔵 15/09: o retorno passou a dizer O QUE foi vinculado, não só que deu
    # certo -- é isso que alimenta o journal de vínculos ("quem vincula o
    # quê"). Antes, quem chamasse a rota não tinha como registrar nada além
    # de um id solto.
    ficha = banco.um(
        """SELECT c.nome, c.cliente_id, cl.nome AS cliente_nome
             FROM contato c LEFT JOIN cliente cl ON cl.id = c.cliente_id
            WHERE c.id = %s""", (alvo,))
    return {
        "ok": True,
        "contato_id": alvo,
        "criou_contato": criou_contato,
        "telefone": conversa_linha["telefone_e164"],
        "contato_nome": (ficha or {}).get("nome"),
        "cliente_id": (ficha or {}).get("cliente_id"),
        "cliente_nome": (ficha or {}).get("cliente_nome"),
    }


def definir_tipo(conversa_id: int, relacao: str) -> dict:
    """Marca o que a pessoa é, de dentro da conversa, COM OU SEM empresa.

    🚨 PEDIDO DELE EM 28/08: *"o tipo… não precisa depender de empresa vinculada
    para ter o campo"*. Ele disse EMPRESA, não contato -- e o tipo mora em
    `contato.relacao`. Então o que faltava não era o campo: era o registro.

    ⚠️ SEM CONTATO, ESTE GESTO CRIA UM. `contato.cliente_id` é anulável no
    schema e `origem` já aceita 'movizap', mas medido em 28/08: **0 dos 1.756
    contatos existem sem empresa**. O caminho existe e nunca rodou -- por isso
    ele nasce aqui pela mesma porta que o `vincular()` já usa, e não por uma
    segunda invenção.

    🚨 NASCE COM O TIPO ESCOLHIDO, NUNCA COM O DEFAULT. `relacao` tem default
    `sem_identificacao` desde a migração 031 -- que é como o contato nasce, e
    não uma marcação de ninguém. Criar e depois atualizar deixaria uma janela
    em que o contato existe dizendo o que ninguém disse.

    ⚠️ O SYNC NÃO DESFAZ. Toda escrita do `sync.py` filtra `origem='harmonit'`
    (conferido em 28/08, incluindo `_inativar_sumidos` e o DELETE de telefone),
    então contato nascido aqui é intocável pela madrugada.

    🚨 MUDA A AUTOMAÇÃO NA HORA, e quem chama precisa poder dizer isso: sem
    contato, `automacao.chave_do_contato()` devolve `sem_cadastro`; com contato, devolve a
    `relacao`. A resposta traz `automacao_antes`/`automacao_depois` para a tela
    avisar em vez de deixar a pessoa descobrir pelo comportamento.
    """
    if relacao not in cadastro.RELACOES:
        return {"ok": False,
                "motivo": f"Tipo inválido. Vale um de: {', '.join(cadastro.RELACOES)}."}

    linha = banco.um(
        "SELECT id, contato_id, telefone_e164, nome_whatsapp, tipo "
        "FROM conversa WHERE id = %s", (conversa_id,))
    if not linha:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    # ⚠️ Grupo não tem tipo: são várias pessoas, e `contato` é UMA.
    if linha.get("tipo") == "grupo":
        return {"ok": False, "motivo": "Grupo não tem tipo de contato."}

    if linha["contato_id"]:
        resultado = cadastro.definir_relacao(linha["contato_id"], relacao)
        if resultado.get("ok"):
            resultado["criou_contato"] = False
            resultado["automacao_antes"] = automacao.chave_do_contato(linha["contato_id"])
            resultado["automacao_depois"] = relacao
        return resultado

    # 🚨 TRAVA DE IDENTIDADE (06/08), a que faltava aqui -- achada em 15/09
    # depois do número de teste (+5518998116168, ambíguo entre duas
    # identidades) ter virado contato exatamente por este caminho.
    # `vincular()` e o parser do webhook sempre checam `por_telefone` antes
    # de decidir dono; este `INSERT` nunca checou nada -- criava contato novo
    # cego, mesmo quando o telefone já respondia por outro cadastro.
    candidatos = cadastro.por_telefone(linha["telefone_e164"])
    if candidatos:
        return {
            "ok": False,
            "motivo": ("Este telefone já existe em outro cadastro. Vincule "
                       "a um dos candidatos em vez de marcar o tipo aqui."),
            "candidatos": [
                {"id": c["id"], "nome": c["nome"], "cliente_nome": c.get("cliente_nome")}
                for c in candidatos
            ],
        }

    nome = _nome_para_cadastro(linha.get("nome_whatsapp"), linha["telefone_e164"])
    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO contato (cliente_id, nome, relacao, origem, ativo)
               VALUES (NULL, %s, %s, 'movizap', true) RETURNING id""",
            (nome, relacao))
        contato_id = cur.fetchone()["id"]
        # Mesma gravação do `vincular()`: o telefone passa a existir no
        # cadastro, marcado para sempre como vindo do atendimento.
        cur.execute(
            """INSERT INTO contato_telefone
                   (contato_id, e164, bruto, origem_campo, tem_whatsapp,
                    verificado_em, principal)
               VALUES (%s, %s, %s, 'atendimento', true, now(), true)
               ON CONFLICT DO NOTHING""",
            (contato_id, linha["telefone_e164"], linha["telefone_e164"]))
        cur.execute(
            "UPDATE conversa SET contato_id = %s, atualizada_em = now() "
            "WHERE id = %s", (contato_id, conversa_id))

    log.info("conversa %s: tipo %s, contato %s criado no atendimento",
             conversa_id, relacao, contato_id)
    return {"ok": True, "id": contato_id, "nome": nome, "relacao": relacao,
            "criou_contato": True,
            "automacao_antes": "sem_cadastro", "automacao_depois": relacao}


def definir_nome_contato(conversa_id: int, nome: str) -> dict:
    """🔵 07/10: renomeia o contato DESTA conversa. A ficha só expõe o campo
    quando o tipo é Lead, mas a trava de existência vale para qualquer chamada:
    sem contato não há o que renomear, e grupo não tem contato único."""
    linha = banco.um(
        "SELECT id, contato_id, tipo FROM conversa WHERE id = %s", (conversa_id,))
    if not linha:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if linha.get("tipo") == "grupo":
        return {"ok": False, "motivo": "Grupo não tem contato para renomear."}
    if not linha["contato_id"]:
        return {"ok": False, "motivo": "Esta conversa não tem cadastro para renomear."}
    return cadastro.definir_nome(linha["contato_id"], nome)


def desvincular(conversa_id: int) -> dict:
    """Desfaz o vínculo da CONVERSA. Não apaga telefone do cadastro.

    ⚠️ De propósito: vincular errado é engano de tela e tem que ser barato de
    corrigir; apagar telefone é perder informação que alguém digitou. Quem quer
    tirar o número do cadastro faz isso no cadastro, olhando para ele.
    """
    # 🔵 15/09: LÊ O VÍNCULO ANTES DE DESFAZER. Sem isto o journal registraria
    # "fulano desvinculou a conversa 123" sem dizer DE QUEM ela era -- e a
    # pergunta que se faz depois é sempre essa.
    antes = banco.um(
        """SELECT c.contato_id, ct.nome AS contato_nome, cl.nome AS cliente_nome,
                  c.telefone_e164
             FROM conversa c
             LEFT JOIN contato ct ON ct.id = c.contato_id
             LEFT JOIN cliente cl ON cl.id = ct.cliente_id
            WHERE c.id = %s""", (conversa_id,))
    with banco.cursor() as cur:
        cur.execute(
            "UPDATE conversa SET contato_id = NULL, atualizada_em = now() "
            "WHERE id = %s RETURNING id", (conversa_id,))
        if not cur.fetchone():
            return {"ok": False, "motivo": "Conversa não encontrada."}
    return {
        "ok": True,
        "contato_id": (antes or {}).get("contato_id"),
        "contato_nome": (antes or {}).get("contato_nome"),
        "cliente_nome": (antes or {}).get("cliente_nome"),
        "telefone": (antes or {}).get("telefone_e164"),
    }


# 🚨 NÃO EXISTE MAIS TETO DE CONVERSA. Havia `TETO_MENSAGENS_NA_TELA = 1000`,
# e a conversa inteira vinha de uma vez. Em 25/08 a maior conversa da base
# chegou a **776 mensagens** -- 78% do teto, contra as 130 de quando o número
# foi escrito. Encostar no teto silenciaria mensagem antiga e faria a busca
# dizer "não encontrado" sobre o que existe.
#
# Decisão do usuário em 25/08: abre com as 60 mais recentes e sobe de 200 em
# 200, sem teto. Quem quiser o começo de uma conversa de 3.000 chega lá.
JANELA_INICIAL = 60
JANELA_ANTERIORES = 200


def _ids_do_historico(conversa_id: int) -> list[int]:
    """🔵 07/10: as conversas IRMÃS — mesmas do mesmo número (ou grupo) no mesmo
    canal. Transferir/reabrir cria uma conversa NOVA (o `garantir_conversa` só
    reaproveita a NÃO-resolvida), e o histórico antigo fica preso nas resolvidas.
    Para a conversa mostrar o fio inteiro, a janela de mensagens passa a abranger
    todas elas. Casa por `grupo_jid` quando é grupo, senão por `telefone_e164`."""
    base = banco.um(
        "SELECT canal_id, telefone_e164, grupo_jid FROM conversa WHERE id = %s",
        (conversa_id,))
    if not base:
        return [conversa_id]
    if base.get("grupo_jid"):
        irmas = banco.varios(
            "SELECT id FROM conversa WHERE canal_id = %s AND grupo_jid = %s",
            (base["canal_id"], base["grupo_jid"]))
    elif base.get("telefone_e164"):
        irmas = banco.varios(
            "SELECT id FROM conversa WHERE canal_id = %s AND telefone_e164 = %s",
            (base["canal_id"], base["telefone_e164"]))
    else:
        return [conversa_id]
    ids = [r["id"] for r in irmas]
    return ids or [conversa_id]


def mensagens(conversa_id: int, limite: int = JANELA_INICIAL,
              antes_de: int | None = None) -> list[dict]:
    """A janela de mensagens da conversa, da mais recente para trás.

    ⚠️ Ordenado pela hora do PROVEDOR, não pela de chegada: fora de ordem é
    normal no WhatsApp, e ordenar por chegada mostraria a conversa embaralhada.

    `antes_de` é o id da mensagem mais ANTIGA que a tela já tem: a próxima
    página é o que vem antes dela. Cursor, não `OFFSET` -- com offset, uma
    mensagem nova chegando entre dois cliques empurra tudo e a pessoa vê a
    mesma linha duas vezes, ou pula uma.

    🚨 O PAR (criada_em, id) É O CURSOR, não só a data. Duas mensagens podem
    ter o mesmo `criada_em` -- o WhatsApp entrega em lote --, e cortar só pela
    data perderia uma delas em silêncio.
    """
    # 🚨 O TETO CORTAVA PELO LADO ERRADO. `ORDER BY criada_em ASC LIMIT n`
    # devolve as n mensagens MAIS ANTIGAS -- numa conversa acima do teto, o
    # atendente veria o começo dela e nunca o que o cliente acabou de dizer,
    # com a tela rolando para o "fim" de um pedaço velho. Nenhuma conversa
    # passou do teto ainda (a maior tem 130), então isso nunca apareceu: é
    # defeito latente, e subir o teto sozinho não o corrigiria.
    # Pega-se as n mais RECENTES e reordena para exibir.
    linhas = banco.varios(
        """SELECT * FROM (
               SELECT m.id, m.conversa_id, m.direcao, m.autor, m.tipo, m.conteudo, m.entrega,
                      m.criada_em, m.id_externo, a.nome AS atendente_nome,
                      -- 🔵 23/09: o id de quem mandou -- a tela só oferece
                      -- editar e apagar na mensagem que é MINHA, e nome não
                      -- serve para isso (dois atendentes podem ter o mesmo).
                      m.atendente_id,
                      -- 🔵 15/10, Bloco 11: a marca de EVENTO. Sem ela a tela
                      -- desenharia o log como nota comum, com balão e com
                      -- botão de editar -- e evento não se edita.
                      m.evento,
                      -- 🔵 15/10, Bloco 12: quem teve esta NOTA na tela, e
                      -- quando. Subconsulta, e não JOIN: com JOIN, uma nota
                      -- vista por três pessoas viraria três linhas no fio.
                      -- Só para nota: mensagem do cliente não tem isto.
                      CASE WHEN m.tipo = 'nota' THEN (
                          SELECT json_agg(json_build_object(
                                     'atendente_id', v.atendente_id,
                                     'nome', av.nome, 'visto_em', v.visto_em)
                                 ORDER BY v.visto_em)
                            FROM nota_leitura v
                            JOIN atendente av ON av.id = v.atendente_id
                           WHERE v.mensagem_id = m.id)
                      END AS vistos,
                      -- Quem falou DENTRO do grupo. Nulo em conversa direta,
                      -- onde o remetente é a própria conversa.
                      m.remetente_jid, m.remetente_nome,
                      m.midia_id, md.mime AS midia_mime,
                      md.tamanho AS midia_tamanho,
                      md.nome_original AS midia_nome,
                      m.citada_id,
                      q.conteudo AS citada_conteudo, q.tipo AS citada_tipo,
                      q.autor    AS citada_autor,
                      -- ⚠️ CAMPO QUE A TELA DESENHA TEM DE VIR NA CONSULTA QUE
                      -- ELA PEDE. Foi a lição do `estrela` no e-mail: a tela
                      -- desenhava a partir de um campo que o SELECT não
                      -- trazia, a rota respondia 200, e nada acusava.
                      --
                      -- 🚨 AS REAÇÕES VÊM AGRUPADAS POR EMOJI, com quantas
                      -- pessoas e se NÓS estamos entre elas. Num grupo de
                      -- quinze, listar uma por uma encheria o balão; e sem o
                      -- `nosso`, o botão de reagir não saberia se está aceso.
                      -- ⚠️ Subconsulta, não JOIN: com `LEFT JOIN` a mesma
                      -- mensagem viria repetida uma vez por reação, e o
                      -- `LIMIT` de 60 passaria a contar reação como mensagem.
                      (SELECT json_agg(x ORDER BY x.n DESC, x.emoji)
                         FROM (SELECT emoji, count(*) AS n,
                                      bool_or(quem = 'nos') AS nosso
                                 FROM mensagem_reacao r
                                WHERE r.mensagem_id = m.id
                                GROUP BY emoji) x) AS reacoes,
                      -- A marca de editada e o texto de antes: a tela mostra
                      -- "editada" e deixa o original alcançável, em vez de
                      -- trocar o texto por baixo de quem já leu.
                      m.editada_em, m.conteudo_original,
                      -- Apagada pelo cliente: a tela diz que foi, e deixa o
                      -- texto atrás de um clique. O registro não se destrói.
                      m.apagada_em,
                      m.encaminhada_de
                 FROM mensagem m
                 LEFT JOIN atendente a ON a.id = m.atendente_id
                 LEFT JOIN midia md ON md.id = m.midia_id
                 LEFT JOIN mensagem q ON q.id = m.citada_id
                WHERE m.conversa_id = ANY(%s)
                  AND (%s::bigint IS NULL OR
                       (m.criada_em, m.id) <
                       (SELECT criada_em, id FROM mensagem WHERE id = %s))
                ORDER BY m.criada_em DESC, m.id DESC
                LIMIT %s
           ) recentes
           ORDER BY criada_em, id""",
        (_ids_do_historico(conversa_id), antes_de, antes_de, limite))

    for linha in linhas:
        # Lista no lugar de NULL: a tela não precisa saber que `json_agg` sem
        # acerto devolve `None`.
        linha["vistos"] = linha.get("vistos") or []
        # ⚠️ O QUE DISTINGUE "NINGUÉM VIU" DE "NÃO HAVIA REGISTRO" (Bloco 12).
        # Sem isto, toda nota anterior a 15/10 apareceria como não vista por
        # ninguém -- afirmação falsa sobre o passado, dita com cara de dado.
        linha["leitura_rastreada"] = bool(
            linha["tipo"] == "nota"
            and linha["criada_em"] >= LEITURA_DE_NOTA_DESDE)
    return linhas


def tem_anteriores(conversa_id: int, antes_de: int | None) -> bool:
    """Há mensagem antes da que a tela tem no topo?

    ⚠️ EXISTE PARA A TELA NÃO MENTIR NOS DOIS SENTIDOS: sem isto, ou ela
    mostra "carregar anteriores" numa conversa que já está inteira na tela, ou
    esconde o botão quando ainda há coisa para trás. `EXISTS` não conta a
    conversa inteira -- para na primeira linha.
    """
    if antes_de is None:
        return False
    return banco.um(
        """SELECT EXISTS (
             SELECT 1 FROM mensagem m
              WHERE m.conversa_id = ANY(%s)
                AND (m.criada_em, m.id) <
                    (SELECT criada_em, id FROM mensagem WHERE id = %s)
           ) AS tem""", (_ids_do_historico(conversa_id), antes_de))["tem"]


# ⚠️ TETO DOS ACERTOS, e ele é DECLARADO. Buscar "a" numa conversa de 776
# mensagens casa com quase tudo, e devolver tudo não ajuda ninguém a achar
# nada. O que não se pode é devolver o teto CALADO -- foi assim que o teto de
# 1.000 mensagens escondeu conversa antiga por semanas. A rota devolve
# `limitado`, e a tela diz que está vendo os primeiros.
TETO_ACHADOS_NA_CONVERSA = 200


def buscar_na_conversa(conversa_id: int, termo: str,
                       limite: int = TETO_ACHADOS_NA_CONVERSA) -> list[dict]:
    """Onde, dentro desta conversa, alguém disse isso.

    🚨 SUBIU PARA O SERVIDOR EM 25/08, JUNTO COM A PAGINAÇÃO. A busca rodava
    no navegador, sobre `aberta.mensagens` -- o que estava carregado. Enquanto
    a conversa inteira vinha de uma vez, isso era correto e rápido. No momento
    em que a tela passou a abrir com 60, a mesma busca passaria a responder
    "nada com esse termo" sobre mensagem que existe três telas acima.
    É por isso que paginação e busca são um item só, e não dois.

    ⚠️ Devolve a POSIÇÃO de cada acerto, não o texto: a tela já sabe desenhar
    o balão, e o que ela precisa é saber para onde rolar e quantos há.

    🚨 16/10: PROCURA NAS CONVERSAS IRMÃS TAMBÉM. Desde 07/10 a tela mostra o
    fio inteiro (`_ids_do_historico`), mas a busca olhava só a conversa
    aberta: a mensagem aparecia na tela e a busca respondia "nada". Agora as
    duas usam a MESMA lista de ids -- e o `irParaMensagem` da tela já carrega
    para trás atravessando as irmãs, então achar e rolar seguem juntos.
    """
    termo = (termo or "").strip()
    if not termo:
        return []
    return banco.varios(
        """SELECT id, criada_em FROM mensagem
            WHERE conversa_id = ANY(%s) AND conteudo ILIKE %s
            ORDER BY criada_em, id
            LIMIT %s""", (_ids_do_historico(conversa_id), f"%{termo}%", limite))


def assumir(conversa_id: int, atendente_id: int) -> dict:
    """🚨 ASSUMIR É ATÔMICO. O `WHERE atendente_id IS NULL` é a trava: dois
    atendentes clicando junto, um ganha e o outro é avisado de quem ficou.
    Sem isso, dois humanos respondem o mesmo cliente e ele vê a bagunça.

    Assumir uma conversa ENCERRADA a reabre (12/08). Antes disso, encerrar era
    uma porta só de ida: o `responder` recusa conversa resolvida e a tela
    escondia a barra inteira, então a conversa virava tela morta e o único
    jeito de voltar a falar era o cliente escrever primeiro.

    🚨 REABRIR ESBARRA NO `ux_conversa_aberta` — índice único em
    `(canal_id, COALESCE(grupo_jid, telefone_e164)) WHERE estado <> 'resolvida'`,
    que é o que faz o cliente que volta reabrir em vez de duplicar. Se ele já
    escreveu depois do encerramento, existe OUTRA conversa aberta com este
    número — ou com este GRUPO, que é o caso que a trava deixava passar até
    30/09 — e reabrir esta estouraria o índice. Nesse caso não se força:
    devolve qual é a conversa viva, porque é nela que a pessoa tem de falar.
    """
    # Caminho comum: conversa aberta e sem dono.
    linha = banco.um(
        """UPDATE conversa SET atendente_id = %s, estado = 'humano',
                               atualizada_em = now()
            WHERE id = %s AND atendente_id IS NULL AND estado <> 'resolvida'
            RETURNING id""", (atendente_id, conversa_id))
    if linha:
        # 🔵 15/10, Bloco 11: o log da ação.
        registrar_evento(conversa_id, "assumiu", "assumiu a conversa", atendente_id)
        return {"ok": True, "conversa_id": conversa_id, "reaberta": False}

    atual = banco.um(
        """SELECT c.id, c.estado, c.canal_id, c.telefone_e164, c.atendente_id,
                  c.grupo_jid, a.nome AS dono_nome
             FROM conversa c LEFT JOIN atendente a ON a.id = c.atendente_id
            WHERE c.id = %s""", (conversa_id,))
    if not atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}

    if atual["estado"] != "resolvida":
        return {"ok": False,
                "motivo": f"A conversa já foi assumida por "
                          f"{atual['dono_nome'] or 'outra pessoa'}."}

    # 🚨 A COMPARAÇÃO TEM DE SER A DO ÍNDICE, `COALESCE(grupo_jid,
    # telefone_e164)`. Comparar só `telefone_e164` deixava GRUPO de fora: em
    # grupo ele é NULL, `telefone_e164 = NULL` nunca é verdade, a trava passava
    # batido e o UPDATE abaixo estourava o índice com 500 na cara do atendente
    # (medido em 30/09 no "Suporte Movisat -> Weso", 4 conversas em risco).
    viva = banco.um(
        """SELECT id FROM conversa
            WHERE canal_id = %s
              AND COALESCE(grupo_jid, telefone_e164) = %s
              AND estado <> 'resolvida'
            LIMIT 1""",
        (atual["canal_id"], atual["grupo_jid"] or atual["telefone_e164"]))
    if viva:
        alvo = "Este grupo" if atual["grupo_jid"] else "Este número"
        return {"ok": False, "conversa_aberta_id": viva["id"],
                "motivo": f"{alvo} já tem uma conversa aberta "
                          f"(#{viva['id']}). É nela que a resposta chega."}

    # ⚠️ `resolvida_em` e `segundos_total` são métricas CONGELADAS no
    # fechamento. Deixá-las preenchidas numa conversa que voltou a andar faria
    # a ATD_5.1 listar como encerrada uma conversa aberta. Quem fecha de novo
    # recalcula as duas.
    #
    # 🚨 `resolvida_por` LIMPA JUNTO, pela MESMA razão. Ela é o que a tela
    # inicial conta em "concluídos por mim": conversa reaberta que continuasse
    # com o autor do fechamento seria contada como desfecho sem ter desfecho --
    # e o número subiria sozinho a cada reabrir/concluir do mesmo atendimento.
    reaberta = banco.um(
        """UPDATE conversa
              SET atendente_id = %s, estado = 'humano',
                  resolvida_em = NULL, segundos_total = NULL,
                  resolvida_por = NULL,
                  atualizada_em = now()
            WHERE id = %s AND estado = 'resolvida'
            RETURNING id""", (atendente_id, conversa_id))
    if not reaberta:
        return {"ok": False,
                "motivo": "Alguém mexeu nesta conversa agora. Recarregue."}

    log.info("conversa %s reaberta e assumida pelo atendente %s",
             conversa_id, atendente_id)
    registrar_evento(conversa_id, "assumiu",
                     "reabriu e assumiu a conversa", atendente_id)
    return {"ok": True, "conversa_id": conversa_id, "reaberta": True}


TETO_MENSAGEM = 4000


def _carimbo_ligado() -> bool:
    """🔵 05/10: a mensagem ao cliente leva o nome de quem responde, como
    carimbo (`*Nome:*` no topo). NASCE LIGADO, e só o owner muda (na Geral).
    Ausente no `config` = ligado."""
    r = banco.um("SELECT valor FROM config WHERE chave = %s", ("carimbo_nome_ligado",))
    return r is None or r["valor"] == "true"


def _com_carimbo(texto: str, atendente_id: int | None) -> str:
    """Prefixa `*Nome:*` quando o carimbo está ligado e há quem assine.
    O que VAI para o cliente leva o nome; o que GRAVAMOS fica sem ele -- o
    painel já mostra o autor de cada mensagem, repetir seria ruído."""
    if not (atendente_id and _carimbo_ligado()):
        return texto
    linha = banco.um("SELECT nome FROM atendente WHERE id = %s", (atendente_id,))
    nome = (linha or {}).get("nome")
    return f"*{nome}:*\n{texto}" if nome else texto


def responder(conversa_id: int, texto: str, atendente_id: int | None,
              citando_id: int | None = None, assumir: bool = True,
              mencionados: list[str] | None = None) -> dict:
    """Responde o cliente pelo WhatsApp e grava a mensagem.

    🚨 O NÚMERO VEM DA CONVERSA, NUNCA DO PARÂMETRO. Não é regra de política:
    é o desenho desta função -- ela responde uma conversa que já existe. Para
    falar com quem ainda não escreveu existe `iniciar_conversa`, que é o
    caminho do botão `+` (25/08).

    🚨 GRAVA COM O `key.id` QUE O WHATSAPP DEVOLVEU. O Evolution ecoa a nossa
    própria mensagem pelo webhook, com `fromMe: true` e o mesmo id; sem gravar
    o id agora, o eco viraria uma segunda mensagem igual na tela.

    ⚠️ ENVIA PRIMEIRO, GRAVA DEPOIS. O contrário registraria como enviada uma
    mensagem que o WhatsApp recusou -- e o atendente acharia que respondeu.
    """
    from . import evolution  # tardio: evolution não conhece conversas

    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "Mensagem vazia."}
    if len(texto) > TETO_MENSAGEM:
        return {"ok": False,
                "motivo": f"Mensagem passa de {TETO_MENSAGEM} caracteres."}

    conversa_atual = banco.um(
        """SELECT c.id, c.telefone_e164, c.estado, c.atendente_id, ca.instancia,
                  c.tipo, c.grupo_jid,
                  -- 🚨 O DESTINO DO ENVIO. Conversa direta vai para o
                  -- telefone; grupo vai para o JID. Os dois saem da CONVERSA:
                  -- responder é responder ESTA conversa. Falar com quem ainda
                  -- não escreveu é `iniciar_conversa`.
                  COALESCE(c.grupo_jid, c.telefone_e164) AS destino
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["estado"] == "resolvida":
        return {"ok": False,
                "motivo": "Conversa encerrada. Reabra ou espere o cliente escrever."}
    if not conversa_atual["instancia"]:
        return {"ok": False, "motivo": "O canal desta conversa não tem instância."}

    # 🚨 08/12: A TRAVA DE DISPARO (ver `trava_disparo`). ANTES de assumir:
    # envio barrado não pode tornar a atendente dona da conversa. E é AQUI, e
    # não na rota, porque o encaminhar e o `+` também passam por esta função.
    from . import trava_disparo
    barrado = trava_disparo.conferir(conversa_id, atendente_id, texto)
    if barrado:
        return {"ok": False, "motivo": barrado, "trava_disparo": True}

    # Quem responde assume. Sem isto, dois atendentes respondem o mesmo cliente
    # sem nunca aparecer dono na lista.
    #
    # 🚨 `assumir=False` EXISTE POR CAUSA DO ENCAMINHAR (achado na auditoria de
    # 25/08). Encaminhar uma mensagem para 5 conversas sem dono tornava quem
    # clicou DONO DAS CINCO, de uma vez, sem pedir nada -- e há 336 conversas
    # sem dono na base. Repassar não é atender.
    if assumir and conversa_atual["atendente_id"] is None and atendente_id:
        banco.executar(
            """UPDATE conversa SET atendente_id = %s, estado = 'humano',
                                   atualizada_em = now()
                WHERE id = %s AND atendente_id IS NULL""",
            (atendente_id, conversa_id))

    # ⚠️ CITAR MENSAGEM DE OUTRA CONVERSA NÃO EXISTE. A chave carrega o
    # `remoteJid` da conversa dela: citar de fora produziria uma citação que o
    # destinatário não consegue abrir. Recusa aqui, com motivo.
    chave_citada = None
    if citando_id:
        dona = banco.um("SELECT conversa_id FROM mensagem WHERE id = %s",
                        (citando_id,))
        if not dona or dona["conversa_id"] != conversa_id:
            return {"ok": False,
                    "motivo": "Só dá para citar mensagem desta conversa."}
        chave_citada = _chave_da_mensagem(citando_id)
        if not chave_citada:
            return {"ok": False,
                    "motivo": "Não dá para citar esta mensagem: nota interna "
                              "ou mensagem sem identificação no WhatsApp."}

    try:
        enviado = evolution.enviar_texto(
            conversa_atual["instancia"], conversa_atual["destino"],
            _com_carimbo(texto, atendente_id),
            citando=chave_citada,
            # 🚨 SO EM GRUPO. Fora dele o WhatsApp ignora `mentioned`, e mandar
            # assim mesmo seria prometer na tela o que o outro lado nao faz.
            mencionados=(mencionados
                         if mencionados and conversa_atual["tipo"] == "grupo"
                         else None))
    except evolution.ErroEvolution as e:
        log.warning("conversa %s: envio recusado pelo Evolution: %s", conversa_id, e)
        return {"ok": False, **motivo_do_envio(e)}

    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO mensagem
                   (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                    atendente_id, entrega, citada_id, criada_em)
               VALUES (%s, %s, 'saida', 'atendente', 'texto', %s, %s, 'enviada',
                       %s, now())
               ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
               RETURNING id""",
            (conversa_id, enviado["id_externo"], texto, atendente_id,
             citando_id))
        nova = cur.fetchone()
        cur.execute(
            """UPDATE conversa
                  SET ultima_atividade_em = now(), atualizada_em = now(),
                      primeira_resposta_em = COALESCE(primeira_resposta_em, now()),
                      segundos_ate_resposta = COALESCE(
                          segundos_ate_resposta,
                          EXTRACT(EPOCH FROM (now() - criada_em))::int)
                WHERE id = %s""", (conversa_id,))

    return {"ok": True, "conversa_id": conversa_id,
            "mensagem_id": nova["id"] if nova else None,
            "id_externo": enviado["id_externo"]}


# 🚨 25 MB É DECISÃO DO USUÁRIO (12/08), NÃO ESCOLHA MINHA. Eu tinha posto 16
# sozinho, e ele já tinha dito -- no dia anterior -- que limite, filtro e teto
# são decisão dele até prova em contrário. Mudar este número é pedir, nunca
# aplicar.
# 🔵 02/12: 25 -> 75 MB, *"mesmos limites do Movizap interno"*.
# ⚠️ Teto de ENVIO: quem decide se o WhatsApp aceita e o WhatsApp. Subir aqui
# so para de recusar antes de tentar.
TETO_ARQUIVO_MB = 75
TETO_ARQUIVO = TETO_ARQUIVO_MB * 1024 * 1024

# O vocabulário de `mensagem.tipo` a partir da família do MIME. É o NOSSO
# vocabulário, não o do Evolution -- os dois se parecem e não são iguais.
_TIPO_POR_FAMILIA = {"image": "imagem", "video": "video", "audio": "audio"}


def _chave_da_mensagem(mensagem_id: int) -> dict | None:
    """O trio `{remoteJid, fromMe, id}` que o WhatsApp usa para apontar uma
    mensagem — o que reagir e citar precisam.

    🚨 A CHAVE É RECONSTRUÍDA, NÃO GUARDADA. Guardamos `id_externo` e a
    conversa sabe o destino; `fromMe` é a nossa `direcao`. Guardar o trio
    inteiro seria copiar o que já está aqui -- e o princípio do modelo é que
    evento referencia, nunca copia.

    ⚠️ Sem `id_externo` não há chave. Acontece com mensagem antiga gravada
    antes de o envio existir, e com nota interna, que nunca foi ao WhatsApp.
    """
    linha = banco.um(
        """SELECT m.id_externo, m.direcao, m.tipo,
                  COALESCE(c.grupo_jid, c.telefone_e164) AS destino
             FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
            WHERE m.id = %s""", (mensagem_id,))
    if not linha or not linha["id_externo"] or linha["tipo"] == "nota":
        return None

    destino = linha["destino"] or ""
    jid = destino if destino.endswith("@g.us") else (
        "".join(ch for ch in destino if ch.isdigit()) + "@s.whatsapp.net")
    return {"remoteJid": jid,
            "fromMe": linha["direcao"] == "saida",
            "id": linha["id_externo"]}


def reagir(conversa_id: int, mensagem_id: int, emoji: str) -> dict:
    """Reage a uma mensagem com um emoji — a resposta de um clique.

    ⚠️ EMOJI VAZIO TIRA A REAÇÃO, e é assim que o WhatsApp desfaz: não existe
    "remover", existe reagir com nada. Por isso string vazia é caminho normal
    aqui, não erro.

    🚨 NOTA INTERNA NÃO RECEBE REAÇÃO. Ela nunca foi ao WhatsApp, então não há
    chave para apontar -- e reagir "só aqui" criaria um estado que o cliente
    nunca vê e que ninguém saberia explicar.
    """
    from . import evolution

    canal = banco.um(
        """SELECT ca.instancia FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not canal or not canal["instancia"]:
        return {"ok": False, "motivo": "O canal desta conversa não tem instância."}

    chave = _chave_da_mensagem(mensagem_id)
    if not chave:
        return {"ok": False,
                "motivo": "Esta mensagem não pode receber reação: nota interna "
                          "ou mensagem antiga, sem identificação no WhatsApp."}

    try:
        evolution.enviar_reacao(canal["instancia"], chave, emoji)
    except evolution.ErroEvolution as e:
        return {"ok": False, "motivo": f"O WhatsApp recusou a reação: {e}"}

    # 🚨 `quem = 'nos'`, a mesma chave que o eco do webhook vai usar. O
    # Evolution devolve a nossa própria reação como evento `fromMe`, e sem a
    # chave igual ela entraria DUAS vezes -- a nossa e a do eco -- e o balão
    # mostraria o mesmo emoji repetido.
    if emoji:
        banco.executar(
            """INSERT INTO mensagem_reacao (mensagem_id, quem, emoji)
               VALUES (%s, 'nos', %s)
               ON CONFLICT (mensagem_id, quem)
               DO UPDATE SET emoji = EXCLUDED.emoji, em = now()""",
            (mensagem_id, emoji[:16]))
    else:
        banco.executar(
            "DELETE FROM mensagem_reacao WHERE mensagem_id = %s AND quem = 'nos'",
            (mensagem_id,))
    return {"ok": True, "mensagem_id": mensagem_id, "reacao": emoji or None}


# ⚠️ Teto do áudio gravado no navegador. 16 MB é ~10 minutos de voz em
# `opus` -- muito além do que alguém grava para um cliente, e bem abaixo do
# teto de arquivo (25 MB), que é para documento.
TETO_AUDIO = 16 * 1024 * 1024


def confirma_saida(nome_grupo: str | None, digitado: str | None) -> bool:
    """🆕 09/12: a SEGUNDA confirmação de "Sair do grupo" -- o nome do grupo ou
    SAIR, sem diferença de maiúscula e espaço nas pontas."""
    d = (digitado or "").strip().casefold()
    return bool(d) and (d == "sair" or d == (nome_grupo or "").strip().casefold())


def saimos_do_grupo(conversa_id: int) -> bool:
    """🆕 09/12: o número da empresa saiu deste grupo pelo painel?

    ⚠️ Antes da migração 141 a coluna não existe: responde False em vez de
    derrubar todo envio (a trava de envio chama isto)."""
    try:
        linha = banco.um("SELECT saimos_do_grupo_em FROM conversa WHERE id = %s", (conversa_id,))
    except Exception:  # noqa: BLE001 -- coluna ainda não criada
        return False
    return bool(linha and linha["saimos_do_grupo_em"])


def sair_do_grupo(conversa_id: int, atendente_id: int | None, confirmacao: str) -> dict:
    """🆕 09/12, dele: *"Sair do grupo" ENTRA: só owner e admin; confirmação
    dupla*. Quem pode é conferido na ROTA; aqui: grupo, ainda dentro,
    confirmação certa, Evolution, marca e evento. Devolve `status` HTTP no erro.
    """
    from . import evolution
    try:
        c = banco.um(
            """SELECT c.tipo, c.grupo_jid, c.grupo_nome, c.saimos_do_grupo_em, ca.instancia
                 FROM conversa c JOIN canal ca ON ca.id = c.canal_id WHERE c.id = %s""",
            (conversa_id,))
    except Exception:  # noqa: BLE001
        return {"ok": False, "status": 503, "motivo": "A migração 141 ainda não foi aplicada."}
    if not c or c["tipo"] != "grupo" or not c["grupo_jid"]:
        return {"ok": False, "status": 409, "motivo": "Esta conversa não é um grupo."}
    if c["saimos_do_grupo_em"]:
        return {"ok": False, "status": 409, "motivo": "Já saímos deste grupo."}
    if not confirma_saida(c["grupo_nome"], confirmacao):
        return {"ok": False, "status": 422,
                "motivo": "Para confirmar, digite o nome do grupo ou SAIR."}
    try:
        evolution.sair_do_grupo(c["instancia"], c["grupo_jid"])
    except evolution.ErroEvolution as e:
        return {"ok": False, "status": 502, "motivo": f"O WhatsApp recusou: {e}"}
    banco.executar(
        """UPDATE conversa SET saimos_do_grupo_em = now(), saimos_do_grupo_por = %s,
                               atualizada_em = now() WHERE id = %s""",
        (atendente_id, conversa_id))
    # ⚠️ Tipo `saiu` (o banco só aceita os tipos já cadastrados); o texto diz
    # que foi o NÚMERO que saiu do grupo, e o autor fica gravado.
    registrar_evento(conversa_id, "saiu", "saiu do grupo do WhatsApp (o número da empresa "
                     "não está mais no grupo)", atendente_id)
    log.info("conversa %s: saímos do grupo %s (por %s)", conversa_id, c["grupo_jid"], atendente_id)
    # 🆕 09/12 (noite), dele: *"eu sai do grupo ... mas ele permanece
    # aparecendo"*. A saída marcava e registrava, mas a conversa ficava ABERTA
    # (estado `nova`) e seguia na lista. Agora conclui junto -- o número da
    # empresa não está mais no grupo, não há o que atender ali. `encerrar` não
    # envia nada ao cliente.
    fim = encerrar(conversa_id, atendente_id=atendente_id,
                   texto_evento="concluída: o número da empresa saiu do grupo")
    if not fim.get("ok") and "já foi concluído" not in (fim.get("motivo") or ""):
        log.warning("conversa %s: saímos do grupo, mas não concluiu: %s",
                    conversa_id, fim.get("motivo"))
    return {"ok": True}


def figurinhas_de(atendente_id: int | None) -> list[dict]:
    """🆕 09/12: a coleção da pessoa e o pacote da casa (quando houver)."""
    return banco.varios(
        """SELECT f.id, f.midia_id, f.pacote, (f.atendente_id IS NULL) AS da_casa, f.criada_em
             FROM figurinha f
            WHERE f.atendente_id = %s OR f.atendente_id IS NULL
            ORDER BY (f.atendente_id IS NULL), f.criada_em DESC""", (atendente_id,))


def salvar_figurinha(mensagem_id: int, atendente_id: int) -> dict:
    """🆕 09/12: "salvar figurinha recebida na minha coleção". Só figurinha
    com mídia; a mesma figurinha não entra duas vezes (chave = hash da mídia)."""
    m = banco.um(
        """SELECT m.tipo, m.midia_id, md.hash FROM mensagem m
             LEFT JOIN midia md ON md.id = m.midia_id WHERE m.id = %s""", (mensagem_id,))
    if not m or m["tipo"] != "figurinha" or not m["midia_id"]:
        return {"ok": False, "status": 422, "motivo": "Só dá para salvar figurinha."}
    chave = m["hash"] or f"midia-{m['midia_id']}"
    banco.executar(
        """INSERT INTO figurinha (atendente_id, midia_id, chave, origem_mensagem_id)
           VALUES (%s, %s, %s, %s)
           ON CONFLICT (atendente_id, chave) WHERE atendente_id IS NOT NULL DO NOTHING""",
        (atendente_id, m["midia_id"], chave, mensagem_id))
    linha = banco.um("SELECT id FROM figurinha WHERE atendente_id = %s AND chave = %s",
                     (atendente_id, chave))
    return {"ok": True, "id": linha["id"]}


def salvar_figurinha_do_chat(sala_id: int, mensagem_id: int, atendente_id: int) -> dict:
    """🆕 17/12, dele: *"quando clica na figurinha para salvar, não tem essa
    função"* (Chat interno, inclusive no celular). No chat a figurinha viaja
    como ARQUIVO de nome `figurinha.<ext>` (é assim que a tela a envia): só
    esse arquivo, de imagem, entra na coleção. Quem confere que a pessoa é da
    sala é a rota (`_minha_sala`). A mesma figurinha não entra duas vezes
    (chave = hash da mídia), como em `salvar_figurinha`."""
    m = banco.um(
        """SELECT c.midia_id, md.hash, md.mime, md.nome_original
             FROM chat_mensagem c
             LEFT JOIN midia md ON md.id = c.midia_id
            WHERE c.id = %s AND c.sala_id = %s""", (mensagem_id, sala_id))
    nome = ((m or {}).get("nome_original") or "").lower()
    mime = ((m or {}).get("mime") or "").lower()
    if not m or not m["midia_id"] or not nome.startswith("figurinha.") or not mime.startswith("image/"):
        return {"ok": False, "status": 422, "motivo": "Só dá para salvar figurinha."}
    chave = m["hash"] or f"midia-{m['midia_id']}"
    banco.executar(
        """INSERT INTO figurinha (atendente_id, midia_id, chave, origem_mensagem_id)
           VALUES (%s, %s, %s, NULL)
           ON CONFLICT (atendente_id, chave) WHERE atendente_id IS NOT NULL DO NOTHING""",
        (atendente_id, m["midia_id"], chave))
    linha = banco.um("SELECT id FROM figurinha WHERE atendente_id = %s AND chave = %s",
                     (atendente_id, chave))
    return {"ok": True, "id": linha["id"]}


def remover_figurinha(figurinha_id: int, atendente_id: int) -> bool:
    """Só da própria coleção; o pacote da casa não sai por aqui."""
    with banco.cursor() as cur:
        cur.execute("DELETE FROM figurinha WHERE id = %s AND atendente_id = %s",
                    (figurinha_id, atendente_id))
        return cur.rowcount > 0


def responder_com_figurinha(conversa_id: int, figurinha_id: int,
                            atendente_id: int | None) -> dict:
    """🆕 09/12: manda uma figurinha da coleção. Espelha `responder_com_arquivo`:
    destino sai da CONVERSA, passa pela TRAVA DE RITMO como qualquer envio
    (dele: "o envio CONTA na trava"), envia primeiro e grava depois com o
    `key.id`. A mídia é a mesma do disco (não se copia)."""
    from . import evolution, trava_disparo
    f = banco.um(
        """SELECT f.midia_id, md.caminho FROM figurinha f JOIN midia md ON md.id = f.midia_id
            WHERE f.id = %s AND (f.atendente_id = %s OR f.atendente_id IS NULL)""",
        (figurinha_id, atendente_id))
    if not f:
        return {"ok": False, "motivo": "Figurinha não encontrada na sua coleção."}
    c = banco.um(
        """SELECT c.estado, c.atendente_id, ca.instancia,
                  COALESCE(c.grupo_jid, c.telefone_e164) AS destino
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id WHERE c.id = %s""",
        (conversa_id,))
    if not c:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if c["estado"] == "resolvida":
        return {"ok": False, "motivo": "Conversa encerrada. Reabra ou espere o cliente escrever."}
    if not c["instancia"]:
        return {"ok": False, "motivo": "O canal desta conversa não tem instância."}
    if saimos_do_grupo(conversa_id):
        return {"ok": False, "motivo": "Saímos deste grupo: não dá mais para enviar."}
    barrado = trava_disparo.conferir(conversa_id, atendente_id, "")
    if barrado:
        return {"ok": False, "motivo": barrado, "trava_disparo": True}
    try:
        dados = Path(f["caminho"]).read_bytes()
    except OSError:
        return {"ok": False, "motivo": "O arquivo da figurinha não está mais no servidor."}
    if c["atendente_id"] is None and atendente_id:
        banco.executar(
            """UPDATE conversa SET atendente_id = %s, estado = 'humano', atualizada_em = now()
                WHERE id = %s AND atendente_id IS NULL""", (atendente_id, conversa_id))
    try:
        enviado = evolution.enviar_figurinha(c["instancia"], c["destino"],
                                             base64.b64encode(dados).decode("ascii"))
    except evolution.ErroEvolution as e:
        log.warning("conversa %s: figurinha recusada pelo Evolution: %s", conversa_id, e)
        return {"ok": False, "motivo": f"O WhatsApp recusou: {e}"}
    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO mensagem (conversa_id, id_externo, direcao, autor, tipo,
                                     atendente_id, entrega, midia_id, criada_em)
               VALUES (%s, %s, 'saida', 'atendente', 'figurinha', %s, 'enviada', %s, now())
               ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
               RETURNING id""",
            (conversa_id, enviado["id_externo"], atendente_id, f["midia_id"]))
        nova = cur.fetchone()
        cur.execute(
            """UPDATE conversa SET ultima_atividade_em = now(), atualizada_em = now(),
                      primeira_resposta_em = COALESCE(primeira_resposta_em, now())
                WHERE id = %s""", (conversa_id,))
    return {"ok": True, "mensagem_id": nova["id"] if nova else None,
            "id_externo": enviado["id_externo"]}


def _telefone_do_participante(p: dict) -> str | None:
    """O telefone REAL de um participante de grupo, ou None.

    🚨 09/12, MEDIDO: `telefone.normalizar("138712345678901@lid")` devolve
    `+138712345678901` -- um telefone INVENTADO a partir do `@lid`. Era assim
    que a lista do `@` mostrava número falso para quem só tinha lid (e podia
    casar com o contato errado). Aqui, `@lid` não vira telefone nunca.
    """
    jid = (p.get("jid") or "").strip()
    if not jid or "@lid" in jid:
        return None
    return tel.normalizar(jid)


def participantes_com_contato(conversa_id: int) -> list[dict]:
    """🆕 09/12, dele: *"ter acesso ao contato dos grupos"*. Quem está no grupo,
    com o contato cadastrado (se houver) e a conversa direta (se houver).

    Cada item: `nome`, `telefone` (E.164 ou None), `sem_numero`, `contato_id`,
    `conversa_id` (a direta mais recente com aquele telefone, no mesmo canal),
    `admin`. Consulta AO VIVO ao Evolution (a única fonte que liga lid a
    telefone), por isso só quando alguém abre o painel do grupo.
    """
    from . import evolution

    linha = banco.um(
        """SELECT c.tipo, c.grupo_jid, c.canal_id, ca.instancia
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha or linha["tipo"] != "grupo" or not linha["grupo_jid"]:
        return []
    participantes = evolution.participantes_do_grupo(linha["instancia"], linha["grupo_jid"])
    if not participantes:
        return []
    por_lid = {m["remetente_jid"]: m["remetente_nome"] for m in banco.varios(
        """SELECT DISTINCT ON (remetente_jid) remetente_jid, remetente_nome
             FROM mensagem
            WHERE conversa_id = %s AND remetente_jid IS NOT NULL
              AND remetente_nome IS NOT NULL
            ORDER BY remetente_jid, criada_em DESC""", (conversa_id,))}
    fones = [f for f in (_telefone_do_participante(p) for p in participantes) if f]
    contato, direta = {}, {}
    if fones:
        for c in banco.varios(
                """SELECT DISTINCT ON (t.e164) t.e164, ct.id, ct.nome
                     FROM contato_telefone t JOIN contato ct ON ct.id = t.contato_id
                    WHERE t.e164 = ANY(%s) AND ct.ativo
                    ORDER BY t.e164, t.principal DESC, ct.id""", (fones,)):
            contato[c["e164"]] = c
        for c in banco.varios(
                """SELECT DISTINCT ON (telefone_e164) telefone_e164, id
                     FROM conversa
                    WHERE telefone_e164 = ANY(%s) AND canal_id = %s
                      AND COALESCE(tipo, 'direta') <> 'grupo'
                    ORDER BY telefone_e164, (estado <> 'resolvida') DESC,
                             atualizada_em DESC NULLS LAST""",
                (fones, linha["canal_id"])):
            direta[c["telefone_e164"]] = c["id"]
    saida = []
    for p in participantes:
        e164 = _telefone_do_participante(p)
        ct = contato.get(e164) if e164 else None
        nome = ((ct or {}).get("nome") or por_lid.get(p.get("lid")) or p.get("nome")
                or e164 or "Participante sem número")
        saida.append({
            "nome": nome,
            "telefone": e164,
            "sem_numero": e164 is None,
            "contato_id": (ct or {}).get("id"),
            "conversa_id": direta.get(e164) if e164 else None,
            "admin": bool(p.get("admin")),
        })
    saida.sort(key=lambda x: (not x["admin"], x["sem_numero"], x["nome"].lower()))
    return saida


# 🆕 09/12: a família da mídia, a mesma régua da tela (`tipoDaMidia`).
_FAMILIA_MIME = {"image": "imagem", "video": "video", "audio": "audio"}


def anexos_da_conversa(conversa_id: int) -> list[dict]:
    """🆕 09/12, dele: *"fichas de anexos ... o hub de anexos; a partir dele,
    andar nas mídias, por tipo, para esquerda e direita"*.

    Toda mídia da conversa, na ordem em que aconteceu (data do WhatsApp), sem
    as mensagens apagadas. `tipo` segue a régua da tela: `documento` e `nota`
    viram a família do mime (um print mandado como documento é imagem).
    """
    linhas = banco.varios(
        """SELECT m.id AS mensagem_id, m.midia_id, m.tipo, m.direcao, m.autor,
                  m.conteudo, COALESCE(m.recebida_em, m.criada_em) AS quando,
                  md.mime, md.tamanho, md.nome_original
             FROM mensagem m JOIN midia md ON md.id = m.midia_id
            WHERE m.conversa_id = %s AND m.apagada_em IS NULL
            ORDER BY COALESCE(m.recebida_em, m.criada_em), m.id""", (conversa_id,))
    saida = []
    for x in linhas:
        tipo = x["tipo"]
        if tipo in ("nota", "documento"):
            tipo = _FAMILIA_MIME.get((x["mime"] or "").split("/")[0], "documento")
        saida.append({
            "mensagem_id": x["mensagem_id"], "midia_id": x["midia_id"], "tipo": tipo,
            "mime": x["mime"], "tamanho": x["tamanho"], "nome": x["nome_original"],
            "legenda": x["conteudo"] or None, "quando": x["quando"],
            "de": "nós" if x["direcao"] != "entrada" else "cliente",
            "interna": x["direcao"] == "interna",
        })
    return saida


def quem_da_para_chamar(conversa_id: int) -> list[dict]:
    """Os participantes do grupo, com o melhor nome que temos para cada um.

    🚨 TRES FONTES, NESTA ORDEM DE PREFERENCIA, e cada uma existe por um
    motivo medido:

      1. o nome do CADASTRO, casado pelo telefone -- e o nome que o atendente
         reconhece, porque e o mesmo que ele ve na ficha;
      2. o `remetente_nome` que ja gravamos, casado pelo `@lid` -- e como a
         pessoa aparece no balao dela nesta mesma conversa;
      3. o nome do perfil que o Evolution devolve.

    ⚠️ SEM NENHUM DOS TRES, entra o telefone. Nunca o `@lid`: `1387...@lid` nao
    diz nada a ninguem e escolher por ele seria escolher as cegas.

    🚨 O `@lid` E POR QUE ISTO PRECISA DO EVOLUTION. Desde que o WhatsApp
    passou a usar LID nos grupos, `mensagem.remetente_jid` guarda `...@lid` --
    medido em 27/08: TODOS os remetentes de grupo da base. So o Evolution liga
    esse lid ao telefone.
    """
    from . import evolution

    linha = banco.um(
        """SELECT c.tipo, c.grupo_jid, ca.instancia
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha or linha["tipo"] != "grupo" or not linha["grupo_jid"]:
        return []

    participantes = evolution.participantes_do_grupo(
        linha["instancia"], linha["grupo_jid"])
    if not participantes:
        return []

    # Como cada um ja apareceu nesta conversa (fonte 2).
    por_lid = {}
    for m in banco.varios(
        """SELECT DISTINCT ON (remetente_jid) remetente_jid, remetente_nome
             FROM mensagem
            WHERE conversa_id = %s AND remetente_jid IS NOT NULL
              AND remetente_nome IS NOT NULL
            ORDER BY remetente_jid, criada_em DESC""", (conversa_id,)):
        por_lid[m["remetente_jid"]] = m["remetente_nome"]

    # Como o cadastro conhece cada um (fonte 1).
    fones = [_telefone_do_participante(p) for p in participantes]
    fones = [f for f in fones if f]
    por_fone = {}
    if fones:
        for c in banco.varios(
            """SELECT t.e164, ct.nome
                 FROM contato_telefone t JOIN contato ct ON ct.id = t.contato_id
                WHERE t.e164 = ANY(%s)""", (fones,)):
            por_fone[c["e164"]] = c["nome"]

    saida = []
    for p in participantes:
        e164 = _telefone_do_participante(p)
        # 🚨 09/12: sem telefone de verdade, "sem número" -- nunca o lid e
        # nunca o `+<lid>` que o normalizador inventava (ver acima).
        nome = (por_fone.get(e164) or por_lid.get(p["lid"]) or p["nome"]
                or e164 or "Participante sem número")
        saida.append({"jid": p["jid"], "nome": nome, "admin": p["admin"]})
    saida.sort(key=lambda x: x["nome"].lower())
    return saida


def responder_com_audio(conversa_id: int, dados: bytes,
                        atendente_id: int | None) -> dict:
    """Manda um áudio gravado no navegador — mensagem de VOZ, não anexo.

    🚨 `sendWhatsAppAudio`, NÃO `sendMedia`. Pelo caminho de mídia o mesmo
    arquivo chega como anexo que o destinatário precisa baixar; pela rota de
    voz ele chega como mensagem de voz, com onda e tocar-seguido. São coisas
    diferentes na tela de quem recebe, e a diferença é o recurso inteiro.

    ⚠️ ENVIA PRIMEIRO, GRAVA DEPOIS -- igual a `responder`. O contrário
    registraria como enviado um áudio que o WhatsApp recusou.
    """
    from . import evolution

    if not dados:
        return {"ok": False, "motivo": "Áudio vazio."}
    if len(dados) > TETO_AUDIO:
        return {"ok": False,
                "motivo": f"Áudio maior que {TETO_AUDIO // (1024 * 1024)} MB."}

    conversa_atual = banco.um(
        """SELECT c.id, c.estado, c.atendente_id, ca.instancia,
                  COALESCE(c.grupo_jid, c.telefone_e164) AS destino
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["estado"] == "resolvida":
        return {"ok": False,
                "motivo": "Conversa concluída. Reabra para voltar a atender."}
    if not conversa_atual["instancia"]:
        return {"ok": False, "motivo": "O canal desta conversa não tem instância."}

    # 🚨 08/12: a trava de disparo vale para voz também -- ver `responder`.
    # Áudio não tem texto: só a regra de retomar conversa parada se aplica.
    from . import trava_disparo
    barrado = trava_disparo.conferir(conversa_id, atendente_id)
    if barrado:
        return {"ok": False, "motivo": barrado, "trava_disparo": True}

    if conversa_atual["atendente_id"] is None and atendente_id:
        banco.executar(
            """UPDATE conversa SET atendente_id = %s, estado = 'humano',
                                   atualizada_em = now()
                WHERE id = %s AND atendente_id IS NULL""",
            (atendente_id, conversa_id))

    try:
        enviado = evolution.enviar_audio(
            conversa_atual["instancia"], conversa_atual["destino"],
            base64.b64encode(dados).decode())
    except evolution.ErroEvolution as e:
        return {"ok": False, "motivo": f"O WhatsApp recusou o áudio: {e}"}

    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO mensagem
                   (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                    atendente_id, entrega, criada_em)
               VALUES (%s, %s, 'saida', 'atendente', 'audio', NULL, %s,
                       'enviada', now())
               ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
               RETURNING id""",
            (conversa_id, enviado["id_externo"], atendente_id))
        nova = cur.fetchone()
        cur.execute(
            """UPDATE conversa
                  SET ultima_atividade_em = now(), atualizada_em = now(),
                      primeira_resposta_em = COALESCE(primeira_resposta_em, now()),
                      segundos_ate_resposta = COALESCE(
                          segundos_ate_resposta,
                          EXTRACT(EPOCH FROM (now() - criada_em))::int)
                WHERE id = %s""", (conversa_id,))

    return {"ok": True, "conversa_id": conversa_id,
            "mensagem_id": nova["id"] if nova else None}


def encaminhar(mensagem_id: int, conversas_destino: list[int],
               atendente_id: int | None) -> dict:
    """Repassa uma mensagem para outras conversas.

    Decisão do usuário em 25/08: encaminhar entra, para todo tipo de mensagem,
    e a regra de "o painel não é caixa de disparo" cai junto.

    🚨 UM ERRO NÃO DERRUBA OS OUTROS. Cada destino é um envio; um falhar
    (número sem WhatsApp, conversa concluída) não pode fazer os outros não
    acontecerem. A resposta diz quantos foram e quantos não.

    ⚠️ MARCA A ORIGEM. `encaminhada_de` guarda de onde a frase veio: seis
    meses depois, ninguém sabe se aquilo foi escrito para o cliente ou
    repassado de outra conversa -- e a diferença importa quando alguém
    reclama do que foi dito.

    🚨 ARQUIVO VAI JUNTO DESDE 26/08. Até 25/08 encaminhar recusava mídia com
    o motivo escrito -- que era honesto, mas continuava sendo "não dá". O
    arquivo é relido do DISCO e reenviado pelo mesmo caminho de quem anexa na
    tela, com a legenda original.

    ⚠️ O TETO DE RECEBER É MAIOR QUE O DE ENVIAR (32 MB contra 25). Um arquivo
    que chegou pode não caber na saída, e isso vira falha COM MOTIVO em cada
    destino -- nunca um envio silencioso só da legenda, que deixaria o outro
    lado sem o anexo achando que recebeu tudo.

    ⚠️ O ARQUIVO NÃO É DUPLICADO NO DISCO. `midia.guardar` grava por SHA256 e
    só escreve se o caminho não existir: encaminhar para cinco conversas cria
    cinco linhas em `midia` (uma por conversa, que é o vínculo) e **um**
    arquivo.
    """
    origem = banco.um(
        """SELECT id, conteudo, tipo, midia_id FROM mensagem WHERE id = %s""",
        (mensagem_id,))
    if not origem:
        return {"ok": False, "motivo": "Mensagem não encontrada."}

    texto = (origem["conteudo"] or "").strip()
    anexo = None
    if origem["midia_id"]:
        anexo = midia_mod.arquivo(origem["midia_id"])
        if not anexo:
            # 🚨 A LINHA EXISTE E O ARQUIVO NÃO. Recusar com o motivo é o
            # certo: mandar só a legenda deixaria o outro lado sem o anexo
            # sem ninguém saber -- e o balão diria "encaminhada".
            return {"ok": False,
                    "motivo": "O arquivo desta mensagem não está mais no disco."}
    elif not texto:
        return {"ok": False, "motivo": "Esta mensagem não tem texto para repassar."}

    destinos = sorted({int(c) for c in (conversas_destino or []) if c})
    if not destinos:
        return {"ok": False, "motivo": "Escolha para onde encaminhar."}

    dados = Path(anexo["caminho"]).read_bytes() if anexo else None

    feitos, falhas = [], []
    for destino in destinos:
        # ⚠️ `assumir=False` NOS DOIS CAMINHOS: ver `responder`. Repassar não é
        # atender, e assumir cinco conversas num clique é efeito que ninguém
        # pediu -- achado na auditoria de 25/08.
        if anexo:
            r = responder_com_arquivo(
                destino, dados, anexo["mime"],
                midia_mod.nome_para_baixar(anexo), texto, atendente_id,
                assumir=False)
        else:
            r = responder(destino, texto, atendente_id, assumir=False)
        if r.get("ok"):
            feitos.append(destino)
            if r.get("mensagem_id"):
                banco.executar(
                    "UPDATE mensagem SET encaminhada_de = %s WHERE id = %s",
                    (mensagem_id, r["mensagem_id"]))
        else:
            falhas.append({"conversa_id": destino, "motivo": r.get("motivo")})

    log.info("mensagem %s encaminhada para %s conversa(s), %s falha(s)",
             mensagem_id, len(feitos), len(falhas))
    return {"ok": bool(feitos), "enviadas": len(feitos), "falhas": falhas,
            "motivo": None if feitos else "Nenhum destino recebeu."}


def gravar_saida_automatica(conversa_id: int, texto: str,
                            enviado: dict) -> int | None:
    """Grava uma mensagem que o SISTEMA mandou, não uma pessoa.

    🚨 `atendente_id` FICA NULO, E ISSO É A INFORMAÇÃO. Atribuir a saudação
    automática a alguém faria o histórico dizer que uma pessoa escreveu o que
    o sistema escreveu -- e o mini-CRM contaria tempo de resposta humana onde
    não houve humano.

    ⚠️ `autor = 'sistema'`, e o valor foi CONFERIDO no CHECK antes de escrever:
    o vocabulário é `cliente | ia | atendente | sistema` (migração 001). Eu ia
    gravar `'bot'`, que não existe lá e teria estourado CheckViolation no
    primeiro cliente real -- dentro do processamento do webhook.

    ⚠️ NÃO MEXE EM `primeira_resposta_em`. Automação não é resposta: se
    contasse, todo tempo de primeira resposta viraria zero no dia em que a
    saudação fosse ligada, e a métrica pareceria excelente justamente porque
    ninguém atendeu.
    """
    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO mensagem
                   (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                    entrega, criada_em)
               VALUES (%s, %s, 'saida', 'sistema', 'texto', %s, 'enviada', now())
               ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
               RETURNING id""",
            (conversa_id, enviado.get("id_externo"), texto))
        nova = cur.fetchone()
        cur.execute(
            """UPDATE conversa SET ultima_atividade_em = now(),
                                   atualizada_em = now()
                WHERE id = %s""", (conversa_id,))
    return nova["id"] if nova else None


def iniciar_conversa(canal_id: int, numero_digitado: str, texto: str,
                     atendente_id: int | None) -> dict:
    """Fala primeiro com um número que ainda não escreveu — o botão `+`.

    Pedido do usuário em 25/08: *"o foco do botão + seria enviar mensagem para
    um número que ainda não temos salvo... então o + já valida se tem whatsapp
    e envia a mensagem nova"*.

    A ordem importa e é esta:

      1. normaliza o número (as duas grafias do nono dígito);
      2. **pergunta ao WhatsApp se o número existe** -- antes de criar
         qualquer linha no banco;
      3. se já houver conversa ABERTA com este número neste canal, ABRE ELA;
      4. senão cria a conversa, já com dono;
      5. envia pelo caminho normal (`responder`), que grava, assume e trata o
         eco do webhook;
      6. identifica DEPOIS do envio.

    🚨 O PASSO 2 VEM ANTES DO 4 DE PROPÓSITO. Criar a conversa e só então
    descobrir que o número não tem WhatsApp deixaria uma conversa órfã na
    caixa de entrada, sem nenhuma mensagem, para sempre -- e alguém teria de
    limpar isso à mão. Nada é gravado enquanto não se sabe que dá para falar.

    🚨 NÃO SE INVENTA `false`. `evolution.tem_whatsapp` devolve `None` quando o
    Evolution não respondeu sobre aquele número, e `None` **não** é "não tem":
    é "não sei". Tratar os dois igual recusaria envio legítimo por uma falha
    de rede.

    ⚠️ O PASSO 3 EXISTE POR CAUSA DO BANCO. `ux_conversa_aberta` é único por
    (canal, número) enquanto a conversa não está resolvida: criar outra
    estouraria o índice no meio do envio, que é a pior hora para falhar. Abrir
    a que existe é também o que a pessoa quer -- a fala continua num lugar só.

    ⚠️ IDENTIFICAR DEPOIS, E SÓ QUANDO NÃO HÁ DÚVIDA. `garantir_conversa` já
    liga o contato quando o número responde por UM cadastro. Vários cadastros
    continuam como sugestão na gaveta, sem escolher: chutar de quem é produz
    ficha errada, que é pior que ficha nenhuma.
    """
    from . import evolution  # tardio: evolution não conhece conversas

    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "Escreva a mensagem antes de enviar."}

    analise = tel.analisar(numero_digitado)
    e164 = analise.e164 if analise else None
    if not e164:
        return {"ok": False,
                "motivo": "Não entendi este número. Use DDD + número, "
                          "como (18) 99811-6168."}

    canal = banco.um(
        "SELECT id, instancia, tipo FROM canal WHERE id = %s AND ativo",
        (canal_id,))
    if not canal or not canal["instancia"]:
        return {"ok": False, "motivo": "Canal inválido ou sem instância."}

    # 🚨 08/12: A TRAVA DE DISPARO ANTES DO PASSO 2. Perguntar ao WhatsApp se
    # dezenas de números existem, em sequência, é sinal de disparo tanto quanto
    # escrever para eles -- e barrar depois deixaria a conversa criada e vazia.
    # ⚠️ Se o número já tem conversa ABERTA neste canal, é ELA que se confere:
    # cliente que escreveu nas últimas 24 h não é alvo frio, mesmo pelo `+`.
    from . import trava_disparo
    ja_aberta = banco.um(
        """SELECT id FROM conversa
            WHERE canal_id = %s AND telefone_e164 = %s AND estado <> 'resolvida'""",
        (canal_id, e164))
    barrado = trava_disparo.conferir(ja_aberta["id"] if ja_aberta else None,
                                     atendente_id, texto)
    if barrado:
        return {"ok": False, "motivo": barrado, "trava_disparo": True}

    # ---- 2. o WhatsApp existe? ---------------------------------------------
    try:
        existe = evolution.tem_whatsapp(canal["instancia"], e164)
    except Exception as e:                                    # noqa: BLE001
        log.warning("nova conversa: falha ao consultar o WhatsApp de %s (%s)",
                    e164, e.__class__.__name__)
        return {"ok": False,
                "motivo": "Não consegui perguntar ao WhatsApp se este número "
                          "existe. Tente de novo em instantes."}

    if existe is False:
        return {"ok": False, "sem_whatsapp": True, "e164": e164,
                "motivo": "Este número não tem WhatsApp. Confira os dígitos e "
                          "teste por um celular antes de cadastrar."}
    if existe is None:
        return {"ok": False,
                "motivo": "O WhatsApp não respondeu sobre este número. Como "
                          "não dá para saber, não enviei."}

    # ---- 3 e 4. abrir a que existe, ou criar --------------------------------
    aberta = banco.um(
        """SELECT id FROM conversa
            WHERE canal_id = %s AND telefone_e164 = %s AND estado <> 'resolvida'""",
        (canal_id, e164))
    if aberta:
        conversa_id, nasceu = aberta["id"], False
    else:
        with banco.cursor() as cur:
            conversa_id = garantir_conversa(cur, canal_id, e164)
            if atendente_id:
                cur.execute(
                    """UPDATE conversa SET atendente_id = %s, estado = 'humano',
                                           atualizada_em = now()
                        WHERE id = %s AND atendente_id IS NULL""",
                    (atendente_id, conversa_id))
        nasceu = True

    # ---- 5. envia pelo caminho normal --------------------------------------
    enviado = responder(conversa_id, texto, atendente_id)
    if not enviado.get("ok"):
        # ⚠️ A conversa recém-criada NÃO é apagada aqui. Ela já existe, e o
        # que falhou foi o envio -- a pessoa vê a conversa aberta e tenta de
        # novo. Apagar deixaria a tela sem para onde voltar.
        return {"ok": False, "conversa_id": conversa_id,
                "motivo": enviado.get("motivo", "Não consegui enviar.")}

    # ---- 6. identificar depois ---------------------------------------------
    linha = banco.um(
        """SELECT c.contato_id, ct.nome AS contato_nome, cl.nome AS cliente_nome
             FROM conversa c
             LEFT JOIN contato ct ON ct.id = c.contato_id
             LEFT JOIN cliente cl ON cl.id = ct.cliente_id
            WHERE c.id = %s""", (conversa_id,))

    log.info("conversa %s iniciada pelo painel para %s (nova=%s)",
             conversa_id, e164, nasceu)
    return {"ok": True, "conversa_id": conversa_id, "nasceu": nasceu,
            "e164": e164,
            "identificada": bool(linha and linha["contato_id"]),
            "contato_nome": linha["contato_nome"] if linha else None,
            "cliente_nome": linha["cliente_nome"] if linha else None}


def responder_com_arquivo(conversa_id: int, dados: bytes, mime: str,
                          nome_arquivo: str, legenda: str,
                          atendente_id: int | None,
                          assumir: bool = True) -> dict:
    """Manda um arquivo para o cliente. Espelha `responder` em tudo que importa.

    🚨 `assumir=False` EXISTE POR CAUSA DO ENCAMINHAR, e a razão está medida:
    a auditoria de 25/08 achou que encaminhar tornava quem clicou **dono de
    até 5 conversas** de uma vez. Repassar não é atender. O texto já tinha
    este parâmetro; o arquivo não tinha, e sem ele encaminhar arquivo traria o
    defeito de volta pela outra porta.

    🚨 O NÚMERO VEM DA CONVERSA, NUNCA DO QUE FOI ENVIADO. Mesma razão de
    `responder`: esta função responde uma conversa que já existe.

    🚨 ENVIA PRIMEIRO, GRAVA DEPOIS. O contrário registraria como enviado um
    arquivo que o WhatsApp recusou -- e o atendente acharia que mandou.

    🚨 GRAVA COM O `key.id` QUE O WHATSAPP DEVOLVEU, pelo mesmo motivo do
    texto: o Evolution ecoa a nossa própria mensagem pelo webhook, e sem o id
    o eco vira um segundo balão igual.

    ⚠️ O ARQUIVO É GUARDADO NO DISCO como o que chega do cliente, e pelo mesmo
    caminho (`midia.guardar`). Sem isso o balão de saída ficaria sem o anexo:
    o eco do Evolution traz a mídia, mas a mensagem já existe pelo `id_externo`
    e o eco é ignorado -- então quem grava tem de ser este envio.
    """
    from . import evolution  # tardio: evolution não conhece conversas

    if not dados:
        return {"ok": False, "motivo": "Arquivo vazio."}
    if len(dados) > TETO_ARQUIVO:
        return {"ok": False,
                "motivo": f"O arquivo tem {len(dados) / 1024 / 1024:.1f} MB e o "
                          f"teto é {TETO_ARQUIVO_MB} MB."}
    legenda = (legenda or "").strip()
    if len(legenda) > TETO_MENSAGEM:
        return {"ok": False, "motivo": "Legenda longa demais."}

    conversa_atual = banco.um(
        """SELECT c.id, c.telefone_e164, c.estado, c.atendente_id, ca.instancia,
                  c.tipo, c.grupo_jid,
                  -- 🚨 O DESTINO DO ENVIO. Conversa direta vai para o
                  -- telefone; grupo vai para o JID. Os dois saem da CONVERSA:
                  -- responder é responder ESTA conversa. Falar com quem ainda
                  -- não escreveu é `iniciar_conversa`.
                  COALESCE(c.grupo_jid, c.telefone_e164) AS destino
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["estado"] == "resolvida":
        return {"ok": False,
                "motivo": "Conversa encerrada. Reabra ou espere o cliente escrever."}
    if not conversa_atual["instancia"]:
        return {"ok": False, "motivo": "O canal desta conversa não tem instância."}

    # 🚨 08/12: a trava de disparo vale para arquivo também -- ver `responder`.
    # A legenda é o texto que conta para a regra da mesma mensagem.
    from . import trava_disparo
    barrado = trava_disparo.conferir(conversa_id, atendente_id, legenda)
    if barrado:
        return {"ok": False, "motivo": barrado, "trava_disparo": True}

    # Quem responde assume, igual ao texto -- mas quem só repassa, não.
    if assumir and conversa_atual["atendente_id"] is None and atendente_id:
        banco.executar(
            """UPDATE conversa SET atendente_id = %s, estado = 'humano',
                                   atualizada_em = now()
                WHERE id = %s AND atendente_id IS NULL""",
            (atendente_id, conversa_id))

    tipo = evolution.tipo_de_midia(mime)
    # 🔵 25/09 (Plano 3, *"se não estiver assim hoje, já aproveite revisitar e
    # ajustar"*): ÁUDIO NÃO TEM LEGENDA NO WHATSAPP. O texto ia como
    # `caption`, o cliente não o via, e o painel o mostrava como enviado. Com
    # áudio, o texto sai numa mensagem própria, logo depois.
    texto_depois = ""
    if tipo == "audio" and legenda:
        texto_depois, legenda = legenda, ""
    try:
        # 🔵 05/10: a legenda da mídia leva o carimbo (não-áudio); no áudio o
        # nome vai no `texto_depois`, que passa pelo `responder` e é carimbado lá.
        enviado = evolution.enviar_midia(
            conversa_atual["instancia"], conversa_atual["destino"],
            base64.b64encode(dados).decode("ascii"), mime, nome_arquivo,
            legenda if tipo == "audio" else _com_carimbo(legenda, atendente_id))
    except evolution.ErroEvolution as e:
        log.warning("conversa %s: arquivo recusado pelo Evolution: %s",
                    conversa_id, e)
        return {"ok": False, "motivo": f"O WhatsApp recusou: {e}"}

    nosso = _TIPO_POR_FAMILIA.get((mime or "").split("/")[0], "documento")
    with banco.cursor() as cur:
        midia_id = midia_mod.guardar(cur, {
            "dados": dados, "mime": mime, "tipo": nosso,
            "nome_original": nome_arquivo,
        }, conversa_id=conversa_id)
        cur.execute(
            """INSERT INTO mensagem
                   (conversa_id, id_externo, direcao, autor, tipo, conteudo,
                    atendente_id, entrega, midia_id, criada_em)
               VALUES (%s, %s, 'saida', 'atendente', %s, %s, %s, 'enviada', %s, now())
               ON CONFLICT (id_externo) WHERE id_externo IS NOT NULL DO NOTHING
               RETURNING id""",
            (conversa_id, enviado["id_externo"], nosso,
             legenda or None, atendente_id, midia_id))
        nova = cur.fetchone()
        cur.execute(
            """UPDATE conversa
                  SET ultima_atividade_em = now(), atualizada_em = now(),
                      primeira_resposta_em = COALESCE(primeira_resposta_em, now()),
                      segundos_ate_resposta = COALESCE(
                          segundos_ate_resposta,
                          EXTRACT(EPOCH FROM (now() - criada_em))::int)
                WHERE id = %s""", (conversa_id,))

    resultado = {"ok": True, "conversa_id": conversa_id,
                 "mensagem_id": nova["id"] if nova else None,
                 "midia_id": midia_id,
                 "id_externo": enviado["id_externo"]}
    if texto_depois:
        # O áudio já foi: se o texto falhar, a resposta diz, e o áudio fica.
        r = responder(conversa_id, texto_depois, atendente_id, assumir=False)
        resultado["texto"] = r
        if not r.get("ok"):
            resultado["aviso"] = ("O áudio foi, mas o texto não: "
                                  f"{r.get('motivo') or 'o WhatsApp recusou'}")
    return resultado


def anotar_com_arquivo(conversa_id: int, dados: bytes, mime: str,
                       nome_arquivo: str, texto: str,
                       atendente_id: int | None) -> dict:
    """Nota interna COM arquivo anexado. Decisão do usuário em 12/08.

    🚨 O ARQUIVO NÃO SAI PARA O CLIENTE, e a garantia é estrutural: esta
    função não chama o `evolution` em lugar nenhum. É o mesmo contrato da nota
    de texto -- o CHECK do banco amarra `tipo = 'nota'` a `direcao = 'interna'`.

    ⚠️ Eu tinha bloqueado anexo em nota, com o argumento de que "prometeria um
    arquivo que o cliente nunca receberia". O argumento estava errado: anexar
    o print de um erro ou o PDF que o cliente mandou por outro canal é
    exatamente o que se quer guardar na conversa sem enviar nada.
    """
    if not dados:
        return {"ok": False, "motivo": "Arquivo vazio."}
    if len(dados) > TETO_ARQUIVO:
        return {"ok": False,
                "motivo": f"O arquivo tem {len(dados) / 1024 / 1024:.1f} MB e o "
                          f"teto é {TETO_ARQUIVO_MB} MB."}
    texto = (texto or "").strip()
    if len(texto) > TETO_MENSAGEM:
        return {"ok": False, "motivo": "Texto da nota longo demais."}
    if not banco.um("SELECT id FROM conversa WHERE id = %s", (conversa_id,)):
        return {"ok": False, "motivo": "Conversa não encontrada."}

    with banco.cursor() as cur:
        midia_id = midia_mod.guardar(cur, {
            "dados": dados, "mime": mime,
            "tipo": _TIPO_POR_FAMILIA.get((mime or "").split("/")[0], "documento"),
            "nome_original": nome_arquivo,
        }, conversa_id=conversa_id)
        cur.execute(
            """INSERT INTO mensagem
                   (conversa_id, direcao, autor, tipo, conteudo, atendente_id,
                    midia_id, criada_em)
               VALUES (%s, 'interna', 'atendente', 'nota', %s, %s, %s, now())
               RETURNING id""",
            (conversa_id, texto or None, atendente_id, midia_id))
        nova = cur.fetchone()
    return {"ok": True, "conversa_id": conversa_id,
            "mensagem_id": nova["id"], "midia_id": midia_id}


def quem_esta_na_conversa(conversa_id: int) -> list[dict]:
    """Quem, DO NOSSO LADO, está nesta conversa: o dono e os convidados ativos.

    🚨 É A MESMA RÉGUA DE `esta_na_conversa`, de propósito. Quem pode ser
    chamado por `@` numa nota é exatamente quem pode AGIR aqui -- duas listas
    com réguas diferentes acabariam oferecendo na tela gente que a rota recusa,
    e a pessoa descobriria isso depois de escrever a nota.

    ⚠️ SÓ ATENDENTE ATIVO. Quem saiu da empresa continua dono de conversa
    antiga; chamá-lo seria avisar quem nunca vai ler.
    """
    return banco.varios(
        """SELECT a.id, a.nome, (c.atendente_id = a.id) AS dono
             FROM conversa c
             JOIN atendente a
               ON a.id = c.atendente_id
                  OR a.id IN (SELECT p.atendente_id
                                FROM conversa_participante p
                               WHERE p.conversa_id = c.id
                                 AND p.saiu_em IS NULL)
            WHERE c.id = %s AND a.ativo
            ORDER BY dono DESC, a.nome""", (conversa_id,))


def _conferir_chamados(conversa_id: int, eu: int | None,
                       chamar: list[int] | None):
    """A lista limpa de quem a nota chama, ou a recusa com o motivo.

    🚨 CHAMAR QUEM NÃO ESTÁ NA CONVERSA É RECUSA, NUNCA REMENDO -- a mesma
    regra do chat interno. Aceitar e ignorar faria a pessoa achar que avisou
    alguem que nunca vai ver: é o "parâmetro aceito e ignorado", o defeito que
    este projeto mais cataloga.

    ⚠️ CHAMAR A SI MESMO SAI DA LISTA, sem recusar: não é erro de quem
    escreve, e o aviso para si mesmo não avisa nada (a sala direta consigo
    mesmo nem existe).
    """
    from . import chat

    if not chamar:
        return []
    pedidos = sorted({int(c) for c in chamar})
    if eu in pedidos:
        pedidos.remove(eu)
    if not pedidos:
        return []
    if len(pedidos) > chat.TETO_MENCOES:
        return {"ok": False,
                "motivo": f"Dá para chamar no máximo {chat.TETO_MENCOES} "
                          f"pessoas numa nota."}
    presentes = {p["id"]: p["nome"] for p in quem_esta_na_conversa(conversa_id)}
    fora = [p for p in pedidos if p not in presentes]
    if fora:
        nomes = banco.varios(
            "SELECT nome FROM atendente WHERE id = ANY(%s) ORDER BY nome",
            (fora,))
        quem = ", ".join(n["nome"] for n in nomes) or "alguem"
        return {"ok": False,
                "motivo": f"{quem} não está nesta conversa — convide primeiro, "
                          f"senão a pessoa recebe o aviso e não consegue agir."}
    return [{"id": p, "nome": presentes[p]} for p in pedidos]


def _titulo_da_conversa(conversa_id: int) -> str:
    """Como a conversa se chama no aviso: cadastro, grupo, nome do WhatsApp ou
    o telefone. O telefone é o fundo do poço, nunca o primeiro."""
    l = banco.um(
        """SELECT ct.nome AS contato, c.grupo_nome, c.nome_whatsapp,
                  c.telefone_e164
             FROM conversa c LEFT JOIN contato ct ON ct.id = c.contato_id
            WHERE c.id = %s""", (conversa_id,))
    if not l:
        return f"conversa {conversa_id}"
    return (l["contato"] or l["grupo_nome"] or l["nome_whatsapp"]
            or l["telefone_e164"] or f"conversa {conversa_id}")


TRECHO_NO_AVISO = 160


def _avisar_chamados(conversa_id: int, eu: int, texto: str,
                     chamados: list[dict]) -> tuple[list[dict], list[dict]]:
    """Manda o aviso de cada chamado pelo CHAT INTERNO, e devolve (feitos, falhos).

    🚨 NÃO HÁ TABELA NOVA, DE PROPÓSITO (21/10, pedido dele: *"tem um
    caminho mais pratico para os @ em chats?"*). A máquina de menção do chat
    interno já existe e já está validada: `chat_mencao`, a recusa de quem não
    é da sala, o contador SEPARADO de menção não lida e o selo no menu e na
    barra do celular. O aviso vai para onde a pessoa já olha.

    ⚠️ O PREÇO, DITO AQUI E NA DOC: a nota não guarda quem foi chamado -- o
    registro é a mensagem do chat. Apagada ela, o aviso se perde (a nota, não).

    ⚠️ FALHA NO AVISO NÃO DESFAZ A NOTA. A nota já está gravada quando isto
    roda, e perder o texto escrito para punir uma falha de aviso seria pior do
    que dizer que o aviso não saiu.
    """
    from . import chat

    titulo = _titulo_da_conversa(conversa_id)
    corte = texto[:TRECHO_NO_AVISO]
    trecho = corte + ("…" if len(texto) > TRECHO_NO_AVISO else "")
    feitos: list[dict] = []
    falhos: list[dict] = []
    for c in chamados:
        aviso = (f"@{c['nome']} chamei você numa nota da conversa com "
                 f"{titulo}:\n\n“{trecho}”\n\n/atendimento/{conversa_id}")
        try:
            sala = chat.abrir_direta(eu, c["id"])
            if not sala.get("ok"):
                falhos.append({**c, "motivo": sala.get("motivo") or "sala"})
                continue
            escrito = chat.escrever(sala["sala_id"], eu, aviso,
                                    mencionados=[c["id"]])
            if not escrito.get("ok"):
                falhos.append({**c, "motivo": escrito.get("motivo") or "chat"})
                continue
            feitos.append(c)
        except Exception as e:   # noqa: BLE001 -- aviso não derruba a nota
            log.warning("nota da conversa %s: aviso para %s falhou: %s",
                        conversa_id, c["id"], e)
            falhos.append({**c, "motivo": "não consegui avisar pelo chat agora"})
    return feitos, falhos


def anotar(conversa_id: int, texto: str, atendente_id: int | None,
           chamar: list[int] | None = None) -> dict:
    """Nota interna: fica na conversa e NUNCA vai para o cliente.

    ⚠️ O CHECK do banco amarra os dois campos: `tipo = 'nota'` só existe com
    `direcao = 'interna'`. É o banco impedindo que uma nota vaze como mensagem.

    🔵 21/10 -- `chamar` são IDS DE ATENDENTE escolhidos na lista do `@` da
    nota. Isto não tem nada a ver com o `mencionados` da resposta ao cliente,
    que é JID de WhatsApp e só vale em grupo: aqui a menção é de gente NOSSA, e
    o aviso sai pelo chat interno (`_avisar_chamados`).

    🚨 A CONFERÊNCIA VEM ANTES DO INSERT. Gravar a nota e só então descobrir
    que um dos chamados não está na conversa deixaria a nota escrita com a
    recusa na tela -- a pessoa reescreveria e a conversa ficaria com duas.
    """
    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "Nota vazia."}
    if not banco.um("SELECT id FROM conversa WHERE id = %s", (conversa_id,)):
        return {"ok": False, "motivo": "Conversa não encontrada."}

    chamados = _conferir_chamados(conversa_id, atendente_id, chamar)
    if isinstance(chamados, dict):
        return chamados

    linha = banco.um(
        """INSERT INTO mensagem
               (conversa_id, direcao, autor, tipo, conteudo, atendente_id, criada_em)
           VALUES (%s, 'interna', 'atendente', 'nota', %s, %s, now())
           RETURNING id""", (conversa_id, texto, atendente_id))

    feitos: list[dict] = []
    falhos: list[dict] = []
    if chamados and atendente_id:
        feitos, falhos = _avisar_chamados(conversa_id, atendente_id, texto,
                                          chamados)
    return {"ok": True, "conversa_id": conversa_id, "mensagem_id": linha["id"],
            "chamados": feitos, "avisos_falhos": falhos}


# ── Editar/apagar a própria nota interna (28/09) ─────────────────────────────
#
# 🔵 Demanda dele, 25/09: nota editável/apagável por quem escreveu, com
# "editada por X, em ..." e ícone da versão anterior.
#
# 🟡 Achado que simplificou o plano original: a nota já é uma linha de
# `mensagem` (tipo='nota'), e as colunas `editada_em`/`conteudo_original`
# (043) e `apagada_em` (045) já existem na tabela -- não são específicas de
# WhatsApp. Reaproveita o MESMO padrão de `editar_enviada`/`apagar_enviada`
# acima, sem migração nova e sem chamar o `evolution` (nota nunca sai daqui).
#
# ⚠️ SEM JANELA DE TEMPO -- decisão dele (28/09): é registro interno, baixo
# risco, e travar por tempo só atrapalharia corrigir uma nota antiga.

# ── EVENTO: o log de ações DENTRO da conversa (Bloco 11, 15/10) ─────────────
#
# 🔵 Pedido dele: *"log dentro da conversa interno apenas sobre ações de
# transfernecia, inserir pessoas, etc, pode ser em Nota interna do Movizap"*.
#
# 🚨 O EVENTO É UMA NOTA INTERNA COM UMA MARCA (`mensagem.evento`, migração
# 064), e não um `tipo` novo: o CHECK `ck_nota_e_interna` amarra
# `tipo = 'nota'` a `direcao = 'interna'` nos dois sentidos, e afrouxá-lo
# abriria a porta para uma nota vazar como mensagem de saída. Como nota, o
# evento aparece na conversa, no ponto do tempo certo, e nunca vai ao cliente.
#
# 🚨 `autor = 'sistema'`, e NÃO 'atendente': a frase foi escrita pelo sistema,
# em nome de quem agiu. Quem agiu vai em `atendente_id`, que é o que a tela usa
# para dizer o nome.
#
# 🚨 EVENTO NÃO SE EDITA NEM SE APAGA -- log que se reescreve não é log. A
# recusa mora em `_minha_nota`, o único caminho de editar e apagar nota. Sem
# ela o próprio autor passaria no teste "só quem escreveu pode editar", porque
# `atendente_id` é dele.
#
# ⚠️ FALHAR AQUI NÃO PODE DERRUBAR A AÇÃO. A transferência já aconteceu e está
# comitada quando o evento é gravado; se a gravação do log estourar, o certo é
# perder a LINHA DO LOG e registrar o erro, nunca desfazer o trabalho de quem
# clicou. É a razão de o `except` ser largo e de o evento ficar FORA da
# transação da ação.
#
# ⚠️ NADA RETROATIVO, decisão declarada: transferência, encerramento e convite
# dariam para reconstituir, mas vínculo e tipo NÃO TÊM HISTÓRICO -- e log pela
# metade, com data inventada para o que falta, engana mais que log que começa
# hoje. A tela diz desde quando registra.
_INSERT_EVENTO = """INSERT INTO mensagem
       (conversa_id, direcao, autor, tipo, conteudo, evento,
        atendente_id, criada_em)
   VALUES (%s, 'interna', 'sistema', 'nota', %s, %s, %s, now())
   RETURNING id"""


def registrar_evento(conversa_id: int, evento: str, texto: str,
                     atendente_id: int | None = None, cur=None) -> int | None:
    """Uma linha no log da conversa. Devolve o id da nota, ou None se falhou.

    `evento` tem de estar na lista do CHECK `ck_evento_conhecido` (migração
    064): valor novo exige migração, e é isso que impede o log de ganhar dois
    verbos diferentes para a mesma ação em dois lugares do código.

    🚨 **QUEM CHAMA DE DENTRO DE UM `with banco.cursor()` TEM DE PASSAR O
    `cur`.** Sem ele, esta função pede uma conexão NOVA e faz `INSERT INTO
    mensagem`, que precisa de trava na linha de `conversa` por causa da FK --
    trava que a transação ainda aberta do chamador já segura. Uma sessão espera
    a outra, que espera a primeira; o Postgres não vê deadlock (só há um
    esperando) e **espera para sempre**. Medido em 15/10 dentro de `sair()`,
    com `faulthandler`, depois de a suíte ficar pendurada.

    ⚠️ Não foi o pool: ele tem `max_size=8` e `timeout=10`, e falta de conexão
    daria erro em 10 s. Aumentar o pool não consertaria nada.

    ⚠️ COM `cur`, O LOG ENTRA NA TRANSAÇÃO DA AÇÃO, e um erro aqui abortaria
    essa transação inteira -- o `except` não desfaz o estado abortado no
    Postgres. Daí o SAVEPOINT: falha de log desfaz só o log, e a ação, que é o
    trabalho de quem clicou, continua valendo.
    """
    dados = (conversa_id, texto, evento, atendente_id)
    if cur is not None:
        try:
            cur.execute("SAVEPOINT evento_log")
            cur.execute(_INSERT_EVENTO, dados)
            return cur.fetchone()["id"]
        except Exception:
            log.exception("evento %r não gravado na conversa %s (na transação)",
                          evento, conversa_id)
            try:
                cur.execute("ROLLBACK TO SAVEPOINT evento_log")
            except Exception:
                log.exception("savepoint do evento não desfeito")
            return None
    try:
        return banco.um(_INSERT_EVENTO, dados)["id"]
    except Exception:
        log.exception("evento %r não gravado na conversa %s", evento, conversa_id)
        return None


# ── "VISTO POR": quem teve a nota interna na tela (Bloco 12, 15/10) ─────────
#
# 🔵 Pedido dele: *"um icone que ao clicar mostra que ja leu aquela nota, junto
# ao carimbo de data e hora, bem pequeno mesmo"*.
#
# 🚨 O RÓTULO É "VISTO POR", NUNCA "LEU", e isto não é preciosismo de palavra.
# O que o sistema sabe é que a nota ESTEVE NA TELA de alguém. Dizer "leu"
# transforma suposição em prova, e alguém vai cobrar com base nisso.
#
# 🚨 MARCA QUANDO A NOTA APARECE, não quando a conversa abre: abrir uma
# conversa de 200 mensagens e não rolar até o fim não é ver a nota de lá atrás.
# Quem decide que apareceu é a tela (ela é a única que sabe o que está visível);
# o backend só aceita ids de nota DESTA conversa.
#
# ⚠️ NOTA ANTERIOR A 15/10 NÃO TEM REGISTRO, e a tela diz isso em vez de
# "ninguém viu". O corte vai junto de cada nota, em `leitura_rastreada`, para a
# tela não precisar saber de data nenhuma.
LEITURA_DE_NOTA_DESDE = datetime(2026, 10, 15, tzinfo=timezone.utc)


def marcar_notas_vistas(conversa_id: int, mensagem_ids: list[int],
                        atendente_id: int | None) -> int:
    """Carimba "visto" nas notas que apareceram na tela desta pessoa.

    Devolve quantas linhas nasceram agora. Idempotente pela PK
    `(mensagem_id, atendente_id)`: a mesma nota reaparecendo na tela não muda
    a hora do primeiro "visto" -- e não deve, senão o carimbo passa a dizer
    "a última vez em que rolou por aqui".
    """
    if not atendente_id or not mensagem_ids:
        return 0
    ids = [int(i) for i in mensagem_ids][:200]
    linha = banco.um(
        """WITH alvo AS (
               SELECT id FROM mensagem
                WHERE id = ANY(%s) AND conversa_id = %s AND tipo = 'nota'
                  AND criada_em >= %s
           ), entrou AS (
               INSERT INTO nota_leitura (mensagem_id, atendente_id)
               SELECT id, %s FROM alvo
               ON CONFLICT DO NOTHING
               RETURNING 1
           )
           SELECT count(*) AS n FROM entrou""",
        (ids, conversa_id, LEITURA_DE_NOTA_DESDE, atendente_id))
    return linha["n"]


# ── AVISO DE NOTA INTERNA (28/10) ────────────────────────────────────────────
#
# 🔵 Pedido dele: *"verifique se as notas internas tbm estao gerando
# notificacoes como mensagens novas no movizap, se nao tiver - proponha para que
# sejam tbm"* -> medido: NÃO geravam. O selo da conversa conta só
# `direcao = 'entrada'`, e nota é `'interna'`; o `decidirToque` lê `nao_lidas`,
# que a nota nunca mexe. Existiam **310 notas** em 183 conversas, 7 autores, e
# **zero** avisos em toda a vida do recurso.
#
# 🚨 NÃO ENTRA NO SELO DO CLIENTE, e isso é a primeira decisão do desenho. Aquele
# número responde *"o cliente falou comigo"*; somar nota ali faria a tela dizer
# que o cliente falou quando foi um colega -- `M12`, tela que mente é defeito.
# Contador próprio, selo próprio, texto próprio no balão.
#
# 🚨 SÓ DAQUI PARA FRENTE -- ordem dele: *"somente daqui para frente, pode
# ajustar notific para notas"*. Sem este corte, as 310 notas que já existem
# virariam 310 avisos no primeiro ciclo de 8 s depois do deploy. É o mesmo
# remédio do `LEITURA_DE_NOTA_DESDE` (15/10), e por isso o nome rima.
NOTIFICA_NOTA_DESDE = datetime(2026, 10, 28, 19, 20, tzinfo=timezone.utc)


def notas_novas_para(atendente_id: int | None, limite: int = 200) -> list[dict]:
    """As notas internas que ESTA pessoa ainda não viu, por conversa.

    🚨 QUEM É AVISADO (a régua, nesta ordem de `OR`): o **dono** da conversa ·
    quem é **participante ativo** (foi convidado e não saiu) · quem **já
    escreveu nota** nesta conversa. Nunca o autor da própria nota.

    O terceiro caso não é enfeite: medido em 28/10, **207 das 310 notas estão em
    conversa SEM DONO**. Com a régua do dono sozinha, dois terços das notas
    seguiriam mudas. Com os três, **136 de 212** notas com autor conhecido
    teriam destinatário (204 avisos); as outras **76** são nota em conversa onde
    o autor é o único que já anotou e não há dono nem convidado -- e aí não há
    a quem avisar, o que é resposta, não falha.

    ⚠️ "NÃO VI" É A AUSÊNCIA DE LINHA EM `nota_leitura`, a tabela do "visto por"
    (Bloco 12, 15/10), que a tela já preenche sozinha ao rolar a nota na tela. É
    o que faz este contador não precisar de migração nenhuma -- igual ao `@`
    interno de 21/10.

    ⚠️ `evento IS NULL`: dos 840 registros `tipo = 'nota'`, **530 são o log de
    ações** (transferência, entrada, saída). Avisar isso encheria o selo de
    ruído sobre o que a própria pessoa acabou de fazer.

    Devolve uma linha por conversa: `{conversa_id, quantas, nome, autor,
    trecho, mensagem_ids}`.
    """
    if not atendente_id:
        return []
    return banco.varios(
        """WITH minhas AS (
               SELECT m.id, m.conversa_id, m.conteudo, m.criada_em,
                      a.nome AS autor
                 FROM mensagem m
                 JOIN conversa c ON c.id = m.conversa_id
                 LEFT JOIN atendente a ON a.id = m.atendente_id
                WHERE m.tipo = 'nota'
                  AND m.evento IS NULL
                  AND m.apagada_em IS NULL
                  AND m.criada_em >= %s
                  AND m.atendente_id IS NOT NULL
                  AND m.atendente_id <> %s
                  AND NOT EXISTS (SELECT 1 FROM nota_leitura v
                                   WHERE v.mensagem_id = m.id
                                     AND v.atendente_id = %s)
                  AND (
                      c.atendente_id = %s
                      OR EXISTS (SELECT 1 FROM conversa_participante p
                                  WHERE p.conversa_id = c.id
                                    AND p.atendente_id = %s
                                    AND p.saiu_em IS NULL)
                      OR EXISTS (SELECT 1 FROM mensagem m2
                                  WHERE m2.conversa_id = c.id
                                    AND m2.tipo = 'nota'
                                    AND m2.evento IS NULL
                                    AND m2.atendente_id = %s)
                  )
           )
           SELECT n.conversa_id,
                  count(*) AS quantas,
                  max(n.id) AS ultima_id,
                  (array_agg(n.id ORDER BY n.id))[1:50] AS mensagem_ids,
                  (array_agg(n.autor ORDER BY n.id DESC))[1] AS autor,
                  (array_agg(n.conteudo ORDER BY n.id DESC))[1] AS trecho,
                  COALESCE(ct.nome, c.nome_whatsapp, c.telefone_e164) AS nome
             FROM minhas n
             JOIN conversa c ON c.id = n.conversa_id
             LEFT JOIN contato ct ON ct.id = c.contato_id
            GROUP BY n.conversa_id, ct.nome, c.nome_whatsapp, c.telefone_e164
            ORDER BY max(n.criada_em) DESC
            LIMIT %s""",
        (NOTIFICA_NOTA_DESDE, atendente_id, atendente_id, atendente_id,
         atendente_id, atendente_id, limite))


def _minha_nota(conversa_id: int, mensagem_id: int, atendente_id: int | None):
    """(linha, motivo). A mensagem, se ela for uma nota MINHA."""
    m = banco.um(
        """SELECT id, conversa_id, tipo, conteudo, evento, atendente_id, apagada_em
             FROM mensagem WHERE id = %s""", (mensagem_id,))
    if not m or m["conversa_id"] != conversa_id:
        return None, "Nota não encontrada nesta conversa."
    if m["tipo"] != "nota":
        return None, "Só nota interna pode ser editada ou apagada por aqui."
    # 🚨 LOG QUE SE REESCREVE NÃO É LOG (Bloco 11, 15/10). A recusa tem de
    # estar aqui porque o `atendente_id` do evento é de quem AGIU -- sem esta
    # linha, essa pessoa passaria no teste "só quem escreveu pode editar".
    if m["evento"]:
        return None, "Isto é um registro de ação, e não se edita nem se apaga."
    if not atendente_id or m["atendente_id"] != atendente_id:
        return None, "Só quem escreveu a nota pode editá-la ou apagá-la."
    if m["apagada_em"]:
        return None, "Esta nota já foi apagada."
    return m, None


def editar_nota(conversa_id: int, mensagem_id: int, texto: str,
                atendente_id: int | None) -> dict:
    """Edita uma nota interna que eu mesmo escrevi. Sem janela de tempo."""
    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "O texto novo está vazio."}
    m, motivo = _minha_nota(conversa_id, mensagem_id, atendente_id)
    if not m:
        return {"ok": False, "motivo": motivo}
    if texto == (m["conteudo"] or "").strip():
        return {"ok": False, "motivo": "O texto não mudou."}
    banco.executar(
        """UPDATE mensagem
              SET conteudo_original = COALESCE(conteudo_original, conteudo),
                  conteudo = %s, editada_em = now()
            WHERE id = %s""", (texto, mensagem_id))
    log.info("nota %s editada pelo atendente %s", mensagem_id, atendente_id)
    return {"ok": True, "mensagem_id": mensagem_id}


def apagar_nota(conversa_id: int, mensagem_id: int,
                atendente_id: int | None) -> dict:
    """Apaga uma nota interna que eu mesmo escrevi. Sem janela de tempo."""
    m, motivo = _minha_nota(conversa_id, mensagem_id, atendente_id)
    if not m:
        return {"ok": False, "motivo": motivo}
    banco.executar(
        "UPDATE mensagem SET apagada_em = now() WHERE id = %s AND apagada_em IS NULL",
        (mensagem_id,))
    log.info("nota %s apagada pelo atendente %s", mensagem_id, atendente_id)
    return {"ok": True, "mensagem_id": mensagem_id}


def fila() -> list[dict]:
    """As conversas sem dono, agrupadas por time e ordenadas por ESPERA.

    🚨 O BALDE "SEM TRIAGEM" VEM PRIMEIRO, E NÃO É DETALHE DE TELA. Quem
    atribui time é a triagem, e a triagem é a IA — que está desligada. Se a
    fila só agrupasse por time, ela apareceria VAZIA enquanto gente real
    espera, porque `time_id` de todas é NULL. Fila que esconde quem espera é
    pior que fila nenhuma.

    ⚠️ Ordena por espera, não por chegada: quem esperou mais aparece primeiro.
    """
    linhas = banco.varios(
        """
        SELECT c.id, c.telefone_e164, c.estado, c.time_id, c.ultima_atividade_em,
               c.criada_em, t.nome AS time_nome, ct.nome AS contato_nome,
               EXTRACT(EPOCH FROM (now() - c.ultima_atividade_em))::bigint AS espera_seg
          FROM conversa c
          LEFT JOIN time t ON t.id = c.time_id
          LEFT JOIN contato ct ON ct.id = c.contato_id
         WHERE c.atendente_id IS NULL AND c.estado <> 'resolvida'
         ORDER BY c.ultima_atividade_em
        """)

    grupos: dict = {}
    for linha in linhas:
        chave = linha["time_id"]
        if chave not in grupos:
            grupos[chave] = {
                "time_id": chave,
                "time_nome": linha["time_nome"],
                "sem_triagem": chave is None,
                "esperando": 0,
                "espera_maior_seg": 0,
                "conversas": [],
            }
        grupo = grupos[chave]
        grupo["esperando"] += 1
        grupo["espera_maior_seg"] = max(grupo["espera_maior_seg"],
                                        linha["espera_seg"] or 0)
        grupo["conversas"].append(linha)

    # Times ativos sem ninguém esperando também aparecem: "0" é informação.
    for t in banco.varios("SELECT id, nome FROM time WHERE ativo ORDER BY nome"):
        grupos.setdefault(t["id"], {
            "time_id": t["id"], "time_nome": t["nome"], "sem_triagem": False,
            "esperando": 0, "espera_maior_seg": 0, "conversas": [],
        })

    return sorted(grupos.values(),
                  key=lambda g: (not g["sem_triagem"], -g["espera_maior_seg"]))


# 🚨 `transferencia.motivo` tem CHECK no banco: é VOCABULÁRIO FECHADO, não
# texto livre. Descobri em 07/08 gravando "motivo de teste" e levando
# CheckViolation. O texto que a pessoa escreve vai no `resumo` -- que é onde o
# doc manda o resumo da transferência ir, de qualquer forma.
MOTIVOS = ("manual", "inatividade", "ia_triagem", "sem_time")

# A frase é dele (24/09) e mora em `presenca`; repetida aqui por nome para a
# tela e a API dizerem exatamente a mesma coisa.
from .presenca import MENSAGEM_OFFLINE  # noqa: E402


def _recebe_transferencia(cur, atendente_id: int) -> bool:
    """O owner assume qualquer conversa, mas ninguém transfere PARA ele.

    ⚠️ A tela já não o oferece, mas a API é pública -- e foi assim que o painel
    de demandas apagou dados em 07/08: a tela nunca fazia aquilo, a rota fazia.
    """
    cur.execute("SELECT transferivel FROM atendente WHERE id = %s", (atendente_id,))
    linha = cur.fetchone()
    return bool(linha and linha["transferivel"])


def texto_da_nota_de_transferencia(destino: str | None, resumo: str) -> str:
    """O texto da nota que a transferência deixa na conversa (23/09).

    ⚠️ A migração 049 escreve o MESMO formato para o resumo que já estava
    gravado -- se um mudar, o outro precisa mudar junto.
    """
    return f"Transferida para {destino or 'a fila'}. Resumo: {resumo}"


def transferir(conversa_id: int, time_id: int | None,
               para_atendente_id: int | None, motivo: str = "manual",
               de_atendente_id: int | None = None,
               texto_resumo: str | None = None,
               so_se_sem_dono: bool = False) -> dict:
    """Manda a conversa para um time ou uma pessoa, deixando rastro.

    🚨 `so_se_sem_dono` (24/09) É A TRAVA DA DISTRIBUIÇÃO AUTOMÁTICA. Sem ela, o
    laço que distribui a fila podia sobrescrever quem ASSUMIU a conversa no
    mesmo segundo -- o UPDATE não olhava o dono atual. Com ela, a condição vai
    no próprio UPDATE: se alguém chegou antes, nada muda e nada é registrado.

    🚨 Enquanto a IA não existe, ISTO É A TRIAGEM: um humano decide o destino
    lendo a conversa. Quando a IA entrar, ela chama o mesmo caminho — e a
    tabela `transferencia` já vai ter o histórico das duas eras.

    ⚠️ Transferir para TIME tira o dono de propósito: a conversa volta a ser
    responsabilidade coletiva e reaparece na fila daquele time. Transferir
    para PESSOA já entrega com dono.
    """
    atual = banco.um("SELECT id, atendente_id FROM conversa WHERE id = %s", (conversa_id,))
    if not atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if not time_id and not para_atendente_id:
        return {"ok": False, "motivo": "Escolha um time ou uma pessoa."}
    if time_id and not banco.um("SELECT id FROM time WHERE id = %s AND ativo", (time_id,)):
        return {"ok": False, "motivo": "Time inexistente ou inativo."}
    if motivo not in MOTIVOS:
        return {"ok": False,
                "motivo": f"Motivo inválido. Vale: {', '.join(MOTIVOS)}."}

    with banco.cursor() as cur:
        # 🚨 Ninguém transfere PARA o owner. A tela já não o oferece, mas a API
        # é pública -- e foi por confiar na tela que o painel de demandas
        # apagou dados em 07/08.
        if para_atendente_id and not _recebe_transferencia(cur, para_atendente_id):
            return {"ok": False,
                    "motivo": "Esta pessoa não recebe transferência."}
        # 🔵 24/09: *"Não é possivel receber conversa se estiver offline, ao
        # transferir, no painel, aparece informação para o atendente 'O
        # atendente escolhido está offline e não poderá continuar o
        # atendimento'"*. A frase é a dele, e a trava é AQUI -- a tela avisa,
        # mas a API é pública. Afastado (férias) conta como offline.
        if para_atendente_id:
            cur.execute("SELECT estado, afastamento_motivo FROM atendente "
                        "WHERE id = %s", (para_atendente_id,))
            destino = cur.fetchone() or {}
            if destino.get("estado") == "offline" or destino.get("afastamento_motivo"):
                return {"ok": False, "motivo": MENSAGEM_OFFLINE}
        cur.execute(
            """UPDATE conversa
                  SET time_id = COALESCE(%s, time_id),
                      atendente_id = %s,
                      estado = %s,
                      qtd_transferencias = qtd_transferencias + 1,
                      atualizada_em = now()
                WHERE id = %s AND (NOT %s OR atendente_id IS NULL)""",
            (time_id, para_atendente_id,
             "humano" if para_atendente_id else "fila", conversa_id,
             so_se_sem_dono))
        if cur.rowcount == 0:
            return {"ok": False, "motivo": "A conversa já tem dono."}
        cur.execute(
            """INSERT INTO transferencia
                   (conversa_id, de_atendente_id, para_atendente_id, para_time_id,
                    motivo, resumo)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (conversa_id, de_atendente_id or atual["atendente_id"],
             para_atendente_id, time_id, motivo, texto_resumo))
        # 🔵 O RESUMO VIRA NOTA INTERNA (23/09). A tela promete *"Resumo para
        # quem vai receber — quem assume não deve precisar ler tudo de novo"*,
        # e até aqui o texto ia para `transferencia.resumo` e NINGUÉM o lia de
        # volta: nenhuma consulta, nenhuma tela. Como nota ele aparece NA
        # conversa, no ponto do tempo certo, e nunca vai ao cliente (o CHECK
        # `ck_nota_e_interna`). Mesma transação da transferência: ou entram as
        # duas, ou nenhuma. Nota não conta como não lida (só `entrada` conta).
        resumo_limpo = (texto_resumo or "").strip()
        if resumo_limpo:
            destino = None
            if para_atendente_id:
                cur.execute("SELECT nome FROM atendente WHERE id = %s",
                            (para_atendente_id,))
                destino = (cur.fetchone() or {}).get("nome")
            elif time_id:
                cur.execute("SELECT nome FROM time WHERE id = %s", (time_id,))
                nome_time = (cur.fetchone() or {}).get("nome")
                destino = f"o time {nome_time}" if nome_time else None
            cur.execute(
                """INSERT INTO mensagem
                       (conversa_id, direcao, autor, tipo, conteudo,
                        atendente_id, criada_em)
                   VALUES (%s, 'interna', 'atendente', 'nota', %s, %s, now())""",
                (conversa_id, texto_da_nota_de_transferencia(destino, resumo_limpo),
                 de_atendente_id or atual["atendente_id"]))
    log.info("conversa %s transferida (time=%s pessoa=%s)",
             conversa_id, time_id, para_atendente_id)
    # ⚠️ ESTE EVENTO NÃO SUBSTITUI A NOTA DE RESUMO de 23/09, e os dois não são
    # a mesma coisa: a nota é o TEXTO que quem assume precisa ler, e só existe
    # quando houve resumo; o evento é o LOG, e existe sempre. Transferência sem
    # resumo não deixava rastro nenhum na conversa até hoje.
    # ⚠️ SÓ O MANUAL VIRA EVENTO. A distribuição automática
    # (`inatividade`, `ia_triagem`, `sem_time`) já grava uma nota do sistema
    # explicando a regra; o evento ali seria uma segunda linha dizendo quase o
    # mesmo, em toda conversa distribuída.
    _destino = None
    if motivo == "manual" and para_atendente_id:
        _destino = (banco.um("SELECT nome FROM atendente WHERE id = %s",
                             (para_atendente_id,)) or {}).get("nome")
    elif motivo == "manual" and time_id:
        _time = (banco.um("SELECT nome FROM time WHERE id = %s", (time_id,)) or {}).get("nome")
        _destino = f"o time {_time}" if _time else None
    if motivo == "manual":
        registrar_evento(conversa_id, "transferiu",
                         f"transferiu para {_destino}" if _destino
                         else "transferiu a conversa",
                         de_atendente_id)
    return {"ok": True, "conversa_id": conversa_id}


def devolver_para_fila(conversa_id: int, de_atendente_id: int | None,
                       observacao: str | None = None) -> dict:
    """Larga a conversa sem fechá-la. É um dos três caminhos de entrada da fila."""
    linha = banco.um(
        """UPDATE conversa SET atendente_id = NULL, estado = 'fila',
                               atualizada_em = now()
            WHERE id = %s AND estado <> 'resolvida' RETURNING id""", (conversa_id,))
    if not linha:
        return {"ok": False, "motivo": "Conversa encerrada ou inexistente."}
    banco.executar(
        """INSERT INTO transferencia (conversa_id, de_atendente_id, motivo, resumo)
           VALUES (%s, %s, 'manual', %s)""",
        (conversa_id, de_atendente_id, observacao))
    registrar_evento(conversa_id, "devolveu",
                     "devolveu a conversa para a fila", de_atendente_id)
    return {"ok": True, "conversa_id": conversa_id}


def encerrar(conversa_id: int, classificacao_id: int | None = None,
             comentario: str | None = None,
             atendente_id: int | None = None,
             texto_evento: str | None = None) -> dict:
    """Conclui o atendimento. Classificar é OPCIONAL desde 11/08.

    ⚠️ A TELA CHAMA ISTO DE "CONCLUIR ATENDIMENTO" desde 25/08. O nome interno
    e a rota continuam `encerrar`: rótulo é da tela, e renomear rota derruba
    quem estiver com o painel aberto no meio do deploy.

    🚨 ERA OBRIGATÓRIO, E A OBRIGATORIEDADE ERA CIRCULAR. O escopo (docs/01,
    item 11) justificava com "é o que alimenta analytics depois" -- mas
    `REL_1.1` é Fase 3, não existe, e nunca houve conversa classificada. Os 9
    rótulos eram invenção minha, e travavam o encerramento de qualquer conversa.

    Volta a ser obrigatória quando houver analytics E uma lista que alguém
    pediu. Até lá, quem quiser classificar classifica; quem não quiser fecha.

    ⚠️ Se vier classificação, ela continua sendo validada: id inexistente ou
    inativo é erro, e a que exige comentário continua exigindo. Aceitar
    qualquer número faria o histórico apontar para nada.

    ----------------------------------------------------------------------
    O QUE MUDOU EM 25/08 (decisão do usuário)

    🚨 CONCLUIR SOLTA O DONO: `atendente_id` volta a NULL e a conversa aparece
    em "sem dono". Concluir é conclusão do ATENDIMENTO, não posse do assunto --
    e conversa fechada que continua contando como "minha" fazia o painel de
    quem atende nunca esvaziar.

    🚨 POR ISSO `resolvida_por` EXISTE (migração 029). Soltar o dono sem
    gravar quem concluiu apagaria o desfecho: `atendente_id` era o único lugar
    onde o autor do fechamento aparecia. Grava-se ANTES de soltar, na mesma
    instrução -- não são dois passos que podem ficar pela metade.

    ⚠️ CONCLUIR VALE COM OUTRAS PESSOAS DENTRO, e os convidados saem junto.
    Quem quer apenas se retirar usa `sair()`, que deixa a conversa com quem
    ficou. São ações diferentes e continuam diferentes.
    """
    conversa_atual = banco.um(
        "SELECT id, criada_em, estado, atendente_id FROM conversa WHERE id = %s",
        (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["estado"] == "resolvida":
        return {"ok": False, "motivo": "Este atendimento já foi concluído."}

    classificacao = None
    if classificacao_id is not None:
        classificacao = banco.um(
            "SELECT id, nome, exige_comentario FROM classificacao "
            "WHERE id = %s AND ativo", (classificacao_id,))
        if not classificacao:
            return {"ok": False, "motivo": "Classificação inexistente ou inativa."}

    comentario = (comentario or "").strip() or None
    if classificacao and classificacao["exige_comentario"] and not comentario:
        return {"ok": False,
                "motivo": f"A classificação {classificacao['nome']!r} exige um "
                          f"comentário dizendo o que foi."}

    # ⚠️ Quem chamou sem dizer o autor (teste, rotina) cai no dono de então:
    # é a melhor resposta disponível, e é melhor que NULL. Nunca o contrário --
    # quem concluiu ganha de quem era dono.
    autor = atendente_id or conversa_atual["atendente_id"]

    with banco.cursor() as cur:
        cur.execute(
            """UPDATE conversa
                  SET estado = 'resolvida', resolvida_em = now(),
                      resolvida_por = %s, atendente_id = NULL,
                      classificacao_id = %s, classificacao_texto = %s,
                      segundos_total = EXTRACT(EPOCH FROM (now() - criada_em))::int,
                      atualizada_em = now()
                WHERE id = %s""",
            (autor, classificacao_id, comentario, conversa_id))
        # Os convidados saem junto: conversa concluída não fica na lista de
        # ninguém. `saiu_em` já é como `sair()` marca a saída -- mesmo campo,
        # mesma leitura, e o histórico continua sabendo quem esteve dentro.
        cur.execute(
            """UPDATE conversa_participante SET saiu_em = now()
                WHERE conversa_id = %s AND saiu_em IS NULL""", (conversa_id,))
        sairam = cur.rowcount

    log.info("conversa %s concluída por %s%s%s", conversa_id, autor,
             f" como {classificacao['nome']}" if classificacao else "",
             f", {sairam} participante(s) saíram" if sairam else "")
    # 🆕 09/12: `texto_evento` -- o "encerrou para todos (time X)" da aba
    # Time usa o mesmo verbo com texto próprio (ver `encerrar_para_todos`).
    registrar_evento(
        conversa_id, "encerrou",
        texto_evento or ("encerrou o atendimento"
                         + (f" como {classificacao['nome']}" if classificacao else "")),
        autor)
    return {"ok": True, "conversa_id": conversa_id,
            "resolvida_por": autor, "participantes_saidos": sairam}


def historico(busca: str = "", classificacao_id: int | None = None,
              limite: int = 100) -> list[dict]:
    """ATD_5.1 — os atendimentos concluídos, pesquisáveis.

    ⚠️ A busca por telefone passa pelo normalizador, como em toda a casa: as
    três grafias do mesmo número acham a mesma conversa.

    🚨 O NOME VEM DE `resolvida_por`, COM `atendente_id` DE RESERVA. Desde
    25/08 concluir solta o dono, então o JOIN antigo em `c.atendente_id` daria
    "—" em toda conversa nova -- o histórico passaria a não saber quem atendeu
    justamente a partir do dia em que a regra melhorou. O COALESCE cobre as
    concluídas ANTES da migração 029, que têm dono e não têm `resolvida_por`.
    """
    condicoes, params = ["c.estado = 'resolvida'"], []
    if classificacao_id:
        condicoes.append("c.classificacao_id = %s")
        params.append(classificacao_id)
    # A MESMA regra da caixa de entrada, pela mesma função. Antes de 12/08 aqui
    # se procurava em `ct.nome OR cl.nome` e lá só em `ct.nome`.
    onde_busca, params_busca = _condicao_busca(busca)
    if onde_busca:
        condicoes.append(onde_busca)
        params.extend(params_busca)
    params.append(limite)

    return banco.varios(
        f"""
        SELECT c.id, c.telefone_e164, c.criada_em, c.resolvida_em,
               c.segundos_total, c.qtd_transferencias, c.resolvida_pela_ia,
               c.classificacao_texto,
               ct.nome AS contato_nome, cl.nome AS cliente_nome,
               a.nome AS atendente_nome, t.nome AS time_nome,
               cf.nome AS classificacao_nome,
               (SELECT COUNT(*) FROM mensagem m WHERE m.conversa_id = c.id) AS qtd_mensagens
          FROM conversa c
          LEFT JOIN contato ct ON ct.id = c.contato_id
          LEFT JOIN cliente cl ON cl.id = ct.cliente_id
          LEFT JOIN atendente a
                 ON a.id = COALESCE(c.resolvida_por, c.atendente_id)
          LEFT JOIN time t ON t.id = c.time_id
          LEFT JOIN classificacao cf ON cf.id = c.classificacao_id
         WHERE {' AND '.join(condicoes)}
         ORDER BY c.resolvida_em DESC
         LIMIT %s
        """, tuple(params))


def resumo() -> dict:
    """O cabeçalho da caixa de entrada — e a prova de que a fila anda."""
    return {
        "conversas": banco.um("SELECT COUNT(*) AS n FROM conversa")["n"],
        # 🔵 02/10: mesma regra do filtro em `listar` e do painel inicial --
        # "sem dono" é cliente ESPERANDO (última mensagem de `entrada`), não só
        # conversa sem atendente. Os três contadores têm de dizer o mesmo
        # número, senão a aba e o selo brigam.
        "sem_dono": banco.um(
            "SELECT COUNT(*) AS n FROM conversa "
            "WHERE atendente_id IS NULL AND estado <> 'resolvida' "
            "AND (SELECT m.direcao FROM mensagem m "
            "      WHERE m.conversa_id = conversa.id "
            "      ORDER BY m.criada_em DESC, m.id DESC "
            "      LIMIT 1) = 'entrada'")["n"],
        "nao_identificadas": banco.um(
            "SELECT COUNT(*) AS n FROM conversa WHERE contato_id IS NULL")["n"],
        # 🔵 23/09: quantos números o painel bloqueou -- o botão do filtro
        # "Bloqueados" só aparece quando há algum.
        "bloqueados": banco.um(
            "SELECT COUNT(*) AS n FROM numero_bloqueado "
            "WHERE desbloqueado_em IS NULL")["n"],
        "mensagens": banco.um("SELECT COUNT(*) AS n FROM mensagem")["n"],
        "eventos_pendentes": banco.um(
            "SELECT COUNT(*) AS n FROM webhook_evento WHERE NOT processado")["n"],
        # 🚨 SÓ FALHA DE VERDADE. Até 07/08 este contador somava também os
        # eventos descartados de propósito (canal informativo, grupo), porque
        # o motivo do descarte era gravado no campo `erro`. O painel acusava
        # 16 erros num sistema saudável -- e alarme falso é o que faz alguém
        # parar de olhar. Ver migração 009.
        "eventos_com_erro": banco.um(
            "SELECT COUNT(*) AS n FROM webhook_evento WHERE erro IS NOT NULL")["n"],
        # Informativo: aparece na tela como número, não como problema.
        "eventos_ignorados": banco.um(
            "SELECT COUNT(*) AS n FROM webhook_evento "
            "WHERE motivo_ignorado IS NOT NULL")["n"],
    }


# ══════════════════════════════════════════════════════════════════════════
# PARTICIPANTES — quem mais está acompanhando a conversa (migração 021)
#
# 🚨 ISTO NÃO É PERMISSÃO. A auditoria de 11/08 mostrou que não existe
# isolamento por conversa: as rotas de atendimento exigem a tela `ATD_1.2` e
# nenhuma pergunta quem é o dono. Convidar faz a conversa APARECER NA LISTA de
# quem foi chamado -- o acesso àquela conversa essa pessoa já tinha.
# ══════════════════════════════════════════════════════════════════════════


def participantes(conversa_id: int) -> list[dict]:
    """Quem está acompanhando agora. Quem saiu não aparece."""
    return banco.varios(
        """SELECT p.atendente_id, a.nome, a.login, p.entrou_em,
                  p.convidado_por, q.nome AS convidado_por_nome
             FROM conversa_participante p
             JOIN atendente a ON a.id = p.atendente_id
             LEFT JOIN atendente q ON q.id = p.convidado_por
            WHERE p.conversa_id = %s AND p.saiu_em IS NULL
            ORDER BY p.entrou_em""", (conversa_id,))


def esta_na_conversa(conversa_id: int, atendente_id: int | None) -> bool:
    """É o dono OU participante ativo. A régua de quem pode AGIR (12/08).

    🚨 ATÉ AQUI NÃO EXISTIA ISOLAMENTO POR CONVERSA, e o efeito não era
    teórico: qualquer atendente com a tela `ATD_1.2` encerrava, transferia e
    devolvia conversa em que não estava. O `souDono || souParticipante` da tela
    governava só o botão *Sair*; os outros ficavam livres, e a rota não
    perguntava nada. Encontrado pelo usuário abrindo a própria conversa depois
    de sair dela.

    ⚠️ LER CONTINUA LIVRE. Isto não fecha a conversa para consulta -- abrir,
    ler o histórico e ver os participantes segue valendo para quem tem
    `ATD_1.2`. O que passa a exigir estar dentro é o que MEXE: responder,
    anotar, encerrar, transferir, devolver e convidar.

    ⚠️ O owner NÃO é exceção. Fazer o dono do sistema passar por cima seria
    justamente perder o registro de quem agiu -- e entrar custa um clique.
    """
    if not atendente_id:
        return False
    linha = banco.um(
        """SELECT 1 FROM conversa c
            WHERE c.id = %s
              AND (c.atendente_id = %s
                   OR EXISTS (SELECT 1 FROM conversa_participante p
                               WHERE p.conversa_id = c.id
                                 AND p.atendente_id = %s
                                 AND p.saiu_em IS NULL))""",
        (conversa_id, atendente_id, atendente_id))
    return linha is not None


def entrar(conversa_id: int, atendente_id: int) -> dict:
    """Entrar por conta própria numa conversa que já tem dono.

    🚨 NÃO EXISTIA CAMINHO PARA ISSO. `convidar` chama OUTRA pessoa e `assumir`
    só funciona em conversa sem dono -- então quem saía de uma conversa com
    dono não tinha como voltar, e quem chegava de fora não tinha como entrar
    sem pedir para alguém convidá-lo.

    ⚠️ ENTRAR NÃO É ASSUMIR. Vira participante; quem responde pela conversa
    continua sendo o dono. Sem dono, o caminho é `assumir`, e a tela oferece
    esse em vez deste.
    """
    conversa_atual = banco.um(
        "SELECT id, atendente_id, estado FROM conversa WHERE id = %s",
        (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["estado"] == "resolvida":
        return {"ok": False,
                "motivo": "Conversa encerrada. Reabra para voltar a atender."}
    if conversa_atual["atendente_id"] == atendente_id:
        return {"ok": True, "conversa_id": conversa_id, "papel": "dono"}
    if conversa_atual["atendente_id"] is None:
        return {"ok": False,
                "motivo": "Esta conversa não tem dono — use Assumir."}

    # Reaproveita o caminho do convite: convidado_por = a própria pessoa diz,
    # no histórico, que ninguém a chamou -- ela entrou.
    resultado = convidar(conversa_id, atendente_id, atendente_id)
    if resultado.get("ok"):
        resultado["papel"] = "participante"
    return resultado


def convidar(conversa_id: int, atendente_id: int,
             convidado_por: int | None) -> dict:
    """Chama alguém para a conversa.

    ⚠️ Convite repetido NÃO é erro -- é conflito esperado, a mesma disciplina
    da idempotência de webhook (metodologia §1). Reconvidar quem saiu reabre a
    participação em vez de criar outra linha.
    """
    conversa_atual = banco.um(
        "SELECT id, atendente_id FROM conversa WHERE id = %s", (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}

    alvo = banco.um("SELECT id, nome, ativo FROM atendente WHERE id = %s",
                    (atendente_id,))
    if not alvo:
        return {"ok": False, "motivo": "Atendente não encontrado."}
    if not alvo["ativo"]:
        return {"ok": False, "motivo": f"{alvo['nome']} está inativo."}

    # 🚨 O dono não é participante: ele é `conversa.atendente_id`. Convidá-lo
    # criaria a mesma pessoa em dois lugares, e a saída dele teria que ser
    # resolvida duas vezes.
    if conversa_atual["atendente_id"] == atendente_id:
        return {"ok": False,
                "motivo": f"{alvo['nome']} já é quem responde por esta conversa."}

    banco.executar(
        """INSERT INTO conversa_participante
               (conversa_id, atendente_id, convidado_por, entrou_em)
           VALUES (%s, %s, %s, now())
           ON CONFLICT (conversa_id, atendente_id) DO UPDATE
              SET saiu_em = NULL,
                  -- 🚨 SÓ quem tinha saído recomeça a contar. Reconvidar quem
                  -- já está dentro não pode mexer em `entrou_em`: a ordem de
                  -- `entrou_em` É A FILA DE HERANÇA da posse, e um convite
                  -- repetido passaria a pessoa para trás sem nada ter mudado.
                  -- Conflito esperado se ignora (metodologia §1).
                  entrou_em = CASE
                      WHEN conversa_participante.saiu_em IS NULL
                          THEN conversa_participante.entrou_em
                      ELSE now() END,
                  convidado_por = CASE
                      WHEN conversa_participante.saiu_em IS NULL
                          THEN conversa_participante.convidado_por
                      ELSE EXCLUDED.convidado_por END""",
        (conversa_id, atendente_id, convidado_por))
    log.info("conversa %s: %s foi convidado", conversa_id, alvo["nome"])
    # 🔵 15/10, Bloco 11. `convidado_por == atendente_id` é a pessoa entrando
    # por conta própria -- `entrar()` reusa este caminho de propósito --, e não
    # alguém sendo chamado. O log diz qual dos dois foi.
    if convidado_por == atendente_id:
        registrar_evento(conversa_id, "entrou", "entrou na conversa", atendente_id)
    else:
        registrar_evento(conversa_id, "convidou",
                         f"chamou {alvo['nome']} para acompanhar", convidado_por)
    return {"ok": True, "conversa_id": conversa_id, "atendente_id": atendente_id,
            "nome": alvo["nome"]}


def sair(conversa_id: int, atendente_id: int) -> dict:
    """Sai da conversa. Se quem sai é o DONO, a posse passa para quem ficou.

    Decisão do usuário em 11/08. Os dois casos são diferentes de verdade:

      · participante sai  -> marca `saiu_em`, e nada mais muda;
      · DONO sai          -> o participante ativo mais antigo vira dono, e a
                             transferência fica registrada. Sem ninguém para
                             herdar, a conversa volta para a fila.

    🚨 TUDO NUM CURSOR SÓ, COM A CONVERSA TRAVADA. Entre escolher o herdeiro e
    gravá-lo, o herdeiro pode ter saído -- e a conversa acabaria com um dono
    que não está mais lá. O `FOR UPDATE` serializa as saídas concorrentes, do
    mesmo jeito que o `WHERE atendente_id IS NULL` serializa o `assumir`.
    """
    with banco.cursor() as cur:
        cur.execute("SELECT id, atendente_id, estado FROM conversa "
                    "WHERE id = %s FOR UPDATE", (conversa_id,))
        conversa_atual = cur.fetchone()
        if not conversa_atual:
            return {"ok": False, "motivo": "Conversa não encontrada."}

        era_dono = conversa_atual["atendente_id"] == atendente_id

        cur.execute(
            """UPDATE conversa_participante SET saiu_em = now()
                WHERE conversa_id = %s AND atendente_id = %s AND saiu_em IS NULL
                RETURNING atendente_id""", (conversa_id, atendente_id))
        era_participante = cur.fetchone() is not None

        if not era_dono and not era_participante:
            return {"ok": False, "motivo": "Você não está nesta conversa."}
        if not era_dono:
            registrar_evento(conversa_id, "saiu", "saiu da conversa", atendente_id, cur=cur)
            return {"ok": True, "conversa_id": conversa_id, "novo_dono": None,
                    "para_fila": False}

        # ── quem sai é o dono: alguém herda
        cur.execute(
            """SELECT p.atendente_id, a.nome FROM conversa_participante p
                 JOIN atendente a ON a.id = p.atendente_id
                WHERE p.conversa_id = %s AND p.saiu_em IS NULL AND a.ativo
                  -- 🔵 24/09 (achado da auditoria): offline não recebe
                  -- conversa, e herdar é receber. Sem isto, o dono saía e a
                  -- conversa caía em quem estava offline ou de férias.
                  AND a.estado <> 'offline' AND a.afastamento_motivo IS NULL
                ORDER BY p.entrou_em LIMIT 1""", (conversa_id,))
        herdeiro = cur.fetchone()

        if not herdeiro:
            # ⚠️ Ninguém para herdar: volta para a fila, que é o caminho que já
            # existe para conversa sem dono. Não se inventa estado novo.
            cur.execute(
                """UPDATE conversa SET atendente_id = NULL, estado = 'fila',
                                       atualizada_em = now()
                    WHERE id = %s AND estado <> 'resolvida'""", (conversa_id,))
            cur.execute(
                """INSERT INTO transferencia
                       (conversa_id, de_atendente_id, motivo, resumo)
                   VALUES (%s, %s, 'saida_do_dono', %s)""",
                (conversa_id, atendente_id, "saiu e não havia quem herdasse"))
            log.info("conversa %s voltou para a fila: o dono saiu sem herdeiro",
                     conversa_id)
            registrar_evento(conversa_id, "saiu",
                             "saiu da conversa, que voltou para a fila", atendente_id, cur=cur)
            return {"ok": True, "conversa_id": conversa_id, "novo_dono": None,
                    "para_fila": True}

        # 🚨 Quem herda deixa de ser participante: agora é o dono. Ficar nos
        # dois lugares faria a próxima saída dele ser tratada duas vezes.
        cur.execute(
            "UPDATE conversa SET atendente_id = %s, atualizada_em = now() "
            "WHERE id = %s", (herdeiro["atendente_id"], conversa_id))
        cur.execute(
            "UPDATE conversa_participante SET saiu_em = now() "
            "WHERE conversa_id = %s AND atendente_id = %s",
            (conversa_id, herdeiro["atendente_id"]))
        cur.execute(
            """INSERT INTO transferencia
                   (conversa_id, de_atendente_id, para_atendente_id, motivo, resumo)
               VALUES (%s, %s, %s, 'saida_do_dono', %s)""",
            (conversa_id, atendente_id, herdeiro["atendente_id"],
             "o dono saiu; herdou quem estava há mais tempo"))
        log.info("conversa %s: dono saiu, %s herdou",
                 conversa_id, herdeiro["nome"])
        registrar_evento(conversa_id, "saiu",
                         f"saiu da conversa; {herdeiro['nome']} herdou", atendente_id, cur=cur)
        return {"ok": True, "conversa_id": conversa_id,
                "novo_dono": herdeiro["atendente_id"],
                "novo_dono_nome": herdeiro["nome"], "para_fila": False}


def remover(conversa_id: int, atendente_id: int, quem_pede: int | None) -> dict:
    """O dono tira alguém da conversa. Decisão do usuário: o próprio sai, e o
    dono também pode remover.

    ⚠️ Não serve para o dono se remover -- para isso existe `sair`, que resolve
    a herança da posse.
    """
    conversa_atual = banco.um(
        "SELECT id, atendente_id FROM conversa WHERE id = %s", (conversa_id,))
    if not conversa_atual:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if conversa_atual["atendente_id"] != quem_pede:
        return {"ok": False,
                "motivo": "Só quem responde pela conversa pode remover alguém."}
    if atendente_id == quem_pede:
        return {"ok": False, "motivo": "Para sair você mesmo, use 'sair'."}

    linha = banco.um(
        """UPDATE conversa_participante SET saiu_em = now()
            WHERE conversa_id = %s AND atendente_id = %s AND saiu_em IS NULL
            RETURNING atendente_id""", (conversa_id, atendente_id))
    if not linha:
        return {"ok": False, "motivo": "Esta pessoa não está na conversa."}
    # O nome de quem saiu vem por consulta: a função recebe só o id, e um log
    # que diz "tirou o atendente 28684" não é legível por ninguém.
    _fora = banco.um("SELECT nome FROM atendente WHERE id = %s", (atendente_id,))
    registrar_evento(conversa_id, "removeu",
                     f"tirou {(_fora or {}).get('nome') or 'um atendente'} da conversa",
                     quem_pede)
    return {"ok": True, "conversa_id": conversa_id}


# ── Editar e apagar o que NÓS mandamos (23/09) ───────────────────────────────
#
# 🔵 Pergunta dele: *"essa edição é de remetente enviado pelo Movizap, certo?
# então eu envio por lá e posso editar, certo?"*. Até 23/09, NÃO: o painel
# mostrava a edição e a exclusão feitas pelo CLIENTE, mas não tinha como
# editar nem apagar o que a própria equipe mandou. A Evolution tem as duas
# rotas (conferidas na instância real em 23/09).
#
# ⚠️ AS JANELAS SÃO DO WHATSAPP, e estão aqui para a tela dizer "não dá mais"
# ANTES de tentar: editar vale por 15 minutos; apagar para todos, por cerca de
# dois dias -- ficamos em 48 horas, abaixo do limite, para não prometer o que o
# WhatsApp pode recusar.
#
# 🚨 SÓ QUEM ESCREVEU. Mensagem de outro atendente, da automação ou da IA não
# se edita nem se apaga por aqui -- corrigir a fala de um colega em nome dele
# seria o painel mentindo sobre quem disse o quê.

JANELA_EDITAR_MIN = 15
JANELA_APAGAR_HORAS = 48


def _minha_enviada(conversa_id: int, mensagem_id: int, atendente_id: int | None):
    """(linha, motivo). A mensagem, se ela for MINHA e tiver ido ao WhatsApp."""
    m = banco.um(
        """SELECT m.id, m.conversa_id, m.direcao, m.tipo, m.conteudo,
                  m.atendente_id, m.id_externo, m.criada_em, m.apagada_em,
                  ca.instancia
             FROM mensagem m
             JOIN conversa c ON c.id = m.conversa_id
             JOIN canal ca ON ca.id = c.canal_id
            WHERE m.id = %s""", (mensagem_id,))
    # 🚨 DUAS FRASES, NÃO UMA (16/10). Até aqui "a mensagem não existe" e "a
    # mensagem é de outra conversa" davam o MESMO texto -- e foi isso que
    # deixou o erro da Aline de 16/10 às 11:55 sem diagnóstico: a frase servia
    # para dois defeitos de causas opostas. Quem lê a tela passa a saber qual
    # dos dois aconteceu, e eu também.
    if not m:
        return None, "Esta mensagem não existe mais."
    if m["conversa_id"] != conversa_id:
        return None, "Esta mensagem é de outra conversa — recarregue a página."
    if m["direcao"] != "saida" or m["tipo"] == "nota":
        return None, "Só dá para mudar mensagem que a equipe mandou ao cliente."
    if not atendente_id or m["atendente_id"] != atendente_id:
        return None, "Só quem escreveu a mensagem pode editar ou apagar."
    if m["apagada_em"]:
        return None, "Esta mensagem já foi apagada."
    if not m["id_externo"] or not m["instancia"]:
        return None, "Esta mensagem não tem identificação no WhatsApp."
    return m, None


def _idade_minutos(m: dict) -> float:
    return (datetime.now(timezone.utc) - m["criada_em"]).total_seconds() / 60


def editar_enviada(conversa_id: int, mensagem_id: int, texto: str,
                   atendente_id: int | None) -> dict:
    """Edita no WhatsApp uma mensagem de texto que eu mandei."""
    from . import evolution
    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "O texto novo está vazio."}
    m, motivo = _minha_enviada(conversa_id, mensagem_id, atendente_id)
    if not m:
        return {"ok": False, "motivo": motivo}
    if m["tipo"] != "texto":
        return {"ok": False, "motivo": "Só mensagem de texto pode ser editada."}
    if texto == (m["conteudo"] or "").strip():
        return {"ok": False, "motivo": "O texto não mudou."}
    if _idade_minutos(m) > JANELA_EDITAR_MIN:
        return {"ok": False, "motivo": f"O WhatsApp só deixa editar por "
                                       f"{JANELA_EDITAR_MIN} minutos."}
    chave = _chave_da_mensagem(mensagem_id)
    try:
        evolution.editar_mensagem(m["instancia"], chave, texto)
    except evolution.ErroEvolution as e:
        return {"ok": False, "motivo": f"O WhatsApp recusou a edição: {e}"}
    # ⚠️ O mesmo `COALESCE` do eco do webhook: guarda só a PRIMEIRA versão, e
    # o eco que chegar depois com o mesmo texto não apaga o original.
    banco.executar(
        """UPDATE mensagem
              SET conteudo_original = COALESCE(conteudo_original, conteudo),
                  conteudo = %s, editada_em = now()
            WHERE id = %s""", (texto, mensagem_id))
    log.info("mensagem %s editada pelo atendente %s", mensagem_id, atendente_id)
    return {"ok": True, "mensagem_id": mensagem_id}


def apagar_enviada(conversa_id: int, mensagem_id: int,
                   atendente_id: int | None) -> dict:
    """Apaga para todos, no WhatsApp, uma mensagem que eu mandei.

    ⚠️ O TEXTO NÃO É DESTRUÍDO -- a mesma regra da exclusão feita pelo
    cliente: o registro diz o que foi dito; muda a exibição.
    """
    from . import evolution
    m, motivo = _minha_enviada(conversa_id, mensagem_id, atendente_id)
    if not m:
        return {"ok": False, "motivo": motivo}
    if _idade_minutos(m) > JANELA_APAGAR_HORAS * 60:
        return {"ok": False, "motivo": f"O WhatsApp só deixa apagar para todos "
                                       f"por cerca de {JANELA_APAGAR_HORAS} horas."}
    chave = _chave_da_mensagem(mensagem_id)
    try:
        evolution.apagar_para_todos(m["instancia"], chave)
    except evolution.ErroEvolution as e:
        return {"ok": False, "motivo": f"O WhatsApp recusou apagar: {e}"}
    # 🚨 O que NÓS apagamos não volta pelo webhook (provado em 17/09): a
    # marca é daqui, ou nunca aparece.
    banco.executar(
        "UPDATE mensagem SET apagada_em = now() WHERE id = %s AND apagada_em IS NULL",
        (mensagem_id,))
    log.info("mensagem %s apagada para todos pelo atendente %s",
             mensagem_id, atendente_id)
    return {"ok": True, "mensagem_id": mensagem_id}


# ── Bloquear pelo painel (23/09) ─────────────────────────────────────────────
#
# 🔵 Pedido dele: *"permitir ler e só bloquear se existir pelo painel tbm"*.
# O painel só conhece o bloqueio que ELE fez -- o WhatsApp não lista os
# bloqueados nem avisa (medido, ver migração 050).

def bloqueio_ativo(conversa_id: int) -> dict | None:
    """O bloqueio ativo do número desta conversa, ou None."""
    return banco.um(
        """SELECT b.id, b.bloqueado_em, b.bloqueado_por, a.nome AS bloqueado_por_nome
             FROM conversa c
             JOIN numero_bloqueado b ON b.canal_id = c.canal_id
                                    AND b.telefone_e164 = c.telefone_e164
                                    AND b.desbloqueado_em IS NULL
             LEFT JOIN atendente a ON a.id = b.bloqueado_por
            WHERE c.id = %s""", (conversa_id,))


def _alvo_do_bloqueio(conversa_id: int):
    c = banco.um(
        """SELECT c.id, c.canal_id, c.telefone_e164, c.grupo_jid, ca.instancia
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not c:
        return None, "Conversa não encontrada."
    if c["grupo_jid"]:
        return None, "Grupo não se bloqueia — só conversa com uma pessoa."
    if not c["telefone_e164"] or not c["instancia"]:
        return None, "Esta conversa não tem número ou canal para bloquear."
    return c, None


def bloquear(conversa_id: int, atendente_id: int | None) -> dict:
    """Bloqueia o número desta conversa no WhatsApp da empresa, e anota."""
    from . import evolution
    c, motivo = _alvo_do_bloqueio(conversa_id)
    if not c:
        return {"ok": False, "motivo": motivo}
    if bloqueio_ativo(conversa_id):
        return {"ok": False, "motivo": "Este número já está bloqueado."}
    try:
        evolution.mudar_bloqueio(c["instancia"], c["telefone_e164"], True)
    except evolution.ErroEvolution as e:
        # 🚨 MEDIDO NA PRIMEIRA PROVA REAL (23/09): o WhatsApp respondeu
        # "Error blocking user / bad-request" para um número que ele já
        # endereça por LID (`addressingMode: lid` no webhook) -- e a Evolution
        # 2.3.7 não expõe o LID por rota nenhuma. A tela diz isso em vez de
        # "Internal Server Error", e deixa claro que NADA foi bloqueado.
        if "bad-request" in str(e):
            return {"ok": False,
                    "motivo": "O WhatsApp recusou bloquear este número (bad-request). "
                              "Com a versão atual da Evolution isso acontece com contatos "
                              "que o WhatsApp já identifica por LID. Nada foi bloqueado."}
        return {"ok": False, "motivo": f"O WhatsApp recusou o bloqueio: {e}"}
    # ⚠️ ANOTA DEPOIS DO WHATSAPP ACEITAR. Anotar antes deixaria o painel
    # dizendo "bloqueado" para um número que o WhatsApp não bloqueou.
    banco.executar(
        """INSERT INTO numero_bloqueado (canal_id, telefone_e164, bloqueado_por)
           VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""",
        (c["canal_id"], c["telefone_e164"], atendente_id))
    log.info("numero da conversa %s bloqueado pelo atendente %s",
             conversa_id, atendente_id)
    registrar_evento(conversa_id, "bloqueou", "bloqueou este número", atendente_id)
    return {"ok": True, "conversa_id": conversa_id}


def desbloquear(conversa_id: int, atendente_id: int | None) -> dict:
    """Desbloqueia no WhatsApp e fecha o registro (sem apagar o histórico)."""
    from . import evolution
    c, motivo = _alvo_do_bloqueio(conversa_id)
    if not c:
        return {"ok": False, "motivo": motivo}
    if not bloqueio_ativo(conversa_id):
        return {"ok": False, "motivo": "Este número não está bloqueado pelo painel."}
    try:
        evolution.mudar_bloqueio(c["instancia"], c["telefone_e164"], False)
    except evolution.ErroEvolution as e:
        return {"ok": False, "motivo": f"O WhatsApp recusou o desbloqueio: {e}"}
    banco.executar(
        """UPDATE numero_bloqueado
              SET desbloqueado_em = now(), desbloqueado_por = %s
            WHERE canal_id = %s AND telefone_e164 = %s AND desbloqueado_em IS NULL""",
        (atendente_id, c["canal_id"], c["telefone_e164"]))
    log.info("numero da conversa %s desbloqueado pelo atendente %s",
             conversa_id, atendente_id)
    registrar_evento(conversa_id, "desbloqueou",
                     "desbloqueou este número", atendente_id)
    return {"ok": True, "conversa_id": conversa_id}


# ============================================================================
# 🆕 09/12 — ENCERRAR PARA TODOS (aba Time) e SILENCIAR GRUPO (por pessoa)
# ============================================================================
# 🔵 Dele: *"nas conversas de 'Time' botão de 'Encerrar para todos' somente
# ali, e ficará registrado quem encerrou para todos a conversa na aba 'Time'"*.
# 🔵 Dele: *"possibilidade de silenciar grupos para que não apareçam
# notificações deles, também nas informações do grupo mesmo, como no WhatsApp"*.

PREFIXO_PARA_TODOS = "encerrou para todos"


def _time_da_conversa_se_meu(conversa_id: int, atendente_id: int) -> dict | None:
    """O time da conversa, SE eu sou membro dele. None = não é de um time meu."""
    return banco.um(
        """SELECT t.id, t.nome FROM conversa c JOIN time t ON t.id = c.time_id
            WHERE c.id = %s
              AND c.time_id IN (SELECT at.time_id FROM atendente_time at
                                 WHERE at.atendente_id = %s)""",
        (conversa_id, atendente_id))


def encerrar_para_todos(conversa_id: int, atendente_id: int,
                        classificacao_id: int | None = None,
                        comentario: str | None = None) -> dict:
    """Conclui a conversa de um time MEU, para todos, e registra quem foi.

    🚨 A permissão é ser do TIME da conversa, não estar dentro dela: na aba
    Time a conversa está sem dono -- exigir "estar na conversa" tornaria o
    botão inútil exatamente onde ele mora.
    ⚠️ O evento é o mesmo verbo `encerrou` (o CHECK `ck_evento_conhecido` só
    aceita verbo conhecido), com texto próprio que começa por
    `PREFIXO_PARA_TODOS` -- é por ele que o recorte "Encerradas" acha a linha.
    """
    t = _time_da_conversa_se_meu(conversa_id, atendente_id)
    if not t:
        return {"ok": False, "motivo": "Esta conversa não é de um time seu."}
    r = encerrar(conversa_id, classificacao_id, comentario,
                 atendente_id=atendente_id,
                 texto_evento=f"{PREFIXO_PARA_TODOS} (time {t['nome']})")
    if not r.get("ok"):
        return r
    return {**r, "para_todos": True, "time": t["nome"]}


def encerradas_para_todos(atendente_id: int, dias: int = 7) -> list[dict]:
    """O recorte "Encerradas" da aba Time: as dos MEUS times encerradas para
    todos nos últimos `dias`, com quem encerrou e quando (a mais recente de
    cada conversa)."""
    linhas = banco.varios(
        """SELECT DISTINCT ON (c.id)
                  c.id, c.tipo, c.grupo_nome, c.telefone_e164, c.nome_whatsapp,
                  ct.nome AS contato_nome, t.nome AS time_nome,
                  m.criada_em AS encerrada_em, a.nome AS encerrada_por
             FROM mensagem m
             JOIN conversa c ON c.id = m.conversa_id
             JOIN time t ON t.id = c.time_id
             LEFT JOIN contato ct ON ct.id = c.contato_id
             LEFT JOIN atendente a ON a.id = m.atendente_id
            WHERE m.evento = 'encerrou'
              AND m.conteudo LIKE %s
              AND m.criada_em > now() - make_interval(days => %s)
              AND c.time_id IN (SELECT at.time_id FROM atendente_time at
                                 WHERE at.atendente_id = %s)
         ORDER BY c.id, m.criada_em DESC""",
        (PREFIXO_PARA_TODOS + "%", int(dias), atendente_id))
    for r in linhas:
        r["nome"] = (r.get("grupo_nome") if r.get("tipo") == "grupo" else None) \
            or r.get("contato_nome") or r.get("nome_whatsapp") or r.get("telefone_e164")
    return sorted(linhas, key=lambda r: r["encerrada_em"], reverse=True)


PRAZOS_DE_SILENCIO = {"8h": "8 hours", "1sem": "7 days", "sempre": None}


def silenciar(conversa_id: int, atendente_id: int, prazo: str) -> dict:
    """Silencia um GRUPO para esta pessoa: 8 horas, 1 semana ou sempre."""
    if prazo not in PRAZOS_DE_SILENCIO:
        return {"ok": False, "motivo": "Prazo inválido: 8h, 1sem ou sempre."}
    c = banco.um("SELECT tipo FROM conversa WHERE id = %s", (conversa_id,))
    if not c:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if c["tipo"] != "grupo":
        return {"ok": False, "motivo": "Só dá para silenciar grupo."}
    intervalo = PRAZOS_DE_SILENCIO[prazo]
    linha = banco.um(
        """INSERT INTO conversa_silenciada (atendente_id, conversa_id, ate)
                VALUES (%s, %s, CASE WHEN %s::text IS NULL THEN NULL
                                     ELSE now() + %s::interval END)
           ON CONFLICT (atendente_id, conversa_id)
           DO UPDATE SET ate = EXCLUDED.ate, criada_em = now()
           RETURNING ate""",
        (atendente_id, conversa_id, intervalo, intervalo))
    return {"ok": True, "ate": linha["ate"] if linha else None}


def reativar(conversa_id: int, atendente_id: int) -> dict:
    banco.executar("DELETE FROM conversa_silenciada WHERE atendente_id = %s "
                   "AND conversa_id = %s", (atendente_id, conversa_id))
    return {"ok": True}


def silenciadas_de(atendente_id: int | None) -> dict:
    """{conversa_id: ate} das conversas que ESTA pessoa silenciou e ainda valem.

    ⚠️ Tolera a tabela ainda não criada (migração 135 aplicada à parte): sem
    ela, nada está silenciado -- a Caixa e o Notificador não podem cair por
    uma leitura acessória.
    """
    if not atendente_id:
        return {}
    try:
        return {r["conversa_id"]: r["ate"] for r in banco.varios(
            """SELECT conversa_id, ate FROM conversa_silenciada
                WHERE atendente_id = %s AND (ate IS NULL OR ate > now())""",
            (atendente_id,))}
    except Exception as e:  # noqa: BLE001 -- tabela ausente antes da 135
        if "conversa_silenciada" in str(e):
            return {}
        raise
