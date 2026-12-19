"""Os formulários próprios — a definição é DADO, e a validação é NOSSA.

🔵 Decisão dele, 22/10: *"nenhuma possibilidade irá usar o bitrix, esse projeto
é movizap"*. Os 15 formulários de `solicite.movisat.com.br` passam a viver
aqui, e o link público sai em `forms.movisat.com.br`.

🚨 O BITRIX NÃO VALIDA OBRIGATÓRIO NO SERVIDOR -- medido em 22/10 enviando
`values=[]` vazio no formulário de Contato: foi aceito e criou o registro
`15620`. Toda a validação dos 15 era no navegador, e navegador é do cliente.
**Aqui a autoridade é este módulo.** Quem escreve a tela não escreve a regra.

🚨 CAMPO ESCONDIDO POR REGRA NÃO VIRA CAMPO VAZIO: ele SOME do registro. É o
comportamento do Bitrix (medido: campo oculto não é enviado nem em branco) e é
o certo -- "a pessoa não respondeu" e "a pergunta não foi feita" são coisas
diferentes, e guardar as duas como `""` perderia a diferença para sempre.

🚨 A VISIBILIDADE SE CALCULA AQUI E NO NAVEGADOR, DA MESMA ESTRUTURA. O espelho
é `frontend/src/util/regras_formulario.js`, e as duas suítes leem o MESMO
arquivo de casos (`tests/casos_regras_formulario.json`). Sem isso seriam duas
verdades -- e 22/10 já mostrou o preço de um `WHERE` copiado em dois lugares,
que divergiu no mesmo dia.

⚠️ O QUE ESTE MÓDULO NÃO FAZ: não fala com o Bitrix (nada neste projeto
manda dado para lá) e não fala com o Harmonit (a OS é da Etapa 2/3).
"""
import hashlib
import hmac
import json
import logging
import pathlib
import re
import secrets
import time
import unicodedata
import uuid

from . import banco, fpsl_ponte, ratelimit, telefone
from .operacao import DadoInvalido

log = logging.getLogger("movizap.formularios")

# ----------------------------------------------------------------------------
# Vocabulário
# ----------------------------------------------------------------------------
# Os 15 tipos medidos nos 239 campos dos 15 formulários. O CHECK da migração
# 074 tem a mesma lista: tipo desconhecido para na CARGA, não na tela do
# cliente -- onde viraria caixa de texto e ninguém notaria.
TIPOS = ("string", "text", "list", "double", "date", "file", "product",
         "phone", "email", "name", "last-name", "second-name",
         "company-name", "page", "layout")

# 🚨 ESTES NÃO SÃO PERGUNTA: `page` é quebra de página e `layout` é um traço
# decorativo. Não têm valor, não são obrigatórios e não entram no registro.
TIPOS_DECORATIVOS = ("page", "layout")

# `product` puxava catálogo do Bitrix. Sem equivalente nosso, nesta etapa é
# texto -- e está escrito aqui para que ninguém "descubra" isso na tela.
TIPOS_TEXTO_LONGO = ("text", "product")

ESTADOS = ("nova", "em_andamento", "concluida")

# 🔵 02/12, DELE: *"O limite de caracteres dos formularios onde pede
# descricao e 255 aumente para 1000"* -- e, confrontado com a medicao,
# *"ok, mas ha erro de limites em alguns forms, se houve, 1000"*.
#
# 🚨 O 255 NAO TINHA COPIA EM LUGAR NENHUM, e isso foi medido antes de
# mexer: a resposta mora em `formulario_solicitacao.valores`, que e `jsonb`,
# e a tela do cliente nao tem `maxlength`. Entao subir aqui sobe de verdade
# -- nao ha porta larga com armario estreito atras.
#
# ⚠️ ELE SOBE PARA OS 64 CAMPOS `string`, e nao so para os de descricao:
# o tipo nao distingue "Detalhe o maximo a ocorrencia" de "Cidade". Dar teto
# por campo seria cadastro novo, e cadastro e decisao dele -- um numero so,
# que ele escolheu, e o que esta no pedido.
TETO_CURTO = 1000
# ⚠️ E ESTE NAO MUDOU: os dois tetos sao dois. `text` e `product` valem
# 4.000 desde que nasceram, e "unificar" os tetos tiraria 3.000 caracteres
# dos 6 campos `text` sem ninguem pedir.
TETO_LONGO = 4000
# Teto de segurança por envio: 60 campos cobre o maior formulário (36 campos)
# com folga, e barra um POST inventado com mil chaves.
TETO_CAMPOS_NO_ENVIO = 60

# ----------------------------------------------------------------------------
# Anexos
# ----------------------------------------------------------------------------
# 🚨 FORA DO PROJETO, como o anexo de e-mail (`movizap/enviar.py`): dentro, o
# arquivo entraria no git e no `dist` -- e o `dist` é servido. E aqui o arquivo
# vem de QUALQUER UM na internet.
PASTA_ANEXOS = pathlib.Path("/home/claude/movizap_formularios_anexos")
# 🔵 02/12: 10 -> 75 MB por arquivo, *"mesmos limites do Movizap interno"*.
TETO_ARQUIVO = 75 * 1024 * 1024
# ⚠️ O ENVELOPE e o total de UM envio, e ele nao falou deste numero. Dois
# arquivos de 75 MB passam; e o que impede um POST inventado com cem anexos.
# Se ele quiser outro valor, e esta linha.
TETO_ENVIO = 150 * 1024 * 1024

# 🔵 02/12, DELE: *"arquivo que vier e para baixar, a responsabilidade e do
# operador e do navegador dele -- nossas travas de seguranca ja protegem o
# Movizap"*, e *"mesmos limites do Movizap interno"* -- que nunca teve lista de
# extensao, so teto de tamanho.
#
# 🔴 EU LEVANTEI O RISCO E ELE DECIDIU, com o numero medido na mao: a base ja
# tem **4** arquivos `application/x-msdownload` recebidos. A recusa por extensao
# sai; fica registrado quem decidiu e com que informacao.
#
# 🚨 O QUE **NAO** SAIU, porque nao e limite e sim defesa, e nenhuma delas ele
# pediu para tirar:
#   1. o nome e saneado (`Path(nome).name`): `fileName` pode vir com barra, e
#      nada do cliente escolhe caminho em disco;
#   2. o arquivo mora FORA do projeto, entao nunca entra no `dist`, que e
#      servido -- nada do que chega pode ser executado pelo servidor;
#   3. a rota de download e autenticada e manda `attachment` para tudo que nao
#      e PDF nem imagem: o navegador baixa em vez de interpretar.
# ⚠️ `EXTENSOES_PERMITIDAS` fica como `()` em vez de desaparecer: a tupla vazia
# e lida como *"nenhuma restricao"* pelo `guardar_arquivo`, e apagar o nome
# quebraria quem o importa.
EXTENSOES_PERMITIDAS = ()


class FormularioNaoExiste(LookupError):
    """Slug que não existe, ou formulário desligado. Vira 404.

    🚨 OS DOIS CASOS DÃO A MESMA RESPOSTA, de propósito: um 404 que distingue
    "não existe" de "existe e está desligado" conta ao mundo quais formulários
    a casa tem.
    """


# ----------------------------------------------------------------------------
# Nome legível
# ----------------------------------------------------------------------------
def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def slugificar(texto: str, teto: int = 40) -> str:
    bruto = _sem_acento(texto or "").lower()
    limpo = re.sub(r"[^a-z0-9]+", "-", bruto).strip("-")
    return limpo[:teto].strip("-")


def nome_legivel(rotulo: str, nome_origem: str, usados: set) -> str:
    """O `nosso_nome` de um campo, derivado do rótulo.

    🚨 OS NOMES DE ORIGEM SÃO ILEGÍVEIS DE PROPÓSITO:
    `DEAL_UF_CRM_DEAL_1649449139431` é campo personalizado do Bitrix, e o
    número é o timestamp em que alguém o criou. O rótulo, esse sim, já é
    humano ('Primeiro Nome', 'Assunto'), então é dele que o nome sai.

    ⚠️ ISTO É RASCUNHO, E ELE REVISA. Dar nome humano aos 239 é o maior
    trabalho manual da etapa; o que este módulo garante é que nasça algo
    legível e ÚNICO -- nome repetido tornaria a leitura da solicitação ambígua.
    """
    base = slugificar(rotulo) or slugificar(nome_origem) or "campo"
    nome = base
    n = 2
    while nome in usados:
        nome = f"{base}-{n}"
        n += 1
    usados.add(nome)
    return nome


# ----------------------------------------------------------------------------
# Leitura da definição
# ----------------------------------------------------------------------------
def _opcoes_da_fonte(campos: list[dict]) -> list[dict]:
    """🆕 16/12: campo `list` com `fonte = 'estoque_itens'` tem as opções LIDAS DO INVENTÁRIO na hora
    (item ativo; o valor é o CÓDIGO do item, que é o mesmo do catálogo). A coluna `opcoes` desse
    campo fica vazia no banco: lista copiada envelheceria a cada item novo."""
    if any(c.get("fonte") == "estoque_itens" for c in campos):
        from . import estoque_inventario
        opcoes = [{"value": i["codigo"], "label": f"{i['codigo']} {i['nome']}"}
                  for i in estoque_inventario.listar() if i["ativo"]]
        for c in campos:
            if c.get("fonte") == "estoque_itens":
                c["opcoes"] = opcoes
    return campos


def definicao(slug: str, so_ativo: bool = True) -> dict:
    """O formulário inteiro: cabeçalho, campos na ordem e regras.

    `so_ativo` é o que separa o público do painel: a internet só alcança
    formulário ligado, o painel vê todos.
    """
    linha = banco.um(
        """SELECT id, codigo, slug, titulo, setor, botao, descricao, ativo,
                  gera_os, problema_id, tipo_os_id, prioridade_id,
                  formato, etapas, busca_cliente,
                  -- 🔵 02/12: o `painel`, e ele FALTAVA no SELECT.
                  -- 🔴 A rota de envio interno devolve `"painel":
                  -- d.get("painel")` com o comentario *"o modal diz isso a
                  -- pessoa"* -- e vinha **None** sempre, porque a definicao
                  -- nunca leu a coluna. O modal escrevia *"Nasceu o card
                  -- 5729"* e engolia o *"no painel Compras"*: o `v-if` do
                  -- `painelPorExtenso` so nao desenhava, sem erro nenhum.
                  -- 📏 Medido exercitando o caminho em 02/12, nao lido.
                  painel,
                  -- 🔵 27/11: a marca de formulario INTERNO (migracao 122).
                  -- 🚨 Sem ela no SELECT as rotas publicas leriam KeyError ao
                  -- conferir a trava, e o `try` da rota de envio engoliria
                  -- isso em silencio -- o mesmo buraco do `NameError` do
                  -- `formularios_mod` em 11/11.
                  interno
             FROM formulario WHERE slug = %s""", (slug,))
    if not linha or (so_ativo and not linha["ativo"]):
        raise FormularioNaoExiste(slug)

    linha["campos"] = banco.varios(
        """SELECT nome, nosso_nome, rotulo, tipo, obrigatorio, multiplo,
                  visivel, ordem, opcoes, ajuda, validacao,
                  fantasma, linhas, fonte
             FROM formulario_campo WHERE formulario_id = %s
            ORDER BY ordem, id""", (linha["id"],))
    linha["regras"] = banco.varios(
        """SELECT ordem, logica, lista FROM formulario_regra
            WHERE formulario_id = %s ORDER BY ordem, id""", (linha["id"],))
    _opcoes_da_fonte(linha["campos"])
    return linha


def lista_para_o_painel() -> list[dict]:
    """O que a FRM_1.1 mostra no alto: cada formulário e quanto chegou nele."""
    return banco.varios(
        """SELECT f.id, f.codigo, f.slug, f.titulo, f.setor, f.ativo, f.ordem,
                  -- 🔵 O FORMATO entra na lista em 29/10: sem ele a tela nao
                  -- tem como mostrar quais formularios ja estao no formato
                  -- novo, que e a informacao de que ele precisa para decidir
                  -- ligar os outros 14.
                  f.formato,
                  count(s.id)                                  AS solicitacoes,
                  count(s.id) FILTER (WHERE s.estado = 'nova') AS novas,
                  max(s.criada_em)                             AS ultima_em
             FROM formulario f
             LEFT JOIN formulario_solicitacao s ON s.formulario_id = f.id
            GROUP BY f.id
            ORDER BY f.ordem, lower(f.titulo)""")


# ----------------------------------------------------------------------------
# As regras condicionais
# ----------------------------------------------------------------------------
# A estrutura é a do Bitrix, como veio:
#
#   {"condition": {"target": <campo>, "event": "change",
#                  "value": "<id da opcao>", "operation": "=" | "any"},
#    "action":    {"target": <campo>, "type": "show" | "hide"}}
#
# 🚨 CADA ITEM É INDEPENDENTE -- condição própria, ação própria --, e isso foi
# MEDIDO, não suposto: nos 62 itens dos 15 formulários, o único grupo com
# `logic: "and"` (ficha cadastral, grupo 2446) tem as OITO condições
# idênticas, então avaliar item por item dá exatamente o mesmo resultado. O
# `logica` fica guardado na tabela porque é dado de origem, não porque mude a
# conta.
#
# 🚨 E O `visible` DO LOADER NÃO DIZ QUEM NASCE ESCONDIDO: nos 15, NENHUM
# campo vem com `visible: false`, e ainda assim há 60 ações `show`. No Bitrix,
# ser alvo de `show` É o que esconde o campo no começo. Quem traduz isso é a
# carga (`gravar_definicao`), que grava `visivel = false` nesses alvos. Confiar
# no `visible` do loader faria todo campo condicional aparecer sempre -- e
# ninguém notaria, porque a tela ficaria "só um pouco mais comprida".
def _condicao_bate(condicao: dict, valores: dict) -> bool:
    alvo = condicao.get("target")
    valor = valores.get(alvo)
    if isinstance(valor, list):
        atuais = [str(v) for v in valor if str(v).strip() != ""]
    else:
        atuais = [] if valor is None or str(valor).strip() == "" else [str(valor)]

    operacao = condicao.get("operation")
    if operacao == "any":
        return bool(atuais)
    if operacao == "=":
        return str(condicao.get("value")) in atuais

    # ⚠️ Operação que não conhecemos NÃO mostra nem esconde: o campo fica como
    # nasceu, e o aviso vai para o log. Levantar aqui derrubaria o formulário
    # público por causa de uma regra que o Bitrix mudou.
    log.warning("regra com operacao desconhecida: %r", operacao)
    return False


def visiveis(d: dict, valores: dict) -> set:
    """Quais campos estão de pé, dados os valores já respondidos.

    🚨 CONDIÇÃO EM CAMPO ESCONDIDO NÃO VALE. As regras se encadeiam -- no
    credenciamento técnico, A mostra B e B mostra C --, então o valor de um
    campo que a pessoa nunca viu não pode mandar em nada. Por isso a conta
    repete até parar de mudar, em vez de passar uma vez na lista.
    """
    todos = {c["nome"] for c in d["campos"]}
    base = {c["nome"] for c in d["campos"] if c["visivel"]}
    vis = set(base)

    for _ in range(len(d["regras"]) + 2):
        novo = set(base)
        for regra in d["regras"]:
            for item in (regra["lista"] or []):
                acao = item.get("action") or {}
                condicao = item.get("condition") or {}
                alvo = acao.get("target")
                if alvo not in todos:
                    continue
                if condicao.get("target") not in vis:
                    continue
                if not _condicao_bate(condicao, valores):
                    continue
                if acao.get("type") == "show":
                    novo.add(alvo)
                elif acao.get("type") == "hide":
                    novo.discard(alvo)
        if novo == vis:
            break
        vis = novo
    return vis


# ----------------------------------------------------------------------------
# Validação
# ----------------------------------------------------------------------------
# 🚨 O CNPJ ALFANUMÉRICO (2026) OBRIGOU A `validacao` A VALER MAIS QUE O
# `tipo`. O campo "CNPJ" é `double` no Bitrix, e a regra do `double` é
# `float()` -- que recusa `WQ0P6GLD000108`, um CNPJ **válido** da nossa própria
# base (Pastelaria Velasco, DV conferido). Quando o campo diz qual documento
# é, é o documento que manda, não o tipo herdado.
#
# ⚠️ E ACEITA TODOS OS FORMATOS DE COLAGEM, por decisão dele: só dígitos, ou
# com ponto, barra e traço. O que se guarda é sempre a forma canônica -- sem
# pontuação, em maiúscula --, para não existirem duas escritas do mesmo
# documento na mesma coluna.
def _canonico(texto: str, regra: str) -> str:
    if regra == "cnpj":
        return re.sub(r"[^A-Za-z0-9]", "", texto).upper()
    return re.sub(r"\D", "", texto)


# Quantos caracteres cada documento tem. ⚠️ `placa` NÃO entra: o campo do
# Suporte é *"Veículo e Placa"*, e a pessoa escreve `SAVEIRO ABC1234` --
# cobrar 7 caracteres ali recusaria a resposta certa. Para a placa a regra é
# só mensagem na tela.
_TAMANHO_DO_DOCUMENTO = {"cnpj": 14, "cpf": 11, "cep": 8}


# ---- 🆕 15/12: O PAR "SAI → ENTRA" DA SUBSTITUIÇÃO ----
# 🔵 Dele, 15/12: *"formulario de substituição, precisa ter veiculo que saira e
# que entrara, pode ser um ao lado do outro ... para quando os dados entrarem
# ficarem 'sai: -> Entra:'"*. Mockup aprovado no mesmo dia.
#
# 📏 O campo era texto livre "1 por linha", e os 9 pedidos recebidos mostram o
# resultado: "Sim", "1", "11180", uma placa só -- e UM cliente que escreveu por
# conta própria "Sai: EYU 1B67 / Entra: FWC 5G60".
#
# · O VALOR CONTINUA SENDO A LISTA DE TEXTOS que o campo já era, uma linha por
#   par, sempre nesta forma: `Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO`
#   (placa em maiúscula, sem espaço nem hífen; "· modelo" só quando há). A ficha
#   da solicitação, o card e a descrição da OS recebem o texto pronto.
# · QUEM LIGA É O DADO (`formulario_campo.validacao`), não o slug:
#   `par_sai_entra` no campo dos pares e `conta_pares` no campo da quantidade,
#   que passa a ser CONTADA pelo servidor (os pares do MESMO formulário).
#   ⚠️ A coluna é `varchar(16)`: as duas marcas cabem, e marca nova tem de caber.
# · Só a placa é obrigatória, nos dois lados; o lado que entra não aceita "a
#   definir". A placa NÃO é conferida contra a frota do cliente (pendência).
REGRA_PARES = "par_sai_entra"
REGRA_CONTA = "conta_pares"
TETO_PLACA_DO_PAR = 17      # cabe o chassi
TETO_MODELO_DO_PAR = 60
_PAR = re.compile(r"^\s*Sai:\s*(.*?)\s*(?:→|->)\s*Entra:\s*(.*?)\s*$",
                  re.IGNORECASE | re.DOTALL)


def _lado_do_par(texto: str) -> tuple[str, str]:
    """`"abc-1d23 · Fiat Strada"` -> `("ABC1D23", "FIAT STRADA")`."""
    partes = str(texto or "").split("·", 1)
    placa = re.sub(r"[^A-Za-z0-9]", "", partes[0]).upper()
    modelo = " ".join(partes[1].split()).upper() if len(partes) > 1 else ""
    return placa, modelo[:TETO_MODELO_DO_PAR]


def placa_que_sai(linha: str) -> str:
    """A placa de saída de uma linha já validada (ou vazio)."""
    m = _PAR.match(str(linha or ""))
    return _lado_do_par(m.group(1))[0] if m else ""


def _um_par(campo: dict, texto: str) -> str:
    rotulo = campo["rotulo"]
    m = _PAR.match(texto)
    if not m:
        raise DadoInvalido(f"{rotulo}: informe a placa que sai e a placa que entra.")
    (sai, sai_modelo), (entra, entra_modelo) = _lado_do_par(m.group(1)), _lado_do_par(m.group(2))
    if not sai:
        raise DadoInvalido(f"{rotulo}: informe a placa do veículo que sai.")
    if not entra:
        raise DadoInvalido(f"{rotulo}: informe a placa do veículo que entra.")
    if len(sai) > TETO_PLACA_DO_PAR or len(entra) > TETO_PLACA_DO_PAR:
        raise DadoInvalido(f"{rotulo}: placa com mais de {TETO_PLACA_DO_PAR} caracteres.")
    # 🔵 Decisão dele (mockup de 15/12): o lado que entra EXIGE placa e não
    # aceita "a definir". ⚠️ Não se cobra o formato brasileiro (há chassi e
    # placa estrangeira): só que pareça placa -- 5+ caracteres e algum dígito.
    for placa, qual in ((sai, "sai"), (entra, "entra")):
        if len(placa) < 5 or not any(c.isdigit() for c in placa):
            raise DadoInvalido(f"{rotulo}: confira a placa do veículo que {qual} ({placa}).")
    if sai == entra:
        raise DadoInvalido(f"{rotulo}: a placa que entra ({entra}) é a mesma que sai.")
    lado = lambda placa, modelo: placa + (f" · {modelo}" if modelo else "")   # noqa: E731
    return f"Sai: {lado(sai, sai_modelo)} → Entra: {lado(entra, entra_modelo)}"


def _um_valor(campo: dict, bruto) -> str:
    tipo = campo["tipo"]
    texto = str(bruto).strip()

    regra = campo.get("validacao")
    if regra == REGRA_PARES:
        return _um_par(campo, texto)
    if regra in _TAMANHO_DO_DOCUMENTO:
        limpo = _canonico(texto, regra)
        if len(limpo) != _TAMANHO_DO_DOCUMENTO[regra]:
            raise DadoInvalido(
                f"{campo['rotulo']}: informe os "
                f"{_TAMANHO_DO_DOCUMENTO[regra]} caracteres.")
        # ⚠️ O dígito verificador NÃO é conferido aqui, e é escolha: a frase
        # que a pessoa lê é da tela (`validacao_campo.js`), e o servidor
        # garante o FORMATO. Passar a recusar DV aqui é mudança de régua, e
        # régua é decisão dele.
        return limpo

    if tipo == "list":
        # 🔵 02/12, DELE: *"deixe o campo de texto e o botão de adicionar livres
        # da validação"* · *"vamos de A que eu já disse"*.
        #
        # 🔴 **O DEFEITO QUE ISTO FECHA, e ele é de tela.** O
        # `CamposDoFormulario.vue` testa o ramo do **REPETIDOR DESENHA CAIXA DE
        # TEXTO** antes do ramo da lista (`repetido()` = `multiplo && tipo !=
        # 'file'`), então `multiplo` ganha de `tipo`: um campo `list` múltiplo é
        # desenhado como caixa livre e as opções **nunca aparecem**. Aqui o
        # servidor exigia que o valor fosse um dos ids — e texto digitado nunca
        # casa com um id. 📏 Resultado medido no formulário administrativo,
        # *"Compra de Equipamento"*: pedia item, não oferecia item, e recusava o
        # que fosse escrito.
        #
        # ⚠️ **VALE PARA TODO `list` + `multiplo`, e não só para aquele campo.**
        # 📏 Hoje são **2** na base: *"Solicitação de Produto/Serviço"* do
        # administrativo (7 opções) e *"Plano desejado"* do `ficha-cadastral`
        # (3) — o segundo tinha o mesmo defeito e ninguém havia relatado.
        # Escrever a regra por slug deixaria o próximo nascer quebrado.
        #
        # 🚨 O PREÇO ESTÁ DITO: a resposta passa a ser **texto**, e some a
        # garantia de que o item existe no catálogo. Ele escolheu isto sabendo;
        # o caminho que preserva o catálogo é desenhar um `<select>` por linha
        # no repetidor, e dá para fazer depois sem desfazer isto.
        if campo.get("multiplo"):
            if len(texto) > TETO_CURTO:
                raise DadoInvalido(
                    f"{campo['rotulo']}: passa de {TETO_CURTO} caracteres.")
            return texto
        ids = {str(o.get("value")) for o in (campo["opcoes"] or [])}
        if texto not in ids:
            raise DadoInvalido(f"{campo['rotulo']}: escolha uma das opções.")
        return texto

    if tipo == "double":
        # ⚠️ Vírgula é como o Brasil escreve número, e o campo "CNPJ" do Bitrix
        # é `double` -- então aqui não se exige ponto nem se recusa máscara: o
        # que se guarda é o que dá para ler como número.
        limpo = texto.replace(".", "").replace(",", ".")
        try:
            float(limpo)
        except ValueError:
            raise DadoInvalido(f"{campo['rotulo']}: informe um número.")
        return texto[:TETO_CURTO]

    if tipo == "date":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            raise DadoInvalido(f"{campo['rotulo']}: informe a data.")
        return texto

    if tipo == "email":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texto):
            raise DadoInvalido(f"{campo['rotulo']}: informe um e-mail válido.")
        return texto[:TETO_CURTO]

    if tipo == "phone":
        # 🚨 O TELEFONE SE NORMALIZA PELO MÓDULO DA CASA, não por regex nova:
        # `telefone.normalizar` é o mesmo que o atendimento usa, com o 9 do
        # celular e o DDI. ⚠️ E não recusa o que ele não entende: número de
        # fora do padrão brasileiro existe, e perder o contato por isso seria
        # pior que guardar o texto como veio.
        return (telefone.normalizar(texto) or texto)[:TETO_CURTO]

    if tipo in TIPOS_TEXTO_LONGO:
        if len(texto) > TETO_LONGO:
            raise DadoInvalido(f"{campo['rotulo']}: passa de {TETO_LONGO} caracteres.")
        return texto

    if len(texto) > TETO_CURTO:
        raise DadoInvalido(f"{campo['rotulo']}: passa de {TETO_CURTO} caracteres.")
    return texto


def validar(d: dict, valores: dict, arquivos: dict | None = None) -> dict:
    """Devolve só o que vale: campo visível, com valor limpo.

    🚨 Levanta `DadoInvalido` -- que a rota vira 400 com a frase que a pessoa
    lê. É aqui que o obrigatório é cobrado, e é por isso que o nosso não
    repete o buraco do Bitrix.
    """
    valores = valores or {}
    arquivos = arquivos or {}
    if len(valores) > TETO_CAMPOS_NO_ENVIO:
        raise DadoInvalido("Envio com campos demais.")

    de_pe = visiveis(d, valores)
    limpo = {}

    for campo in d["campos"]:
        nome = campo["nome"]
        if campo["tipo"] in TIPOS_DECORATIVOS:
            continue

        if nome not in de_pe:
            # 🚨 Escondido SOME, não vira vazio. Mesmo que o cliente mande.
            continue

        if campo["tipo"] == "file":
            if campo["obrigatorio"] and not arquivos.get(nome):
                raise DadoInvalido(f"{campo['rotulo']}: anexe o arquivo.")
            continue

        # 🆕 15/12: a QUANTIDADE que o servidor conta não se lê do envio.
        if campo.get("validacao") == REGRA_CONTA:
            continue

        bruto = valores.get(nome)
        if isinstance(bruto, list):
            partes = [_um_valor(campo, v) for v in bruto if str(v).strip() != ""]
            if partes:
                limpo[nome] = partes if campo["multiplo"] else partes[0]
        elif bruto is not None and str(bruto).strip() != "":
            limpo[nome] = _um_valor(campo, bruto)

        if campo["obrigatorio"] and nome not in limpo:
            raise DadoInvalido(f"{campo['rotulo']}: preencha este campo.")

        # 🆕 15/12: a mesma placa não SAI em duas substituições do mesmo pedido.
        if campo.get("validacao") == REGRA_PARES and nome in limpo:
            pares = limpo[nome] if isinstance(limpo[nome], list) else [limpo[nome]]
            vistas: set[str] = set()
            for linha in pares:
                placa = placa_que_sai(linha)
                if placa in vistas:
                    raise DadoInvalido(
                        f"{campo['rotulo']}: a placa {placa} sai em mais de uma substituição.")
                vistas.add(placa)

    # 🆕 15/12: `conta_pares` -- a quantidade é o número de pares que passaram,
    # contado AQUI. O que a tela mandou nesse campo não é lido.
    for campo in d["campos"]:
        if campo.get("validacao") != REGRA_CONTA or campo["nome"] not in de_pe:
            continue
        alvo = next((c for c in d["campos"] if c.get("validacao") == REGRA_PARES), None)
        contados = limpo.get(alvo["nome"]) if alvo else None
        if contados:
            limpo[campo["nome"]] = str(len(contados) if isinstance(contados, list) else 1)
        elif campo["obrigatorio"]:
            raise DadoInvalido(f"{campo['rotulo']}: preencha este campo.")

    return limpo


# ----------------------------------------------------------------------------
# Escrita
# ----------------------------------------------------------------------------
def guardar_arquivo(nome: str, dados: bytes) -> dict:
    """Guarda um anexo da solicitação e devolve o que vai para a tabela.

    ⚠️ O NOME VEM DA INTERNET E NUNCA VIRA CAMINHO -- é o mesmo cuidado do
    `enviar.guardar_anexo`: cada arquivo ganha uma pasta com id próprio, e só
    o nome-base é preservado, para o painel mostrar o arquivo com o nome que a
    pessoa enviou. Um anexo chamado `../../.env` é um nome esquisito, e nada
    além disso.
    """
    if len(dados) > TETO_ARQUIVO:
        raise DadoInvalido(f"Arquivo maior que {TETO_ARQUIVO // (1024 * 1024)} MB.")

    seguro = pathlib.Path(str(nome).replace("\\", "/")).name or "arquivo"
    # ⚠️ Tupla vazia = nenhuma restricao de extensao (decisao dele, 02/12).
    # `str.endswith(())` devolve **False** para qualquer texto, entao sem esta
    # guarda a lista vazia recusaria TODO arquivo -- o oposto do que ele pediu.
    if EXTENSOES_PERMITIDAS and not seguro.lower().endswith(EXTENSOES_PERMITIDAS):
        raise DadoInvalido(
            "Tipo de arquivo não aceito. Vale: "
            + ", ".join(e.lstrip(".") for e in EXTENSOES_PERMITIDAS) + ".")

    ident = uuid.uuid4().hex
    pasta = PASTA_ANEXOS / ident
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / seguro
    caminho.write_bytes(dados)
    return {"nome_original": seguro, "caminho": str(caminho), "bytes": len(dados)}


def registrar(d: dict, valores: dict, arquivos: list | None = None,
              ip: str | None = None, vinculo: dict | None = None,
              placas_conferidas: bool | None = None) -> dict:
    """Grava a solicitação. `valores` já passou por `validar`.

    `arquivos` é a lista que `guardar_arquivo` devolveu, cada item com o
    `campo` a que pertence. `vinculo` é da Etapa 2 (conversa/contato/cliente) e
    na Etapa 1 é nulo -- formulário genérico é anônimo, e é o desenho.
    """
    vinculo = vinculo or {}
    linha = banco.um(
        """INSERT INTO formulario_solicitacao
               (formulario_id, ip, valores, conversa_id, contato_id, cliente_id,
                placas_conferidas)
           VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id, criada_em""",
        (d["id"], ip, json.dumps(valores, ensure_ascii=False),
         vinculo.get("conversa_id"), vinculo.get("contato_id"),
         vinculo.get("cliente_id"), placas_conferidas))

    for arq in (arquivos or []):
        banco.executar(
            """INSERT INTO formulario_arquivo
                   (solicitacao_id, campo, nome_original, caminho, bytes, mime)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (linha["id"], arq["campo"], arq["nome_original"], arq["caminho"],
             arq.get("bytes") or 0, arq.get("mime")))

    log.info("solicitacao %s no formulario %s (%s campos, %s anexos)",
             linha["id"], d["slug"], len(valores), len(arquivos or []))
    return {"id": linha["id"], "criada_em": linha["criada_em"],
            "mensagem": "Recebemos sua solicitação. Em breve entraremos em contato."}


def gravar_definicao(bruto: dict, codigo: str, slug: str, setor: str,
                     titulo: str | None = None, painel: str | None = None,
                     busca_cliente: bool = False,
                     ordem: int = 100, formato: str = "classico",
                     etapas: list | None = None,
                     validacoes: dict | None = None,
                     ajustes: dict | None = None) -> dict:
    """Escreve (ou reescreve) um formulário a partir da definição do Bitrix.

    🚨 IDEMPOTENTE PELO `bitrix_id`: rodar de novo não duplica nem apaga
    solicitação -- reescreve campos e regras, que são definição. A solicitação
    é retrato e fica onde está.

    🚨 ALVO DE `show` NASCE ESCONDIDO -- é aqui que a tradução acontece, e o
    porquê está em `visiveis()`.

    🚨 `formato`, `etapas` e `validacoes` SÃO REESCRITOS A CADA CARGA, como o
    `painel` e ao contrário de `ativo`: são decisão dele e vivem no
    `scripts/carregar_formularios.py`, então mudar o agrupamento das etapas ou
    ligar o formato novo no 2º formulário não exige migração nem deploy.

    ⚠️ `validacoes` é `{nosso_nome: regra}`, e as etapas também citam campo
    pelo `nosso_nome`. Casar pelo nome do Bitrix
    (`DEAL_UF_CRM_1647530180887`) seria ilegível para quem revisa -- e quem
    revisa é ele.
    """
    dados = bruto["data"]
    campos = dados["fields"]
    regras = dados.get("dependencies") or []

    alvos_de_show = {
        item["action"]["target"]
        for regra in regras for item in regra["list"]
        if (item.get("action") or {}).get("type") == "show"
    }

    for campo in campos:
        if campo["type"] not in TIPOS:
            raise DadoInvalido(
                f"Tipo de campo desconhecido no formulário {codigo}: "
                f"{campo['type']!r} em {campo['name']!r}.")

    # ----------------------------------------------------------------------
    # OS AJUSTES NOSSOS, em cima da definição do Bitrix
    # ----------------------------------------------------------------------
    # 🔵 Decisão dele, 29/10: *"vamos mudar as opções do 'Tipo de solicitação',
    # pois são do bitrix e não nos satisfazem mais"*. A definição continua
    # vindo de lá -- o que muda é que ela deixa de ser a palavra final.
    #
    # 🚨 ISTO NÃO EDITA O `mapa_bruto.json`. O bruto é **procedência**: diz de
    # onde a definição foi lida em 22/10. Reescrevê-lo apagaria a prova de como
    # o formulário era no Bitrix, e é essa prova que permite responder *"o que
    # foi perdido em relação ao original?"* -- pergunta que ele já fez.
    ajustes = ajustes or {}
    fora = set(ajustes.get("fora") or [])
    por_campo = ajustes.get("campos") or {}
    nao_casados = set(fora) | set(por_campo)
    sobraram = []
    # 🚨 DUAS CHAVES POR CAMPO, e a razão é um defeito que custou uma carga
    # recusada em 04/11. O `nosso_nome` do registro é derivado COM acumulador
    # (`nome_legivel` põe `-2` em nome repetido), mas este laço derivava com o
    # acumulador vazio -- então o campo gravado como `banco-2` só podia ser
    # citado aqui como `banco`, que é o nome da PÁGINA "BANCO". Um ajuste de
    # rótulo caía nos dois campos, e citar o nome verdadeiro parava a carga.
    #
    # Agora o ajuste pode citar os dois: o nome curto (que os ajustes do
    # SUPORTE usam desde 29/10) e o nome FINAL, com sufixo, que é o que a
    # tabela guarda e o que `conferir_formularios.py --nomes` imprime.
    #
    # ⚠️ O nome final só é previsível enquanto o campo que "tomou" o nome curto
    # continua na definição. Tirar a página "BANCO" por `fora` faria o campo
    # virar `banco` na gravação -- e aí é o nome curto que o ajuste deve citar.
    # Quem mexer nos dois ao mesmo tempo roda `conferir_formularios.py --nomes`
    # e confere, em vez de supor.
    usados_do_ajuste: set = set()
    for campo in campos:
        rotulo_original = campo.get("label") or ""
        curto = nome_legivel(rotulo_original, campo["name"], set())
        final = nome_legivel(rotulo_original, campo["name"], usados_do_ajuste)
        nao_casados.discard(curto)
        nao_casados.discard(final)
        # O mais específico ganha: um ajuste em `banco-2` não deve respingar na
        # página, e um em `banco` continua valendo para quem só tem nome curto.
        nosso = final if (final in fora or final in por_campo) else curto
        if nosso in fora:
            # ⚠️ Campo TIRADO não é campo escondido: ele não existe, não vem na
            # definição e não entra no registro. Quem some por regra é outra
            # coisa, e continua sendo.
            continue
        mudar = por_campo.get(nosso) or {}
        # 🚨 O RÓTULO NOVO VAI NUM CAMPO À PARTE, e isto não é estilo: o
        # `nosso_nome` é DERIVADO do rótulo (`nome_legivel`). Trocar
        # `campo["label"]` aqui renomearia o campo -- "Primeiro Nome" viraria
        # `nome-completo` --, e aí as tabelas `ETAPAS` e `VALIDACOES`, que
        # citam `primeiro-nome`, apontariam para um campo que não existe mais.
        # O nome continua saindo do rótulo ORIGINAL; o rótulo novo é só o que
        # a pessoa lê.
        campo["_rotulo"] = mudar.get("rotulo")
        if "opcoes" in mudar:
            campo["items"] = [{"value": o["value"], "label": o["label"]}
                              for o in mudar["opcoes"]]
        if "obrigatorio" in mudar:
            campo["required"] = mudar["obrigatorio"]
        # 🚨 O TIPO TAMBEM E AJUSTAVEL, e isto nasceu de um defeito medido em
        # 11/11: a migracao 104 consertou no BANCO o tipo de dois campos da
        # Rescisao (`string` -> `email`/`phone`), e a carga seguinte os
        # devolveu a `string`, porque o tipo vem da definicao do Bitrix. O
        # conserto durava ate a proxima rodada -- nos campos que definem o
        # DONO DO CONTRATO.
        #
        # ⚠️ O tipo decide o que o SERVIDOR exige, nao so o que a tela mostra:
        # errar aqui afrouxa a validacao sem aviso. O CHECK de
        # `formulario_campo.tipo` barra valor desconhecido.
        if "tipo" in mudar:
            campo["type"] = mudar["tipo"]
        campo["_fantasma"] = mudar.get("fantasma")
        campo["_linhas"] = mudar.get("linhas")
        campo["_fonte"] = mudar.get("fonte")
        sobraram.append(campo)

    # 🚨 AJUSTE QUE NÃO ACHOU CAMPO PARA NA CARGA. Um `nosso_nome` escrito
    # errado aqui seria ajuste que não acontece -- e o formulário ficaria com a
    # cara antiga sem ninguém saber por quê.
    if nao_casados:
        raise DadoInvalido(
            f"{codigo}: ajuste citando campo que nao existe: "
            + ", ".join(sorted(nao_casados)))

    # ⚠️ As REGRAS continuam as do Bitrix, e podem apontar para campo tirado.
    # Regra com alvo inexistente é ignorada por `visiveis()` (`if alvo not in
    # todos`), então não há o que limpar -- e deixá-las registradas preserva a
    # procedência.
    campos = sobraram

    linha = banco.um(
        """INSERT INTO formulario (codigo, slug, titulo, setor, botao,
                                   bitrix_id, bitrix_sec, painel, ordem,
                                   formato, etapas, busca_cliente)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (codigo) DO UPDATE
              SET slug = EXCLUDED.slug, titulo = EXCLUDED.titulo,
                  setor = EXCLUDED.setor, botao = EXCLUDED.botao,
                  bitrix_id = EXCLUDED.bitrix_id,
                  bitrix_sec = EXCLUDED.bitrix_sec,
                  -- 🚨 O PAINEL E REESCRITO A CADA CARGA, ao contrario de
                  -- `ativo`: o mapa e decisao dele e vive no script, entao
                  -- mudar de painel nao exige migracao nem deploy. `ativo`
                  -- NAO entra nesta lista de proposito -- recarregar nao pode
                  -- publicar formulario nenhum.
                  painel = EXCLUDED.painel,
                  formato = EXCLUDED.formato, etapas = EXCLUDED.etapas,
                  -- 🚨 REESCRITO A CADA CARGA, pela mesma razão do `painel`:
                  -- quem procura cliente é decisão dele e vive no
                  -- `scripts/carregar_formularios.py` (`BUSCA_CLIENTE`).
                  -- Deixar de fora faria a lista divergir do banco em
                  -- silêncio, que é a bomba de 11/11 outra vez.
                  busca_cliente = EXCLUDED.busca_cliente,
                  ordem = EXCLUDED.ordem, atualizado_em = now()
        RETURNING id, ativo""",
        (codigo, slug,
         (titulo or dados.get("title") or "").strip() or slug,
         setor, (dados.get("buttonCaption") or "Enviar").strip()[:60],
         str(bruto.get("id")), bruto.get("sec"), painel, ordem,
         formato,
         json.dumps(etapas, ensure_ascii=False) if etapas else None,
         bool(busca_cliente)))

    # 🚨 O DESTINO ACOMPANHA O PAINEL, e e reescrito a cada carga como ele:
    # formulario criado depois da migracao 106 nascia com painel e SEM
    # destino, e o envio dele nao criava card -- em silencio, com o cliente
    # ja tendo lido "recebemos". A suite achou isso, nao a tela.
    #
    # ⚠️ REESCRITO, e nao "so quando esta nulo": e o mesmo contrato do
    # `painel`. Mover um formulario de painel sem mover a fila dele deixaria
    # o card nascendo na fila antiga, que e pior que nao nascer.
    banco.executar(
        "UPDATE formulario SET etapa_destino_id = %s WHERE id = %s",
        (destino_padrao(painel, codigo), linha["id"]))

    banco.executar("DELETE FROM formulario_campo WHERE formulario_id = %s",
                   (linha["id"],))
    banco.executar("DELETE FROM formulario_regra WHERE formulario_id = %s",
                   (linha["id"],))

    usados = set()
    validacoes = validacoes or {}
    sem_campo = set(validacoes)
    nossos_todos: list[str] = []
    nossas_perguntas: list[str] = []
    for i, campo in enumerate(campos):
        opcoes = [{"value": str(it.get("value")), "label": it.get("label") or ""}
                  for it in (campo.get("items") or [])]
        nosso = nome_legivel(campo.get("label") or "", campo["name"], usados)
        sem_campo.discard(nosso)
        nossos_todos.append(nosso)
        if campo["type"] not in TIPOS_DECORATIVOS:
            nossas_perguntas.append(nosso)
        banco.executar(
            """INSERT INTO formulario_campo
                   (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio,
                    multiplo, visivel, ordem, opcoes, ajuda, validacao,
                    fantasma, linhas, fonte)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                       %s, %s, %s)""",
            (linha["id"], campo["name"][:80], nosso,
             # 🚨 O rotulo pode ter sido trocado pelos AJUSTES, mas o
             # `nosso_nome` sai do rotulo ORIGINAL -- ver o comentario em
             # `campo["_rotulo"]`, acima.
             (campo.get("_rotulo") or campo.get("label") or "").strip(),
             campo["type"],
             bool(campo.get("required")), bool(campo.get("multiple")),
             campo["name"] not in alvos_de_show, i,
             json.dumps(opcoes, ensure_ascii=False),
             (campo.get("hint") or "").strip() or None,
             validacoes.get(nosso),
             campo.get("_fantasma"), campo.get("_linhas"),
             campo.get("_fonte")))

    # 🚨 MÁSCARA SEM CAMPO PARA NA CARGA, nunca na tela do cliente. Um
    # `nosso_nome` escrito errado na tabela viraria campo sem máscara -- e
    # ninguém notaria, porque a tela ficaria só um pouco mais permissiva.
    if sem_campo:
        raise DadoInvalido(
            f"{codigo}: validacao citando campo que nao existe: "
            + ", ".join(sorted(sem_campo)))

    # 🚨 E A MESMA RÉGUA PARA AS ETAPAS, com os dois erros possíveis:
    #   · etapa que cita campo inexistente -> some da tela em silêncio;
    #   · pergunta que ficou fora de toda etapa -> o cliente NUNCA a vê, e o
    #     formulário segue "funcionando" com uma pergunta menos.
    # O segundo é o perigoso, e é por isso que a conferência é dos dois lados.
    if etapas:
        citados = [n for e in etapas for n in (e.get("campos") or [])]
        fantasmas = sorted(set(citados) - set(nossos_todos))
        de_fora = sorted(set(nossas_perguntas) - set(citados))
        if fantasmas or de_fora:
            raise DadoInvalido(
                f"{codigo}: etapas erradas -- "
                f"campos que nao existem: {fantasmas or 'nenhum'}; "
                f"perguntas fora de toda etapa: {de_fora or 'nenhuma'}")

    for i, regra in enumerate(regras):
        banco.executar(
            """INSERT INTO formulario_regra (formulario_id, ordem, logica, lista)
               VALUES (%s, %s, %s, %s)""",
            (linha["id"], i, regra.get("logic") or "or",
             json.dumps(regra["list"], ensure_ascii=False)))

    log.info("definicao do formulario %s gravada: %s campos, %s regras, "
             "%s campos escondidos por regra",
             codigo, len(campos), len(regras), len(alvos_de_show))
    return {"id": linha["id"], "ativo": linha["ativo"], "campos": len(campos),
            "regras": len(regras), "escondidos": len(alvos_de_show)}


# ----------------------------------------------------------------------------
# A tela interna (FRM_1.1)
# ----------------------------------------------------------------------------
def listar_solicitacoes(slug: str | None = None, estado: str | None = None,
                        limite: int = 50, antes_de: int | None = None) -> list[dict]:
    where = ["TRUE"]
    params: list = []
    if slug:
        where.append("f.slug = %s")
        params.append(slug)
    if estado:
        if estado not in ESTADOS:
            raise DadoInvalido("Estado desconhecido.")
        where.append("s.estado = %s")
        params.append(estado)
    if antes_de:
        where.append("s.id < %s")
        params.append(antes_de)
    params.append(min(max(int(limite), 1), 200))

    return banco.varios(
        f"""SELECT s.id, s.criada_em, s.estado, s.valores,
                   f.slug, f.titulo, f.setor,
                   a.nome AS lida_por_nome, s.lida_em,
                   (SELECT count(*) FROM formulario_arquivo x
                     WHERE x.solicitacao_id = s.id) AS anexos,
                   -- 🔵 13/11: O CARD QUE NASCEU, na mesma linha da
                   -- solicitação. Dele: *"a entrada dos cards pode ser
                   -- convertida em um grid de visualização na tela mesmo, para
                   -- quando eu quiser"*.
                   -- 🚨 É ISSO QUE O SELO NUNCA DISSE: desde a migração 106 o
                   -- envio abre card, e a solicitação e o card viviam em telas
                   -- diferentes, sem nada ligando os dois no olho. Card que não
                   -- nasceu (o `try` do envio engole o erro de propósito) fica
                   -- NULO aqui -- e é assim que ele aparece.
                   c.id   AS card_id,
                   e.titulo AS card_etapa,
                   ab.titulo AS card_aba,
                   ab.codigo_tela AS card_tela
              FROM formulario_solicitacao s
              JOIN formulario f ON f.id = s.formulario_id
              LEFT JOIN atendente a ON a.id = s.lida_por
              -- ⚠️ LATERAL com LIMIT 1: uma solicitação pode ter mais de um
              -- card se alguém regerar, e o grid mostra o primeiro -- somar ou
              -- repetir a linha faria a contagem da tela discordar da lista.
              LEFT JOIN LATERAL (
                    SELECT p.id, p.etapa_id FROM pipeline_card p
                     WHERE p.solicitacao_id = s.id
                     ORDER BY p.id LIMIT 1
              ) c ON true
              LEFT JOIN pipeline_etapa e ON e.id = c.etapa_id
              LEFT JOIN painel_aba ab ON ab.id = e.aba_id
             WHERE {' AND '.join(where)}
             ORDER BY s.id DESC
             LIMIT %s""", tuple(params))


def uma(solicitacao_id: int) -> dict | None:
    """Uma solicitação, com os valores já traduzidos para o nome legível.

    🚨 A TRADUÇÃO É NA LEITURA, NÃO NA GRAVAÇÃO: o registro guarda a chave de
    origem (que é estável), e o rótulo vem da definição de agora. Campo que
    saiu da definição continua aparecendo -- pela chave crua, porque some-lo
    seria a tela mentir sobre o que a pessoa respondeu.
    """
    linha = banco.um(
        """SELECT s.id, s.criada_em, s.estado, s.valores, s.ip,
                  s.conversa_id, s.contato_id, s.cliente_id,
                  s.os_id, s.numero_ordem, s.lida_em,
                  a.nome AS lida_por_nome,
                  f.id AS formulario_id, f.slug, f.titulo, f.setor
             FROM formulario_solicitacao s
             JOIN formulario f ON f.id = s.formulario_id
             LEFT JOIN atendente a ON a.id = s.lida_por
            WHERE s.id = %s""", (solicitacao_id,))
    if not linha:
        return None

    campos = banco.varios(
        """SELECT nome, nosso_nome, rotulo, tipo, ordem, opcoes, fonte
             FROM formulario_campo WHERE formulario_id = %s
            ORDER BY ordem, id""", (linha["formulario_id"],))
    _opcoes_da_fonte(campos)   # 16/12: o rótulo do item do inventário
    por_nome = {c["nome"]: c for c in campos}

    respostas = []
    valores = linha["valores"] or {}
    for campo in campos:
        if campo["nome"] not in valores:
            continue
        respostas.append({**_rotular(campo, valores[campo["nome"]])})
    for nome, valor in valores.items():
        if nome not in por_nome:
            respostas.append({"nome": nome, "nosso_nome": nome,
                              "rotulo": nome, "tipo": "string",
                              "valor": valor, "fora_da_definicao": True})

    linha["respostas"] = respostas
    linha["anexos"] = banco.varios(
        """SELECT id, campo, nome_original, bytes, mime
             FROM formulario_arquivo WHERE solicitacao_id = %s ORDER BY id""",
        (solicitacao_id,))
    return linha


def _rotular(campo: dict, valor) -> dict:
    """O valor como gente lê: opção de lista vira o rótulo dela.

    ⚠️ Opção que saiu da lista mostra o ID cru, e não um rótulo inventado --
    é a mesma régua do grid do FPSL: *"estado desconhecido mostra o valor
    cru"*.
    """
    mostrado = valor
    if campo["tipo"] == "list":
        rotulos = {str(o.get("value")): o.get("label") for o in (campo["opcoes"] or [])}
        if isinstance(valor, list):
            mostrado = [rotulos.get(str(v)) or str(v) for v in valor]
        else:
            mostrado = rotulos.get(str(valor)) or str(valor)
    return {"nome": campo["nome"], "nosso_nome": campo["nosso_nome"],
            "rotulo": campo["rotulo"] or campo["nosso_nome"],
            "tipo": campo["tipo"], "valor": mostrado}


def definir_estado(solicitacao_id: int, estado: str, atendente_id: int | None) -> dict:
    if estado not in ESTADOS:
        raise DadoInvalido("Estado desconhecido.")
    linha = banco.um(
        """UPDATE formulario_solicitacao
              SET estado = %s,
                  lida_por = COALESCE(%s, lida_por),
                  lida_em = CASE WHEN %s = 'nova' THEN lida_em ELSE now() END
            WHERE id = %s
        RETURNING id, estado, lida_em""",
        (estado, atendente_id, estado, solicitacao_id))
    if not linha:
        raise DadoInvalido("Solicitação não encontrada.")
    return linha


def arquivo(solicitacao_id: int, arquivo_id: int) -> dict | None:
    """O anexo, para a rota AUTENTICADA do painel baixar.

    🚨 O HOST PÚBLICO NUNCA SERVE ANEXO. Quem envia o arquivo é a internet;
    quem o lê é a casa.
    """
    return banco.um(
        """SELECT id, campo, nome_original, caminho, mime
             FROM formulario_arquivo
            WHERE id = %s AND solicitacao_id = %s""",
        (arquivo_id, solicitacao_id))


# ----------------------------------------------------------------------------
# As defesas do envio público
# ----------------------------------------------------------------------------
# 🔵 Decisão dele, 22/10: *"1 + 2, talvez, pensar em isolar os anexos sem
# perder controle na VPS pode ser o caminho, captcha no final pode se legal,
# mas tbm usam pelo cel então não pode virar entrave de processo"*.
#
# 🚨 O PROBLEMA É REAL E JÁ VALE HOJE NO BITRIX: o envio deles é anônimo e
# aberto -- sem token, sem sessão, sem CORS restritivo --, e 13 dos 15
# formulários estão assim em produção. Qualquer um com `id`+`sec` enche o CRM.
# O nosso não repete isso.
#
# 🚨 E A ORDEM É PENSADA PARA NÃO ATRAPALHAR QUEM PREENCHE DE VERDADE:
#   1. isca   -- custa zero para a pessoa, pega robô burro;
#   2. tempo  -- robô preenche em menos de 3 s, gente não;
#   3. conta  -- quantos envios deste IP na última hora;
#   4. desafio -- SÓ depois de estourar a conta, e é uma conta de somar servida
#      por nós: sem imagem, sem terceiro, sem JavaScript de fora, e dá para
#      responder no celular com uma mão.
#
# ⚠️ NENHUMA DELAS BLOQUEIA PARA SEMPRE. O pior caso de um falso positivo é a
# pessoa responder "3 + 4"; não é "ligue para o suporte", que é justamente o
# que ela está tentando fazer.
CHAVE_DESAFIO_SEMPRE = "formulario_desafio_sempre"
ENVIOS_ANTES_DO_DESAFIO = 5
SEGUNDOS_MINIMOS = 3
# Duas horas: ficha cadastral tem 36 campos, e ninguém a preenche com pressa.
ABERTURA_VALE_SEG = 2 * 60 * 60
DESAFIO_VALE_SEG = 30 * 60


def desafio_sempre() -> bool:
    """O interruptor do sistema, em `/config › Geral`. Nasce DESLIGADO."""
    linha = banco.um("SELECT valor FROM config WHERE chave = %s",
                     (CHAVE_DESAFIO_SEMPRE,))
    return bool(linha) and linha["valor"] == "true"


def definir_desafio_sempre(ligado: bool) -> dict:
    banco.executar(
        """INSERT INTO config (chave, valor, descricao, atualizado_em)
           VALUES (%s, %s, %s, now())
           ON CONFLICT (chave) DO UPDATE
              SET valor = EXCLUDED.valor, atualizado_em = now()""",
        (CHAVE_DESAFIO_SEMPRE, "true" if ligado else "false",
         "Formulario publico pede a conta de somar em todo envio. Nasce "
         "desligada: por padrao ela so aparece depois de 5 envios do mesmo IP "
         "na hora."))
    log.info("desafio sempre %s", "ligado" if ligado else "desligado")
    return {"ok": True, "desafio_sempre": ligado}


def _segredo() -> bytes:
    """O segredo dos tokens públicos.

    ⚠️ VAZIO NÃO DERRUBA NADA: deriva do `jwt_secret` e avisa. Recurso novo não
    pode impedir o serviço de subir -- mas o aviso tem de existir, senão a
    derivação viraria o normal sem ninguém decidir isso.
    """
    from .config import settings
    bruto = (settings.formularios_segredo or "").strip()
    if bruto:
        return bruto.encode("utf-8")
    log.warning("MOVIZAP_FORMULARIOS_SEGREDO vazio: derivando do jwt_secret")
    return hmac.new(settings.jwt_secret.encode("utf-8"), b"formularios",
                    hashlib.sha256).digest()


def _assinar(corpo: str) -> str:
    mac = hmac.new(_segredo(), corpo.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{corpo}.{mac[:32]}"


def _conferir(token: str) -> str | None:
    """O corpo, se a assinatura confere. `None` em qualquer outro caso."""
    corpo, _, mac = (token or "").rpartition(".")
    if not corpo or not mac:
        return None
    esperado = _assinar(corpo).rpartition(".")[2]
    return corpo if secrets.compare_digest(mac, esperado) else None


def abertura() -> str:
    """O carimbo de "o formulário abriu agora", que volta no envio."""
    return _assinar(f"a{int(time.time())}")


def conferir_abertura(token: str) -> None:
    """🚨 Levanta `DadoInvalido` com frase que a PESSOA lê, não "token".

    ⚠️ Sem token também é recusa, e é o caso de quem chama a rota por fora da
    nossa página -- que é exatamente quem não queremos. Mas a frase fala de
    recarregar a página, porque é isso que resolve para gente de verdade (aba
    aberta desde ontem, por exemplo).
    """
    corpo = _conferir(token)
    if not corpo or not corpo.startswith("a"):
        raise DadoInvalido("Recarregue a página e envie de novo.")
    try:
        quando = int(corpo[1:])
    except ValueError:
        raise DadoInvalido("Recarregue a página e envie de novo.")
    idade = time.time() - quando
    if idade < SEGUNDOS_MINIMOS:
        raise DadoInvalido("Confira os dados e envie de novo.")
    if idade > ABERTURA_VALE_SEG:
        raise DadoInvalido("A página ficou muito tempo aberta. "
                           "Recarregue e envie de novo.")


def exige_desafio(ip: str | None) -> bool:
    if desafio_sempre():
        return True
    if not ip:
        return False
    return ratelimit.quantos_eventos(f"formulario|{ip}") >= ENVIOS_ANTES_DO_DESAFIO


def registrar_envio(ip: str | None) -> None:
    if ip:
        ratelimit.registrar_evento(f"formulario|{ip}")


# ----------------------------------------------------------------------------
# Buscar o cliente pelo documento (29/10)
# ----------------------------------------------------------------------------
# 🔵 Pedido dele: *"ao colocar CPF CNPJ, ter botao de buscar pelo CNPJ para
# preenchimento automatico da base do harmonit"*.
#
# 🚨 NÃO FALA COM O HARMONIT. A base dele já está espelhada aqui (`cliente`,
# pela `CFG_3.1`), e esta rota é alcançável por QUALQUER UM na internet -- uma
# chamada ao vivo daqui seria um caminho de fora para dentro do ERP. A resposta
# sai do nosso banco.
#
# 🚨 DEVOLVE SÓ O NOME. Nem documento, nem e-mail, nem id: quem preenche está
# confirmando a empresa dele, não consultando a nossa carteira.
#
# 🚨 E AINDA ASSIM É UM ORÁCULO ("este CNPJ é cliente?"), por isso tem teto por
# hora (`BUSCAS_POR_HORA`) e exige o carimbo de abertura da página.
BUSCAS_POR_HORA = 20

# ⚠️ 8 dos 960 clientes têm `documento` com 14 zeros -- é preenchimento de
# fachada da base, não CNPJ. Sem esta guarda, quem digitasse zeros casaria com
# oito empresas de verdade.
_DOCUMENTO_DE_FACHADA = "0" * 14


def passou_do_teto_de_buscas(ip: str | None) -> bool:
    """⚠️ O mesmo teto da busca por CNPJ, e de propósito: as duas rotas
    consultam a nossa base a partir da internet, e somar no mesmo contador
    impede que alguém use uma para contornar o limite da outra."""
    if not ip:
        return False
    return ratelimit.quantos_eventos(f"busca|{ip}") >= BUSCAS_POR_HORA


def cliente_por_documento(documento: str, ip: str | None = None) -> dict:
    """`{achou, nome, varios}` -- e nada mais que isso.

    ⚠️ "Não achou" NÃO é erro: a maior parte de quem preenche o formulário
    público não é cliente nosso ainda, e dizer "falhou" ali seria mentira.
    """
    # 🚨 ALFANUMÉRICO, e todos os formatos de colagem: `WQ0P6GLD000108`,
    # `WQ.0P6.GLD/0001-08`, só dígitos, com ponto, barra ou traço. Tudo cai na
    # mesma forma canônica -- foi ele quem achou isto colando o CNPJ da
    # Velasco, que a versão só-numérica recusava.
    so = re.sub(r"[^A-Za-z0-9]", "", documento or "").upper()
    if len(so) not in (11, 14):
        raise DadoInvalido("Informe o CNPJ completo, com 14 caracteres.")
    if ip and ratelimit.quantos_eventos(f"busca|{ip}") >= BUSCAS_POR_HORA:
        raise DadoInvalido("Muitas consultas seguidas. Tente mais tarde.")
    if ip:
        ratelimit.registrar_evento(f"busca|{ip}")
    if set(so) == {"0"} or so == _DOCUMENTO_DE_FACHADA:
        return {"achou": False}

    # ⚠️ O documento é comparado SÓ POR DÍGITO dos dois lados: na base há 1
    # registro com letra e a máscara varia. São 960 linhas -- a varredura é
    # barata, e casar por texto cru perderia o cliente por causa de um ponto.
    # ⚠️ Os DOIS LADOS são comparados na forma canônica: na base há documento
    # com letra (o da Velasco) e a pontuação varia. São 960 linhas -- a
    # varredura é barata, e casar por texto cru perderia o cliente por um
    # ponto.
    linhas = banco.varios(
        """SELECT nome, nome_fantasia, harmonit_id FROM cliente
            WHERE upper(regexp_replace(coalesce(documento, ''),
                                       '[^A-Za-z0-9]', '', 'g')) = %s
            ORDER BY ativo DESC, id
            LIMIT 5""", (so,))
    if not linhas:
        return {"achou": False}
    # 🚨 MAIS DE UM COM O MESMO DOCUMENTO EXISTE (10 pares na base). A tela diz
    # que há mais de um em vez de escolher calada.
    achado = {"achou": True, "nome": linhas[0]["nome"],
              "varios": len(linhas) > 1}

    # 🔵 As placas ativas, pedido dele em 29/10. ⚠️ `harmonit_id` NÃO SAI na
    # resposta -- é id interno; o que sai são as placas.
    #
    # 🚨 FALHA DA PONTE NÃO VIRA "SEM VEÍCULO": `placas_erro` existe para a
    # tela dizer *"não deu para consultar seus veículos"* e deixar digitar. Um
    # `[]` silencioso faria o cliente concluir que a frota dele saiu do ar.
    if linhas[0]["harmonit_id"]:
        try:
            achado["placas"] = fpsl_ponte.placas_ativas(linhas[0]["harmonit_id"])
        except Exception as e:  # noqa: BLE001 -- qualquer falha da ponte
            log.warning("placas do cliente %s: %s", linhas[0]["harmonit_id"], e)
            achado["placas"] = []
            achado["placas_erro"] = True
    else:
        # ⚠️ 1 dos 960 clientes não tem `harmonit_id` -- cadastro nascido no
        # MoviZap. Sem id não há frota para cruzar, e isso não é erro.
        achado["placas"] = []
    return achado


# ----------------------------------------------------------------------------
# A REGRA DA PLACA (29/10)
# ----------------------------------------------------------------------------
# 🔵 Dita por ele em uma linha: *"so e possivel abrir chamados para placas
# ativas na weso. o match e basicamente de 100% mesmo. essa e a regra"*.
#
# 🚨 ISTO INVERTEU O QUE EU HAVIA ESCRITO de manha. Eu tratava a lista da frota
# como SUGESTAO -- *"lista nossa incompleta nao pode barrar chamado"* -- e a
# regra dele diz o contrario: placa ativa na WESO e a CONDICAO do chamado.
#
# 🚨 E A MINHA CONTA DE 95% ESTAVA GROSSEIRA. Medido em 29/10, normalizando a
# placa dos dois lados, nas 1.998 linhas da WESO: **50 nao sao placa** (a
# coluna tem chassi e numero de serie) e **30 sao placa que o Harmonit nao
# tem**. Entre as que SAO placa o casamento e 1.918 de 1.948 = **98,5%** -- e
# os 80 restantes sao dado sujo de um lado, nao cliente de fora. A frase dele
# bate com o dado; o meu "1 em 20 vai digitar" nao batia.
#
# ⚠️ POR QUE NAO ENTRA NO `validar`: ele e sincrono, puro, e roda na suite sem
# rede. Pendurar nele uma chamada a outro servico faria 1.874 testes
# depenaderem do FPSL de pe. A conferencia mora na ROTA, ao lado da guarda de
# anexo.
def placas_informadas(d: dict, valores: dict) -> list[str]:
    """O que a pessoa escreveu nos campos de placa -- os que declaram
    `fonte = 'weso_placas'`."""
    saida = []
    for campo in d["campos"]:
        if campo.get("fonte") != "weso_placas":
            continue
        bruto = valores.get(campo["nome"])
        partes = bruto if isinstance(bruto, list) else [bruto]
        saida += [str(p).strip() for p in partes if str(p or "").strip()]
    return saida


def conferir_regra_da_placa(d: dict, valores: dict) -> bool | None:
    """Levanta `DadoInvalido` se alguma placa informada não está ativa na WESO.

    Devolve `True` (conferidas), `False` (**não deu para conferir** -- a ponte
    não respondeu) ou `None` (não havia placa).

    🚨 PONTE FORA DO AR DEIXA PASSAR, MARCADO. Recusar o chamado por causa de
    uma indisponibilidade nossa transformaria o nosso problema no problema do
    cliente -- e o cliente não tem como consertar. O rastro fica em
    `formulario_solicitacao.placas_conferidas` (migração 081).
    """
    placas = placas_informadas(d, valores)
    if not placas:
        return None
    try:
        resposta = fpsl_ponte.conferir_placas(placas)
    except Exception as e:  # noqa: BLE001 -- qualquer falha da ponte
        log.warning("regra da placa: nao deu para conferir %s: %s", placas, e)
        return False

    inativas = [p for p in placas
                if not (resposta.get(p) or {}).get("ativa")]
    if inativas:
        # ⚠️ A FRASE DIZ O QUE FAZER. "Placa não permitida" deixaria a pessoa
        # sem saída; ela não sabe o que é a WESO nem tem como consertar o
        # cadastro sozinha.
        raise DadoInvalido(
            "Só conseguimos abrir chamado para veículo com rastreador ativo. "
            + ("Esta placa não está ativa no seu cadastro: "
               if len(inativas) == 1 else
               "Estas placas não estão ativas no seu cadastro: ")
            + ", ".join(inativas)
            + ". Confira a placa ou fale com a Movisat pelo WhatsApp.")
    return True


def novo_desafio() -> dict:
    """Uma conta de somar e o token que guarda a resposta certa.

    🚨 A RESPOSTA NÃO FICA NO SERVIDOR: ela vai assinada dentro do token, que
    volta no envio. Sem sessão, sem tabela, e funciona com o serviço
    reiniciando no meio -- que é o que acontece em dia de entrega.
    """
    a = secrets.randbelow(9) + 1
    b = secrets.randbelow(9) + 1
    corpo = f"d{int(time.time())}:{a + b}"
    return {"pergunta": f"Quanto é {a} + {b}?", "token": _assinar(corpo)}


def conferir_desafio(token: str, resposta) -> None:
    corpo = _conferir(token)
    if not corpo or not corpo.startswith("d"):
        raise DadoInvalido("Responda a conta para enviar.")
    carimbo, _, certa = corpo[1:].partition(":")
    try:
        if time.time() - int(carimbo) > DESAFIO_VALE_SEG:
            raise DadoInvalido("A conta expirou. Peça outra e envie de novo.")
    except ValueError:
        raise DadoInvalido("Responda a conta para enviar.")
    if str(resposta).strip() != certa:
        raise DadoInvalido("A conta não está certa. Tente de novo.")

def contar_novas() -> int:
    """Quantas solicitações ainda estão em `nova` — o selo do menu.

    🚨 UMA FONTE SÓ. O selo e a tela contam pela MESMA coluna `estado`, e é de
    propósito: em 22/10 um selo de e-mail nasceu de uma CÓPIA do `WHERE` da
    aba e mostrou 61 onde a verdade era 5. Selo que discorda da lista manda a
    pessoa procurar o que a tela não mostra.
    """
    linha = banco.um("SELECT count(*) AS n FROM formulario_solicitacao "
                     "WHERE estado = 'nova'")
    return int(linha["n"] if linha else 0)


# 🚨 O DESEMPATE NOMEADO DE ABA. O destino de um formulario e a PRIMEIRA etapa
# do painel dele -- regra derivada, e nao 16 linhas escritas a mao. Quando um
# painel tem MAIS DE UMA aba e o formulario deve nascer numa que nao e a
# primeira, o desempate e NOMEADO aqui, nao deixado ao acaso da `ordem`.
#
# 🔵 15/12: nasceu para o Pos-venda (CES e NPS iam para a `PNL_1.3`, a segunda
# aba). O painel foi ELIMINADO por ele (*"pode eliminar, nada nasce ali ... vai
# parar no CRM externo"*; migracao 154) e as duas pesquisas ficaram sem painel:
# a resposta fica so em Solicitacoes. O mapa fica vazio e continua valendo para
# o proximo painel com duas abas. 🔴 A escolha e dele: mudar e editar aqui.
ABA_POR_FORMULARIO: dict[str, str] = {}


def destino_padrao(painel: str | None, codigo: str | None = None) -> int | None:
    """A etapa em que o card deste formulario deve nascer.

    🚨 Derivado do `painel`, como o proprio `painel` e derivado do mapa dele:
    mudar um formulario de fila nao pode exigir migracao nem deploy.

    ⚠️ `None` quando o formulario nao tem painel -- e isso e decisao dele, nao
    cadastro incompleto: o Contato e o `IDEIAS` nao tem fila.
    """
    if not painel:
        return None
    # 🆕 10/12 (migração 146): a coluna "Pagamento técnicos" é SÓ do formulário
    # de pagamento. Ela é a primeira do Financeiro (`ordem` 0), então a regra
    # "a primeira etapa do painel" a escolheria para TODOS os formulários do
    # Financeiro -- por isso ela sai da derivação e entra por nome aqui.
    # Sem a migração (`etapa_id()` None) tudo segue como antes.
    from . import pagamento_tecnicos
    pagamento = pagamento_tecnicos.etapa_id()
    if pagamento and (codigo or "").upper() == "PAGAMENTO_TECNICOS":
        return pagamento
    aba = ABA_POR_FORMULARIO.get((codigo or "").upper())
    if aba:
        linha = banco.um(
            """SELECT e.id FROM pipeline_etapa e JOIN painel_aba a
                      ON a.id = e.aba_id
                WHERE a.codigo_tela = %s AND e.ativo AND a.ativo
                  AND e.id <> %s
                ORDER BY e.ordem, e.id LIMIT 1""", (aba, pagamento or 0))
        if linha:
            return linha["id"]
    linha = banco.um(
        """SELECT e.id FROM pipeline_etapa e JOIN painel_aba a
                  ON a.id = e.aba_id
            WHERE a.painel = %s AND e.ativo AND a.ativo
              AND e.id <> %s
            ORDER BY a.ordem, a.id, e.ordem, e.id LIMIT 1""", (painel, pagamento or 0))
    return linha["id"] if linha else None


def etapa_de_destino(slug: str) -> dict | None:
    """A etapa em que o card deste formulario nasce, ou `None`.

    🔵 Dele, 11/11: *"fiz teste com form de aditivo e não abriu card no
    contratual como foi pedido"*.

    🚨 LIDO A CADA ENVIO, sem cache. O `_mapa_de_painel` do `paineis.py` tem
    um comentario inteiro sobre o preco de cachear isto: com o mapa velho, um
    formulario criado depois do primeiro acesso ficava sem card -- e card que
    nao nasce nao da erro em lugar nenhum. Uma consulta por envio de
    formulario e barato; o silencio nao e.

    ⚠️ Devolve `None` tambem quando a etapa existe mas esta DESLIGADA: card em
    etapa desligada nao aparece no quadro (fica em `fora_do_quadro`), e nascer
    invisivel e pior que nao nascer.
    """
    return banco.um(
        """SELECT e.id, e.aba_id, e.titulo, a.codigo_tela, a.painel
             FROM formulario f
             JOIN pipeline_etapa e ON e.id = f.etapa_destino_id
             JOIN painel_aba a ON a.id = e.aba_id
            WHERE f.slug = %s AND e.ativo AND a.ativo""", (slug,))

# ---------------------------------------------------------------- o CONVITE
#
# 🔵 Dele, 11/11: formularios *"pre-preenchidos quando abertos pelo botao
# dentro do chat"*.
#
# 🚨 O QUE VIAJA NA URL E UM BILHETE OPACO, e os valores ficam no banco. Por
# que, esta escrito inteiro na `migracoes/107_convite_de_formulario.sql`: a
# query string entra no `access.log`, no historico do navegador e em qualquer
# repasse do link, e base64 esconde do olho, nao do log.

CONVITE_VALE_DIAS = 7
"""🚨 O convite VENCE. Link pre-preenchido e um ponteiro para dado de cliente:
sem prazo, um link repassado no ano que vem ainda abriria a ficha de alguem.
⚠️ O numero e meu, nao dele -- se ele quiser outro, e uma linha."""

CONVITE_TETO_DE_VALORES = 60
"""⚠️ Teto de campos sugeridos num convite. O maior formulario da casa tem 36
campos; 60 e folga com fim. Sem teto, a rota aceitaria um JSON de qualquer
tamanho vindo de quem esta autenticado -- e teto que nunca aperta nao custa
nada."""


def criar_convite(slug: str, valores: dict | None = None,
                  conversa_id: int | None = None,
                  cliente_id: int | None = None,
                  criado_por: int | None = None) -> dict:
    """Cria o convite e devolve `{bilhete, slug, url, expira_em}`.

    🚨 CONFERE O FORMULARIO ANTES: convite para slug que nao existe ou que
    esta desligado nasceria como um link que abre *"Formulario nao
    encontrado"* -- e quem recebeu o link acharia que a Movisat mandou um link
    quebrado.

    ⚠️ **Guarda so os valores de campos que EXISTEM na definicao de hoje.** O
    resto e descartado aqui, nao na leitura: convite nasce no momento em que a
    definicao e conhecida, e guardar chave que nao existe seria guardar lixo
    com cara de dado.
    """
    d = definicao(slug)  # levanta FormularioNaoExiste; `so_ativo` por padrao
    # 🚨 27/11, A TERCEIRA PORTA DO FORMULARIO INTERNO. O convite e um bilhete
    # opaco que abre a PAGINA PUBLICA -- se um formulario interno pudesse
    # virar convite, a trava das duas rotas publicas seria contornada por um
    # link. A recusa e a MESMA de slug que nao existe, pelo mesmo motivo de
    # sempre: recusa diferente conta de fora que o formulario existe.
    if d.get("interno"):
        raise FormularioNaoExiste(slug)
    nomes = {c["nome"] for c in d["campos"]}
    limpos = {}
    for nome, valor in (valores or {}).items():
        if nome not in nomes:
            continue
        if valor is None or valor == "" or valor == []:
            continue
        limpos[nome] = valor
    if len(limpos) > CONVITE_TETO_DE_VALORES:
        raise DadoInvalido("Este convite tem campos demais.")

    bilhete = secrets.token_urlsafe(16)
    linha = banco.um(
        """INSERT INTO formulario_convite
               (bilhete, slug, valores, conversa_id, cliente_id, criado_por,
                expira_em)
           VALUES (%s, %s, %s::jsonb, %s, %s, %s,
                   now() + make_interval(days => %s))
           RETURNING id, bilhete, slug, expira_em""",
        (bilhete, d["slug"], json.dumps(limpos, ensure_ascii=False),
         conversa_id, cliente_id, criado_por, CONVITE_VALE_DIAS))
    log.info("convite %s do formulario %s por %s (%d campo(s))",
             linha["id"], d["slug"], criado_por, len(limpos))
    return {
        "id": linha["id"],
        "bilhete": linha["bilhete"],
        "slug": linha["slug"],
        "titulo": d["titulo"],
        "campos_sugeridos": len(limpos),
        "expira_em": linha["expira_em"],
        "url": f"{_base_publica()}/f/{linha['slug']}?c={linha['bilhete']}",
    }


def _base_publica() -> str:
    """O endereco publico dos formularios, sem barra no fim.

    ⚠️ Vem da configuracao, com o dominio de hoje como queda: link montado com
    o host errado e um link que nao abre, e isso nao pode depender de alguem
    lembrar de uma variavel de ambiente.
    """
    from .config import settings
    bruto = (getattr(settings, "formularios_base_url", "") or "").strip()
    return (bruto or "https://forms.movisat.com.br").rstrip("/")


def convite(bilhete: str) -> dict | None:
    """O convite daquele bilhete: `{slug, valores}`, ou `None`.

    🚨 **Marca a abertura e NAO gasta o convite.** Recarregar a pagina, perder
    a aba, voltar no dia seguinte: gastar no primeiro `GET` viraria *"o link
    nao funciona mais"*, que e o pior jeito de proteger.

    ⚠️ **Vencido devolve `None`, igual a inexistente.** A pagina ja tem a
    frase certa para "nao achei" e ela nao distingue os casos, de proposito --
    e um convite vencido nao deve contar que existiu.

    ⚠️ **E filtra pelos campos da definicao de HOJE:** campo que saiu do
    formulario desde que o convite nasceu nao e sugerido. O convite guarda o
    retrato; a leitura obedece a definicao viva.
    """
    bilhete = (bilhete or "").strip()
    if not bilhete:
        return None
    linha = banco.um(
        """SELECT id, slug, valores
             FROM formulario_convite
            WHERE bilhete = %s AND expira_em > now()""", (bilhete,))
    if not linha:
        return None
    try:
        d = definicao(linha["slug"])
    except FormularioNaoExiste:
        # ⚠️ O formulario foi desligado depois do convite. O link deixa de
        # pre-preencher, e a pagina dira que nao achou o formulario -- o que e
        # a verdade.
        return None
    nomes = {c["nome"] for c in d["campos"]}
    valores = {k: v for k, v in (linha["valores"] or {}).items() if k in nomes}
    banco.executar(
        """UPDATE formulario_convite
              SET aberto_em = coalesce(aberto_em, now()),
                  aberturas = aberturas + 1
            WHERE id = %s""", (linha["id"],))
    return {"slug": linha["slug"], "valores": valores}


def marcar_convite_usado(bilhete: str, solicitacao_id: int) -> None:
    """O convite virou solicitacao.

    ⚠️ NAO apaga nem invalida: o rastro de quem convidou quem fica, e apagar
    deixaria a solicitacao sem origem. ⚠️ E nao derruba o envio se falhar --
    marca de rastro que quebra o envio seria pior que marca que falta.
    """
    bilhete = (bilhete or "").strip()
    if not bilhete:
        return
    try:
        banco.executar(
            """UPDATE formulario_convite
                  SET usado_em = coalesce(usado_em, now()),
                      solicitacao_id = coalesce(solicitacao_id, %s)
                WHERE bilhete = %s""", (solicitacao_id, bilhete))
    except Exception:  # noqa: BLE001 -- ver o docstring
        log.warning("nao deu para marcar o convite como usado", exc_info=True)


def ativos_para_convite() -> list[dict]:
    """Os formularios que podem virar link, para a tela da conversa.

    🚨 So os ATIVOS. Formulario desligado nesta lista viraria um link que abre
    *"Formulario nao encontrado"* na cara do cliente -- e quem mandou nao teria
    como saber antes de mandar.

    ⚠️ So `slug`, `titulo` e `setor`: quem monta um link nao precisa de
    contagem de solicitacoes nem de formato, e cada campo a mais aqui e um
    campo a mais exposto a quem so atende.
    """
    # 🚨 27/11: `AND NOT interno`. Formulario interno nao tem pagina publica,
    # e convite abre a pagina publica -- oferece-lo aqui seria montar um link
    # que morre na cara do cliente, e pior: um caminho para fora da trava.
    return banco.varios(
        """SELECT slug, titulo, setor
             FROM formulario
            WHERE ativo AND NOT interno
            ORDER BY ordem, lower(titulo)""")


def internos() -> list[dict]:
    """Os formularios INTERNOS e ligados -- a lista do botao do chat interno.

    🚨 So os ATIVOS, pela mesma regra do `ativos_para_convite`: formulario
    desligado nesta lista abriria um modal que recusa o envio depois de a
    pessoa preencher.

    ⚠️ So `slug`, `titulo`, `setor` e `botao`: o menu mostra o titulo e o modal
    precisa do rotulo do botao de enviar. Campo a mais aqui e campo a mais
    exposto a quem so tem o chat interno.

    🆕 18/12: o `VISITA_IMPRODUTIVA` (migracao 162) fica DE FORA. Ele e interno,
    mas quem o envia e o botao do Painel operacional (`visita_improdutiva.py`,
    permissao `PNL_1.1`), com a lista de OS montada pela tela -- no "Solicitar"
    do chat ele abriria um modal generico pedindo "OS" em texto livre.
    """
    return banco.varios(
        """SELECT slug, titulo, setor, botao
             FROM formulario
            WHERE ativo AND interno
              AND codigo <> 'VISITA_IMPRODUTIVA'
            ORDER BY ordem, lower(titulo)""")


def convites_da_conversa(conversa_id: int, teto: int = 20) -> list[dict]:
    """Os convites que sairam daquela conversa, do mais novo para o mais velho.

    ⚠️ **Nao devolve os VALORES** -- a tela do chat nao precisa deles e
    mostra-los poria a ficha do cliente numa lista. O que ela mostra e qual
    formulario, quando, quem, e se ja foi aberto ou enviado.
    """
    return banco.varios(
        """SELECT c.id, c.bilhete, c.slug, f.titulo, c.criado_em, c.expira_em,
                  c.aberto_em, c.aberturas, c.usado_em, c.solicitacao_id,
                  q.nome AS criado_por_nome,
                  (c.expira_em <= now()) AS vencido
             FROM formulario_convite c
             LEFT JOIN formulario f ON f.slug = c.slug
             LEFT JOIN atendente q ON q.id = c.criado_por
            WHERE c.conversa_id = %s
            ORDER BY c.criado_em DESC
            LIMIT %s""", (int(conversa_id), int(teto)))

# 🚨 O MAPA DO CONVITE: de fato conhecido -> rotulo do campo, **exato**.
#
# Medido em 11/11, lendo as 16 definicoes: mapear por TIPO parece obvio e e
# errado. `rescisao` tem dois `phone` e dois `email`, e os segundos sao
# *"... do novo titular"*; `ficha-cadastral` tem dois `phone`; e `double` e
# CNPJ, CPF, **RG** e *"Quantidade de veiculos"* -- quatro significados no
# mesmo tipo.
#
# ⚠️ Sugerir o telefone do cliente no campo do **novo titular** de uma
# rescisao nao e defeito de tela: e escrever a pessoa errada num termo. Por
# isso aqui e lista fechada de rotulos, e o que nao esta nela nao e sugerido.
#
# ⚠️ E a ordem de cada tupla IMPORTA: vale o primeiro rotulo que o formulario
# tiver. *"Nome completo"* e *"Primeiro Nome"* pedem coisas diferentes, e e por
# isso que sao dois fatos e nao um.
SUGESTAO_POR_ROTULO = {
    "cnpj": ("CNPJ",),
    "cpf": ("CPF",),
    "empresa": ("Empresa", "Nome da Empresa", "Nome Fantasia"),
    "nome_completo": ("Nome completo",),
    "primeiro_nome": ("Primeiro Nome", "Nome"),
    "sobrenome": ("Sobrenome",),
    "email": ("E-mail",),
    "telefone": ("Telefone",),
}


def valores_sugeridos(slug: str, fatos: dict) -> dict:
    """De `{cnpj, cpf, empresa, nome_completo, primeiro_nome, sobrenome,
    email, telefone}` para `{nome_do_campo: valor}` naquele formulario.

    🚨 **So o PRIMEIRO campo de cada rotulo**, e so rotulo que bate **exato**
    (sem acento e sem caixa). *"Telefone com DDD do novo titular"* nao bate com
    *"Telefone"*, e e exatamente isso que o exato protege.

    ⚠️ Campo escondido pelas regras do formulario tambem recebe sugestao: a
    regra pode revela-lo depois (o CNPJ do Suporte nasce escondido e aparece
    quando a pessoa diz que e empresa), e deixar o valor pronto e o que faz o
    campo aparecer **ja preenchido**.

    ⚠️ **Um campo recebe UMA sugestao.** Se o formulario tem *"Nome completo"*
    e nada mais, o primeiro nome nao entra em cima dele.
    """
    d = definicao(slug)
    por_rotulo = {}
    for c in d["campos"]:
        chave = _sem_acento((c.get("rotulo") or "").strip()).lower()
        # ⚠️ `setdefault`: o PRIMEIRO campo com aquele rotulo ganha.
        por_rotulo.setdefault(chave, c["nome"])

    saida = {}
    usados = set()
    for fato, rotulos in SUGESTAO_POR_ROTULO.items():
        valor = (fatos or {}).get(fato)
        if valor is None or str(valor).strip() == "":
            continue
        for rotulo in rotulos:
            nome = por_rotulo.get(_sem_acento(rotulo).lower())
            if nome and nome not in usados:
                saida[nome] = str(valor).strip()
                usados.add(nome)
                break
    return saida


# 🔵 `cadastro.TIPO_PESSOA`, repetido aqui como NUMERO porque e o numero que
# decide: 1 = Juridica, 2 = Fisica. ⚠️ `0` e `3` (Estrangeiro) nao sugerem
# documento nenhum -- documento no campo errado e pior que campo vazio.
_PJ, _PF = 1, 2


def fatos_da_conversa(conversa_id: int) -> dict:
    """O que a casa sabe do cliente daquela conversa, para sugerir.

    ⚠️ **Nao inventa nada.** Fato que nao existe no cadastro simplesmente nao
    volta, e campo sem sugestao nasce vazio -- que e o estado de hoje.

    🚨 **O telefone e o da CONVERSA**, nao o do cadastro: e o numero por onde a
    pessoa esta falando agora, e e o que ela espera ver escrito.

    🚨 **A conversa nao tem `cliente_id`** (medido): o cliente vem por
    `contato.cliente_id`. Conversa sem contato associado devolve so o telefone
    -- e o nome do WhatsApp, quando houver, que e o unico nome que a casa tem
    de quem ainda nao esta no cadastro.
    """
    linha = banco.um(
        """SELECT cv.telefone_e164, cv.nome_whatsapp, cv.contato_id,
                  ct.nome AS contato_nome, ct.email AS contato_email,
                  ct.cliente_id,
                  cl.nome AS cliente_nome, cl.nome_fantasia, cl.documento,
                  cl.tipo_pessoa, cl.email AS cliente_email
             FROM conversa cv
             LEFT JOIN contato ct ON ct.id = cv.contato_id
             LEFT JOIN cliente cl ON cl.id = ct.cliente_id
            WHERE cv.id = %s""", (int(conversa_id),))
    if not linha:
        return {}

    nome = (linha.get("contato_nome") or linha.get("nome_whatsapp") or "").strip()
    primeiro, _, resto = nome.partition(" ")
    fatos = {
        "telefone": linha.get("telefone_e164"),
        "empresa": (linha.get("nome_fantasia") or linha.get("cliente_nome")),
        "nome_completo": nome or None,
        "primeiro_nome": primeiro.strip() or None,
        "sobrenome": resto.strip() or None,
        "email": (linha.get("contato_email") or linha.get("cliente_email")),
    }

    # ⚠️ O documento e UM campo no cadastro e DOIS no formulario (CNPJ e CPF).
    # Quem decide qual e o `tipo_pessoa`, **nunca o comprimento do texto**:
    # cadastro com documento pela metade existe, e adivinhar pelo tamanho
    # poria CNPJ no campo de CPF.
    doc = (linha.get("documento") or "").strip()
    if doc and linha.get("tipo_pessoa") == _PJ:
        fatos["cnpj"] = doc
    elif doc and linha.get("tipo_pessoa") == _PF:
        fatos["cpf"] = doc

    return {k: v for k, v in fatos.items() if v}
