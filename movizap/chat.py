"""ATD_6.1 — chat entre atendentes.

Resolve "falar sobre qualquer coisa". A **nota interna** resolve "falar sobre
ESTA conversa" e continua onde está — as duas convivem de propósito.

🚨 NADA AQUI TOCA EM `conversa` NEM EM `mensagem`. É a decisão da migração 026:
tabelas próprias, para que nenhuma consulta sobre conversa de cliente precise
lembrar de filtrar chat interno. Filtro que precisa ser lembrado em seis
lugares é defeito esperando data.

⚠️ NÃO É CANAL DE CLIENTE. Nada daqui sai para o WhatsApp, e não existe caminho
para isso — este módulo não conhece o `evolution`.
"""
import logging
from datetime import datetime, timezone

from . import banco
from . import midia as midia_mod

log = logging.getLogger(__name__)

TETO_TEXTO = 4000

# 🔵 25 MB, DECIDIDO POR ELE EM 22/09, junto do pedido de anexo no chat
# interno ("igual no aberto"). É o mesmo teto da conversa com o cliente, por
# simetria — e a simetria aqui é escolha, não imposição: anexo interno não
# passa pelo WhatsApp, então ninguém de fora impõe este número.
#
# ⚠️ O TETO É CONFERIDO LENDO, na rota, e não pelo `content-length` que o
# navegador manda — cabeçalho é o que o cliente DIZ, não o que ele envia.
# 🔵 02/12: 25 -> 75 MB. ⚠️ Este e o *"Movizap interno"* que ele usou como
# regua -- e ele nunca teve lista branca de extensao, so teto.
TETO_ARQUIVO_MB = 75
TETO_ARQUIVO = TETO_ARQUIVO_MB * 1024 * 1024

# 🔵 TETO MEU, ROTULADO COMO MEU. Não há decisão do usuário sobre quantas
# pessoas se pode chamar numa mensagem; 20 é maior que a equipe inteira (5
# atendentes hoje), então na prática ele não morde ninguém — existe só para
# que uma lista vinda do cliente não vire uma inserção sem fim.
# **Limite é decisão dele:** se um dia isto apertar, o número é dele, não meu.
TETO_MENCOES = 20

# 🔵 16/10: reagir no Chat interno "como do externo". OS MESMOS SEIS da Caixa
# (`REACOES` em CaixaDeEntrada.vue), escritos por codepoint para não depender
# de como o editor grava o coração (U+2764 + U+FE0F). Lista fechada de
# propósito: sem ela a rota aceitaria qualquer texto e viraria um segundo
# campo de mensagem. Há teste que confere que as três listas são iguais.
REACOES = ("\U0001F44D", "❤️", "\U0001F602",
           "\U0001F62E", "\U0001F622", "\U0001F64F")

# ⚠️ TETO DOS ACERTOS DA BUSCA, DECLARADO -- o mesmo 200 da Caixa
# (`conversas.TETO_ACHADOS_NA_CONVERSA`). Termo largo casa com quase tudo, e
# devolver tudo não ajuda a achar nada; o que não pode é encostar calado. A
# rota devolve `limitado` e a tela diz que está vendo os primeiros.
TETO_ACHADOS = 200


def _chave_do_par(a: int, b: int) -> str:
    """'menor:maior' — a chave que impede sala duplicada para o mesmo par.

    🚨 Precisa ser a MESMA string independente de quem começou a conversa.
    Ordenar é o que garante isso: sem ordenar, `12:34` e `34:12` seriam duas
    salas para as mesmas duas pessoas.
    """
    return f"{min(a, b)}:{max(a, b)}"


def abrir_direta(eu: int, outro: int) -> dict:
    """Acha ou cria a sala direta entre duas pessoas.

    🚨 `ON CONFLICT` NA CHAVE DO PAR, não "procura e depois insere". Dois
    atendentes clicando um no outro no mesmo segundo passariam os dois pela
    busca antes de qualquer inserção, e criariam duas salas -- a conversa se
    partiria em duas metades sem nada acusar.
    """
    if eu == outro:
        return {"ok": False, "motivo": "Não dá para conversar consigo mesmo."}

    alvo = banco.um("SELECT id, nome, ativo FROM atendente WHERE id = %s",
                    (outro,))
    if not alvo:
        return {"ok": False, "motivo": "Atendente não encontrado."}
    if not alvo["ativo"]:
        return {"ok": False, "motivo": f"{alvo['nome']} está inativo."}

    par = _chave_do_par(eu, outro)
    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO chat_sala (tipo, par) VALUES ('direta', %s)
               ON CONFLICT (par) DO UPDATE SET par = EXCLUDED.par
               RETURNING id""", (par,))
        sala_id = cur.fetchone()["id"]
        # Conflito esperado se ignora: reabrir a sala não pode zerar o
        # `lido_ate` de ninguém -- isso faria tudo voltar a parecer não lido.
        for pessoa in (eu, outro):
            cur.execute(
                """INSERT INTO chat_membro (sala_id, atendente_id)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (sala_id, pessoa))
    return {"ok": True, "sala_id": sala_id, "com": alvo["nome"]}


TETO_NOME_GRUPO = 60


def criar_grupo(nome: str, criador: int, membros: list[int]) -> dict:
    """Cria um grupo e põe o criador junto com quem ele escolheu.

    ⚠️ O CRIADOR ENTRA SEMPRE, mesmo que não esteja na lista. Criar um grupo e
    ficar de fora dele não é caso de uso -- é engano de quem montou a lista.

    ⚠️ GRUPO NÃO TEM CHAVE DE PAR. Dois grupos com o mesmo nome são grupos
    diferentes, e é assim de propósito: "Financeiro" criado hoje e "Financeiro"
    criado ano que vem não são a mesma conversa. O CHECK do banco garante que
    grupo tem `nome` e não tem `par`.
    """
    nome = (nome or "").strip()
    if not nome:
        return {"ok": False, "motivo": "O grupo precisa de um nome."}
    if len(nome) > TETO_NOME_GRUPO:
        return {"ok": False,
                "motivo": f"Nome passa de {TETO_NOME_GRUPO} caracteres."}

    escolhidos = {int(m) for m in (membros or [])} | {criador}
    validos = {r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE ativo AND id = ANY(%s)",
        (sorted(escolhidos),))}
    fora = escolhidos - validos
    if fora:
        return {"ok": False,
                "motivo": f"Atendente inativo ou inexistente: {sorted(fora)}"}
    if len(validos) < 2:
        return {"ok": False, "motivo": "Um grupo precisa de mais alguém."}

    with banco.cursor() as cur:
        cur.execute(
            "INSERT INTO chat_sala (tipo, nome) VALUES ('grupo', %s) RETURNING id",
            (nome,))
        sala_id = cur.fetchone()["id"]
        for pessoa in sorted(validos):
            cur.execute(
                """INSERT INTO chat_membro (sala_id, atendente_id)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""", (sala_id, pessoa))
    log.info("grupo %s criado por %s com %s membros",
             sala_id, criador, len(validos))
    return {"ok": True, "sala_id": sala_id, "nome": nome,
            "membros": len(validos)}


def membros(sala_id: int, eu: int | None = None) -> list[dict]:
    """Quem está na sala. Com `eu`, marca qual dos membros é quem perguntou.

    ⚠️ MESMO PADRÃO DO `minha` DAS MENSAGENS: quem sabe quem é "eu" nesta
    requisição é quem a atendeu. A tela comparando ids por conta própria é o
    tipo de coisa que passa a mentir quando a sessão muda de forma.
    """
    linhas = banco.varios(
        """SELECT m.atendente_id, a.nome, m.entrou_em,
                  (m.atendente_id = %s) AS sou_eu
             FROM chat_membro m JOIN atendente a ON a.id = m.atendente_id
            WHERE m.sala_id = %s ORDER BY m.entrou_em, a.nome""", (eu, sala_id))
    # 🆕 09/12: o recado "Como você está hoje?" de cada membro.
    from . import recado as _recado
    recados = _recado.de_varios([l["atendente_id"] for l in linhas])
    # 🆕 17/12: o tema de cada membro -- é o enfeite que os colegas veem em volta da foto.
    from . import tema as _tema
    temas = _tema.de_varios([l["atendente_id"] for l in linhas])
    for l in linhas:
        l["recado"] = recados.get(l["atendente_id"])
        l["tema"] = temas.get(l["atendente_id"])
    return linhas


def adicionar_ao_grupo(sala_id: int, quem_pede: int, novo: int) -> dict:
    """Chama alguém para um grupo. Só quem está dentro pode chamar.

    ⚠️ NÃO VALE PARA SALA DIRETA: conversa de duas pessoas que vira de três é
    outra conversa, e transformá-la escondido faria as duas primeiras
    descobrirem a terceira lendo o histórico.
    """
    sala = banco.um("SELECT id, tipo FROM chat_sala WHERE id = %s", (sala_id,))
    if not sala:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if sala["tipo"] != "grupo":
        return {"ok": False,
                "motivo": "Conversa direta não recebe gente. Crie um grupo."}
    if not e_membro(sala_id, quem_pede):
        return {"ok": False, "motivo": "Você não está neste grupo."}

    alvo = banco.um("SELECT id, nome, ativo FROM atendente WHERE id = %s", (novo,))
    if not alvo:
        return {"ok": False, "motivo": "Atendente não encontrado."}
    if not alvo["ativo"]:
        return {"ok": False, "motivo": f"{alvo['nome']} está inativo."}
    if e_membro(sala_id, novo):
        return {"ok": True, "sala_id": sala_id, "nome": alvo["nome"],
                "ja_estava": True}

    # 🚨 `lido_ate` fica NULO de propósito: quem entra agora NÃO ganha o
    # histórico como "já lido", mas também não recebe um contador com tudo que
    # foi dito antes dele. Quem chega vê a conversa e o contador conta a partir
    # da próxima mensagem -- por isso o `lido_ate` recebe o último id atual.
    ultimo = banco.um(
        "SELECT max(id) AS id FROM chat_mensagem WHERE sala_id = %s", (sala_id,))
    # Sair do grupo apaga a linha, então voltar é INSERT limpo -- o
    # `DO NOTHING` é só a rede para o clique duplo.
    banco.executar(
        """INSERT INTO chat_membro (sala_id, atendente_id, lido_ate)
           VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""",
        (sala_id, novo, (ultimo or {}).get("id")))
    return {"ok": True, "sala_id": sala_id, "nome": alvo["nome"]}


def sair_do_grupo(sala_id: int, eu: int) -> dict:
    """Sai de um grupo. A sala continua para os outros.

    ⚠️ Não apaga a sala nem quando sai o último: as mensagens são o registro
    do que foi combinado, e apagar conversa por esvaziamento perderia isso sem
    ninguém pedir.
    """
    sala = banco.um("SELECT id, tipo FROM chat_sala WHERE id = %s", (sala_id,))
    if not sala:
        return {"ok": False, "motivo": "Conversa não encontrada."}
    if sala["tipo"] != "grupo":
        return {"ok": False, "motivo": "Não dá para sair de uma conversa direta."}
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está neste grupo."}
    banco.executar(
        "DELETE FROM chat_membro WHERE sala_id = %s AND atendente_id = %s",
        (sala_id, eu))
    return {"ok": True, "sala_id": sala_id}


def esconder(sala_id: int, eu: int) -> dict:
    """Tira a conversa da MINHA lista. Não apaga nada, e não afeta o outro.

    Pedido dele em 27/08: *"botão de excluir conversa"*, na tela que ele mandou
    desenhar como a caixa de entrada do WhatsApp.

    🚨 É O QUE "EXCLUIR CONVERSA" FAZ NO WHATSAPP, e é a única versão segura.
    Apagar a sala levaria junto o histórico da OUTRA pessoa, que não pediu nada
    e não tem como desfazer -- e conversa interna é prova de combinado: quem
    disse o quê sobre um atendimento.

    ⚠️ VOLTA SOZINHA na próxima mensagem. Guardar ATÉ QUE MENSAGEM foi
    escondida, em vez de um booleano, é o que permite isso sem um segundo
    lugar para saber quando ela reaparece.
    """
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}
    # 🆕 09/12: as Anotações são FIXAS (dele: "conversa fixa interna").
    if _tipo_da_sala(sala_id) == TIPO_ANOTACOES:
        return {"ok": False, "motivo": "As Anotações ficam sempre na lista."}
    ultima = banco.um(
        "SELECT COALESCE(MAX(id), 0) AS id FROM chat_mensagem WHERE sala_id = %s",
        (sala_id,))
    banco.executar(
        "UPDATE chat_membro SET oculta_ate_id = %s "
        " WHERE sala_id = %s AND atendente_id = %s",
        (ultima["id"], sala_id, eu))
    log.info("chat: sala %s escondida para %s ate a mensagem %s",
             sala_id, eu, ultima["id"])
    return {"ok": True, "sala_id": sala_id, "ate_id": ultima["id"]}


def mostrar(sala_id: int, eu: int) -> dict:
    """Desfaz o esconder. Abrir a conversa pelo endereço dela já faz isto."""
    banco.executar(
        "UPDATE chat_membro SET oculta_ate_id = NULL "
        " WHERE sala_id = %s AND atendente_id = %s", (sala_id, eu))
    return {"ok": True, "sala_id": sala_id}


def _eh_owner(atendente_id: int) -> bool:
    """🔵 05/10: mensagem apagada no Chat interno some o CONTEÚDO para todos --
    só o owner continua vendo o que dizia (*"apagar mesmo e não deixar
    registrado o que dizia, somente ao owner deixar para ver"*). O texto fica
    no banco (senão o owner não veria), mas a leitura é que o esconde."""
    r = banco.um("SELECT owner FROM atendente WHERE id = %s", (atendente_id,))
    return bool(r and r["owner"])


def salas(eu: int) -> list[dict]:
    """As salas desta pessoa, com quem é, a última mensagem e o não lido.

    ⚠️ Ordena por atividade e não por nome: o que acabou de chegar tem de
    estar no topo, como em qualquer chat.
    """
    linhas = banco.varios(
        """
        SELECT s.id, s.tipo, s.nome,
               -- 🚨 SÓ NA SALA DIRETA o "com" é a outra pessoa. Sem o
               -- `CASE`, um grupo de cinco mostraria o nome de UM membro
               -- qualquer (o LIMIT 1 escolhe sem critério) no lugar do nome
               -- do grupo -- e a lista ficaria com salas que ninguém
               -- reconhece.
               CASE WHEN s.tipo = 'direta' THEN
                 (SELECT a.nome FROM chat_membro m2
                    JOIN atendente a ON a.id = m2.atendente_id
                   WHERE m2.sala_id = s.id AND m2.atendente_id <> %s
                   LIMIT 1)
               END AS com,
               -- 🚨 O ESTADO DA OUTRA PESSOA. `atendente.estado` existe desde
               -- a migração 001 e NENHUMA tela o usava. Num canal interno é
               -- ele que responde a pergunta que se faz antes de escrever:
               -- adianta chamar agora? Só na sala direta -- num grupo de
               -- cinco, o estado de quem?
               CASE WHEN s.tipo = 'direta' THEN
                 (SELECT a.estado FROM chat_membro m4
                    JOIN atendente a ON a.id = m4.atendente_id
                   WHERE m4.sala_id = s.id AND m4.atendente_id <> %s
                   LIMIT 1)
               END AS com_estado,
               -- 🔵 05/10: estado_automatico + id do outro, para o rótulo do
               -- offline virar "Ausente" dentro do turno (em_jornada anexado
               -- depois). Os marcadores abaixo são todos `eu`, então a ordem
               -- posicional não importa -- seis iguais. (Nada de marcador no
               -- comentário: o driver conta e desalinha -- aconteceu aqui.)
               CASE WHEN s.tipo = 'direta' THEN
                 (SELECT a.estado_automatico FROM chat_membro m5
                    JOIN atendente a ON a.id = m5.atendente_id
                   WHERE m5.sala_id = s.id AND m5.atendente_id <> %s
                   LIMIT 1)
               END AS com_estado_auto,
               CASE WHEN s.tipo = 'direta' THEN
                 (SELECT m6.atendente_id FROM chat_membro m6
                   WHERE m6.sala_id = s.id AND m6.atendente_id <> %s
                   LIMIT 1)
               END AS com_id,
               (SELECT count(*) FROM chat_membro m3
                 WHERE m3.sala_id = s.id) AS qtd_membros,
               u.texto  AS ultima_mensagem,
               u.apagada_em AS ultima_apagada_em,
               u.criada_em AS ultima_em,
               ua.nome  AS ultimo_autor,
               (SELECT count(*) FROM chat_mensagem x
                 WHERE x.sala_id = s.id
                   AND x.atendente_id <> %s
                   AND x.id > COALESCE(m.lido_ate, 0)) AS nao_lidas
          FROM chat_membro m
          JOIN chat_sala s ON s.id = m.sala_id
          LEFT JOIN LATERAL (
                SELECT id, texto, criada_em, atendente_id, apagada_em FROM chat_mensagem c
                 WHERE c.sala_id = s.id ORDER BY c.id DESC LIMIT 1
          ) u ON true
          LEFT JOIN atendente ua ON ua.id = u.atendente_id
         WHERE m.atendente_id = %s
           -- 🚨 A CONVERSA ESCONDIDA SOME DA LISTA, E VOLTA SOZINHA quando
           -- chega mensagem nova (migração 038). Esconder não pode virar um
           -- jeito de deixar de receber recado da equipe.
           --
           -- ⚠️ SALA VAZIA ESCONDIDA CONTINUA ESCONDIDA: sem o `COALESCE`, uma
           -- conversa sem nenhuma mensagem teria `u.id` NULL e o `>` daria
           -- NULL -- que não é verdadeiro, mas também não é o que se quer
           -- dizer. Com o zero, a comparação é explícita.
           AND (m.oculta_ate_id IS NULL
                OR COALESCE(u.id, 0) > m.oculta_ate_id)
         ORDER BY COALESCE(u.criada_em, s.criada_em) DESC
        """,
        # 🚨 SEIS `%s` desde 05/10 (eram quatro). `com_estado`, `com_estado_auto`
        # e `com_id` põem placeholders no meio e psycopg casa por POSIÇÃO -- mas
        # TODOS são `eu`, então seis iguais e a ordem não muda nada.
        #
        # ⚠️ E ESTE COMENTÁRIO FICA FORA DAS ASPAS. Escrevi-o dentro da string
        # na primeira tentativa: o `%s` do próprio texto virou um placeholder
        # extra e o psycopg recusou a consulta. Comentário dentro de SQL é SQL.
        (eu, eu, eu, eu, eu, eu))
    # 🔵 05/10: quem do outro lado da sala direta está dentro do turno agora --
    # a tela usa para o offline automático virar "Ausente".
    from .operacao import em_jornada_agora
    comids = {l["com_id"] for l in linhas if l.get("com_id")}
    em_turno = em_jornada_agora(comids) if comids else set()
    # 🔵 05/10: quem do outro lado tem foto (Minha conta) -- a tela usa a foto
    # em vez das iniciais na sala direta. Servida por /api/atendentes/{id}/foto.
    com_fotos = {r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE id = ANY(%s) AND foto IS NOT NULL",
        (list(comids),))} if comids else set()
    # 🔵 13/11: os minutos do estado de quem esta do outro lado da sala direta.
    com_minutos = minutos_no_estado(comids) if comids else {}
    # 🆕 09/12: o recado "Como você está hoje?" de quem está do outro lado
    # (dele: *"igual tem no whatsapp e tinha no MSN"*). Uma consulta só.
    from . import recado as _recado
    com_recados = _recado.de_varios(comids)
    # 🆕 17/12: e o tema dele (o enfeite em volta da foto).
    from . import tema as _tema
    com_temas = _tema.de_varios(comids)
    for l in linhas:
        l["com_em_jornada"] = l.get("com_id") in em_turno
        l["com_tem_foto"] = l.get("com_id") in com_fotos
        l["com_estado_minutos"] = com_minutos.get(l.get("com_id"))
        l["com_recado"] = com_recados.get(l.get("com_id"))
        l["com_tema"] = com_temas.get(l.get("com_id"))
    # 🔵 05/10: a prévia não pode mostrar o texto de uma última mensagem
    # apagada para quem não é owner.
    if not _eh_owner(eu):
        for l in linhas:
            if l.get("ultima_apagada_em"):
                l["ultima_mensagem"] = None
    # 🆕 09/12: a sala de Anotações tem nome fixo e vai SEMPRE para o topo
    # (ordenação estável: o resto segue por atividade).
    for l in linhas:
        if l.get("tipo") == TIPO_ANOTACOES:
            l["nome"] = NOME_ANOTACOES
    linhas.sort(key=lambda l: 0 if l.get("tipo") == TIPO_ANOTACOES else 1)
    return linhas


TIPO_ANOTACOES = "anotacoes"
NOME_ANOTACOES = "Anotações"


def _tipo_da_sala(sala_id: int) -> str | None:
    r = banco.um("SELECT tipo FROM chat_sala WHERE id = %s", (sala_id,))
    return r["tipo"] if r else None


def anotacoes(eu: int) -> dict:
    """🆕 09/12: a sala FIXA "Anotações" desta pessoa -- devolve ou cria.

    🔵 Dele: *"possibilidade de ter uma conversa fixa interna chamada
    'Anotações'"*. Uma por pessoa, só ela dentro, sempre no topo da lista.

    🚨 NASCE AQUI (POST), NÃO NA LEITURA DA LISTA: leitura que escreve vaza na
    suíte e em quem só olha. A tela mostra o atalho fixo e chama isto no clique.
    ⚠️ `par = 'notas:<id>'` usa a chave única da sala direta: dois cliques ao
    mesmo tempo dão a mesma sala. Sem a migração 139 o banco recusa o tipo, e a
    resposta diz isso em vez de estourar.
    """
    par = f"notas:{eu}"
    try:
        with banco.cursor() as cur:
            cur.execute(
                """INSERT INTO chat_sala (tipo, par) VALUES (%s, %s)
                   ON CONFLICT (par) DO NOTHING RETURNING id""",
                (TIPO_ANOTACOES, par))
            linha = cur.fetchone()
            if not linha:
                cur.execute("SELECT id FROM chat_sala WHERE par = %s", (par,))
                linha = cur.fetchone()
            cur.execute(
                """INSERT INTO chat_membro (sala_id, atendente_id) VALUES (%s, %s)
                   ON CONFLICT DO NOTHING""", (linha["id"], eu))
    except Exception as e:  # noqa: BLE001 -- só a recusa do banco (migração)
        if "chat_sala" not in str(e):
            raise
        log.warning("chat: Anotações indisponíveis (migração 139?): %s", e)
        return {"ok": False,
                "motivo": "As Anotações ainda não estão disponíveis neste servidor."}
    return {"ok": True, "sala_id": linha["id"], "nome": NOME_ANOTACOES}


def anexos(sala_id: int, eu: int, limite: int = 500) -> dict:
    """🆕 09/12: o HUB DE ANEXOS da sala, do mais novo para o mais antigo.

    🔵 Dele: *"o hub de anexos; também a partir dele, andar nas mídias, por
    tipo, para esquerda e direita"* -- e, no mesmo dia, em MODAL.
    🚨 MESMA RÉGUA DA LISTA DE MENSAGENS: só quem está na sala; anexo de
    mensagem apagada não aparece para quem não é owner (regra de 05/10).
    """
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}
    linhas = banco.varios(
        """SELECT c.id AS mensagem_id, c.midia_id, c.criada_em, c.texto,
                  c.apagada_em, a.nome AS autor, md.mime,
                  md.nome_original AS nome, md.tamanho
             FROM chat_mensagem c
             JOIN midia md ON md.id = c.midia_id
             JOIN atendente a ON a.id = c.atendente_id
            WHERE c.sala_id = %s
            ORDER BY c.id DESC LIMIT %s""", (sala_id, limite))
    dono = _eh_owner(eu)
    familia = {"image": "imagem", "video": "video", "audio": "audio"}
    itens, contagem = [], {"imagem": 0, "video": 0, "audio": 0, "documento": 0}
    for l in linhas:
        if l["apagada_em"] and not dono:
            continue
        tipo = familia.get((l["mime"] or "").split("/")[0], "documento")
        contagem[tipo] += 1
        itens.append({"mensagem_id": l["mensagem_id"], "midia_id": l["midia_id"],
                      "tipo": tipo, "mime": l["mime"], "nome": l["nome"],
                      "tamanho": l["tamanho"], "autor": l["autor"],
                      "texto": (l["texto"] or "").strip() or None,
                      "criada_em": l["criada_em"]})
    return {"ok": True, "sala_id": sala_id, "contagem": contagem, "itens": itens}


def e_membro(sala_id: int, eu: int) -> bool:
    """A régua de acesso: só quem está na sala lê e escreve nela.

    🚨 DIFERENTE DA CONVERSA DE CLIENTE, AQUI O ISOLAMENTO É REAL. Conversa de
    cliente é responsabilidade coletiva e qualquer atendente pode ler. Conversa
    entre duas pessoas não é -- ler a conversa alheia não é "colaborar".
    """
    return banco.um(
        "SELECT 1 FROM chat_membro WHERE sala_id = %s AND atendente_id = %s",
        (sala_id, eu)) is not None


def mensagens(sala_id: int, eu: int, limite: int = 500) -> list[dict]:
    """As mensagens da sala, das mais antigas para as mais novas.

    ⚠️ Pega as N mais RECENTES e reordena — o mesmo cuidado do `conversas`:
    `ORDER BY id ASC LIMIT n` devolveria o começo da sala e esconderia o que
    acabou de ser dito.
    """
    linhas = banco.varios(
        """SELECT * FROM (
               SELECT c.id, c.texto, c.criada_em, c.atendente_id,
                      a.nome AS autor, (c.atendente_id = %s) AS minha,
                      c.midia_id, md.mime AS midia_mime,
                      md.nome_original AS midia_nome, md.tamanho AS midia_tamanho,
                      c.editada_em, c.conteudo_original, c.apagada_em,
                      c.citada_id, q.texto AS citada_texto,
                      q.midia_id AS citada_midia_id, qmd.mime AS citada_midia_mime,
                      qa.nome AS citada_autor, q.apagada_em AS citada_apagada_em,
                      COALESCE((
                          SELECT MIN(COALESCE(cm.lido_ate, 0))
                            FROM chat_membro cm
                           WHERE cm.sala_id = c.sala_id
                             AND cm.atendente_id != c.atendente_id
                      ), 0) >= c.id AS lida
                 FROM chat_mensagem c
                 JOIN atendente a ON a.id = c.atendente_id
                 LEFT JOIN midia md ON md.id = c.midia_id
                 LEFT JOIN chat_mensagem q ON q.id = c.citada_id
                 LEFT JOIN atendente qa ON qa.id = q.atendente_id
                 LEFT JOIN midia qmd ON qmd.id = q.midia_id
                WHERE c.sala_id = %s
                ORDER BY c.id DESC LIMIT %s
           ) recentes ORDER BY id""", (eu, sala_id, limite))
    _juntar_mencoes(linhas, eu)
    _juntar_reacoes(linhas, eu)
    # 🔵 05/10: apagada no Chat interno some o conteúdo para todos menos o owner
    # -- texto, histórico de edição e mídia. `apagada_em` continua indo, para a
    # tela desenhar "mensagem excluída"; sem conteúdo, o botão "ver o que dizia"
    # (condicionado a `texto || midia_id`) nem aparece para quem não é owner.
    # 🚨 07/10: A CITAÇÃO VAZAVA. Quem respondeu a uma mensagem depois apagada
    # carregava o texto dela em `citada_texto` para todo mundo. Mesma regra.
    if not _eh_owner(eu):
        for l in linhas:
            if l.get("apagada_em"):
                l["texto"] = None
                l["conteudo_original"] = None
                l["midia_id"] = None
                l["midia_mime"] = None
                l["midia_nome"] = None
                l["midia_tamanho"] = None
                # 16/10: a reação é sobre o conteúdo -- "❤️ 3" embaixo de
                # "mensagem excluída" diria que havia algo de que gostar.
                l["reacoes"] = []
                l["minha_reacao"] = None
            if l.get("citada_apagada_em"):
                l["citada_texto"] = None
                l["citada_midia_id"] = None
                l["citada_midia_mime"] = None
    return linhas


def _juntar_mencoes(linhas: list[dict], eu: int) -> None:
    """Pendura em cada mensagem quem ela chamou.

    ⚠️ UMA CONSULTA PARA A JANELA INTEIRA, não uma por mensagem. São até 500
    mensagens por sala; consultar de uma em uma seria 500 idas ao banco para
    desenhar uma tela.

    ⚠️ `me_chamou` vem pronto do backend. A tela não deve descobrir isso
    comparando ids: quem sabe quem é "eu" nesta requisição é quem a atendeu.
    """
    if not linhas:
        return
    ids = [linha["id"] for linha in linhas]
    por_mensagem: dict[int, list[dict]] = {}
    for m in banco.varios(
        """SELECT mc.mensagem_id, mc.atendente_id, a.nome
             FROM chat_mencao mc
             JOIN atendente a ON a.id = mc.atendente_id
            WHERE mc.mensagem_id = ANY(%s)
            ORDER BY a.nome""", (ids,)):
        por_mensagem.setdefault(m["mensagem_id"], []).append(
            {"id": m["atendente_id"], "nome": m["nome"]})
    for linha in linhas:
        chamados = por_mensagem.get(linha["id"], [])
        linha["mencionados"] = chamados
        linha["me_chamou"] = any(c["id"] == eu for c in chamados)


def _juntar_reacoes(linhas: list[dict], eu: int) -> None:
    """Pendura em cada mensagem as reações, agrupadas por emoji.

    Formato: `reacoes = [{emoji, n, minha, nomes}]`, do mais usado para o
    menos, e `minha_reacao` = o emoji que EU pus, ou None.

    ⚠️ OS NOMES VÊM JUNTO, e é aí que difere da Caixa. Lá quem reage é o
    cliente e um "nós" coletivo; aqui são colegas, e num grupo de quinze "👍 4"
    sem dizer quem não responde a pergunta que a reação existe para responder.

    ⚠️ UMA CONSULTA PARA A JANELA INTEIRA, pelo mesmo motivo das menções.
    """
    for linha in linhas:
        linha["reacoes"] = []
        linha["minha_reacao"] = None
    if not linhas:
        return
    por_id = {linha["id"]: linha for linha in linhas}
    grupos: dict[int, dict[str, dict]] = {}
    for r in banco.varios(
        """SELECT r.mensagem_id, r.emoji, r.atendente_id, a.nome
             FROM chat_reacao r
             JOIN atendente a ON a.id = r.atendente_id
            WHERE r.mensagem_id = ANY(%s)
            ORDER BY r.em, a.nome""", (list(por_id),)):
        g = grupos.setdefault(r["mensagem_id"], {}).setdefault(
            r["emoji"], {"emoji": r["emoji"], "n": 0, "minha": False, "nomes": []})
        g["n"] += 1
        g["nomes"].append(r["nome"])
        if r["atendente_id"] == eu:
            g["minha"] = True
            por_id[r["mensagem_id"]]["minha_reacao"] = r["emoji"]
    for mensagem_id, por_emoji in grupos.items():
        # `sorted` é estável: empate fica na ordem de chegada, que é a do SQL.
        por_id[mensagem_id]["reacoes"] = sorted(
            por_emoji.values(), key=lambda g: -g["n"])


def reagir(sala_id: int, mensagem_id: int, eu: int, emoji: str) -> dict:
    """Reajo a uma mensagem da sala. 🔵 16/10, "como do externo".

    ⚠️ EMOJI VAZIO TIRA A REAÇÃO -- o mesmo gesto da Caixa e do WhatsApp:
    não existe "remover", existe reagir com nada. Reagir de novo com OUTRO
    emoji troca; a chave `(mensagem, atendente)` é a trava de uma por pessoa.

    🚨 MENSAGEM APAGADA NÃO RECEBE REAÇÃO. O conteúdo some para quem não é
    owner (05/10); reagir ao vazio seria reagir a algo que ninguém vê.

    ⚠️ REAGIR À PRÓPRIA MENSAGEM PODE, como no WhatsApp. E reagir NÃO conta
    como mensagem: não mexe em `lido_ate`, não notifica, não sobe a sala.
    """
    emoji = (emoji or "").strip()
    if emoji and emoji not in REACOES:
        return {"ok": False, "motivo": "Essa reação não está na lista."}
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}
    m = banco.um("SELECT sala_id, apagada_em FROM chat_mensagem WHERE id = %s",
                 (mensagem_id,))
    if not m or m["sala_id"] != sala_id:
        return {"ok": False, "motivo": "Mensagem não encontrada nesta sala."}
    if m["apagada_em"]:
        return {"ok": False, "motivo": "Mensagem apagada não recebe reação."}

    if emoji:
        banco.executar(
            """INSERT INTO chat_reacao (mensagem_id, atendente_id, emoji)
               VALUES (%s, %s, %s)
               ON CONFLICT (mensagem_id, atendente_id)
               DO UPDATE SET emoji = EXCLUDED.emoji, em = now()""",
            (mensagem_id, eu, emoji))
    else:
        banco.executar(
            "DELETE FROM chat_reacao WHERE mensagem_id = %s AND atendente_id = %s",
            (mensagem_id, eu))
    return {"ok": True, "mensagem_id": mensagem_id, "reacao": emoji or None}


def buscar(sala_id: int, eu: int, termo: str,
           limite: int = TETO_ACHADOS) -> dict:
    """Onde, DENTRO desta sala, alguém disse isso. 🔵 16/10, "como do externo".

    ⚠️ DEVOLVE A POSIÇÃO (id), não o texto -- o mesmo contrato da
    `conversas.buscar_na_conversa`: a tela já desenha o balão, e o que ela
    precisa é saber para onde rolar e quantos há.

    🚨 RODA NO SERVIDOR, NÃO NO NAVEGADOR. A tela carrega as 500 mais recentes;
    buscar só no que está carregado responderia "nada" sobre mensagem que
    existe. Aqui acha tudo, e a tela diz quantos acertos estão ANTES do que
    ela mostra, em vez de fingir que não existem.

    🚨 APAGADA NÃO ENTRA PARA QUEM NÃO É OWNER. A leitura esconde o texto
    (05/10); se a busca achasse, devolveria a posição de algo que a tela
    esconde -- e "achei 1" sobre um balão vazio entrega que ali dizia isso.
    """
    termo = (termo or "").strip()
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}
    if not termo:
        return {"ok": True, "achados": [], "limitado": False}
    filtro_apagada = "" if _eh_owner(eu) else "AND apagada_em IS NULL"
    achados = banco.varios(
        f"""SELECT id, criada_em FROM chat_mensagem
             WHERE sala_id = %s AND texto ILIKE %s {filtro_apagada}
             ORDER BY id
             LIMIT %s""", (sala_id, f"%{termo}%", limite))
    return {"ok": True, "achados": achados, "limitado": len(achados) >= limite}


def _conferir_citada(sala_id: int, citando_id: int | None) -> dict | None:
    """Confere que a mensagem citada é DESTA sala. `None` = pode gravar.

    ⚠️ CITAR MENSAGEM DE OUTRA SALA NÃO EXISTE, mesmo espírito da recusa em
    `conversas.responder` — mas aqui não há `evolution` nem `stanzaId` para
    resolver: citar é só um FK para `chat_mensagem`, então a checagem é
    direta no banco.
    """
    if not citando_id:
        return None
    dona = banco.um("SELECT sala_id FROM chat_mensagem WHERE id = %s",
                     (citando_id,))
    if not dona or dona["sala_id"] != sala_id:
        return {"ok": False, "motivo": "Só dá para citar mensagem desta conversa."}
    return None


def escrever(sala_id: int, eu: int, texto: str,
             mencionados: list[int] | None = None,
             citando_id: int | None = None) -> dict:
    """Grava a mensagem e, com ela, quem foi chamado por `@`.

    🚨 QUEM RESOLVE O `@` É QUEM ESCREVE. O compositor manda os IDS que a
    pessoa escolheu na lista; aqui só se CONFERE que cada um é membro da sala.
    Um regex lendo o texto teria de adivinhar onde o nome termina
    ("@Suporte Erika" tem espaço no meio), casar apelido e desempatar homônimo
    -- e erraria em silêncio nos três casos.

    🚨 CHAMAR QUEM NÃO ESTÁ NA SALA É RECUSA, NÃO REMENDO. Aceitar e ignorar
    faria a pessoa achar que avisou alguém que nunca vai ver a mensagem -- é o
    "parâmetro aceito e ignorado", que é o pior defeito que este projeto
    cataloga. A recusa diz o nome de quem não está.

    ⚠️ A MENSAGEM E AS MENÇÕES ENTRAM NA MESMA TRANSAÇÃO. Meia gravação --
    mensagem sem menção -- seria pior que nenhuma: a pessoa veria a mensagem
    enviada e ninguém seria chamado.
    """
    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "Mensagem vazia."}
    if len(texto) > TETO_TEXTO:
        return {"ok": False,
                "motivo": f"Mensagem passa de {TETO_TEXTO} caracteres."}
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}

    recusa = _conferir_citada(sala_id, citando_id)
    if recusa:
        return recusa

    chamados = _conferir_mencionados(sala_id, mencionados)
    if isinstance(chamados, dict):          # veio recusa, não lista
        return chamados

    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO chat_mensagem (sala_id, atendente_id, texto, citada_id)
               VALUES (%s, %s, %s, %s) RETURNING id, criada_em""",
            (sala_id, eu, texto, citando_id))
        linha = cur.fetchone()
        for quem in chamados:
            cur.execute(
                """INSERT INTO chat_mencao (mensagem_id, atendente_id)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (linha["id"], quem))

    # ⚠️ Quem escreve leu o que escreveu: sem isto a própria mensagem entraria
    # como não lida para o autor no próximo carregamento.
    marcar_lido(sala_id, eu, linha["id"])
    return {"ok": True, "mensagem_id": linha["id"], "mencionados": chamados}


def escrever_com_arquivo(sala_id: int, eu: int, dados: bytes, mime: str,
                         nome_arquivo: str, texto: str,
                         mencionados: list[int] | None = None,
                         citando_id: int | None = None) -> dict:
    """Mensagem da sala COM anexo. 🔵 Pedido dele em 22/09.

    🚨 O ARQUIVO NÃO SAI DA CASA, e a garantia é estrutural: este módulo não
    importa o `evolution` nem o `conversas`. É o mesmo contrato que a nota
    interna da conversa já tem desde 12/08 -- guarda e serve, não envia.

    🚨 MENSAGEM PODE SER SÓ O ANEXO. O `escrever` recusa texto vazio, e está
    certo: mensagem sem nada não é mensagem. Aqui o anexo É o conteúdo -- quem
    manda um print raramente escreve legenda --, então o vazio é permitido e o
    que se grava é string vazia. Reaproveitar o `escrever` obrigaria a
    inventar um texto, e texto inventado aparece no histórico e na busca.

    ⚠️ A MÍDIA, A MENSAGEM E AS MENÇÕES NA MESMA TRANSAÇÃO. Meia gravação
    deixaria arquivo no disco sem mensagem que o mostre -- lixo que ninguém
    encontra para apagar.
    """
    if not dados:
        return {"ok": False, "motivo": "Arquivo vazio."}
    if len(dados) > TETO_ARQUIVO:
        return {"ok": False,
                "motivo": f"O arquivo tem {len(dados) / 1024 / 1024:.1f} MB e o "
                          f"teto é {TETO_ARQUIVO_MB} MB."}
    texto = (texto or "").strip()
    if len(texto) > TETO_TEXTO:
        return {"ok": False,
                "motivo": f"Mensagem passa de {TETO_TEXTO} caracteres."}
    if not e_membro(sala_id, eu):
        return {"ok": False, "motivo": "Você não está nesta conversa."}

    recusa = _conferir_citada(sala_id, citando_id)
    if recusa:
        return recusa

    chamados = _conferir_mencionados(sala_id, mencionados)
    if isinstance(chamados, dict):          # veio recusa, não lista
        return chamados

    familia = (mime or "").split("/")[0]
    nosso = {"image": "imagem", "video": "video", "audio": "audio"}.get(
        familia, "documento")

    with banco.cursor() as cur:
        midia_id = midia_mod.guardar(cur, {
            "dados": dados, "mime": mime, "tipo": nosso,
            "nome_original": nome_arquivo,
        }, sala_id=sala_id)
        cur.execute(
            """INSERT INTO chat_mensagem (sala_id, atendente_id, texto, midia_id, citada_id)
               VALUES (%s, %s, %s, %s, %s) RETURNING id, criada_em""",
            (sala_id, eu, texto, midia_id, citando_id))
        linha = cur.fetchone()
        for quem in chamados:
            cur.execute(
                """INSERT INTO chat_mencao (mensagem_id, atendente_id)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (linha["id"], quem))

    marcar_lido(sala_id, eu, linha["id"])
    return {"ok": True, "mensagem_id": linha["id"], "midia_id": midia_id,
            "mencionados": chamados}


def dono_da_midia(midia_id: int) -> dict | None:
    """De quem é esta mídia: conversa, sala, ou nenhuma (não existe).

    🚨 EXISTE PARA A REGRA DE PERMISSÃO (22/09). As rotas `/api/midia/{id}`
    serviam qualquer arquivo a qualquer um que tivesse a tela da Caixa de
    entrada, sem conferir participação. Numa caixa compartilhada isso passa;
    numa conversa de duas pessoas, não -- o `midia_id` é sequencial, e trocar
    o número no link daria o anexo alheio a quem chutasse.
    """
    return banco.um(
        "SELECT id, conversa_id, sala_id FROM midia WHERE id = %s", (midia_id,))


def midia_escondida(midia_id: int, eu: int) -> bool:
    """Se este anexo é de uma mensagem do chat apagada que `eu` não pode mais ver.

    🚨 07/10: a lista já escondia o `midia_id` da apagada, mas a rota de
    download só conferia se a pessoa está na sala. O id é sequencial: com o
    número na mão (ou guardado de antes de apagar), o arquivo saía igual.
    Mesma regra de 05/10 -- apagada, só o owner vê.

    🚨 20/10: o dedupe por hash (`midia.guardar`) reaproveita o MESMO `midia_id`
    quando a mesma mídia é mandada mais de uma vez na mesma sala -- então duas
    mensagens podem apontar pro mesmo `midia_id`. A conferência olhava só "existe
    ALGUMA mensagem apagada com este midia_id", e isso escondia o anexo até de
    quem tinha a mensagem original intacta (Erika mandou em dobro pra Aline e
    apagou a duplicata; a original ficou 404). Agora só esconde se NENHUMA
    mensagem viva ainda referencia este midia_id.
    """
    if _eh_owner(eu):
        return False
    return banco.um(
        "SELECT 1 FROM chat_mensagem WHERE midia_id = %s AND apagada_em IS NULL",
        (midia_id,)) is None


# ── Editar/apagar a própria mensagem (25/09, item B) ─────────────────────────
#
# 🔵 Demanda dele: "Chat interno: editar (15 min) e apagar (48 h) a própria
# mensagem, como na Caixa". Mesmo padrão de `conversas.editar_enviada`/
# `apagar_enviada`, sem chamar o `evolution` -- é mensagem interna, nunca vai
# ao WhatsApp.

JANELA_EDITAR_MIN = 15
JANELA_APAGAR_HORAS = 48


def _minha_mensagem(sala_id: int, mensagem_id: int, eu: int):
    """(linha, motivo). A mensagem do chat, se ela for MINHA."""
    m = banco.um(
        """SELECT id, sala_id, atendente_id, texto, criada_em, apagada_em
             FROM chat_mensagem WHERE id = %s""", (mensagem_id,))
    if not m or m["sala_id"] != sala_id:
        return None, "Mensagem não encontrada nesta sala."
    if m["atendente_id"] != eu:
        return None, "Só quem escreveu a mensagem pode editar ou apagar."
    if m["apagada_em"]:
        return None, "Esta mensagem já foi apagada."
    return m, None


def _idade_minutos(m: dict) -> float:
    return (datetime.now(timezone.utc) - m["criada_em"]).total_seconds() / 60


def editar_propria(sala_id: int, mensagem_id: int, eu: int, texto: str) -> dict:
    """Edita, por até 15 min, uma mensagem que eu mesmo escrevi."""
    texto = (texto or "").strip()
    if not texto:
        return {"ok": False, "motivo": "O texto novo está vazio."}
    if len(texto) > TETO_TEXTO:
        return {"ok": False,
                "motivo": f"Mensagem passa de {TETO_TEXTO} caracteres."}
    m, motivo = _minha_mensagem(sala_id, mensagem_id, eu)
    if not m:
        return {"ok": False, "motivo": motivo}
    if texto == (m["texto"] or "").strip():
        return {"ok": False, "motivo": "O texto não mudou."}
    if _idade_minutos(m) > JANELA_EDITAR_MIN:
        return {"ok": False, "motivo": f"Só dá para editar por "
                                       f"{JANELA_EDITAR_MIN} minutos depois de enviar."}
    banco.executar(
        """UPDATE chat_mensagem
              SET conteudo_original = COALESCE(conteudo_original, texto),
                  texto = %s, editada_em = now()
            WHERE id = %s""", (texto, mensagem_id))
    log.info("mensagem de chat %s editada pelo atendente %s", mensagem_id, eu)
    return {"ok": True, "mensagem_id": mensagem_id}


def apagar_propria(sala_id: int, mensagem_id: int, eu: int) -> dict:
    """Apaga, por até 48h, uma mensagem que eu mesmo escrevi.

    ⚠️ O TEXTO NÃO É DESTRUÍDO -- mesma regra da Caixa (045): o registro diz
    o que foi dito, a exibição é que muda.
    """
    m, motivo = _minha_mensagem(sala_id, mensagem_id, eu)
    if not m:
        return {"ok": False, "motivo": motivo}
    if _idade_minutos(m) > JANELA_APAGAR_HORAS * 60:
        return {"ok": False, "motivo": f"Só dá para apagar por cerca de "
                                       f"{JANELA_APAGAR_HORAS} horas depois de enviar."}
    banco.executar(
        "UPDATE chat_mensagem SET apagada_em = now() WHERE id = %s AND apagada_em IS NULL",
        (mensagem_id,))
    log.info("mensagem de chat %s apagada pelo atendente %s", mensagem_id, eu)
    return {"ok": True, "mensagem_id": mensagem_id}


def _conferir_mencionados(sala_id: int, mencionados: list[int] | None):
    """A lista limpa de quem foi chamado, ou a recusa com o motivo."""
    if not mencionados:
        return []
    # Sem repetido e sem ordem do cliente: a chave da tabela é (mensagem, quem).
    pedidos = sorted({int(m) for m in mencionados})
    if len(pedidos) > TETO_MENCOES:
        return {"ok": False,
                "motivo": f"Dá para chamar no máximo {TETO_MENCOES} pessoas "
                          f"numa mensagem."}
    # ⚠️ `membros()` devolve `atendente_id`, NÃO `id` -- a trava pegou isto na
    # primeira rodada. Ler a chave errada num dict dá KeyError alto e claro;
    # o mesmo erro num `.get()` daria conjunto vazio e recusaria TODA menção,
    # em silêncio.
    da_sala = {m["atendente_id"] for m in membros(sala_id)}
    fora = [p for p in pedidos if p not in da_sala]
    if fora:
        nomes = banco.varios(
            "SELECT nome FROM atendente WHERE id = ANY(%s) ORDER BY nome", (fora,))
        quem = ", ".join(n["nome"] for n in nomes) or "alguém"
        return {"ok": False,
                "motivo": f"{quem} não está nesta conversa — chame só quem "
                          f"está aqui, senão a pessoa nunca vê o aviso."}
    return pedidos


def mencoes_nao_lidas(eu: int) -> list[dict]:
    """As salas em que me chamaram e eu ainda não li, com a contagem.

    🚨 MENÇÃO NÃO LIDA É DIFERENTE DE MENSAGEM NÃO LIDA, e por isso tem conta
    própria: 40 mensagens não lidas numa sala de grupo é rotina; UMA em que
    alguém te chamou pelo nome é a que não pode esperar.

    ⚠️ Usa o mesmo `lido_ate` do resto — não há segundo marcador para
    dessincronizar.
    """
    return banco.varios(
        """SELECT s.id AS sala_id, s.tipo, s.nome, COUNT(*) AS quantas
             FROM chat_mencao mc
             JOIN chat_mensagem cm ON cm.id = mc.mensagem_id
             JOIN chat_membro mb ON mb.sala_id = cm.sala_id
                                AND mb.atendente_id = mc.atendente_id
             JOIN chat_sala s ON s.id = cm.sala_id
            WHERE mc.atendente_id = %s
              AND cm.id > COALESCE(mb.lido_ate, 0)
            GROUP BY s.id, s.tipo, s.nome
            ORDER BY s.id""", (eu,))


def marcar_lido(sala_id: int, eu: int, ate_id: int | None = None) -> dict:
    """Avança o marcador de leitura.

    🚨 SÓ AVANÇA, NUNCA VOLTA. `GREATEST` impede que abrir uma sala antiga
    depois de já ter lido tudo faça mensagens voltarem a contar como não
    lidas -- que é o tipo de defeito que ninguém reporta e todo mundo sente.
    """
    if ate_id is None:
        ultimo = banco.um(
            "SELECT max(id) AS id FROM chat_mensagem WHERE sala_id = %s",
            (sala_id,))
        ate_id = (ultimo or {}).get("id")
    if ate_id is None:
        return {"ok": True, "lido_ate": None}
    banco.executar(
        """UPDATE chat_membro
              SET lido_ate = GREATEST(COALESCE(lido_ate, 0), %s)
            WHERE sala_id = %s AND atendente_id = %s""",
        (ate_id, sala_id, eu))
    return {"ok": True, "lido_ate": ate_id}


def nao_lidas(eu: int) -> int:
    """Total de não lidas, para o selo do menu."""
    linha = banco.um(
        """SELECT count(*) AS n
             FROM chat_membro m
             JOIN chat_mensagem c ON c.sala_id = m.sala_id
            WHERE m.atendente_id = %s
              AND c.atendente_id <> %s
              AND c.id > COALESCE(m.lido_ate, 0)""", (eu, eu))
    return (linha or {}).get("n", 0)


def minutos_no_estado(ids) -> dict[int, int]:
    """Ha quantos minutos o estado de cada um destes esta valendo.

    🔵 13/11, DELE: *"na conversa interna, pode colocar a frente do nome
    'status a x minutos'"*, arredondado em multiplos de 10.

    🚨 QUEM ARREDONDA E A TELA, e quem conta e o SERVIDOR. O relogio do
    navegador de quem olha nao entra na conta -- maquina com a hora errada
    diria "online ha 3 horas" sobre quem acabou de entrar.

    ⚠️ Devolve MINUTOS INTEIROS; `estado_em` nulo fica de fora do dicionario, e
    a tela nao escreve nada -- "ha 0min" sobre uma hora que ninguem sabe seria
    inventar.
    """
    ids = [int(i) for i in ids if i]
    if not ids:
        return {}
    return {r["id"]: int(r["minutos"]) for r in banco.varios(
        """SELECT id,
                  GREATEST(0, floor(EXTRACT(EPOCH FROM (now() - estado_em)) / 60))
                    AS minutos
             FROM atendente
            WHERE id = ANY(%s) AND estado_em IS NOT NULL""", (ids,))}


def com_quem_falar(eu: int) -> list[dict]:
    """Os atendentes ativos, menos eu — a lista de quem dá para chamar.

    ⚠️ Exige e-mail, a mesma régua do vínculo de atendimento: quem não tem
    vínculo não aparece como destinatário, porque não teria como responder.
    """
    linhas = banco.varios(
        """SELECT id, nome, login, estado, estado_automatico FROM atendente
            WHERE ativo AND id <> %s AND btrim(COALESCE(email, '')) <> ''
            ORDER BY lower(nome)""", (eu,))
    # 🔵 13/11: ha quantos minutos cada um esta neste estado -- uma consulta so
    # para a lista inteira, como `em_jornada_agora` faz com o turno.
    minutos = minutos_no_estado([l["id"] for l in linhas])
    for l in linhas:
        l["estado_minutos"] = minutos.get(l["id"])
    return linhas
