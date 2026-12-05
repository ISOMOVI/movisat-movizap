"""As etapas NOSSAS — o motor dos cards que não são OS (05/11).

🔵 **Dois pedidos dele que são a mesma coisa:**
  1. *"vamos criar uma coluna nova antes de 'Nova solicitação', chamada
     'Chamados' (…) nessa coluna não são OS ainda, somente o CARD mesmo"*;
  2. *"a aba 'Operação' do Movizap é a mesma lógica para os demais"*.

🚨 **POR QUE O MOTOR É UM SÓ, e é a descoberta que desenhou este módulo:** a
coluna do painel da Operação é uma **situação da OS no Harmonit**, e mover
escreve no ERP (`passagem.mover` → `fpsl_ponte.gravar_situacao_da_os`). Já
`Chamados`, `Treinamentos` e `Pós-venda` têm colunas que **não existem no
Harmonit** — são etapas **nossas**, e mover nelas escreve **só aqui**. Fazer a
coluna Chamados sozinha seria escrever este módulo duas vezes.

🚨 **ESTE MÓDULO NUNCA FALA COM O HARMONIT, e isso é a linha que o separa do
`passagem.py`.** Nem importa o `fpsl_ponte`. Se um dia alguém precisar criar OS
a partir de um chamado, o caminho é o `chamado_os.abrir`, que já existe e
continua testado — não um atalho daqui.

⚠️ **E ele não valida transição**, pela mesma decisão dele que vale no
`passagem.py`: *"que tal de caminho proibido é esse??"* — **não existe caminho
proibido**. O que se valida é que a etapa é da aba do card; para onde ela vai
dentro da aba é de quem opera.

⚠️ **O DESFECHO NÃO É O `estado` DA SOLICITAÇÃO.** `formulario_solicitacao`
tem um CHECK que aceita só `nova`/`em_andamento`/`concluida`, e dois contadores
leem `estado = 'nova'`. `estado` é ciclo de vida; desfecho é **como terminou**.
São duas perguntas, e vivem em dois lugares.
"""
import logging

from . import banco
from .operacao import DadoInvalido

log = logging.getLogger("movizap.pipeline")

# 🔵 Decisão dele: *"Resolvido encerra o card (…) com status de concluído"* e
# *"se não resolvido, o mesmo procedimento, mas o status de 'Virou OS'"*.
# 🚨 E "Virou OS" **só marca** — ele foi explícito: *"só marca; a OS é pelo
# Operação"*. Nada neste módulo escreve no ERP, e é isso que torna o botão
# reversível por quem tiver a tela.
DESFECHOS = {
    "resolvido": "Resolvido",
    "virou_os": "Virou OS",
    # 🔵 02/12 (migracao 125), dele: *"Os paineis de compras, financeiro e
    # contratual, devem ter aquelas duas colunas finais de 'Atendimento
    # realizado' e 'Nao atendido' ... Os cards estao so desaparecendo apos o
    # finalizar, devem vir para ca, como no Operacional"*.
    # 🚨 SEM ESTE TERCEIRO, A COLUNA *Nao atendido* SERIA ENFEITE: nenhum
    # gesto a alcancaria, porque `resolvido` e `virou_os` nao significam "nao
    # atendido". Coluna que nenhum desfecho aponta e coluna morta.
    "nao_atendido": "Não atendido",
}

# Para onde o card ANDA quando e finalizado, por desfecho.
#
# 🚨 OS DOIS PRIMEIROS VAO PARA A MESMA COLUNA, e e proposito: *"Virou OS"*
# **foi atendido** -- virou ordem de servico. O que distingue os dois continua
# escrito no `desfecho` do card e no selo que a tela mostra; a coluna responde
# outra pergunta, que e *"foi atendido ou nao?"*.
#
# ⚠️ O TITULO, nunca o id: `883` e `884` sao o que o Financeiro tem hoje, e
# id escrito no codigo e a primeira coisa que mente quando alguem recadastra uma
# coluna. A aba que nao tiver a coluna simplesmente nao move (ver `finalizar`).
COLUNA_DO_DESFECHO = {
    "resolvido": "Atendimento feito",
    "virou_os": "Atendimento feito",
    "nao_atendido": "Não atendido",
}


# ----------------------------------------------------------------------------
# As abas e as etapas — o catálogo
# ----------------------------------------------------------------------------
# 🔵 A aba da Operacao reusa o codigo da tela que ja existe: a
# coluna `Chamados` e parte do quadro da Operacao, nao uma tela nova.
ABA_DA_OPERACAO = "PNL_1.1"
ETAPA_DOS_CHAMADOS = "Chamados"


def etapa_dos_chamados() -> dict | None:
    """A etapa `Chamados` da aba da Operacao, ou `None` se nao existir.

    ⚠️ DEVOLVE `None` EM VEZ DE ESTOURAR: a migracao 092 a semeia, mas
    um banco sem ela (ambiente novo, restore antigo) tem de montar o quadro
    com as 17 e seguir -- e nao derrubar a tela da operacao inteira, nem o
    envio do formulario, por falta de uma coluna.
    """
    aba = aba_por_codigo(ABA_DA_OPERACAO)
    if not aba:
        return None
    for e in etapas(aba['id']):
        if e['titulo'] == ETAPA_DOS_CHAMADOS:
            return {'id': e['id'], 'aba_id': aba['id']}
    return None


def abas(painel: str | None = None, incluir_inativas: bool = False) -> list[dict]:
    """As abas de um painel, na ordem dele.

    ⚠️ Sem `painel`, devolve todas — é o que a tela de configuração vai querer.
    """
    sql = ["""SELECT id, painel, codigo_tela, titulo, ordem, ativo
                FROM painel_aba WHERE 1 = 1"""]
    p: list = []
    if painel:
        sql.append("AND painel = %s")
        p.append(painel)
    if not incluir_inativas:
        sql.append("AND ativo")
    sql.append("ORDER BY painel, ordem, id")
    return banco.varios(" ".join(sql), tuple(p))


def aba_por_codigo(codigo_tela: str) -> dict | None:
    """A aba pelo código de tela — que é como a permissão a nomeia.

    🚨 O `codigo_tela` É O QUE TORNA A PERMISSÃO REAL, e ele tem de ter entrada
    no `movizap/telas.py`: é a lição dele de 03/11 (*"ESTÁ NO AR NÃO É 200"*),
    quando uma tela subiu sem registro e ficou **invisível no menu**, sem nem
    dar 403.
    """
    return banco.um(
        """SELECT id, painel, codigo_tela, titulo, ordem, ativo
             FROM painel_aba WHERE codigo_tela = %s""", (codigo_tela,))


def etapas(aba_id: int, incluir_inativas: bool = False) -> list[dict]:
    """As colunas de uma aba, na ordem dele.

    🚨 `recebe_situacao` ESTA AQUI DESDE 12/11, e a falta dele era um defeito
    silencioso: o `quadro_da_aba` decide semear os cards de OS daquela aba com
    `any(e.get('recebe_situacao') for e in etapas)`, e a chave nunca vinha na
    consulta. O `.get()` devolvia None sem reclamar, o `any` era sempre falso,
    e o bloco de semear NUNCA rodou -- os cards do Financeiro nasciam so
    quando alguem abria a OPERACAO, que e exatamente o acoplamento invisivel
    que aquele bloco existe para evitar.

    ⚠️ Nao havia como um teste de unidade pegar: nao e erro de sintaxe nem de
    import, e a estrutura devolvida continuava valida. So medindo o VALOR em
    producao.
    """
    sql = ["""SELECT id, aba_id, titulo, ordem, ativo, final,
                     recebe_situacao, depois_da_situacao
                FROM pipeline_etapa WHERE aba_id = %s"""]
    if not incluir_inativas:
        sql.append("AND ativo")
    sql.append("ORDER BY ordem, id")
    return banco.varios(" ".join(sql), (int(aba_id),))


def etapa(etapa_id: int) -> dict | None:
    return banco.um(
        """SELECT id, aba_id, titulo, ordem, ativo, final
             FROM pipeline_etapa WHERE id = %s""", (int(etapa_id),))


# ----------------------------------------------------------------------------
# O card
# ----------------------------------------------------------------------------
def criar(aba_id: int, etapa_id: int, *, solicitacao_id: int | None = None,
          cliente_id: int | None = None, atendente_id: int | None = None,
          titulo: str | None = None, origem_card_id: int | None = None,
          termo: str | None = None) -> dict:
    """Cria o card numa etapa, e registra a primeira passagem.

    🚨 **IDEMPOTENTE POR SOLICITAÇÃO**, e é o que impede o chamado de virar dois
    cards: `ux_pipeline_card_solicitacao` é único, e aqui a colisão devolve o
    card que já existe em vez de estourar. O envio do formulário é retentável
    (o cliente pode reenviar), e dois cards para o mesmo chamado seriam duas
    análises da mesma coisa.
    """
    if solicitacao_id is not None:
        achado = da_solicitacao(solicitacao_id)
        if achado:
            return achado

    e = etapa(etapa_id)
    if not e or e["aba_id"] != int(aba_id):
        raise DadoInvalido("Esta etapa não é da aba informada.")

    linha = banco.um(
        # 🔵 02/12 (migracao 124): `titulo` e `origem_card_id`.
        # ⚠️ Os tres novos sao OPCIONAIS e nascem nulos: o caminho do
        # formulario, que e quem chama isto desde 05/11, nao muda em nada.
        # 🚨 `termo` vem junto porque o card gerado precisa do NUMERO para a
        # Operacao achar o contrato -- e o `pipeline_card_termo_tem_data` exige
        # que `termo` e `termo_em` existam ou faltem JUNTOS.
        """INSERT INTO pipeline_card
               (aba_id, etapa_id, solicitacao_id, cliente_id, criado_por,
                titulo, origem_card_id, termo, termo_em, termo_por)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s,
                   -- ⚠️ `::text` nos dois CASE: parametro nulo sem tipo faz o
                   -- Postgres recusar a consulta inteira com *"could not
                   -- determine data type"* -- e o card sem termo e o caso
                   -- NORMAL, nao a excecao.
                   CASE WHEN %s::text IS NULL THEN NULL ELSE now() END,
                   -- ⚠️ O `::integer` E NECESSARIO: sem ele o Postgres resolve o
                   -- tipo do CASE pelo primeiro parametro, que e o `termo`
                   -- (texto), e recusa gravar em `termo_por`, que e inteiro.
                   CASE WHEN %s::text IS NULL THEN NULL ELSE %s::integer END)
           RETURNING id, criado_em""",
        (int(aba_id), int(etapa_id), solicitacao_id, cliente_id, atendente_id,
         titulo, origem_card_id, termo, termo, termo, atendente_id))
    banco.executar(
        """INSERT INTO pipeline_passagem
               (card_id, de_etapa, para_etapa, para_titulo, quem)
           VALUES (%s, NULL, %s, %s, %s)""",
        (linha["id"], int(etapa_id), e["titulo"], atendente_id))
    log.info("pipeline: card %s criado na etapa %s (solicitacao %s)",
             linha["id"], etapa_id, solicitacao_id)
    return {"id": linha["id"], "criado_em": linha["criado_em"],
            "aba_id": int(aba_id), "etapa_id": int(etapa_id),
            "solicitacao_id": solicitacao_id}


def da_solicitacao(solicitacao_id: int) -> dict | None:
    """O card de um chamado, se existir."""
    return banco.um(
        """SELECT id, aba_id, etapa_id, solicitacao_id, cliente_id,
                  criado_em, desfecho, desfecho_em
             FROM pipeline_card WHERE solicitacao_id = %s""",
        (int(solicitacao_id),))


# ----------------------------------------------------------------------------
# 🔵 02/12 -- "O termo foi enviado pelo painel?"
# ----------------------------------------------------------------------------
# Pedido dele: *"No financeiro, depois de abrir a outra aba do FPSL para subir o
# termo, abrir na tela do Movizap uma caixa de dialogo que pergunta: 'O termo
# foi enviado pelo painel?' SIM = move para coluna de finalizado / NAO = gera um
# card de nova solicitacao para o Operacional chamado 'Termo assinado'"*.
TITULO_DO_CARD_GERADO = "Termo assinado"
# 🚨 OS DOIS DESTINOS SAIEM DO BANCO PELO TITULO, nunca por id escrito aqui:
# `883` e `1` sao o que a producao tem hoje, e id no codigo e a primeira coisa
# que mente quando alguem recadastra uma coluna.
ETAPA_DO_SIM = "Atendimento feito"
PAINEL_DO_NAO = "operacao"
ETAPA_DO_NAO = "Chamados"


def _etapa_por_titulo(aba_id: int, titulo: str) -> dict | None:
    return banco.um(
        """SELECT id, aba_id, titulo, final FROM pipeline_etapa
            WHERE aba_id = %s AND ativo AND titulo = %s""",
        (int(aba_id), titulo))


def termo_enviado(card_id: int, enviado: bool,
                  atendente_id: int | None) -> dict:
    """A resposta da pergunta. `enviado` verdadeiro move; falso gera o card.

    🚨 **O SIM MOVE E NAO FINALIZA.** Ele disse *"move para coluna de
    finalizado"* -- e "Atendimento feito" **e** uma coluna `final`. Gravar
    desfecho junto seria decidir, no lugar dele, QUAL desfecho um termo enviado
    tem: hoje os dois sao *Resolvido* e *Virou OS*, e nenhum e "termo enviado".
    Essa escolha esta na lista de decisoes dele e nao se antecipa aqui.

    🚨 **O NAO NAO FECHA O CARD DO FINANCEIRO.** Gerar a tarefa da Operacao
    **e** arquivar o pedido tiraria do radar de quem pediu exatamente o pedido
    que ainda nao foi atendido. O card fica aberto, com o ponteiro para o novo.

    ⚠️ **IDEMPOTENTE NO "NAO"**: dois cliques nao geram dois cards. A
    segunda chamada devolve o card que ja existe, pelo `origem_card_id`.
    """
    card = banco.um(
        """SELECT c.id, c.aba_id, c.etapa_id, c.cliente_id, c.solicitacao_id,
                  c.termo, c.desfecho, a.painel
             FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.id = %s""", (int(card_id),))
    if not card:
        raise DadoInvalido("Este card não existe.")
    # ⚠️ A pergunta e do FINANCEIRO. Sem esta recusa, a mesma rota moveria
    # card de qualquer aba para uma coluna que talvez nao exista nela.
    if card["painel"] != "financeiro":
        raise DadoInvalido("Esta pergunta é do painel do Financeiro.")

    if enviado:
        destino = _etapa_por_titulo(card["aba_id"], ETAPA_DO_SIM)
        if not destino:
            raise DadoInvalido(
                "A coluna %r não existe nesta aba." % ETAPA_DO_SIM)
        if card["etapa_id"] == destino["id"]:
            return {"ok": True, "etapa_id": destino["id"],
                    "etapa_titulo": destino["titulo"], "card_gerado": None}
        movido = mover(card_id, destino["id"], atendente_id)
        return {"ok": True, "etapa_id": movido["etapa_id"],
                "etapa_titulo": destino["titulo"], "card_gerado": None}

    # ---- o NAO: a tarefa da Operacao -------------------------------------
    ja = banco.um(
        """SELECT id, aba_id, etapa_id FROM pipeline_card
            WHERE origem_card_id = %s AND titulo = %s""",
        (int(card_id), TITULO_DO_CARD_GERADO))
    if ja:
        return {"ok": True, "etapa_id": card["etapa_id"],
                "etapa_titulo": None, "card_gerado": ja["id"], "repetido": True}

    aba = banco.um(
        """SELECT a.id, a.codigo_tela FROM painel_aba a
            WHERE a.painel = %s AND a.ativo ORDER BY a.ordem, a.id LIMIT 1""",
        (PAINEL_DO_NAO,))
    if not aba:
        raise DadoInvalido("O painel da Operação não existe.")
    destino = _etapa_por_titulo(aba["id"], ETAPA_DO_NAO)
    if not destino:
        raise DadoInvalido("A coluna %r não existe na Operação." % ETAPA_DO_NAO)

    novo = criar(aba["id"], destino["id"],
                 # 🚨 SEM SOLICITACAO, e nao por economia:
                 # `ux_pipeline_card_solicitacao` e UNIQUE, entao dois cards
                 # nao dividem uma. O caminho de volta as respostas e ao PDF e
                 # o `origem_card_id`.
                 solicitacao_id=None,
                 cliente_id=card["cliente_id"],
                 atendente_id=atendente_id,
                 titulo=TITULO_DO_CARD_GERADO,
                 origem_card_id=int(card_id),
                 termo=card["termo"])
    log.info("termo nao enviado: card %s gerou o card %s na Operacao",
             card_id, novo["id"])
    return {"ok": True, "etapa_id": card["etapa_id"], "etapa_titulo": None,
            "card_gerado": novo["id"], "repetido": False}


def par_do_card(card_id: int) -> dict:
    """O par de ponteiros: quem gerou este card, e o que este card gerou.

    ⚠️ Duas leituras pequenas na abertura do card, e nao duas colunas
    mantidas em sincronia: ponteiro de ida e de volta divergem na primeira
    excecao, e aqui o de volta **se descobre** (`WHERE origem_card_id = N`).
    """
    def _retrato(linha):
        if not linha:
            return None
        return {"id": linha["id"], "titulo": linha["titulo"],
                "aba": linha["codigo_tela"], "painel": linha["painel"],
                "etapa": linha["etapa_titulo"], "aba_titulo": linha["aba_titulo"]}

    base = """SELECT c.id, c.titulo, a.codigo_tela, a.painel,
                     a.titulo AS aba_titulo, e.titulo AS etapa_titulo
                FROM pipeline_card c
                JOIN painel_aba a ON a.id = c.aba_id
                JOIN pipeline_etapa e ON e.id = c.etapa_id """
    return {
        "origem": _retrato(banco.um(
            base + """WHERE c.id = (SELECT origem_card_id FROM pipeline_card
                                     WHERE id = %s)""", (int(card_id),))),
        "gerado": _retrato(banco.um(
            base + "WHERE c.origem_card_id = %s ORDER BY c.id LIMIT 1",
            (int(card_id),))),
    }


def mover(card_id: int, para_etapa: int, atendente_id: int | None) -> dict:
    """Move o card de etapa, dentro da MESMA aba.

    🚨 **NADA AQUI CHEGA AO HARMONIT**, e é a diferença inteira em relação ao
    `passagem.mover`. Card de pipeline não tem OS: não há `situacaoId` para
    gravar, e inventar um seria escrever no ERP sobre uma OS que não existe.

    ⚠️ **A etapa tem de ser da aba do card.** Não é validação de caminho (não
    existe caminho proibido, decisão dele) — é a garantia de que o card não
    atravessa para a pipeline de outro setor, onde ele ficaria invisível.
    """
    card = banco.um(
        """SELECT id, aba_id, etapa_id, desfecho
             FROM pipeline_card WHERE id = %s""", (int(card_id),))
    if not card:
        raise DadoInvalido("Este card não existe.")
    # ⚠️ Card arquivado não se move: o desfecho é o fim da linha, e mover um
    # arquivado faria o histórico mentir sobre quando ele terminou.
    if card["desfecho"]:
        raise DadoInvalido(
            f"Este card já foi finalizado como "
            f"'{DESFECHOS.get(card['desfecho'], card['desfecho'])}'.")

    e = etapa(para_etapa)
    if not e:
        raise DadoInvalido("Esta etapa não existe.")
    if e["aba_id"] != card["aba_id"]:
        raise DadoInvalido("Esta etapa é de outra aba.")
    if e["id"] == card["etapa_id"]:
        return {"ok": True, "etapa_id": e["id"], "mudou": False}

    banco.executar(
        "UPDATE pipeline_card SET etapa_id = %s WHERE id = %s",
        (e["id"], card["id"]))
    de = etapa(card["etapa_id"])
    banco.executar(
        """INSERT INTO pipeline_passagem
               (card_id, de_etapa, para_etapa, de_titulo, para_titulo, quem)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (card["id"], card["etapa_id"], e["id"],
         (de or {}).get("titulo"), e["titulo"], atendente_id))
    log.info("pipeline: card %s de %s para %s por %s",
             card["id"], card["etapa_id"], e["id"], atendente_id)
    return {"ok": True, "etapa_id": e["id"], "mudou": True}


def finalizar(card_id: int, desfecho: str, atendente_id: int | None) -> dict:
    """Arquiva o card com um desfecho.

    🔵 *"ter o botão de 'Finalizar Chamado' e daí vai perguntar 'Resolvido' ou
    'Não resolvido'"*.

    🚨 **NÃO ESCREVE NO ERP**, nos dois desfechos — nem no *"Virou OS"*. Ele foi
    explícito: *"só marca; a OS é pelo Operação"*. O card diz que **vai** virar
    OS; abrir a OS é passo separado, e é o que torna este botão reversível.
    """
    if desfecho not in DESFECHOS:
        raise DadoInvalido("Desfecho desconhecido.")
    card = banco.um(
        """SELECT id, desfecho, etapa_id, aba_id
             FROM pipeline_card WHERE id = %s""", (int(card_id),))
    if not card:
        raise DadoInvalido("Este card não existe.")
    if card["desfecho"]:
        # ⚠️ Já finalizado não refinaliza: a segunda chamada reescreveria o
        # "quando" e apagaria o desfecho que alguém registrou.
        raise DadoInvalido(
            f"Este card já foi finalizado como "
            f"'{DESFECHOS.get(card['desfecho'], card['desfecho'])}'.")

    # 🔵 02/12 -- O CARD ANDA PARA A COLUNA FINAL, e e o pedido dele:
    # *"Os cards estao so desaparecendo apos o finalizar, devem vir para ca"*.
    #
    # 🚨 **MOVE ANTES DE MARCAR, e a ordem e obrigatoria:** o `mover` recusa
    # card que ja tem desfecho (*"arquivado nao se move"*, regra de 11/11 que
    # continua valendo). Marcar primeiro deixaria o card parado com desfecho --
    # exatamente o defeito que ele achou.
    #
    # ⚠️ **NAO MOVE QUEM JA ESTA NUMA COLUNA FINAL.** O *Comprado* do Compras
    # e o *Assinado* do Contratual **sao** conclusoes, com o vocabulario daquele
    # setor; arrastar o card de la para *Atendimento feito* apagaria a
    # informacao de COMO terminou. Quem anda e quem estava no meio da fila.
    #
    # ⚠️ E a aba que nao tem a coluna (Treinamentos, Pos-venda) nao move e nao
    # estoura: o card fica onde esta e o desfecho e gravado igual.
    # 🔵 02/12, SEM EXCECAO -- ele foi explicito ao corrigir a primeira
    # versao disto: *"Os itens finalizados, nao devem ficar esmaecidos na
    # propria coluna, devem ir para atendimento finalizado ou nao atendido - em
    # financeiro, contratual e compras"*.
    #
    # 🔴 A VERSAO ANTERIOR ABRIA UMA EXCECAO QUE ELE DERRUBOU: eu nao movia
    # quem ja estava numa coluna `final`, para "nao apagar COMO terminou" --
    # *Comprado* e *Assinado* ficavam com o card esmaecido dentro. Era
    # exatamente o esmaecido que ele nao quer nesses tres paineis. ⚠️ O "como
    # terminou" nao se perde: fica no `desfecho`, no selo da tela e na
    # `pipeline_passagem`, que guarda de qual coluna ele saiu.
    #
    # ⚠️ E QUEM DECIDE O ALCANCE E O CADASTRO, nao uma lista de paineis escrita
    # aqui: anda quem tem a coluna do mapa na propria aba. Hoje isso e
    # exatamente Financeiro, Contratual e Compras (migracao 125); a Operacao e
    # as abas de Pos-venda nao tem o par, e la o card continua no pe da coluna,
    # que e o comportamento que ele aprovou em 11/11.
    andou = None
    destino = _etapa_por_titulo(card["aba_id"], COLUNA_DO_DESFECHO[desfecho])
    if destino and destino["id"] != card["etapa_id"]:
        mover(card_id, destino["id"], atendente_id)
        andou = {"etapa_id": destino["id"], "titulo": destino["titulo"]}

    linha = banco.um(
        """UPDATE pipeline_card
              SET desfecho = %s, desfecho_em = now(), desfecho_por = %s
            WHERE id = %s
        RETURNING desfecho, desfecho_em""",
        (desfecho, atendente_id, int(card_id)))
    log.info("pipeline: card %s finalizado como %s por %s (andou: %s)",
             card_id, desfecho, atendente_id, andou)
    return {"ok": True, "desfecho": linha["desfecho"],
            "desfecho_em": linha["desfecho_em"],
            "rotulo": DESFECHOS[desfecho],
            # ⚠️ A TELA PRECISA SABER QUE O CARD MUDOU DE COLUNA, senao ela
            # redesenha o quadro e o card "pula" sem explicacao.
            "andou_para": andou}


def reabrir(card_id: int, atendente_id: int | None) -> dict:
    """Desfaz o arquivamento.

    🔵 Ele decidiu que finalizar **só marca** — e marca que não se desmarca é
    uma porta de mão única numa tela que a operação usa o dia todo. Nada foi
    escrito fora, então desfazer é seguro.
    ⚠️ A passagem NÃO é apagada: o histórico de etapas continua sendo o que
    aconteceu.
    """
    card = banco.um(
        "SELECT id, desfecho FROM pipeline_card WHERE id = %s", (int(card_id),))
    if not card:
        raise DadoInvalido("Este card não existe.")
    if not card["desfecho"]:
        return {"ok": True, "mudou": False}
    banco.executar(
        """UPDATE pipeline_card
              SET desfecho = NULL, desfecho_em = NULL, desfecho_por = NULL
            WHERE id = %s""", (int(card_id),))

    # 🔵 02/12 -- REABRIR DESANDA O PASSO QUE O FINALIZAR DEU.
    #
    # 🚨 Sem isto, reabrir deixaria o card **parado numa coluna final e sem
    # desfecho** -- um card aberto no lugar onde a tela procura concluidos. Era
    # a pergunta que estava na lista dele (*"card finalizado que se reabre
    # volta para onde?"*), e a resposta sai do DADO, nao de um palpite: a
    # `pipeline_passagem` guarda de onde ele veio.
    #
    # ⚠️ So desanda se ele estiver numa das colunas do mapa, e o passo de
    # volta sai da `pipeline_passagem`. 🔵 02/12: desde que a excecao caiu, a
    # volta pode ser para uma coluna **final** -- card finalizado em *Assinado*
    # anda para *Atendimento feito*, e reabrir o devolve para *Assinado*. E o
    # certo: e de la que ele saiu.
    voltou = None
    card = banco.um(
        """SELECT c.etapa_id, c.aba_id, e.titulo, e.final
             FROM pipeline_card c JOIN pipeline_etapa e ON e.id = c.etapa_id
            WHERE c.id = %s""", (int(card_id),))
    if card and card["final"] and card["titulo"] in COLUNA_DO_DESFECHO.values():
        veio = banco.um(
            """SELECT de_etapa FROM pipeline_passagem
                WHERE card_id = %s AND para_etapa = %s AND de_etapa IS NOT NULL
                ORDER BY em DESC, id DESC LIMIT 1""",
            (int(card_id), card["etapa_id"]))
        if veio and veio["de_etapa"]:
            anterior = etapa(veio["de_etapa"])
            if anterior and anterior["aba_id"] == card["aba_id"]:
                mover(card_id, anterior["id"], atendente_id)
                voltou = {"etapa_id": anterior["id"],
                          "titulo": anterior["titulo"]}

    log.info("pipeline: card %s reaberto por %s (voltou: %s)",
             card_id, atendente_id, voltou)
    return {"ok": True, "mudou": True, "voltou_para": voltou}


def aba_do_card(card_id: int) -> dict | None:
    """A aba a que o card pertence -- e, com ela, o `codigo_tela`.

    🚨 E ISTO QUE TORNA A PERMISSAO DO CARD CORRETA quando ha mais de uma
    aba: ate 05/11 as rotas de card exigiam `PNL_1.1` fixo, e um card do
    Pos-venda cairia em 403 pedido pela tela certa. A permissao sai do
    CARD, nao da rota.
    """
    return banco.um(
        """SELECT a.id, a.painel, a.codigo_tela, a.titulo, a.ordem, a.ativo
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.id = %s""", (int(card_id),))


def aba_da_solicitacao(solicitacao_id: int) -> dict | None:
    """A aba do card daquela solicitacao, para a rota de observacao."""
    return banco.um(
        """SELECT a.id, a.painel, a.codigo_tela, a.titulo, a.ordem, a.ativo
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.solicitacao_id = %s
            ORDER BY c.id LIMIT 1""", (int(solicitacao_id),))


def abas_que_alcancam_solicitacao(solicitacao_id: int) -> list[str]:
    """Os codigos de tela que tem direito aos anexos daquela solicitacao.

    🔵 02/12, dele: *"negativo, abre dentro do card ou com o link, como
    pedi"* -- os anexos do termo precisam abrir **no card da Operacao**, e nao
    so no card do Financeiro que os recebeu.

    🚨 SAO DUAS PROCEDENCIAS, E A SEGUNDA E O MOTIVO DISTO EXISTIR: a aba do
    card que **tem** a solicitacao, e a aba de todo card **gerado a partir
    dele** (`origem_card_id`, migracao 124). O card *"Termo assinado"* nasce
    sem solicitacao -- `ux_pipeline_card_solicitacao` e UNIQUE --, entao sem
    esta segunda linha quem tem a Operacao levaria **403** no anexo que o card
    dele mostra: a porta trancada de sempre, tela certa e permissao de outro.

    ⚠️ E NAO E "deixa passar": a lista sai do PARENTESCO entre cards, nao de
    um curinga. Quem nao tem nenhuma dessas abas continua de fora.
    """
    return [r["codigo_tela"] for r in banco.varios(
        """SELECT DISTINCT a.codigo_tela
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.solicitacao_id = %s
              OR c.origem_card_id IN (SELECT id FROM pipeline_card
                                       WHERE solicitacao_id = %s)""",
        (int(solicitacao_id), int(solicitacao_id)))]


TETO_DO_TERMO = 20


def gravar_termo(card_id: int, termo, atendente_id: int | None) -> dict:
    """Poe (ou limpa) o numero do termo que o OPERADOR digita no card.

    🔵 Ele, 25/11: *"o operador coloca a mao no card, pois so depois de
    assinado que ele sera gerado oficialmente"*.

    📏 A razao de existir, medida: o quadro do Contratual tem **6 cards e
    nenhum com termo**, porque os seis sao solicitacoes **sem OS** -- e o termo
    nao e campo da OS, e extraido de dentro dela. Entre assinar e gerar a OS o
    numero nao existe em lugar nenhum do sistema.

    🚨 **NAO GRAVA `pipeline_passagem`.** Medido: o `etapa_desde` do card
    sai de `max(pipeline_passagem.em)`, e uma passagem a cada digitacao zeraria
    o contador de "parado nesta etapa desde" -- justamente o que mostra card
    esquecido. A historia deste campo sao as colunas `termo_por` e `termo_em`.

    ⚠️ **Vazio LIMPA**, e grava NULO nos dois campos: o `CHECK` da migracao
    120 exige `termo` e `termo_em` nulos juntos, e o operador que digitou errado
    precisa poder apagar.
    ⚠️ **Teto de 20 caracteres, SEM MASCARA**: a coluna e `text` e a tela
    tem largura, mas formato inventado a partir dos dois unicos termos medidos
    barraria dado verdadeiro.
    """
    card = banco.um("SELECT id FROM pipeline_card WHERE id = %s",
                    (int(card_id),))
    if not card:
        raise DadoInvalido("Este card nao existe.")
    limpo = (termo or "").strip()
    if len(limpo) > TETO_DO_TERMO:
        raise DadoInvalido(
            f"O numero do termo tem no maximo {TETO_DO_TERMO} caracteres.")
    banco.executar(
        """UPDATE pipeline_card
              SET termo = %s, termo_por = %s,
                  -- 🚨 `::text` NÃO É ENFEITE: sem ele o Postgres devolve
                  -- `could not determine data type of parameter $3`, porque o
                  -- parâmetro aparece só dentro de `CASE WHEN ... IS NULL` e
                  -- nada ali diz o tipo dele. Achado EXERCITANDO: o dublê de
                  -- banco das travas nunca mostra a consulta ao Postgres.
                  termo_em = CASE WHEN %s::text IS NULL THEN NULL ELSE now() END
            WHERE id = %s""",
        (limpo or None, atendente_id if limpo else None,
         limpo or None, int(card_id)))
    log.info("pipeline: termo %s no card %s por %s",
             limpo or "(limpo)", card_id, atendente_id)
    return {"id": int(card_id), "termo": limpo or None}


def historico(card_id: int) -> list[dict]:
    """As passagens deste card, da mais nova para a mais velha.

    🔵 *"deve ter o log de quem faz o que SEMPRE"*.

    🚨 LE O RETRATO, e nao faz JOIN com a etapa: o titulo guardado e o
    de ENTAO. Renomear a etapa amanha nao pode reescrever o que a passagem
    dizia -- e apagar a aba nao pode levar o historico (migracao 093, pelo
    molde do `orcamento_item.servico`).
    """
    return banco.varios(
        """SELECT p.id, p.em, p.de_etapa, p.para_etapa,
                  p.de_titulo, p.para_titulo,
                  a.nome AS quem
             FROM pipeline_passagem p
             LEFT JOIN atendente a ON a.id = p.quem
            WHERE p.card_id = %s
            ORDER BY p.em DESC, p.id DESC""", (int(card_id),))


def etapas_nossas_da_operacao() -> list[dict]:
    """As etapas NOSSAS da aba da Operação, com onde cada uma entra entre as 17.

    🔵 11/11: a `Serviço Realizado` tem de aparecer **entre a 1316 e a 15694**,
    e "entre" não se diz com um número solto -- por isso a etapa carrega
    `depois_da_situacao` (migração 105).

    ⚠️ `depois_da_situacao` NULO = na frente de todas, que é a `Chamados`.
    """
    return banco.varios(
        """SELECT e.id, e.titulo, e.ordem, e.depois_da_situacao
             FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id
            WHERE a.codigo_tela = %s AND e.ativo
            ORDER BY e.ordem, e.id""", (ABA_DA_OPERACAO,))


def cards_por_os(aba_id: int) -> dict:
    """`numero_os` -> a etapa nossa em que aquela OS está. UMA consulta.

    🚨 É O QUE FAZ UM CARD TER DUAS POSIÇÕES. A OS segue em 1316 no Harmonit e o
    card aparece na nossa etapa -- então o quadro precisa saber, antes de
    distribuir, quais OS não vão para a coluna da situação delas.

    ⚠️ Card com desfecho NÃO conta: card finalizado volta para a coluna da
    situação dele, que é o estado real no ERP.
    """
    return {r["numero_os"]: r["etapa_id"] for r in banco.varios(
        """SELECT numero_os, etapa_id FROM pipeline_card
            WHERE aba_id = %s AND numero_os IS NOT NULL
              AND desfecho IS NULL""", (int(aba_id),))}


def por_os(aba_id: int, numero_os: int) -> dict | None:
    return banco.um(
        """SELECT id, aba_id, etapa_id, numero_os FROM pipeline_card
            WHERE aba_id = %s AND numero_os = %s AND desfecho IS NULL""",
        (int(aba_id), int(numero_os)))


def pousar_os(aba_id: int, etapa_id: int, numero_os: int,
              atendente_id: int | None = None) -> dict:
    """Põe uma OS numa etapa NOSSA (ou a move entre etapas nossas).

    🚨 NÃO FALA COM O HARMONIT, e é o ponto inteiro: a OS fica onde está no ERP
    (1316) e o card passa a morar aqui. Quem escreve no ERP é a saída desta
    etapa, pela `passagem.mover` de sempre.

    ⚠️ Idempotente: pousar duas vezes na mesma etapa não duplica card nem grava
    passagem -- o índice único já proíbe o duplo, e um clique repetido no arrasto
    não é uma passagem.
    """
    atual = por_os(aba_id, numero_os)
    if atual and atual["etapa_id"] == int(etapa_id):
        return atual
    if atual:
        return mover(atual["id"], etapa_id, atendente_id)

    etapa = banco.um(
        "SELECT id, aba_id, titulo FROM pipeline_etapa WHERE id = %s",
        (int(etapa_id),))
    if not etapa or etapa["aba_id"] != int(aba_id):
        raise DadoInvalido("Esta etapa não é desta aba.")

    linha = banco.um(
        """INSERT INTO pipeline_card (aba_id, etapa_id, numero_os, criado_por)
           VALUES (%s, %s, %s, %s) RETURNING id""",
        (int(aba_id), int(etapa_id), int(numero_os), atendente_id))
    banco.executar(
        """INSERT INTO pipeline_passagem (card_id, de_etapa, para_etapa,
                                          de_titulo, para_titulo, quem)
           VALUES (%s, NULL, %s, NULL, %s, %s)""",
        (linha["id"], int(etapa_id), etapa["titulo"], atendente_id))
    log.info("pipeline: OS %s pousou na etapa %s (card %s)",
             numero_os, etapa_id, linha["id"])
    return por_os(aba_id, numero_os)


def soltar_os(aba_id: int, numero_os: int,
              atendente_id: int | None = None) -> bool:
    """Tira a OS da etapa nossa — ela volta para a coluna da situação dela.

    🚨 **NÃO APAGA O CARD: FINALIZA.** O histórico de passagens é o registro de
    que a auditoria aconteceu, e apagar a linha levaria isso junto
    (`pipeline_passagem` tem `ON DELETE CASCADE` no card).
    ⚠️ O desfecho é `resolvido`, que é o que o `DESFECHOS` já conhece -- inventar
    um valor novo exigiria migração e não diria mais nada.
    """
    atual = por_os(aba_id, numero_os)
    if not atual:
        return False
    banco.executar(
        """UPDATE pipeline_card SET desfecho = 'resolvido', desfecho_em = now(),
               desfecho_por = %s WHERE id = %s""",
        (atendente_id, atual["id"]))
    log.info("pipeline: OS %s saiu da etapa nossa (card %s)",
             numero_os, atual["id"])
    return True


def cards_da_aba(aba_id: int, teto: int = 200) -> list[dict]:
    """Os cards de uma aba, com o que o card fechado precisa mostrar.

    🚨 **O ARQUIVADO VEM NO FIM, e é decisão dele:** *"ele esmaece e fica no fim
    da fila arquivado com status de concluído"*. A ordem é `desfecho IS NOT
    NULL` primeiro (falso antes de verdadeiro), e dentro disso o mais novo
    primeiro — a mesma régua de nulo-vai-para-o-fim que o `_ordenar` do painel
    já usa.

    ⚠️ **UMA consulta para a aba toda**, como o `quantas_observacoes` faz: uma
    por card seriam N idas ao banco por abertura de tela.

    🚨 **O `resumo` ENTROU EM 23/11, e o card era MUDO sem ele.** Medido
    enviando um teste de verdade no `pagamento-tecnicos` (solicitação 5990,
    card 4051): as 13 respostas vinham no payload e a tela não mostrava
    nenhuma, porque `CorpoDoCard` desenha `card.resumo` e esta consulta nunca
    devolveu esse campo. Os outros painéis já tinham o resumo (`paineis._resumo`
    em três lugares); o quadro de aba era o único sem.
    """
    linhas = banco.varios(
        """SELECT c.id, c.aba_id, c.etapa_id, c.solicitacao_id, c.cliente_id,
                  c.numero_os,
                  c.criado_em, c.desfecho, c.desfecho_em,
                  qa.nome AS desfecho_por_nome,
                  -- 🔵 25/11: o TERMO POSTO A MAO (migracao 120). Campo novo
                  -- nao entra sozinho: sem estas tres linhas a coluna existe
                  -- no banco e a tela nunca a ve.
                  c.termo, c.termo_em,
                  -- 🔵 02/12 (migracao 124): o NOME proprio do card e o
                  -- ponteiro de quem o gerou. 🚨 Campo novo nao entra
                  -- sozinho: sem estas duas linhas a coluna existe no
                  -- banco e o card "Termo assinado" apareceria como
                  -- *"Card 5731"*.
                  c.titulo AS titulo_do_card, c.origem_card_id,
                  qt.nome AS termo_por_nome,
                  s.valores, s.criada_em AS solicitada_em,
                  f.titulo AS formulario, f.slug,
                  -- 🚨 POR SOLICITACAO **OU** POR OS. Ate 12/11 contava so
                  -- por `solicitacao_id`, e o card nascido de OS -- as
                  -- reenderecadas para Financeiro, Pos-venda e Contratual --
                  -- dizia "0 observacoes" com observacao gravada. 📏 Medido no
                  -- card 1301 (OS 17120): a observacao 1523 existia e a tela
                  -- mostrava zero.
                  -- ⚠️ `apagada_em IS NULL`: observacao apagada nao conta,
                  -- senao o numero no card nunca diminui.
                  (SELECT count(*) FROM os_observacao o
                    WHERE o.apagada_em IS NULL
                      AND ((c.solicitacao_id IS NOT NULL
                            AND o.solicitacao_id = c.solicitacao_id)
                           OR (c.numero_os IS NOT NULL
                               AND o.numero_os = c.numero_os))) AS observacoes,
                  -- 🔵 27/11: OS ANEXOS DO FORMULARIO. 🚨 O
                  -- `_card_do_chamado` devolvia `"anexos": 0` FIXO, enquanto os
                  -- dois construtores de card mais antigos ja contavam de
                  -- `formulario_arquivo`. 📏 Medido: o card 4360 (Contratual)
                  -- tem 1 anexo e o card dizia 0; o 4134 tem 2. Nos quatro
                  -- paineis que usam este quadro a pilula "N anexo(s)" nunca
                  -- aparecia, e o orcamento que o cliente anexou ficava
                  -- invisivel.
                  -- ⚠️ So por solicitacao: anexo de formulario pende da
                  -- SOLICITACAO, e card de OS nao tem nenhuma.
                  (SELECT count(*) FROM formulario_arquivo x
                    WHERE c.solicitacao_id IS NOT NULL
                      AND x.solicitacao_id = c.solicitacao_id) AS anexos,
                  -- 🚨 QUANDO A ETAPA ATUAL COMEÇOU, e é o que faz o contador
                  -- do card parar de dizer "não medido". O dado sempre
                  -- existiu: a `pipeline_passagem` ganha linha na CRIAÇÃO
                  -- (`de_etapa` nulo) e em cada movimento, então o máximo é a
                  -- entrada na etapa de agora -- e no card recém-criado é o
                  -- próprio `criado_em`, que é a verdade.
                  -- ⚠️ SUBCONSULTA, e não `JOIN` com `GROUP BY`: o `JOIN`
                  -- multiplicaria as linhas e a contagem de observações acima
                  -- passaria a contar errado.
                  (SELECT max(p.em) FROM pipeline_passagem p
                    WHERE p.card_id = c.id) AS etapa_desde
             FROM pipeline_card c
             LEFT JOIN atendente qa ON qa.id = c.desfecho_por
             LEFT JOIN atendente qt ON qt.id = c.termo_por
             LEFT JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
             LEFT JOIN formulario f ON f.id = s.formulario_id
            WHERE c.aba_id = %s
            ORDER BY (c.desfecho IS NOT NULL), c.criado_em DESC, c.id DESC
            LIMIT %s""", (int(aba_id), int(teto)))

    # 🚨 A MESMA FUNÇÃO DOS OUTROS PAINÉIS, e não uma segunda régua: o resumo
    # é "as duas primeiras respostas de texto", decisão já tomada (*"card não
    # é ficha"*). Escrever outra aqui faria o mesmo card ter dois resumos
    # diferentes dependendo da tela que o abre.
    #
    # ⚠️ Import local: `paineis` importa `pipeline`, então no topo seria ciclo.
    from .paineis import _resumo
    for linha in linhas:
        # ⚠️ `None` quando não há resposta nenhuma, nunca string vazia: o
        # `v-if` do card não desenha o parágrafo, em vez de desenhar um vazio.
        linha["resumo"] = _resumo(linha.get("valores")) or None
    return linhas


def etapas_que_recebem() -> list[dict]:
    """As etapas que RECEBEM OS de uma situacao do ERP (migracao 106).

    🔵 Dele (11/11): a OS financeira *"deveria ter nascido no painel
    Financeiro, na etapa correta 'Nova solicitação'"*.

    🚨 Isto e o que substitui as tres colunas que sairam da Operacao
    (15746 Financeiro, 15695 Pos venda, 16492 Contratual). A OS continua na
    situacao dela no Harmonit -- o que muda e ONDE o card aparece.
    """
    # 🆕 04/12 (migração 130): A LISTA VEM DE `pipeline_destino`, NÃO DAS
    # COLUNAS DA ETAPA.
    #
    # 🚨 ERA UMA SITUAÇÃO POR COLUNA, e não cabia no que ele pediu. A "Nova
    # solicitação" do Financeiro tem de receber DUAS: a 15746, que já recebia, e
    # a 16487 com problema 7524, que é o ressarcimento novo. Com a situação
    # morando numa coluna da própria etapa, dar a segunda à mesma fila era
    # impossível -- e repontar a única (migração 129) deixou a 15746 SEM
    # DESTINO, o que faria a OS dela desaparecer de todas as telas, porque
    # 15746 não é uma das 17 colunas do painel da Operação.
    #
    # ⚠️ OS NOMES DAS CHAVES SÃO OS DE ANTES (`recebe_situacao`,
    # `recebe_problema`) de propósito: `semear_os`, `_destinos_da_os` e as
    # travas de 11/11 continuam valendo sem tocar em nada. O que mudou é DE ONDE
    # a lista sai.
    #
    # 🚨 `d.problema` PODE SER NULO E ISSO SIGNIFICA "toda OS desta situação" --
    # é o comportamento da 106, e `_destinos_da_os` depende disso.
    return banco.varios(
        """SELECT e.id, e.aba_id, e.titulo,
                  d.situacao AS recebe_situacao,
                  d.problema AS recebe_problema,
                  e.depois_da_situacao,
                  a.codigo_tela, a.painel
             FROM pipeline_destino d
             JOIN pipeline_etapa e ON e.id = d.etapa_id
             JOIN painel_aba a ON a.id = e.aba_id
            WHERE e.ativo AND a.ativo
            ORDER BY d.situacao, d.problema NULLS FIRST""")


def semear_os(os_do_erp: list[dict]) -> int:
    """Cria o card das OS cujas situacoes tem etapa de destino. Devolve quantos.

    🚨 O CARD E MATERIALIZADO, NAO CALCULADO NA HORA, e a escolha e deliberada:
    se o quadro daquele painel fosse montado lendo a ponte, ele ficaria VAZIO
    quando o FPSL ou o Harmonit caissem -- e o `quadro_da_aba` existe
    justamente com a promessa oposta (*"este quadro nao pode ficar vazio porque
    um terceiro caiu"*). Materializado, a queda de um terceiro impede card
    NOVO de aparecer, e nunca apaga o que ja esta na tela.

    🚨 IDEMPOTENTE PELO INDICE, nao por consulta: o
    `idx_pipeline_card_os_unica (aba_id, numero_os)` da migracao 105 e quem
    garante que a mesma OS nao entre duas vezes. Conferir antes com um SELECT
    deixaria uma janela entre a conferencia e a escrita, e duas pessoas abrindo
    o painel ao mesmo tempo e o caso comum, nao o raro.

    ⚠️ CARD FINALIZADO NAO RENASCE: o indice unico so vale para
    `desfecho IS NULL`, entao uma OS ja tratada e movida para fora voltaria a
    nascer a cada leitura da ponte. Por isso a guarda extra olha TAMBEM o card
    com desfecho -- e, se ele existir, nao recria.
    """
    # 🚨 ERA UM DICIONÁRIO `{situacao: etapa}`, E ISSO LIMITAVA A UM DESTINO.
    #
    # 🔵 04/12, dele, sobre o ressarcimento: *"nasce nos dois ja disse, é
    # hibirda"*. Com um dicionário chaveado pela situação, "nos dois" era
    # impossível: a segunda etapa com a mesma situação sobrescrevia a primeira,
    # e o índice único da 106 nem permitia as duas existirem.
    #
    # 🆕 Agora é uma LISTA por situação, e cada destino pode ter escopo de
    # problema (`recebe_problema`, migração 129). Uma situação pode semear em
    # várias abas; qual delas depende do problema da OS.
    destinos: dict[int, list[dict]] = {}
    for e in etapas_que_recebem():
        destinos.setdefault(e["recebe_situacao"], []).append(e)
    if not destinos:
        return 0
    criados = 0
    for o in os_do_erp:
        numero = o.get("numero_os")
        if not numero:
            continue
        for destino in _destinos_da_os(destinos, o):
            criados += _semear_um(destino, numero, o)
    log.info("pipeline: semeadas %s OS", criados)
    return criados


def _destinos_da_os(destinos: dict[int, list[dict]], o: dict) -> list[dict]:
    """Os destinos que esta OS alcança: os sem escopo mais os do problema dela.

    🚨 `recebe_problema` NULO NÃO É CURINGA -- é "este destino vale para toda
    OS desta situação". E destino COM escopo só pega a OS daquele problema. É a
    mesma régua que o `checklist.do_card` usa desde a 128, e ela existe para o
    card do Financeiro não nascer em toda OS que passa por "Pendente de ação da
    Movisat".

    ⚠️ PROBLEMA DESCONHECIDO (nulo na leitura da ponte) alcança só os destinos
    SEM escopo: tratá-lo como curinga daria o card do ressarcimento a qualquer
    OS cuja origem não soubesse informar o problema.
    """
    candidatos = destinos.get(o.get("situacao_id")) or []
    problema = o.get("problema")
    return [d for d in candidatos
            if d.get("recebe_problema") is None
            or (problema is not None
                and int(d["recebe_problema"]) == int(problema))]


def _semear_um(destino: dict, numero: int, o: dict) -> int:
    """Cria o card de UMA OS num destino. Devolve 1 se criou, 0 se não."""
    # ⚠️ A guarda do card JA TRATADO (ver o docstring do `semear_os`): aqui um
    # SELECT e correto, porque o que ele evita e RESSUSCITAR, nao duplicar.
    ja = banco.um(
        """SELECT 1 FROM pipeline_card
            WHERE aba_id = %s AND numero_os = %s LIMIT 1""",
        (destino["aba_id"], numero))
    if ja:
        return 0
    try:
        banco.executar(
            """INSERT INTO pipeline_card
                   (aba_id, etapa_id, numero_os, cliente_id, criado_por)
               VALUES (%s, %s, %s, %s, NULL)
               ON CONFLICT DO NOTHING""",
            (destino["aba_id"], destino["id"], numero,
             o.get("cliente_id")))
        return 1
    except Exception:  # noqa: BLE001
        # 🚨 UMA OS QUE NAO ENTRA NAO PODE DERRUBAR O QUADRO: quem abriu o
        # painel veria uma tela de erro em vez da fila inteira.
        log.exception("nao deu para semear o card da OS %s", numero)
        return 0
