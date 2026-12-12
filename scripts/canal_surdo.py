"""O vigia do canal surdo: socket `open` que envia e não recebe.

🔵 Nasceu do `C4` de 19/11 (*"alerta para saída parada em 'enviada' além de X
minutos, e para silêncio de webhook além de Y minutos"*), proposto naquele dia
e **nunca construído**. Em 30/11 o mesmo defeito voltou e quem o viu, de novo,
foi ele olhando a tela: duas vezes no mesmo dia.

🚨 **A CAUSA que este vigia persegue** (issue #2778 da Evolution API): desde
fins de setembro de 2026 o WhatsApp manda stanzas `<status>` de topo que o
Baileys `7.0.0-rc.9` não confirma. ~50 min depois o servidor fecha o stream
pelo ack pendente; na reconexão o mesmo `<status>` volta e segue sem ack. A
sessão fica **`open`**, o envio continua funcionando, e as entrantes ficam
retidas no servidor do WhatsApp. Consertado na **2.3.8** (ack + descarte, com
`readStatus: false` nada se perde). Este vigia existe para o caso de voltar
por outra porta.

Dois caminhos, o mesmo texto -- igual ao `agentes_mudos.py`:

  · **sem argumento** — imprime. Serve ao gancho `SessionStart` e à mão.
  · **`--avisar-whatsapp`** — além de imprimir, manda UMA mensagem para
    `MOVIZAP_CANAL_AVISO_NUMERO`. É o cron, e é o que faz o alerta existir
    mesmo que ninguém abra sessão.

🚨 EM SILÊNCIO QUANDO ESTÁ TUDO EM DIA: nenhuma linha, nenhuma mensagem. Aviso
que aparece todo dia vira aviso que ninguém lê.

⚠️ **POR QUE AVISAR POR WHATSAPP NÃO É CONTRADIÇÃO AQUI, e qual é o limite.**
Copiar o molde sem pensar seria erro: o canal está com defeito, e o aviso sai
pelo canal. Mas este defeito é **surdez**, não mudez -- medido duas vezes em
30/11, o envio seguiu funcionando e recebendo `SEND_MESSAGE` enquanto a entrada
estava morta. Então o aviso passa. **O limite:** se o Evolution estiver fora
por inteiro (como em 26/11, quando um `apt upgrade` reiniciou o Docker), o envio
falha e o alerta só existe na saída impressa. Por isso a falha de envio **não**
engole o alerta: ele já foi impresso antes.
"""
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logging  # noqa: E402
logging.disable(logging.CRITICAL)  # o log do pool não pode sujar a saída

from movizap import banco  # noqa: E402
from movizap import canal_vigia_regras as regras  # noqa: E402
from movizap.config import settings  # noqa: E402

AVISAR = "--avisar-whatsapp" in sys.argv
# `--sempre` ignora a janela comercial: para exercitar o vigia fora do horário
# sem ter de esperar as 09h. Não entra no cron.
SEMPRE = "--sempre" in sys.argv
# `--divergencia` lista NOMINALMENTE o que a régua 6 achou, em vez de só
# contar. É o que o texto do alerta promete, e promessa de tela tem de
# existir (`M12`).
DIVERGENCIA = "--divergencia" in sys.argv
br = ZoneInfo("America/Sao_Paulo")

# 🔵 Limiares aprovados por ele em 30/11. Declarados no `config.py` para que
# mudá-los não exija mexer em código -- e porque configuração que nenhum módulo
# declara é dado inalcançável.
MIN_SILENCIO = settings.canal_silencio_min
MIN_PRESA = settings.canal_presa_min
HORA_DE, HORA_ATE = 9, 18
CONTAINER = "movisat_evolution"
# Janela de log um pouco maior que o passo do cron, para nenhum ciclo cair na
# fenda entre duas execuções.
LOG_MIN = 20

agora = datetime.now(br)
em_horario = SEMPRE or (agora.weekday() < 5 and HORA_DE <= agora.hour < HORA_ATE)


# 🚨 CARIMBO E ORDEM — achado em 01/12, lendo 24 h de log do próprio vigia.
# Dois defeitos no MESMO arquivo, e nenhum deles aparecia na tela de ninguém:
#
# 1. **Sem hora.** O log nasceu do `>>` do cron, copiado do molde
#    `agentes_mudos.py`, que também não carimba. O que foi desenhado foram os
#    dois destinos onde a hora é implícita -- a mensagem de WhatsApp (chega com
#    a hora do celular) e a saída impressa do `SessionStart` ("agora" é quando
#    se lê). O arquivo não foi desenhado: ele sobrou. Em 01/12 isso custou
#    datar ocorrência por INFERÊNCIA, cruzando com as horas de dentro do texto.
# 2. 🚨 **Linhas trocadas.** O alerta saía em `stdout`, que é bufferizado em
#    BLOCO quando o destino é arquivo, e as notas de envio e de supressão em
#    `stderr`, que não tem buffer. As duas correndo para o mesmo `>>` punham a
#    nota ANTES do alerta a que ela pertence. Quem lia o log cru lia pares
#    invertidos -- e foi exatamente o que me fez tomar a 1ª linha do arquivo
#    por órfã.
#
# ⚠️ A hora do carimbo é a do INÍCIO da execução (`agora`), a MESMA que as
# réguas usam para medir "21 min sem entrante". Carimbar com um `now()` novo
# faria o log divergir da conta que o texto apresenta: o log mentiria em
# segundos, e `M12` vale para arquivo também.
# O padrão do carimbo é o do `fpsl_pagamento.log`, que já o usa na casa.
def diga(texto: str) -> None:
    """Imprime com carimbo e `flush`, uma linha por linha do texto."""
    for ln in texto.splitlines() or [""]:
        print(f"[{agora:%d/%m/%Y %H:%M:%S}] {ln}", flush=True)

linhas: list[str] = []
# 🚨 A ASSINATURA VEM DAQUI, NÃO DO TEXTO. Em 30/11 09:50 eu descobri, pelo
# log do cron, que a supressão não suprimia nada: eu havia montado a assinatura
# com `ln[:60]`, que carrega a CONTAGEM ("3 saída(s)" × "2 saída(s)") e a hora.
# Toda execução virava notícia nova e ele mandou 3 mensagens em 16 min --
# exatamente o spam que eu disse ter evitado. O comentário estava certo e o
# código fazia o contrário. Agora cada régua carimba o seu código ao disparar.
codigos: set[str] = set()
# 🆕 11/12: o par (código, texto), para decidir DEPOIS quais linhas vão para o
# WhatsApp dele (`canal_vigia_regras.o_que_ainda_avisa`).
achados: list[tuple[str, str]] = []


def achou(codigo: str, texto: str) -> None:
    """Registra um achado: o texto vai para a saída, o código para a assinatura."""
    linhas.append(texto)
    codigos.add(codigo)
    achados.append((codigo, texto))


def _log_do_container(minutos: int) -> str | None:
    """Devolve o log recente, ou None se não deu para ler.

    ⚠️ None é diferente de "sem erro": não poder ler o log **é** um achado, e
    quem chama tem de dizer isso em voz alta em vez de tratar como silêncio.
    """
    try:
        r = subprocess.run(
            ["docker", "logs", "--since", f"{minutos}m", CONTAINER],
            capture_output=True, text=True, timeout=30, errors="replace")
    except Exception:  # noqa: BLE001
        return None
    # 🚨 ACHADO AO EXERCITAR, 30/11 09:32: sem esta linha a régua FICAVA MUDA
    # quando não conseguia ler o log -- justamente o que a docstring dizia que
    # ela evitava. `docker logs` num container inexistente, ou sem permissão,
    # NÃO lança: devolve código != 0 e o erro no stderr, e eu tratava isso
    # como "log sem nenhum ciclo". Silêncio por cegueira parecia silêncio por
    # saúde.
    if r.returncode != 0:
        return None
    return (r.stdout or "") + (r.stderr or "")


try:
    banco.abrir()

    # ---------------------------------------------- régua 1: a impressão digital
    # 🚨 É A MAIS PRECOCE: em 30/11 o `stream errored out` com ack
    # `class="status"` caiu às 07:55:41 e a última entrante foi 07:53:44 -- o
    # sinal chegou DOIS MINUTOS antes do dano, numa cadência de 3000 s.
    log = _log_do_container(LOG_MIN)
    if log is None:
        achou("r1-cega", "AVISO MoviZap Canal: não consegui ler o log do container "
              f"{CONTAINER} -- a régua do ack de status está CEGA.")
    else:
        ciclos = [ln for ln in log.splitlines()
                  if "stream errored out" in ln and '"class":"status"' in ln]
        if ciclos:
            achou("r1-ciclo",
                f"ALERTA MoviZap Canal: {len(ciclos)} 'stream errored out' com ack "
                f"class=status nos últimos {LOG_MIN} min. É o defeito do <status> "
                f"sem ack (issue #2778): a sessão fica 'open', envia e PARA DE "
                f"RECEBER em minutos.")

    # ------------------------------------------ régua 2: silêncio de entrada
    if em_horario:
        ult = banco.um("SELECT MAX(recebida_em) AS q FROM mensagem "
                       "WHERE direcao = 'entrada'")
        quando = ult["q"] if ult else None
        if quando is None:
            achou("r2-sem-base", "AVISO MoviZap Canal: não há nenhuma mensagem de "
                  "entrada na base -- vigia sem linha de base.")
        else:
            paradoy = (agora - quando.astimezone(br)).total_seconds() / 60
            if paradoy >= MIN_SILENCIO:
                achou("r2-silencio",
                    f"ALERTA MoviZap Canal: {paradoy:.0f} min sem nenhuma mensagem "
                    f"de entrada (limiar {MIN_SILENCIO}). Última às "
                    f"{quando.astimezone(br):%d/%m %H:%M:%S}.")

    # -------------------------------------------- régua 3: saída presa
    # ⚠️ 'enviada' significa que saiu e o recibo não voltou. O recibo chega
    # como `messages.update`, pelo MESMO caminho de entrada -- então saída
    # presa é sintoma de surdez, não de falha de envio.
    # 🚨 ACHADO AO EXERCITAR, 30/11 09:31: com piso de 6 h esta régua disparou
    # num canal SADIO, porque encontrou as 18 presas de ANTES do conserto das
    # 09:26. Alerta que acusa entulho do passado é o alerta que ninguém lê --
    # e era o defeito que o molde `agentes_mudos.py` avisa em voz alta.
    # A pergunta certa é "está preso AGORA", não "esteve preso algum dia":
    # então a janela é de `MIN_PRESA` até `PISO_PRESA` atrás. Fora dela é
    # backlog operacional conhecido, não sinal vivo.
    PISO_PRESA = 60
    corte = agora - timedelta(minutes=MIN_PRESA)
    # 🆕 11/12, dele: *"erros de mensagens para grupos, acho que não
    # precisamos"*. 📏 As 17 saídas para grupo dos últimos 7 dias estão TODAS
    # em 'enviada': grupo não devolve recibo de entrega neste canal, e a régua
    # acusava surdez sempre que alguém escrevia num grupo (8 dos 12 avisos de
    # 11/12). A consulta sem grupo mora em `canal_vigia_regras.SQL_PRESAS`.
    presas = banco.varios(regras.SQL_PRESAS,
                          (corte, agora - timedelta(minutes=PISO_PRESA)))
    if presas:
        mais_velha = min(p["criada_em"] for p in presas).astimezone(br)
        achou("r3-presa",
            f"ALERTA MoviZap Canal: {len(presas)} saída(s) presas em 'enviada' entre "
            f"{MIN_PRESA} e {PISO_PRESA} min atrás (a mais velha é de "
            f"{mais_velha:%d/%m %H:%M:%S}). O recibo chega pelo caminho de entrada: "
            f"isto é sintoma de surdez.")

    # ------------------------- régua 6: O PONTO CEGO DE 30/11
    # 🚨 POR QUE ELA EXISTE. Em 30/11 o Evolution RECEBEU 10 mensagens de
    # cliente e NÃO AVISOU o painel -- provavelmente porque, na ressincronização
    # pós-QR, o nó vem com `attrs.offline` e o Baileys grava como `append`, e só
    # `notify` dispara MESSAGES_UPSERT. As cinco réguas acima olham SURDEZ e
    # ficaram todas caladas: a entrada estava funcionando, o estado era `open`,
    # nada estava preso. Quem achou o buraco foi ELE, colando a conversa do
    # celular. Esta régua é a que teria achado sozinha.
    #
    # 📏 Compara CONJUNTO DE IDENTIFICADORES, não contagem: medido em 30/11, o
    # `mensagem.id_externo` do MoviZap é o mesmo `key->>'id'` do Evolution, e as
    # 56 entrantes do dia tinham todas o campo preenchido. Diferença de conjunto
    # é exata e NOMEIA a mensagem que falta; contagem só diria que há um buraco.
    #
    # ⚠️ A janela termina `ATRASO_R6` min atrás: mensagem de 10 segundos atrás
    # pode estar em trânsito, e acusá-la seria alarme falso a cada rodada.
    JANELA_R6, ATRASO_R6 = 65, 3
    # `reactionMessage` e `secretEncryptedMessage` NÃO viram linha em `mensagem`
    # por desenho (reação vai para `mensagem_reacao`; a cifrada o painel não
    # abre), então entram aqui como exceção legítima -- foi o que inflou a minha
    # primeira contagem de 10 para 13.
    TIPOS_SEM_LINHA = ("reactionMessage", "secretEncryptedMessage")

    de_r6 = agora - timedelta(minutes=JANELA_R6)
    ate_r6 = agora - timedelta(minutes=ATRASO_R6)
    sql_evo = (
        "select \"key\"->>'id' || '|' || coalesce(nullif(\"pushName\",''), "
        "\"key\"->>'remoteJid') || '|' || \"messageType\" "
        "from \"Message\" where (\"key\"->>'fromMe')::boolean = false "
        f"and \"messageTimestamp\" between {int(de_r6.timestamp())} "
        f"and {int(ate_r6.timestamp())} "
        f"and \"messageType\" not in {TIPOS_SEM_LINHA}")
    try:
        r = subprocess.run(
            ["docker", "exec", "movisat_postgres", "psql", "-U", "evolution",
             "-d", "evolution_db", "-t", "-A", "-c", sql_evo],
            capture_output=True, text=True, timeout=30, errors="replace")
        falhou_r6 = r.returncode != 0
    except Exception:  # noqa: BLE001
        falhou_r6, r = True, None

    if falhou_r6:
        # 🚨 A LIÇÃO DO DEFEITO 2: cegueira grita, não cala.
        achou("r6-cega", "AVISO MoviZap Canal: não consegui ler o banco do "
              "Evolution -- a régua de divergência Evolution x MoviZap está CEGA.")
    else:
        no_evo = {}
        for linha in (r.stdout or "").splitlines():
            if not linha.strip():
                continue
            partes = linha.split("|")
            if len(partes) >= 3:
                no_evo[partes[0]] = (partes[1], partes[2])
        no_painel = {
            x["id_externo"] for x in banco.varios(
                "SELECT id_externo FROM mensagem "
                "WHERE direcao = 'entrada' AND id_externo IS NOT NULL "
                "  AND criada_em BETWEEN %s AND %s", (de_r6, ate_r6))}
        sumidas = [(k, v) for k, v in no_evo.items() if k not in no_painel]
        # 🆕 11/12 (noite): a cópia em alta definição de uma mídia que JÁ ESTÁ
        # no painel não é mensagem perdida (`regras.copias_com_original`). Só
        # sai da conta com a original provada; sem prova, continua avisando.
        copias = regras.copias_com_original(
            banco, [k for k, v in sumidas if v[1] == regras.TIPO_COPIA])
        if copias:
            sumidas = [(k, v) for k, v in sumidas if k not in copias]
            if DIVERGENCIA:
                diga(f"({len(copias)} cópia(s) em alta definição de mídia que já "
                     f"está no painel: fora da divergência.)")
        if sumidas:
            quem = ", ".join(sorted({v[0] for _, v in sumidas}))
            achou("r6-divergencia",
                  f"ALERTA MoviZap Canal: {len(sumidas)} mensagem(ns) de cliente "
                  f"que o Evolution RECEBEU e o painel NÃO MOSTRA, nos últimos "
                  f"{JANELA_R6} min. De: {quem}. O canal pode parecer saudável e "
                  f"ainda assim haver conversa esperando resposta invisível. "
                  f"Para listar: scripts/canal_surdo.py --divergencia")
            if DIVERGENCIA:
                for k, (nome, tipo) in sorted(sumidas, key=lambda x: x[0]):
                    achou("r6-divergencia",
                          f"   - {nome} ({tipo}) id_externo={k}")

    # -------------------------- réguas 4 e 5: estado e a lição de 19/11
    canais = banco.varios(
        "SELECT id, nome, tipo, instancia FROM canal "
        "WHERE ativo AND instancia IS NOT NULL ORDER BY id")
except Exception as e:  # noqa: BLE001
    diga(f"ALERTA MoviZap Canal: não consegui consultar o banco "
         f"({e.__class__.__name__}: {e}).")
    sys.exit(0)

# 🆕 09/12: o estado do `atendimento`, para o teste de recibo e a segunda via.
estado_atendimento = ""

# 🆕 09/12: o que cada código de queda QUER DIZER, na língua de quem lê o aviso.
# 🔵 Dele: *"o aviso em si é inútil se não for fático, a mensagem precisa ser
# mais clara"*.
MOTIVOS = {401: "sessão encerrada: aparelho removido no WhatsApp ou logout feito aqui",
           428: "o Evolution desistiu depois do limite de QRs sem leitura",
           440: "a sessão foi aberta em outro lugar",
           500: "erro do servidor do WhatsApp"}


def _fato_da_queda(evolution, instancia: str) -> str:
    """Desde quando e por quê, lidos do Evolution, + o último cliente recebido."""
    partes = []
    try:
        info = next((i for i in evolution.instancias()
                     if (i.get("name") or i.get("instanceName")) == instancia), {}) or {}
        desde = info.get("disconnectionAt")
        if desde:
            # ⚠️ `disconnectionAt` vem em UTC com `Z` (memória de 08/12).
            quando = datetime.fromisoformat(str(desde).replace("Z", "+00:00")).astimezone(br)
            partes.append(f"desde {quando:%d/%m %H:%M}")
        cod = info.get("disconnectionReasonCode")
        if cod:
            partes.append(MOTIVOS.get(int(cod), f"código {cod}"))
    except Exception:  # noqa: BLE001 -- o fato é bônus; o alerta sai sem ele
        pass
    try:
        ult = banco.um("SELECT MAX(recebida_em) AS q FROM mensagem WHERE direcao = 'entrada'")
        if ult and ult["q"]:
            partes.append(f"último cliente recebido {ult['q'].astimezone(br):%d/%m %H:%M}")
    except Exception:  # noqa: BLE001
        pass
    return "; ".join(partes)


try:
    from movizap import evolution
    for c in canais:
        # 🚨 O `informativos` está `close` desde 24/11 por decisão dele e pede
        # QR novo. Alertar sobre ele todo dia é o aviso que ninguém lê.
        if c["tipo"] != "atendimento":
            continue
        # ⚠️ `evolution.estado` -- o nome foi LIDO da definição. Eu havia
        # escrito `estado_instancia` de cabeça, com um `hasattr` de guarda, e
        # isso teria CEGADO esta régua em silêncio (`M15`).
        estado = (evolution.estado(c["instancia"]) or "").lower()
        estado_atendimento = estado
        if estado and estado != "open":
            fato = _fato_da_queda(evolution, c["instancia"])
            achou("r4-estado",
                  f"CANAL DE ATENDIMENTO FORA DO AR: o WhatsApp está '{estado}'"
                  f"{' (' + fato + ')' if fato else ''}. Nenhuma mensagem entra "
                  f"nem sai. O que fazer: UMA pessoa pede UM QR em Configurações › "
                  f"Canais e escaneia na hora (roteiro em docs/17).")
        # A lição de 19/11: o pareamento já apagou esta decisão uma vez e os
        # grupos ficaram fora das 07:42 às 15:58.
        atuais = evolution.settings_atuais(c["instancia"]) or {}
        esperado = c["tipo"] != "atendimento"
        if "groupsIgnore" in atuais and bool(atuais["groupsIgnore"]) != esperado:
            achou("r5-groupsignore",
                f"ALERTA MoviZap Canal: groupsIgnore da {c['instancia']} está "
                f"{atuais['groupsIgnore']} e deveria ser {esperado} "
                f"(canal.tipo = {c['tipo']}). É a regressão de 19/11.")
except Exception as e:  # noqa: BLE001
    achou("r45-cega", f"AVISO MoviZap Canal: não consegui falar com o Evolution "
                  f"({e.__class__.__name__}: {e}) -- as réguas de estado e de "
                  f"groupsIgnore ficaram cegas.")

if not linhas:
    # 🚨 O SILÊNCIO É A REGRA.
    sys.exit(0)

for linha in linhas:
    diga(linha)

if not AVISAR:
    sys.exit(0)

# ------------------------------------------------------------ aviso por WhatsApp
numero = (settings.canal_aviso_numero or "").strip()
if not numero:
    diga("(MOVIZAP_CANAL_AVISO_NUMERO vazio no .env: nada foi enviado.)")
    sys.exit(0)

# 🚨 REPETIÇÃO MATA VIGIA. Com cron de 10 min, um defeito em curso mandaria
# mensagem a cada 10 min até alguém silenciar o vigia -- e vigia silenciado é
# vigia inexistente. É a mesma regra que o molde escreve em voz alta: "aviso que
# aparece todo dia vira aviso que ninguém lê".
#
# ⚠️ A supressão é só do ENVIO. A saída impressa sai sempre, em toda execução:
# quem lê o log ou abre sessão continua vendo o estado real. O que se evita é
# repetir no WhatsApp a mesma notícia que já foi dada.
SILENCIO_REPETICAO_MIN = 60
_marca = Path("/home/claude/logs/.canal_surdo_ultimo_aviso")
# A assinatura é o conjunto de réguas que dispararam, não o texto: o texto
# muda de minuto em minuto (contagens, horas) e faria toda execução parecer
# notícia nova.
# 🚨 SO OS CODIGOS DAS REGUAS -- nenhuma contagem, nenhuma hora, nenhum texto.
assinatura = "|".join(sorted(codigos))
try:
    if _marca.exists():
        antes, _, assin_antes = _marca.read_text(encoding="utf-8").partition("\n")
        # `.strip()` é higiene de ida-e-volta em arquivo, não afrouxamento da
        # regra: quem grava não põe `\n` final, mas um editor ou um `echo`
        # põem, e um `\n` perdido não pode derrotar a supressão.
        antes, assin_antes = antes.strip(), assin_antes.strip()
        idade = (agora - datetime.fromisoformat(antes)).total_seconds() / 60
        if assin_antes == assinatura and idade < SILENCIO_REPETICAO_MIN:
            diga(f"(mesmo alerta já avisado há {idade:.0f} min; "
                 f"não reenvio antes de {SILENCIO_REPETICAO_MIN} min.)")
            sys.exit(0)
except Exception as e:  # noqa: BLE001
    # 🚨 Falha ao LER a marca não pode engolir o aviso: na dúvida, avisa.
    diga(f"(não consegui ler a marca de repetição: {e.__class__.__name__}; "
         f"vou avisar de qualquer forma.)")

# ------------------------------------------------- 🆕 09/12: TESTE DE RECIBO
# 🔵 Dele: *"termos já um disparo de validação em caso de surdez, que não
# dependa do operador; esse disparo avisa se teve êxito ou não pela mensagem
# mesmo"*. Quando uma régua de SURDEZ acende com o canal `open`, o vigia manda
# uma mensagem curta ao número de aviso e espera o RECIBO: ele volta como
# `messages.update`, pelo MESMO caminho da entrada -- surdez mata o recibo.
# Recibo em até `ESPERA_RECIBO_S` = o canal ouve; sem recibo = surdez provada.
REGUAS_DE_SURDEZ = {"r2-silencio", "r3-presa", "r1-ciclo"}
ESPERA_RECIBO_S = 120
_ACKS = ("SERVER_ACK", "DELIVERY_ACK", "READ", "PLAYED")


def _teste_de_recibo(evo, numero: str) -> str:
    import time as _t
    enviado_em = datetime.now(br)
    r = evo.enviar_texto(settings.evolution_instancia, numero,
                         f"MoviZap - teste automático do canal ({enviado_em:%H:%M}). "
                         f"Se o recibo desta mensagem voltar, o canal está ouvindo.")
    chave = (r or {}).get("id_externo")
    if not chave:
        return (f"Teste de recibo {enviado_em:%H:%M}: o envio não devolveu id -- "
                f"não deu para medir.")
    inicio = _t.monotonic()
    while _t.monotonic() - inicio < ESPERA_RECIBO_S:
        achado = banco.um(
            "SELECT payload::jsonb->'data'->>'status' AS st FROM webhook_evento "
            " WHERE evento = 'messages.update' AND payload::jsonb->'data'->>'keyId' = %s "
            "   AND payload::jsonb->'data'->>'status' = ANY(%s) LIMIT 1",
            (chave, list(_ACKS)))
        if achado:
            return (f"Teste de recibo {enviado_em:%H:%M}: RECIBO VOLTOU em "
                    f"{_t.monotonic() - inicio:.0f} s ({achado['st']}) -- o canal ESTÁ "
                    f"ouvindo; o silêncio é falta de cliente.")
        _t.sleep(5)
    return (f"Teste de recibo {enviado_em:%H:%M}: a mensagem SAIU e o recibo NÃO "
            f"voltou em {ESPERA_RECIBO_S} s -- canal SURDO confirmado: as mensagens "
            f"de cliente não estão chegando ao painel.")


def _gravar_marca() -> None:
    try:
        _marca.parent.mkdir(parents=True, exist_ok=True)
        _marca.write_text(f"{agora.isoformat()}\n{assinatura}", encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass  # não gravar a marca só causa repetição, não perde alerta


# 🆕 11/12, dele: *"se o vigia consegue validar e depois já retorna se for
# cliente, acho que ambas não precisam chegar a mim - só quando não for de
# cliente ... não é eliminar a ação, é ter a necessidade de me avisar"*.
# 📏 Em 11/12, 4 avisos de "N min sem entrada" saíram com o teste de recibo, na
# MESMA mensagem, dizendo que o canal ouvia.
#   1. Antes de mandar o teste, procura-se a mesma prova no que JÁ CHEGOU: um
#      recibo recebido nos últimos minutos é o canal ouvindo, sem mandar nada.
#   2. Sem esse recibo, o teste ativo de 09/12 continua (uma mensagem curta).
#   3. Canal ouvindo: silêncio e saída presa ficam NO LOG e não vão para ele.
#      As outras réguas seguem avisando (`regras.o_que_ainda_avisa`).
#   4. Canal que NÃO ouve (ou teste que falhou): tudo como antes, e-mail junto.
a_avisar = list(achados)
whatsapp_serve = estado_atendimento == "open"
resultado = ""
if whatsapp_serve and codigos & REGUAS_DE_SURDEZ:
    canal_ouvindo = False
    mandou_teste = False
    try:
        prova = regras.recibo_recente(banco)
    except Exception:  # noqa: BLE001 -- sem a prova passiva, vale o teste ativo
        prova = None
    if prova:
        canal_ouvindo = True
        resultado = (f"Recibo recebido às {prova['recebido_em'].astimezone(br):%H:%M:%S} "
                     f"({prova['st']}) -- o canal ESTÁ ouvindo; o silêncio é falta de cliente.")
    else:
        mandou_teste = True
        try:
            from movizap import evolution as evo_t
            resultado = _teste_de_recibo(evo_t, numero)
        except Exception as e:  # noqa: BLE001
            resultado = f"Teste de recibo: falhou ao enviar ({e.__class__.__name__}: {e})."
        canal_ouvindo = "RECIBO VOLTOU" in resultado
    diga(resultado)
    a_avisar = regras.o_que_ainda_avisa(achados, canal_ouvindo)
    if canal_ouvindo and not a_avisar:
        diga("(o canal está ouvindo: é falta de cliente, não surdez. Registrado, sem aviso.)")
        if mandou_teste:
            # ⚠️ a marca vale para o teste também: sem ela, o teste (que é uma
            # mensagem) se repetiria a cada 10 min enquanto durasse o silêncio.
            _gravar_marca()
        sys.exit(0)
    if "SURDO" in resultado or "falhou" in resultado:
        whatsapp_serve = False  # o aviso vai também pela segunda via

texto = "MoviZap - Canal de atendimento\n\n" + "\n".join(t for _, t in a_avisar)
if resultado:
    texto += "\n\n" + resultado


avisado = False
if estado_atendimento == "open":
    try:
        from movizap import evolution as evo2
        evo2.enviar_texto(settings.evolution_instancia, numero, texto)
        avisado = True
        diga(f"(aviso enviado para {numero[:7]}…)")
    except Exception as e:  # noqa: BLE001
        # Falhar aqui não pode esconder o alerta: ele já foi impresso acima.
        diga(f"(não consegui enviar o aviso por WhatsApp: {e.__class__.__name__}: {e})")

# ---------------------------------------------- 🆕 09/12: A SEGUNDA VIA, e-mail
# O vigia avisava pelo MESMO canal que vigia: em 08/12 tentou 27 vezes e não
# conseguiu. Com o WhatsApp fora (ou surdo provado), o aviso vai por e-mail, da
# conta Gmail do painel para ela mesma -- é a dele, e o endereço sai do banco.
if not whatsapp_serve or not avisado:
    try:
        from movizap import enviar as enviar_email
        conta = banco.um("SELECT id, endereco FROM email_conta WHERE ativa ORDER BY id LIMIT 1")
        if not conta:
            diga("(segunda via: nenhuma conta de e-mail ativa no painel.)")
        else:
            enviar_email.enviar(conta["id"], conta["endereco"],
                                "MoviZap - Canal de atendimento", texto)
            avisado = True
            diga("(aviso enviado por e-mail, a segunda via.)")
    except Exception as e:  # noqa: BLE001
        diga(f"(segunda via: não consegui enviar o e-mail: {e.__class__.__name__}: {e})")

if avisado:
    _gravar_marca()
