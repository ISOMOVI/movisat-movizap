"""Automação por tipo de contato — o filtro de uso pedido em 25/08.

Pedido do usuário: *"terá um interruptor nela que aciona IA ou bot, por tipo
de contato, então quando a mensagem chegar, será um filtro de uso ou não,
assim evitamos desgaste"*.

🚨 DESDE 26/08 SÃO DOIS: **boas-vindas** e **IA**. O motor migrou (passo 8,
`movizap/ia.py` + `movizap/llm/`), e `relacao_automacao.ia_ligada` deixou de
ser uma coluna que ninguém lê -- é a segunda das três travas da IA, a que
filtra por TIPO de contato. Até 25/08 a tela a mostrava travada com o motivo,
porque `docs/09` item 4 diz que configuração não afirma o que o código não faz.

🚨 LIGAR A IA POR TIPO NÃO BASTA PARA ELA FALAR. `canal.ia_ligada` também tem
de estar ligado, na CFG_1.1, e as duas coisas são deliberadamente separadas:
o tipo é o filtro de desgaste, o canal é o ato de colocar no ar.

🚨 O TIPO DE QUEM ESCREVEU, NÃO O DA CONVERSA. A conversa não tem tipo: quem
tem é a pessoa. E quando não há pessoa no cadastro -- 64% dos casos em 25/08 --
a linha que vale é `sem_cadastro`, que existe justamente porque é o caso
majoritário.
"""
import logging

from . import banco

log = logging.getLogger("movizap.automacao")

# ⚠️ Espelho do CHECK de `relacao_automacao` (migração 032). O banco é quem
# manda; esta tupla existe para a tela montar a lista e a rota recusar cedo.
CHAVES = ('cliente', 'fornecedor', 'parceiro', 'tecnico', 'lead',
          'colaborador', 'teste', 'sem_identificacao', 'sem_cadastro')

# O teto do texto é o mesmo da mensagem normal: quem escreve aqui está
# escrevendo uma mensagem de WhatsApp, não um documento.
TETO_TEXTO = 4000


def listar() -> list[dict]:
    """Uma linha por tipo, na ordem em que a tela mostra."""
    return banco.varios(
        """SELECT relacao, boas_vindas_ligado, boas_vindas_texto, ia_ligada,
                  atualizado_em,
                  -- Quantos contatos existem hoje com este tipo. É o número
                  -- que diz o ALCANCE de ligar o interruptor -- sem ele,
                  -- ligar "cliente" parece inofensivo e atinge 1.750 pessoas.
                  (SELECT count(*) FROM contato c
                    WHERE c.relacao = a.relacao AND c.ativo) AS contatos
             FROM relacao_automacao a
            ORDER BY a.relacao""")


def definir(relacao: str, boas_vindas_ligado: bool | None = None,
            boas_vindas_texto: str | None = None,
            ia_ligada: bool | None = None) -> dict:
    """Liga, desliga ou reescreve a automação de um tipo.

    🚨 NÃO SE LIGA SEM TEXTO. Interruptor ligado com texto vazio mandaria uma
    mensagem em branco para o cliente -- e o defeito só apareceria do lado
    dele. A recusa é aqui, com o motivo, e não no envio.

    🚨 E NÃO SE LIGA A IA SEM MOTOR. Mesma regra, outro assunto: sem chave de
    modelo ou sem versão de prompt publicada, ligar aqui deixaria o painel
    dizendo que a IA atende esse tipo enquanto ninguém responde. A recusa vem
    com o motivo que a tela mostra.
    """
    if relacao not in CHAVES:
        return {"ok": False, "motivo": f"Tipo desconhecido: {relacao!r}."}

    atual = banco.um(
        "SELECT boas_vindas_ligado, boas_vindas_texto, ia_ligada "
        "  FROM relacao_automacao WHERE relacao = %s", (relacao,))
    if not atual:
        return {"ok": False, "motivo": "Tipo sem linha de automação."}

    ligado = (atual["boas_vindas_ligado"] if boas_vindas_ligado is None
              else bool(boas_vindas_ligado))
    texto = (atual["boas_vindas_texto"] if boas_vindas_texto is None
             else (boas_vindas_texto or "").strip() or None)
    ia = atual["ia_ligada"] if ia_ligada is None else bool(ia_ligada)

    if texto and len(texto) > TETO_TEXTO:
        return {"ok": False,
                "motivo": f"A mensagem passa de {TETO_TEXTO} caracteres."}
    if ligado and not texto:
        return {"ok": False,
                "motivo": "Escreva a mensagem antes de ligar: ligado sem texto "
                          "mandaria uma mensagem em branco para o cliente."}

    # ⚠️ Só confere quando está LIGANDO. Desligar tem de funcionar mesmo com o
    # motor fora do ar -- é justamente quando alguém quer desligar.
    if ia and not atual["ia_ligada"]:
        from . import ia as motor
        estado_motor = motor.estado()
        if not estado_motor["disponivel"]:
            return {"ok": False, "motivo": estado_motor.get(
                "motivo", "O motor de IA não está disponível.")}

    banco.executar(
        """UPDATE relacao_automacao
              SET boas_vindas_ligado = %s, boas_vindas_texto = %s,
                  ia_ligada = %s, atualizado_em = now()
            WHERE relacao = %s""", (ligado, texto, ia, relacao))
    log.info("automação de %s: boas-vindas %s, IA %s", relacao,
             "ligada" if ligado else "desligada",
             "ligada" if ia else "desligada")
    return {"ok": True, "relacao": relacao, "boas_vindas_ligado": ligado,
            "ia_ligada": ia}


def chave_do_contato(contato_id: int | None) -> str:
    """Qual linha de `relacao_automacao` vale para quem escreveu.

    ⚠️ Pública porque a IA precisa da MESMA regra. Duplicar a consulta em
    `ia.py` faria a saudação e a IA divergirem no dia em que a regra mudasse,
    e o `sem_cadastro` (64% dos casos) é justamente onde isso doeria.
    """
    if not contato_id:
        return "sem_cadastro"
    linha = banco.um("SELECT relacao FROM contato WHERE id = %s", (contato_id,))
    if not linha:
        return "sem_cadastro"
    return linha["relacao"] if linha["relacao"] in CHAVES else "sem_cadastro"


# O nome antigo continua valendo: é chamado em `boas_vindas` e nos testes.
_chave_do_contato = chave_do_contato


def boas_vindas(conversa_id: int) -> dict:
    """Manda a mensagem automática, se for o caso. Devolve o que aconteceu.

    Chamada quando uma mensagem de ENTRADA é gravada. Sai sem fazer nada na
    imensa maioria das vezes, e isso é o normal.

    🚨 A TRAVA DE "UMA VEZ SÓ" É DO BANCO. `UPDATE ... WHERE boas_vindas_em IS
    NULL` só passa uma vez, mesmo com dois processos entrando juntos -- e o
    Evolution reentrega webhook por desenho. Trava em `if` perderia a corrida,
    e o cliente receberia "seja bem-vindo" duas vezes.

    🚨 MARCA ANTES DE ENVIAR. Se o envio falhar depois da marca, o cliente fica
    sem a saudação -- perda pequena. Na ordem inversa, uma falha entre enviar e
    marcar faria a próxima mensagem dele disparar outra saudação, e mais outra.
    Repetir é pior do que faltar.

    ⚠️ NUNCA em grupo. Saudação automática num grupo de quinze pessoas é ruído
    para catorze delas.
    """
    from . import conversas, evolution  # tardio: os dois conhecem este módulo

    linha = banco.um(
        """SELECT c.id, c.contato_id, c.tipo, c.boas_vindas_em,
                  c.telefone_e164, ca.instancia, ca.tipo AS canal_tipo
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha:
        return {"enviou": False, "motivo": "conversa inexistente"}
    if linha["tipo"] == "grupo":
        return {"enviou": False, "motivo": "grupo"}
    if linha["boas_vindas_em"]:
        return {"enviou": False, "motivo": "ja recebeu"}

    # 🚨 SÓ NA PRIMEIRA MENSAGEM DA CONVERSA. Achado na auditoria de 25/08: a
    # trava `boas_vindas_em IS NULL` sozinha valia para as 332 conversas que
    # já existiam -- todas com o campo nulo. Ligar a saudação hoje mandaria
    # "olá, seja bem-vindo" para gente NO MEIO de uma conversa em andamento,
    # conforme cada uma escrevesse de novo.
    #
    # ⚠️ Conta 1 porque a mensagem que disparou isto JÁ foi gravada: o
    # processamento grava e só então chama a automação.
    entradas = banco.um(
        """SELECT count(*) AS n FROM mensagem
            WHERE conversa_id = %s AND direcao = 'entrada'""",
        (conversa_id,))["n"]
    if entradas != 1:
        return {"enviou": False, "motivo": "conversa ja em andamento"}
    if linha["canal_tipo"] != "atendimento" or not linha["instancia"]:
        return {"enviou": False, "motivo": "canal nao atende"}

    chave = _chave_do_contato(linha["contato_id"])
    regra = banco.um(
        """SELECT boas_vindas_ligado, boas_vindas_texto FROM relacao_automacao
            WHERE relacao = %s""", (chave,))
    if not regra or not regra["boas_vindas_ligado"] or not regra["boas_vindas_texto"]:
        return {"enviou": False, "motivo": "desligado", "tipo": chave}

    # A corrida se resolve aqui: quem ganhar o UPDATE manda.
    ganhou = banco.executar(
        """UPDATE conversa SET boas_vindas_em = now()
            WHERE id = %s AND boas_vindas_em IS NULL""", (conversa_id,))
    if not ganhou:
        return {"enviou": False, "motivo": "ja recebeu"}

    try:
        enviado = evolution.enviar_texto(
            linha["instancia"], linha["telefone_e164"],
            regra["boas_vindas_texto"])
    except Exception as e:                                    # noqa: BLE001
        # ⚠️ A marca FICA. Tentar de novo na próxima mensagem transformaria
        # uma indisponibilidade momentânea em saudação atrasada e fora de
        # contexto, no meio de uma conversa já em andamento.
        log.warning("boas-vindas falhou na conversa %s (%s)",
                    conversa_id, e.__class__.__name__)
        return {"enviou": False, "motivo": "falha no envio", "tipo": chave}

    conversas.gravar_saida_automatica(
        conversa_id, regra["boas_vindas_texto"], enviado)
    log.info("boas-vindas enviada na conversa %s (tipo %s)", conversa_id, chave)
    return {"enviou": True, "tipo": chave}


# ============================================================================
# FIM DE EXPEDIENTE — 24/09
# ============================================================================

# Uma vez por período: quem escreve três vezes à noite recebe o aviso uma vez,
# e volta a receber no fim do expediente seguinte.
HORAS_ENTRE_AVISOS = 12


def equipe_em_expediente() -> bool:
    """Alguém da equipe (ativo, com jornada cadastrada) está dentro da jornada AGORA?

    🆕 18/12: o "expediente" da conversa sem dono é o da equipe -- a loja está
    aberta enquanto houver alguém no turno. Ninguém com jornada cadastrada conta
    como ABERTA (sem isto, a mensagem sairia para sempre).
    """
    from . import operacao
    ids = [r["id"] for r in banco.varios(
        """SELECT a.id FROM atendente a
            WHERE a.ativo AND EXISTS (SELECT 1 FROM atendente_jornada j
                                       WHERE j.atendente_id = a.id)""")]
    if not ids:
        return True
    return bool(operacao.em_jornada_agora(ids))


def fora_do_expediente(conversa_id: int) -> dict:
    """Avisa o cliente que escreve numa conversa NOVA (sem dono) fora do expediente da equipe.

    🔵 Decisão dele em 24/09: *"fim do expediente não transfere, só informará
    mensagem pronta que pode criar o campo, mas deixar em branco e com flag de
    'mensagem automatica' 'ativar' ou 'não'"*. Nasce desligada e em branco.

    🔵 QUANDO VALE, dele em 18/12 (substitui o desenho de 24/09, que era o
    contrário): *"ligar ela para novas conversas, as que já estiverem com dono,
    a mensagem de fora do expediente não aparece"*. Então: conversa SEM dono
    (nova, na fila), a jornada está ligada (CFG_7.1) e NINGUÉM da equipe está
    dentro da jornada agora (`equipe_em_expediente`). Conversa com dono não
    recebe. Ninguém com jornada cadastrada também não: seria "fora do horário"
    para sempre.

    🚨 MESMAS TRAVAS DA SAUDAÇÃO: nunca em grupo, só canal de atendimento,
    marca ANTES de enviar e a corrida se resolve no UPDATE.
    """
    from . import conversas, evolution, operacao, presenca

    cfg = presenca.config()
    texto = cfg["mensagem_texto"].strip()
    if not cfg["mensagem_ligada"] or not texto:
        return {"enviou": False, "motivo": "desligada"}

    linha = banco.um(
        """SELECT c.id, c.tipo, c.atendente_id, c.telefone_e164,
                  ca.instancia, ca.tipo AS canal_tipo
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha:
        return {"enviou": False, "motivo": "conversa inexistente"}
    if linha["tipo"] == "grupo":
        return {"enviou": False, "motivo": "grupo"}
    if linha["canal_tipo"] != "atendimento" or not linha["instancia"]:
        return {"enviou": False, "motivo": "canal nao atende"}
    if linha["atendente_id"]:
        return {"enviou": False, "motivo": "com dono"}
    if not operacao.jornada_ativa():
        return {"enviou": False, "motivo": "jornada desligada"}
    if equipe_em_expediente():
        return {"enviou": False, "motivo": "no expediente"}

    ganhou = banco.executar(
        """UPDATE conversa SET fora_expediente_em = now()
            WHERE id = %s
              AND (fora_expediente_em IS NULL
                   OR fora_expediente_em < now() - make_interval(hours => %s))""",
        (conversa_id, HORAS_ENTRE_AVISOS))
    if not ganhou:
        return {"enviou": False, "motivo": "ja avisada"}

    try:
        enviado = evolution.enviar_texto(linha["instancia"], linha["telefone_e164"], texto)
    except Exception as e:                                    # noqa: BLE001
        # ⚠️ A marca FICA, pela mesma razão da saudação: repetir é pior do que
        # faltar.
        log.warning("fim de expediente falhou na conversa %s (%s)",
                    conversa_id, e.__class__.__name__)
        return {"enviou": False, "motivo": "falha no envio"}

    conversas.gravar_saida_automatica(conversa_id, texto, enviado)
    log.info("fim de expediente avisado na conversa %s", conversa_id)
    return {"enviou": True}
