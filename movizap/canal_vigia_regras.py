"""O que o vigia do canal AVISA e o que ele só REGISTRA (11/12/2026).

🔵 Dele (11/12): *"erros de mensagens para grupos, acho que não precisamos -- se
o vigia consegue validar e depois já retorna se for cliente, acho que ambas não
precisam chegar a mim - só quando não for de cliente ... não é eliminar a ação,
é ter a necessidade de me avisar, sendo que ele já sabe dizer e ver se é ok por
motivos de cliente e não de surdez de fato"*.

📏 O que foi medido no dia: das 12 mensagens que o vigia mandou a ele, 8 eram
"saída presa" de mensagem para GRUPO (as 17 saídas para grupo dos últimos 7
dias estão todas em `enviada`: grupo não devolve recibo de entrega neste canal)
e 4 eram "N min sem entrada" em que o PRÓPRIO vigia tinha acabado de provar,
pelo teste de recibo, que o canal ouvia.

A REGRA NOVA (`scripts/canal_surdo.py` usa estas funções):
  · a régua de saída presa não olha conversa de grupo (`SQL_PRESAS`);
  · antes de mandar o teste de recibo, o vigia procura a MESMA prova no que já
    chegou: um recibo (`messages.update`) recebido nos últimos minutos é o
    canal ouvindo, sem precisar mandar mensagem nenhuma (`recibo_recente`);
  · canal ouvindo = silêncio e saída presa são falta de cliente: ficam no log e
    NÃO vão para o WhatsApp dele (`o_que_ainda_avisa`). As outras réguas
    (estado do canal, ciclo de erro no log, divergência com o Evolution, vigia
    cego) continuam avisando sempre.

🚨 NADA DEIXA DE SER MEDIDO NEM DE SER ESCRITO NO LOG: o que muda é só quando a
mensagem sai para ele.
"""

# As réguas que o canal OUVINDO explica: sem cliente escrevendo não há entrada,
# e saída sem recibo de quem está com o celular desligado não é surdez.
# ⚠️ `r1-ciclo` (o erro de stream repetido no log do Evolution) NÃO entra aqui:
# é a impressão digital do defeito, e avisa mesmo com recibo voltando.
EXPLICADAS_POR_FALTA_DE_CLIENTE = frozenset({"r2-silencio", "r3-presa"})

# Os estados de recibo que servem de prova PASSIVA: os que vêm do APARELHO de
# quem recebeu (entregue, lida, ouvida). 🚨 `SERVER_ACK` fica de fora de
# propósito: é a resposta do servidor ao NOSSO envio, e não está medido que ela
# pare numa surdez (o envio funciona com o canal surdo). Na dúvida, a prova
# passiva exige o recibo que só chega se a entrada estiver chegando. O teste
# ativo de 09/12 segue com a régua que ele aprovou.
ACKS = ("DELIVERY_ACK", "READ", "PLAYED")

# Quanto tempo vale um recibo já chegado como prova de que o canal ouve. Pouco
# mais que o passo do cron (10 min): surdez que comece depois disso cai no
# teste ativo da execução seguinte.
RECIBO_VALE_MIN = 15

# 🚨 SEM GRUPO: `conversa.grupo_jid IS NULL`. Mensagem para grupo fica em
# `enviada` para sempre neste canal, e contá-la fazia a régua acusar surdez
# toda vez que alguém escrevia num grupo.
SQL_PRESAS = (
    "SELECT m.id, m.conversa_id, m.criada_em "
    "  FROM mensagem m JOIN conversa c ON c.id = m.conversa_id "
    " WHERE m.direcao = 'saida' AND m.entrega = 'enviada' "
    "   AND c.grupo_jid IS NULL "
    "   AND m.criada_em < %s AND m.criada_em > %s "
    " ORDER BY m.id")


def recibo_recente(banco, minutos: int = RECIBO_VALE_MIN) -> dict | None:
    """O último recibo que voltou pelo caminho de entrada nos últimos
    `minutos`, ou None. É a prova passiva de que o canal ouve."""
    return banco.um(
        "SELECT recebido_em, payload::jsonb->'data'->>'status' AS st "
        "  FROM webhook_evento "
        " WHERE evento = 'messages.update' "
        "   AND recebido_em >= now() - make_interval(mins => %s) "
        "   AND payload::jsonb->'data'->>'status' = ANY(%s) "
        " ORDER BY recebido_em DESC LIMIT 1", (int(minutos), list(ACKS)))


def o_que_ainda_avisa(achados: list[tuple[str, str]], canal_ouvindo: bool) -> list[tuple[str, str]]:
    """Dos achados `(código, texto)`, os que ainda vão para o WhatsApp dele.
    Com o canal ouvindo, saem os que a falta de cliente explica."""
    if not canal_ouvindo:
        return list(achados)
    return [(c, t) for c, t in achados if c not in EXPLICADAS_POR_FALTA_DE_CLIENTE]


# ---------------------------------------------------------------------------
# 🆕 11/12 (noite): A CÓPIA EM ALTA DEFINIÇÃO NÃO É MENSAGEM PERDIDA
# ---------------------------------------------------------------------------
# 📏 Medido em 11/12: o aviso das 17:30 ("1 mensagem que o Evolution recebeu e
# o painel não mostra", Raster Company) era um `associatedChildMessage` -- a
# cópia em alta definição que o WhatsApp manda como SEGUNDA mensagem, ligada à
# original (`messageAssociation.parentMessageKey`). A foto original estava na
# conversa desde 17:23:30. Nos últimos 30 dias foram 20 assim (18 de foto, 2 de
# vídeo), todas com a original no painel.
#
# 🚨 NÃO É "IGNORAR O TIPO": a cópia só deixa de contar quando a ORIGINAL dela
# ESTÁ no painel. Cópia cuja original não chegou é perda de verdade e continua
# avisando -- e se o painel nem tem o evento da cópia (o Evolution recebeu e
# não avisou, o caso de 30/11), não há como provar a original: avisa também.
TIPO_COPIA = "associatedChildMessage"


def mae_da_copia(payload) -> str | None:
    """O `id` da mensagem ORIGINAL de uma cópia, lido do evento do webhook.
    A associação vem em um de dois lugares, e os dois foram vistos na base."""
    if isinstance(payload, str):
        import json
        try:
            payload = json.loads(payload)
        except ValueError:
            return None
    msg = ((payload or {}).get("data") or {}).get("message") or {}
    filho = ((msg.get(TIPO_COPIA) or {}).get("message")) or {}
    for contexto in (msg.get("messageContextInfo"), filho.get("messageContextInfo")):
        chave = (((contexto or {}).get("messageAssociation") or {}).get("parentMessageKey") or {})
        if chave.get("id"):
            return str(chave["id"])
    return None


def copias_com_original(banco, ids: list[str]) -> set[str]:
    """Dos `ids` (mensagens do tipo cópia que o painel não mostra), os que são
    cópia de uma original que ESTÁ no painel. Só estes saem da divergência."""
    ids = [i for i in (ids or []) if i]
    if not ids:
        return set()
    maes = {}
    for l in banco.varios(
            "SELECT id_externo, payload FROM webhook_evento "
            " WHERE evento = 'messages.upsert' AND id_externo = ANY(%s)", (ids,)):
        mae = mae_da_copia(l["payload"])
        if mae:
            maes[l["id_externo"]] = mae
    if not maes:
        return set()
    presentes = {x["id_externo"] for x in banco.varios(
        "SELECT id_externo FROM mensagem WHERE id_externo = ANY(%s)",
        (sorted(set(maes.values())),))}
    return {copia for copia, mae in maes.items() if mae in presentes}
