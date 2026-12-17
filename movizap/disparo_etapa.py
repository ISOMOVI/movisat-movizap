"""O DISPARO DA ETAPA — a mensagem que a etapa manda ao cliente (migração 102).

🔵 Pedido dele (11/11): *"Em configurações tela nova de 'Disparos Operação' ->
Deixar o campo de menagens que são enviadas em cada etapa do fluxo com
interruptor de 'ligado e desligado'"*, e, sobre como sai: *"inicialmente todo o
painel pronto com interuptor desligado, depois será validado em tela as
mensagens e ao ligar o interruptor, sairá automaticamente como na regra"*.

🚨 **17/11: O INTERRUPTOR PASSA A SIGNIFICAR "PERGUNTA", NÃO "MANDA".** Decisão
dele: *"quando o card for movido e houver disparo de mensagens perguntar em
caixa de diálogo (se tiver ligado o interruptor) 'Deseja enviar aviso ao
cliente?' Se Sim = abre a mensagem que será enviada e permite edição rápida
dela e o botão enviar envia (...) Se clicar não, não envia nada."*

  Isto **inverte, com autorização, o "sairá automaticamente" de 11/11** e
  restaura a régua da ÁREA F de 04/11, que exigia confirmação antes de cada
  envio -- a mesma que a 102 havia afrouxado de propósito. Está escrito aqui
  para ninguém "consertar" de volta achando que é engano.

  🚨 **NENHUMA FUNÇÃO DESTE MÓDULO É CHAMADA PELO `mover` PARA ENVIAR.** O
  `passagem.mover` só chama o `preparar_da_etapa`, que **não fala com ninguém**;
  quem envia é a rota do disparo, atrás de um clique. Quem procurar aqui a
  função que o mover usava (`enviar_da_etapa`) não vai achar: ela foi partida
  em duas de propósito, e isso é a trava mais importante do arquivo.

O que protege o cliente, hoje:

  1. **nasce desligada e sem texto**, e o banco não deixa ligar vazia;
  2. **nunca envia ao técnico** (*"por enquanto somente cliente"*), e não há
     caminho no código para isso -- o destinatário é derivado da OS, não
     escolhido;
  3. **o operador vê o texto e o destinatário antes**, e pode editar;
  4. **uma decisão por passagem** (migração 111): a mesma passagem não envia
     duas vezes, e recarregar a tela não reenvia;
  5. **falhar no envio não desfaz o mover** nem derruba a tela; fica registrado
     como observação do sistema no card;
  6. **só canal de atendimento**: o canal informativo é de campanha, e mandar
     mensagem de operação por ele a misturaria com disparo em massa.

⚠️ `canal` É SÓ WHATSAPP POR ORA (*"por hora só whatsapp"*), e o CHECK da 102
guarda isso: e-mail exige migração, de propósito -- canal novo muda para quem a
mensagem vai.
"""
import logging
import re
import time

from datetime import datetime, timedelta, timezone

from . import banco, telefone
from .config import settings
from .operacao import DadoInvalido

log = logging.getLogger("movizap.disparo_etapa")

TETO_TEXTO = 2000

# As variáveis que o texto dele usa, com as palavras dele (04/11 e 17/11).
#
# 🚨 A GRAFIA É A DELE, LITERAL, e não se "melhora": ele escreve o texto na
# tela copiando estes nomes, e qualquer divergência deixaria a variável sem
# resolver -- aparecendo crua para o cliente.
# ⚠️ O texto que ele passou em 04/11 NÃO sobreviveu em documento nenhum: do
# bloco daquele dia restaram só os três primeiros nomes. Nada foi semeado.
# 🆕 17/11: as três últimas são dele, copiadas das mensagens que ele já
# escreveu na `CFG_16.1`. ⚠️ `{{Nome}}` continua sendo **o número da OS** --
# parece nome de pessoa e não é, e trocar o significado agora mudaria em
# silêncio as mensagens que ele já escreveu.
VARIAVEIS = {
    "{{Contato: Primeiro nome}}": "primeiro nome do contato do cliente",
    "{{Nome}}": "o número da OS",
    "{{Código de envio/acompanhamento transporte}}":
        "o código de rastreio gravado na etapa 677",
    "{{Termo}}": "o número do termo, lido da descrição da OS",
    "{{Serviço Técnico}}": "o serviço, lido da descrição da OS",
    "{{Veículo e Placa}}": "o veículo e a placa, lidos da descrição da OS",
    # 🆕 09/12: a grafia é a que ele já tinha escrito no texto da avaliação.
    "{{Tipo de Solicitação}}": "o serviço do cabeçalho da OS (ex.: INSTALAÇÃO)",
    # 🆕 10/12 (mover em grupo, dele): *"a mensagem enviada ser somente
    # referente ao grupo, mas informando as placas e OS envolvidas"*. Uma linha
    # por OS ("OS 17126 – TJN 0B09"); num card só, a OS dele.
    "{{Grupo: OS e placas}}": "as OS e placas do movimento, uma por linha",
}


def todos() -> list[dict]:
    """Uma linha por etapa, na ordem das colunas do painel."""
    from . import paineis
    ordem = {sid: i for i, (sid, _) in enumerate(paineis.SITUACOES)}
    linhas = banco.varios(
        """SELECT m.id, m.situacao_id, m.canal, m.texto, m.ativo,
                  m.atualizado_em, a.nome AS atualizado_por_nome
             FROM etapa_mensagem m
             LEFT JOIN atendente a ON a.id = m.atualizado_por""")
    nomes = dict(paineis.SITUACOES)
    # 🚨 AS TRES QUE SAIRAM DA OPERACAO EM 11/11 (15746, 15695, 16492) ainda
    # TEM LINHA nesta tabela, e as linhas ficam: apagar seria destruir
    # cadastro por causa de uma mudanca de layout. O que elas nao tem mais e
    # COLUNA -- e um disparo "ao mover para uma etapa que nao existe neste
    # painel" nao dispara nunca.
    #
    # ⚠️ Entao a tela nao as lista. As tres estao congeladas: `definir()` ja
    # recusa qualquer situacao fora das colunas, e todas as 17 nasceram
    # VAZIAS e DESLIGADAS -- nenhuma mensagem se perde.
    linhas = [l for l in linhas if l["situacao_id"] in nomes]
    for linha in linhas:
        linha["nome"] = nomes.get(linha["situacao_id"])
    return sorted(linhas, key=lambda x: ordem.get(x["situacao_id"], 999))


def da_etapa(situacao_id: int) -> dict | None:
    return banco.um(
        "SELECT id, situacao_id, canal, texto, ativo FROM etapa_mensagem "
        "WHERE situacao_id = %s", (int(situacao_id),))


def definir(situacao_id: int, texto: str | None, ativo: bool,
            atendente_id: int | None = None) -> dict:
    """Guarda o texto e o interruptor de uma etapa.

    🚨 LIGAR SEM TEXTO É RECUSADO AQUI **E** NO BANCO. Aqui para a pessoa ler
    uma frase; no banco porque é a única garantia que não depende de alguém ter
    lembrado.
    """
    from . import paineis
    situacao_id = int(situacao_id)
    if situacao_id not in dict(paineis.SITUACOES):
        raise DadoInvalido(
            f"A situação {situacao_id} não é uma das colunas do painel da "
            f"Operação.")

    limpo = (texto or "").strip() or None
    if limpo and len(limpo) > TETO_TEXTO:
        raise DadoInvalido(
            f"A mensagem passa de {TETO_TEXTO} caracteres.")
    if ativo and not limpo:
        raise DadoInvalido(
            "Escreva a mensagem antes de ligar o disparo desta etapa.")
    # 🆕 10/12 (preventivo 1, aprovado por ele): variável que não existe é
    # recusada AQUI, ao salvar -- e não descoberta pelo operador ao mover o
    # card ("Precisa do Iago: o texto desta etapa usa uma variável que não
    # existe"). Medido antes: os 6 textos gravados usam só variáveis que existem.
    if limpo:
        fora = sorted(set(re.findall(r"\{\{[^}]*\}\}", limpo)) - set(VARIAVEIS))
        if fora:
            raise DadoInvalido(
                f"A mensagem usa {', '.join(fora)}, que não existe. As que "
                f"existem: {', '.join(VARIAVEIS)}.")

    banco.executar(
        """UPDATE etapa_mensagem
              SET texto = %s, ativo = %s, atualizado_em = now(),
                  atualizado_por = %s
            WHERE situacao_id = %s""",
        (limpo, bool(ativo), atendente_id, situacao_id))
    log.info("disparo da etapa %s: ativo=%s, %s caracteres, por %s",
             situacao_id, bool(ativo), len(limpo or ""), atendente_id)
    return da_etapa(situacao_id)


# ── O que se lê da DESCRIÇÃO da OS (17/11) ───────────────────────────────────
#
# 🔵 DECISÃO DELE, 17/11: o `{{Termo}}`, o `{{Serviço Técnico}}` e o
# `{{Veículo e Placa}}` saem do **texto da descrição da OS**.
#
# 📏 MEDIDO ANTES, em 6 OS reais pela ponte, e é o que descartou as outras
# fontes: `ficha.placas` veio **VAZIA em 6 de 6** (a placa vem da oficina, e só
# 236 de 572 OS têm oficina), e `ficha.problema` veio como **número** (7502,
# 7384) e não como nome. A descrição, essa sim, trazia tudo em texto:
#
#   'Retirada: TJN 0B09 | FABIANO ALPHA ROTA NORTE | 007563342 (Suntech ST310)
#    | TERMO 8952 | O.S: 17126'
#
# 🚨 O FORMATO NÃO É ADIVINHAÇÃO: são os `descricao_template` do FPSL que o
# escrevem, e todos têm a forma `PREFIXO: {placa} | {veiculo} | ...`, com
# `| TERMO {termo}` quando vem de contrato. Os prefixos medidos: `Instalação`,
# `Retirada`, `SUBSTITUIÇÃO RETIRADA`, `SUBSTITUIÇÃO INSTALAÇÃO`,
# `TRANSFERENCIA TITULARIDADE (ANTIGO TITULAR)`, `Upgrade`,
# `MANUTENÇÃO NO LOCAL`, `MANUTENÇÃO COM TROCA`.
#
# ⚠️ MANUTENÇÃO NÃO TEM TERMO, e isso é da natureza dela: não vem de contrato,
# e o template dela não escreve TERMO nenhum. `{{Termo}}` sair vazio ali é
# certo, não defeito -- medido: 1 das 6 OS da amostra tinha TERMO.
# 🆕 16/12: `TERMO:8943` TAMBÉM VALE. O molde da MANUTENÇÃO COM TROCA escreve com dois-pontos e sem
# espaço, e o leitor só aceitava `TERMO 8943`: a OS 17240 teve o aviso barrado por "não tem esse dado"
# com o termo escrito na descrição. ⚠️ Continua exigindo espaço OU dois-pontos depois de TERMO:
# "TERMOS de uso" não é termo.
_RX_TERMO = re.compile(r"\bTERMO(?:\s*:\s*|\s+)([A-Za-z0-9][A-Za-z0-9\-/\.]*)", re.I)
# Segmento que é campo técnico da descrição (termo, série que sai/entra, número da OS), não veículo.
_RX_CAMPO_TECNICO = re.compile(r"^\s*(TERMO|SAIR[ÁA]|ENTRAR[ÁA]|O\.?\s?S)\s*(:|\s|$)", re.I)


def _da_descricao(descricao: str | None) -> dict:
    """Serviço, placa, veículo e termo, lidos da descrição da OS.

    🚨 NUNCA LEVANTA E NUNCA ADIVINHA. Descrição fora do padrão devolve tudo
    vazio, e a régua do `resolver` faz o resto: variável sem valor sai como
    nada. Inventar valor aqui mandaria texto errado ao cliente, que é pior que
    uma frase mais curta.

    ⚠️ A GUARDA É ESTRUTURAL, NÃO DE VOCABULÁRIO: só aceita o prefixo como
    serviço se **depois dos dois pontos houver pelo menos um `|`**. Sem isso,
    uma OS aberta à mão com *"Cliente pediu X: fazer Y"* teria "Cliente pediu X"
    como serviço. Conferir o prefixo contra uma lista de nomes seria criar aqui
    uma sétima lista de serviços do ecossistema -- e ela divergiria na primeira
    operação nova do FPSL.
    """
    vazio = {"servico": "", "placa": "", "veiculo": "", "termo": ""}
    texto = (descricao or "").strip()
    if not texto:
        return vazio

    achado = dict(vazio)
    m = _RX_TERMO.search(texto)
    if m:
        achado["termo"] = m.group(1).strip(" .|")

    prefixo, dois_pontos, resto = texto.partition(":")
    if not dois_pontos or "|" not in resto or "|" in prefixo:
        return achado
    achado["servico"] = prefixo.strip()
    partes = [p.strip() for p in resto.split("|")]
    achado["placa"] = partes[0] if partes else ""
    # ⚠️ RISCO MEDIDO: o nome do veículo pode conter ` | ` ('M. BENZ | 314 CDIS
    # TREET C'), e aí este segundo segmento perde a cauda. Fica o começo, que é
    # o que identifica o veículo para o cliente -- juntar até o próximo segmento
    # "técnico" (série, SAIRÁ, TERMO, O.S) seria heurística com mais chance de
    # errar do que de acertar. A placa, que é o 1º segmento, foi consistente em
    # 3 de 3 descrições legíveis.
    achado["veiculo"] = partes[1] if len(partes) > 1 else ""
    # 🆕 16/12: descrição sem o veículo põe um campo técnico no 2º lugar (`TERMO:8943` na 17240), e
    # ele iria ao cliente como veículo. Campo técnico não é veículo: sai vazio.
    if _RX_CAMPO_TECNICO.match(achado["veiculo"]):
        achado["veiculo"] = ""
    return achado


def _porque_faltou(descricao: str | None, faltando) -> str:
    """🆕 16/12 (dele: *"se não tiver termo descrito ou tiver divergência de campo, informar já na
    mensagem do erro"*). A CAUSA de cada chave vazia, olhando a descrição da OS: não está escrito,
    ou está escrito fora do formato. Devolve frases prontas, ou vazio quando não há o que dizer.
    🚨 Só descreve o que LEU; não sugere valor."""
    faltando = set(faltando or [])
    da_descricao = {"{{Termo}}", "{{Serviço Técnico}}", "{{Veículo e Placa}}"}
    texto = (descricao or "").strip()
    frases = []
    if faltando & da_descricao:
        if not texto:
            frases.append("A OS está sem descrição.")
        else:
            if "{{Termo}}" in faltando:
                m = re.search(r"\bTERMO\b[^|]*", texto, re.I)
                if m:
                    frases.append(f"A descrição traz “{m.group(0).strip()[:40]}”, fora do formato “TERMO 0000”.")
                else:
                    frases.append("A descrição da OS não traz o termo (falta o trecho “TERMO 0000”).")
            if faltando & {"{{Serviço Técnico}}", "{{Veículo e Placa}}"}:
                frases.append("A descrição não está no formato “Serviço: placa | veículo | ...”.")
    if "{{Tipo de Solicitação}}" in faltando:
        frases.append("O cabeçalho da OS está sem o serviço.")
    return " ".join(frases)


# As chaves que podem sair vazias sem barrar o envio.
#
# 🚨 SÓ O RASTREIO, e com razão: etapa que ainda não despachou não TEM código de
# transporte, e barrar o envio aí impediria o aviso de uma etapa inteira. As
# outras cinco, vazias, são frase com buraco.
#
# 🆕 10/12: E O PRIMEIRO NOME. 🔵 A decisão dele de 04/12 é *"Fantasia, senão
# razão, senão sem nome"* -- a ponta "sem nome" quer dizer SAIR sem nome
# ("Olá, tudo bem?", a vírgula costurada no `_resolver`), não barrar. Barrar foi
# o defeito que a Erika relatou: 31 de 37 avisos sem sair entre 07 e 09/12.
VARIAVEIS_OPCIONAIS = {"{{Código de envio/acompanhamento transporte}}",
                       "{{Contato: Primeiro nome}}"}

# 🆕 09/12: opcionais SÓ NUMA ETAPA, e a LINHA inteira sai quando vazia.
# 🔵 Dele, sobre a avaliação de "Atendimento finalizado" (15694): *"ok para o
# termo tbm nessa mensagem"* -- OS de manutenção não tem termo, e a avaliação
# era barrada por isso. Some a linha "Termo: ..." inteira, não só o valor:
# "Termo:" seguido de nada é frase com buraco.
OPCIONAIS_POR_ETAPA = {15694: {"{{Termo}}"}}


def _fantasia_do_cliente(harmonit_id) -> str | None:
    """O nome fantasia do cliente, do NOSSO cadastro, ou None.

    🚨 A FICHA DA OS NÃO TRAZ FANTASIA: ela devolve `cliente` (razão social).
    📏 Medido em 04/12: 772 dos 961 clientes do MoviZap têm `nome_fantasia`
    preenchido, então a saudação ganha o nome usado de verdade na maioria.

    ⚠️ BANCO MUDO NÃO BARRA O DISPARO: sem fantasia, o `nome_do_cumprimento`
    cai na razão social, que é o comportamento de antes. Falta de fantasia não
    é falta de dado da mensagem.
    """
    if not harmonit_id:
        return None
    linha = banco.um(
        "SELECT nome_fantasia FROM cliente WHERE harmonit_id = %s LIMIT 1",
        (str(harmonit_id),))
    return (linha or {}).get("nome_fantasia")


def _razao_do_cliente(harmonit_id) -> str | None:
    """A razão social do NOSSO cadastro (`cliente.nome`), ou None.

    🆕 10/12: 🚨 A FICHA DA OS NUNCA TROUXE A RAZÃO. O `os_ponte` do FPSL devolve
    `cliente_id` e `cliente_telefone`, e nenhum `cliente` -- então o "senão
    razão" de 04/12 nunca funcionou, e o dublê do teste (que trazia `cliente`)
    escondia isso. Mesma fonte e mesma chave da fantasia.
    """
    if not harmonit_id:
        return None
    linha = banco.um(
        "SELECT nome FROM cliente WHERE harmonit_id = %s LIMIT 1",
        (str(harmonit_id),))
    return (linha or {}).get("nome")


def nome_do_cumprimento(fantasia: str | None, razao: str | None) -> str:
    """O nome que entra na saudação: fantasia, senão razão, senão NADA.

    🔵 DECISÃO DELE, 04/12, escolhida entre quatro opções medidas: *"Fantasia,
    senão razão, senão sem nome"*.

    🚨 O QUE ISTO MATA. Até 04/12 o `resolver` fazia
    `primeiro = nome.split()[0] if nome else "tudo bem"` -- sem nome, a
    **palavra "tudo bem" entrava no lugar do nome** e a frase saía *"Olá tudo
    bem, tudo bem?"*. 📏 Foi exatamente o que chegou no aparelho dele nas 5
    mensagens de teste. Nome falso é pior que frase curta.

    🚨 A FANTASIA VAI INTEIRA, A RAZÃO VAI SÓ A PRIMEIRA PALAVRA. São naturezas
    diferentes: fantasia é como a empresa se chama ("BANANAS MAGARIO"); razão
    social é o nome de registro, e "ZAGO COMERCIO E SERVICOS DE REBOQUE LTDA"
    inteiro numa saudação não é uma saudação.

    ⚠️ O SUFIXO DE FILIAL SAI DA FANTASIA. O cadastro guarda "BANANAS MAGARIO -
    RIO PRETO", e foi "Olá BANANAS MAGARIO" que ele aprovou vendo o exemplo.
    📏 Medido em 04/12: 772 dos 961 clientes têm fantasia -- os outros 189 caem
    na razão, e quem não tem nenhum dos dois é saudado sem nome.
    """
    f = (fantasia or "").strip()
    if f:
        return f.split(" - ")[0].strip() or f
    r = (razao or "").strip()
    return r.split()[0] if r else ""


def _linha_da_os(numero_os, placa: str) -> str:
    """"OS 17126 – TJN 0B09" (sem placa, só a OS; sem OS, vazio)."""
    if not numero_os:
        return ""
    return f"OS {numero_os}" + (f" – {placa}" if (placa or "").strip() else "")


def _valores_do_grupo(itens: list[dict]) -> dict:
    """🆕 10/12 (mover em grupo): as variáveis de UMA OS com os dados do GRUPO.

    🚨 ESTRITO: se uma OS do grupo não tem o dado que o texto usa, o valor sai
    VAZIO e a régua de sempre barra o envio ("frase com buraco" não sai, nem
    para um grupo). Juntar só as que têm esconderia a OS que faltou.
    """
    def todos(chave):
        vals = [str(i.get(chave) or "").strip() for i in itens]
        return vals if all(vals) else None

    def unicos(vals):
        return ", ".join(dict.fromkeys(vals)) if vals else ""

    veic = [" - ".join(p for p in (str(i.get("veiculo") or "").strip(),
                                   str(i.get("placa") or "").strip()) if p)
            for i in itens]
    return {
        "{{Nome}}": ", ".join(str(i["numero_os"]) for i in itens),
        "{{Termo}}": unicos(todos("termo")),
        "{{Serviço Técnico}}": unicos(todos("servico")),
        "{{Veículo e Placa}}": "; ".join(veic) if all(veic) else "",
        "{{Tipo de Solicitação}}": unicos(todos("tipo")),
        "{{Grupo: OS e placas}}": "\n".join(
            _linha_da_os(i["numero_os"], i.get("placa") or "") for i in itens),
    }


def _resolver(texto: str, contexto: dict,
              opcionais_da_etapa: set | frozenset = frozenset()) -> tuple[str, list[str]]:
    """Troca as variáveis dele pelos valores, e diz QUAIS ficaram sem valor.

    ⚠️ VARIÁVEL SEM VALOR SAI COMO NADA, e não como `{{...}}` cru: o cliente não
    tem o que fazer com a chave, e ver a chave é pior que ver a frase um pouco
    mais curta.

    🚨 E A SAUDAÇÃO SEM NOME NÃO INVENTA NOME (04/12): ver
    `nome_do_cumprimento`. Quando não há nome, a vírgula que sobraria antes do
    "tudo bem" é costurada aqui -- `"Olá , tudo bem?"` é defeito visível.
    """
    primeiro = nome_do_cumprimento(contexto.get("contato_fantasia"),
                                   contexto.get("contato_nome"))
    da_os = _da_descricao(contexto.get("descricao"))
    # 🆕 17/11: *"Veículo e Placa"* na ordem em que ele escreveu a chave, e o
    # separador é ` - ` porque é o que esta casa já usa para dizer "depois disto
    # vem a placa" (a régua do `reference_placa_identificador`).
    veiculo_e_placa = " - ".join(p for p in (da_os["veiculo"], da_os["placa"]) if p)
    valores = {
        "{{Contato: Primeiro nome}}": primeiro,
        "{{Nome}}": str(contexto.get("numero_os") or ""),
        "{{Código de envio/acompanhamento transporte}}":
            str(contexto.get("rastreio") or ""),
        "{{Termo}}": da_os["termo"],
        "{{Serviço Técnico}}": da_os["servico"],
        "{{Veículo e Placa}}": veiculo_e_placa,
        # 🆕 09/12: a chave que o texto da avaliação já usava (com a grafia
        # dele) e que não existia -- 14 avaliações barradas desde 02/12. O valor
        # é o SERVIÇO DO CABEÇALHO da OS (INSTALAÇÃO, RETIRADA CLIENTE...), que
        # desde 09/12 é amarrado por perfil no FPSL e por isso é sempre certo.
        "{{Tipo de Solicitação}}": str(contexto.get("tipo_solicitacao") or ""),
        "{{Grupo: OS e placas}}": _linha_da_os(contexto.get("numero_os"), da_os["placa"]),
    }
    # 🆕 10/12: MOVER EM GRUPO — os dados de UMA OS viram os do grupo.
    if contexto.get("grupo_itens"):
        valores.update(_valores_do_grupo(contexto["grupo_itens"]))
    saida = texto or ""
    # 🆕 09/12: a opcional DESTA etapa que veio vazia leva a linha inteira.
    for chave in opcionais_da_etapa:
        if chave in saida and not str(valores.get(chave) or "").strip():
            saida = "\n".join(l for l in saida.split("\n") if chave not in l)
    # 🚨 QUEM FICOU SEM VALOR SE CONTA, e é o que o `preparar_da_etapa` usa para
    # NÃO ENVIAR (04/12). Até aqui a chave sem valor virava vazio e só deixava
    # `log.warning`: a frase saía com buraco, o cliente recebia, e ninguém via.
    # 🔵 Ele autorizou em 04/12: *"se tiver correçõs das chaves, pode propor ja
    # tbm e entra nesse"*.
    # ⚠️ Só conta a chave que ESTÁ NO TEXTO: etapa cujo texto não cita o termo
    # não pode ser barrada por não ter termo.
    faltando: list[str] = []
    for chave, valor in valores.items():
        if chave not in saida:
            continue
        if not str(valor or "").strip() and chave not in VARIAVEIS_OPCIONAIS:
            faltando.append(chave)
        saida = saida.replace(chave, valor)
    # 🚨 Qualquer `{{...}}` que sobrou sai FORA. Variável que eu não conheço
    # chegando ao cliente é o pior resultado possível desta função.
    sobrou = re.findall(r"\{\{[^}]*\}\}", saida)
    if sobrou:
        log.warning("variaveis desconhecidas no disparo: %s", sobrou)
        faltando.extend(sobrou)
        saida = re.sub(r"\{\{[^}]*\}\}", "", saida)
    # ⚠️ A VÍRGULA ÓRFÃ DA SAUDAÇÃO SEM NOME. Com o nome vazio, `"Olá {{Contato:
    # Primeiro nome}}, tudo bem?"` viraria `"Olá , tudo bem?"` -- e isso é
    # defeito que se vê. Costura só o par ESPAÇO+VÍRGULA, que não existe em
    # texto escrito por gente.
    saida = re.sub(r"\s+,", ",", saida)
    saida = re.sub(r"[ \t]{2,}", " ", saida).strip()
    return saida, faltando


def resolver(texto: str, contexto: dict) -> str:
    """Só o texto, para quem não decide sobre envio.

    ⚠️ EXISTE PARA O `enviar_preparado` NÃO MUDAR DE FORMA: ele chama isto para
    varrer chave crua que o operador tenha colado na caixa, e ali não há decisão
    a tomar -- o envio já foi confirmado por gente.
    """
    return _resolver(texto, contexto)[0]


def _canal_de_atendimento() -> dict | None:
    """O canal por onde a mensagem sai.

    🚨 **NUNCA O CANAL INFORMATIVO.** Ele é de campanha (`informativos.py`), e
    mandar mensagem de operação por ele a misturaria com disparo em massa -- com
    o número errado na tela do cliente.
    ⚠️ Escolher canal é frente própria: hoje existe **um** de atendimento.
    """
    # ⚠️ `estado` NAO E COLUNA do canal -- e derivado do Evolution a cada
    # leitura (`canais.listar`). Conferir conexao aqui custaria uma ida ao
    # gateway dentro do clique de mover; se o canal estiver fora do ar, o
    # proprio envio falha e o motivo chega na observacao do card.
    return banco.um(
        """SELECT id, nome FROM canal
            WHERE ativo AND tipo = 'atendimento'
            ORDER BY id LIMIT 1""")


def telefone_da_os(ficha: dict) -> dict:
    """Para quem a mensagem vai: o contato da OS e, faltando, o do cadastro.

    🔵 DECISÃO DELE, 17/11: *"envia para o numero que estiver como contato na
    OS e depois do cliente"*, e, perguntado se era um envio ou dois, ele
    escolheu **um envio, com reserva** -- o contato da OS manda, e o telefone
    do cliente cadastrado é o caminho de quem não tem contato na OS.

    🚨 CONTINUA DERIVADO, NUNCA ESCOLHIDO. É o que garante o *"por enquanto
    somente cliente"* sem depender de ninguém lembrar: não existe parâmetro
    nesta função para dizer "manda para outro número".

    📏 MEDIDO (17/11): 819 dos 960 clientes têm telefone pelo caminho do
    cadastro, então a reserva alcança a maioria -- mas não todos, e `telefone`
    nulo é resposta legítima.

    🆕 04/12: O NÚMERO DA OS PASSA PELO `telefone.analisar()`, e devolve
    `motivo` quando não dá.

    🔵 Pedido dele: *"se faltar o + ou ddi ou ddd ou digitos, informar na caixa
    para que o operador possa corrigilo ou enviar a mao"*.

    🚨 O DEFEITO QUE ISTO FECHA: a perna do CADASTRO já era `e164` canônico; a
    perna da OS devolvia o texto **cru, como o Harmonit o guardou**, sem passar
    por nada. 📏 Na OS 17197 real ele vem `"551636384848"`; noutras vem
    `"(16) 3638-4848"`. Número sem DDI ou sem o nono dígito não vira erro
    bonito: vira envio para o número errado, ou recusa sem explicação.

    🚨 E O VALIDADOR NÃO É NOVO. `movizap/telefone.py` já existe e já devolve o
    motivo em português -- "DDD 80 não existe", "4 dígitos -- esperado 10 ou 11
    com DDD", "sem dígito" --, e ainda **conserta** o `+55` que falta e o nono
    dígito do celular na grafia antiga. Escrever outro aqui seria uma segunda
    régua para a mesma coisa.
    """
    da_os = (ficha.get("cliente_telefone") or "").strip()
    if da_os:
        analise = telefone.analisar(da_os)
        if analise.e164:
            return {"telefone": analise.e164, "de_onde": "o contato da OS",
                    "motivo": None, "bruto": da_os}
        # ⚠️ NÃO CAI PARA O CADASTRO QUANDO O DA OS É ILEGÍVEL. 🔵 A regra dele
        # é *"envia para o numero que estiver como contato na OS e depois do
        # cliente"*: a reserva é para quem NÃO TEM contato na OS, não para
        # contornar um contato que existe e está errado. Mandar para outro
        # número sem ninguém saber é pior que não mandar.
        # ⚠️ A FRASE ENVOLVE O MOTIVO, NÃO O CONJUGA. Os motivos do
        # `telefone.analisar` são fragmentos ("6 dígitos -- esperado 10 ou 11
        # com DDD", "DDD 80 não existe", "vazio"), e costurá-los com um verbo
        # dava *"o telefone está 6 dígitos"*.
        return {"telefone": None, "de_onde": "o contato da OS",
                "motivo": ("não consigo usar o telefone do contato da OS: "
                           f"{analise.motivo} (veio {da_os!r})"),
                "bruto": da_os}

    harmonit_id = ficha.get("cliente_id")
    if not harmonit_id:
        return {"telefone": None, "de_onde": None,
                "motivo": "a OS não tem telefone de contato nem cliente para "
                          "procurar no cadastro",
                "bruto": None}
    linha = banco.um(
        """SELECT t.e164
             FROM cliente c
             JOIN contato ct ON ct.cliente_id = c.id
             JOIN contato_telefone t ON t.contato_id = ct.id
            WHERE c.harmonit_id = %s
            ORDER BY t.principal DESC, t.id
            LIMIT 1""", (str(harmonit_id),))
    if linha and (linha.get("e164") or "").strip():
        return {"telefone": linha["e164"].strip(),
                "de_onde": "o cadastro do cliente", "motivo": None,
                "bruto": linha["e164"].strip()}
    return {"telefone": None, "de_onde": None,
            "motivo": "a OS não tem telefone de contato, e o cadastro deste "
                      "cliente também não tem nenhum",
            "bruto": None}


# ===========================================================================
# QUEM RESOLVE (10/12)
# ---------------------------------------------------------------------------
# 🔵 Dele: *"o objetivo é que se tiver erro, saibamos já e que o operador
# também tenha informações se ele mesmo pode arrumar ou me chamar"*.
# Cada saída sem pergunta leva a CAUSA (código estável), QUEM RESOLVE e COMO.
# 🚨 A classificação mora AQUI, num lugar só: a tela só mostra.
# ===========================================================================
_COMO = {
    "sem_canal": ("iago", "Chame o Iago: o WhatsApp do atendimento está "
                          "desconectado."),
    "ficha": ("iago", "O FPSL não respondeu agora. Tente mover de novo em "
                      "alguns minutos; se repetir, chame o Iago."),
    "telefone": ("operador", "Corrija o telefone de contato na OS (ou no "
                             "cadastro do cliente) e mova de novo, ou fale com "
                             "o cliente pela conversa."),
    "texto_vazio": ("iago", "Chame o Iago: o texto desta etapa está vazio em "
                            "Disparos Operação."),
    "texto_da_etapa": ("iago", "Chame o Iago: o texto desta etapa usa uma "
                               "variável que não existe."),
    "envio": ("iago", "O WhatsApp recusou o envio. Tente de novo; se "
                      "repetir, chame o Iago."),
    # 🆕 10/12 (D21): o card que NASCE na etapa avisa sozinho, com teto.
    "teto_nascimento": ("operador", "Avise o cliente pela conversa, ou mova o "
                                    "card de novo para a etapa."),
}


# 🆕 10/12 (preventivo 6, dele): *"coloque um ícone de interrogação com breves
# comentários explicando ao operador em caso desses erros"*. O "?" da caixa
# mostra ISTO — por que acontece, em uma ou duas frases. Mora aqui, junto da
# classificação, para a tela só mostrar.
_PORQUE = {
    "sem_canal": ("O aviso sai pelo WhatsApp do atendimento. Quando o número "
                  "cai (celular sem internet, restrição do WhatsApp), nada sai "
                  "até reconectar pelo QR."),
    "ficha": ("Para montar o aviso, o MoviZap lê a OS no FPSL, que busca no "
              "Harmonit. Quando o Harmonit demora, a leitura falha; costuma "
              "voltar em minutos."),
    "telefone": ("O aviso vai para o telefone de contato da OS; sem ele, para o "
                 "do cadastro do cliente. O número precisa de DDD (e do 9, se "
                 "for celular)."),
    "dado_da_os": ("A mensagem desta etapa usa um dado que vem da OS (como o "
                   "termo ou a placa). Sem esse dado a frase sairia com um "
                   "buraco, por isso não sai."),
    "texto_vazio": ("O texto de cada etapa é escrito em Configurações › "
                    "Disparos Operação; vazio, não há o que enviar."),
    "texto_da_etapa": ("O texto de cada etapa é escrito em Configurações › "
                       "Disparos Operação; uma variável que não existe não tem "
                       "de onde tirar o valor."),
    "envio": ("O WhatsApp às vezes recusa um envio quando a conexão oscila. O "
              "sistema confere se o canal segue conectado e tenta mais uma vez; "
              "se repetir, para, para não disparar em massa."),
    "operador_texto": "A mensagem precisa ter texto e caber em 2.000 caracteres.",
    "desligado_agora": ("Alguém desligou o aviso desta etapa em Disparos "
                        "Operação; desligado, nada é enviado."),
    "teto_nascimento": ("Quando a OS nasce numa etapa com aviso, o aviso sai "
                        "sozinho. Muitos cards nascendo no mesmo minuto param o "
                        "aviso automático, para não disparar em massa."),
}


def _sem_pergunta(causa: str, motivo: str, **extra) -> dict:
    """Saída sem pergunta, com a causa e quem resolve. `desligado` não passa
    por aqui: não é erro de ninguém."""
    quem, como = _COMO.get(causa, ("iago", "Chame o Iago."))
    return {"pergunta": False, "motivo": motivo, "causa": causa,
            "quem_resolve": quem, "como": como,
            "porque": _PORQUE.get(causa, ""), **extra}


# ===========================================================================
# "TENTAR DE NOVO" QUANDO O FPSL NÃO RESPONDE (10/12, preventivo 2)
# ---------------------------------------------------------------------------
# 🔵 Dele: *"respeitando tempos e com limites seguros de tentativas, e então
# avisar-me"*. Por MOVIMENTO (passagem): no máximo `TENTATIVAS_MAX`, com
# `INTERVALO_TENTATIVA_S` entre elas; passou do limite, não tenta mais e o
# Iago é avisado. Memória do processo (reiniciar zera — aceitável).
# ===========================================================================
TENTATIVAS_MAX = 3
INTERVALO_TENTATIVA_S = 20
_TENTATIVAS: dict[int, list[float]] = {}


def pode_tentar_preparar(passagem_id: int) -> dict:
    """`{"pode": bool, "espera_s": int, "restam": int}`. Só CONSULTA."""
    agora = time.monotonic()
    feitas = _TENTATIVAS.get(int(passagem_id), [])
    restam = max(0, TENTATIVAS_MAX - len(feitas))
    if not restam:
        return {"pode": False, "espera_s": 0, "restam": 0}
    if feitas and agora - feitas[-1] < INTERVALO_TENTATIVA_S:
        return {"pode": False, "restam": restam,
                "espera_s": int(INTERVALO_TENTATIVA_S - (agora - feitas[-1])) + 1}
    return {"pode": True, "espera_s": 0, "restam": restam}


def registrar_tentativa(passagem_id: int) -> int:
    """Conta uma tentativa e devolve quantas RESTAM."""
    feitas = _TENTATIVAS.setdefault(int(passagem_id), [])
    feitas.append(time.monotonic())
    return max(0, TENTATIVAS_MAX - len(feitas))


PREFIXO_AVISO_IAGO = "aviso_disparo_etapa:"
SILENCIO_AVISO_IAGO_MIN = 60


def avisar_iago(causa: str, motivo: str, numero_os: int,
                situacao_id: int) -> bool:
    """Manda ao número de aviso, NA HORA, o que impediu o aviso ao cliente.

    🚨 NÃO É CHAMADA PELO `preparar_da_etapa` (que não fala com ninguém): quem
    chama é o `passagem.mover` e a rota do envio, depois do resultado.
    ⚠️ UM POR CAUSA POR HORA: dez cards movidos com o FPSL fora viram um
    aviso, não dez. ⚠️ CANAL CAÍDO NÃO AVISA POR ELE MESMO (não chegaria; o
    vigia `canal_surdo` já cobre). Nunca levanta. Devolve se o aviso saiu.
    """
    if causa == "sem_canal":
        return False
    try:
        numero = (settings.canal_aviso_numero or "").strip()
        if not numero:
            log.warning("aviso do disparo: MOVIZAP_CANAL_AVISO_NUMERO vazio")
            return False
        agora = datetime.now(timezone.utc)
        chave = f"{PREFIXO_AVISO_IAGO}{causa}"
        ultimo = banco.um("SELECT valor FROM config WHERE chave = %s", (chave,))
        if ultimo and ultimo.get("valor"):
            antes = datetime.fromisoformat(ultimo["valor"])
            if (agora - antes) < timedelta(minutes=SILENCIO_AVISO_IAGO_MIN):
                return False
        from . import evolution  # tardio, como na trava de disparo
        texto = (f"MoviZap - aviso ao cliente não saiu\n\nOS {numero_os}, etapa "
                 f"{situacao_id}: {motivo}\n\n(próximo aviso desta causa só "
                 f"daqui a {SILENCIO_AVISO_IAGO_MIN} min)")
        evolution.enviar_texto(settings.evolution_instancia, numero, texto)
        banco.executar(
            """INSERT INTO config (chave, valor, descricao, atualizado_em)
               VALUES (%s, %s, 'disparo da etapa: ultimo aviso ao Iago', now())
               ON CONFLICT (chave) DO UPDATE
                  SET valor = EXCLUDED.valor, atualizado_em = now()""",
            (chave, agora.isoformat()))
        return True
    except Exception:  # noqa: BLE001
        log.exception("aviso do disparo: nao consegui avisar (causa %s)", causa)
        return False


def _contexto(numero_os: int, ficha: dict, rastreio) -> dict:
    """O que as variáveis da mensagem leem — UM lugar só, para o aviso de
    verdade (`preparar_da_etapa`) e a conferência prévia (`checar_aviso`)
    nunca divergirem."""
    return {
        # 🆕 10/12: a ficha não traz razão (ver `_razao_do_cliente`); o
        # cadastro dá.
        "contato_nome": (ficha.get("cliente") or ficha.get("cliente_nome")
                         or _razao_do_cliente(ficha.get("cliente_id"))),
        # 🆕 04/12: a fantasia do cadastro, para a saudação (ver
        # `nome_do_cumprimento`). ⚠️ Vem do NOSSO banco, pelo `harmonit_id` --
        # a ficha da OS não traz fantasia.
        "contato_fantasia": _fantasia_do_cliente(ficha.get("cliente_id")),
        "numero_os": numero_os,
        "rastreio": rastreio,
        "descricao": ficha.get("descricao"),
        "tipo_solicitacao": ficha.get("produto_descricao"),
    }


# ===========================================================================
# O AVISO VAI FALHAR? — antes de mover (10/12, preventivo 5)
# ---------------------------------------------------------------------------
# 🔵 Aprovado por ele: o selo ao ABRIR o card quando o aviso ao cliente vai
# falhar (sem telefone, ou sem um dado que alguma etapa LIGADA usa), e "sem
# termo" no quadro. Usa as MESMAS regras do aviso de verdade (`telefone_da_os`
# e `_resolver` com o `_contexto`) — só que contra a ficha que a tela JÁ leu:
# nenhuma ida a mais ao Harmonit.
# ⚠️ Variável que não existe no texto NÃO entra aqui: desde o preventivo 1 ela
# é recusada ao salvar; texto antigo assim é do Iago, não do card.
# ===========================================================================
def checar_aviso(numero_os: int, ficha: dict) -> dict:
    from . import campo_etapa
    ligadas = [e for e in todos() if e["ativo"] and (e["texto"] or "").strip()]
    if not ligadas:
        return {"vai_falhar": False, "telefone": None, "etapas": []}
    destino = telefone_da_os(ficha or {})
    telefone = None
    if not destino["telefone"]:
        telefone = {"motivo": destino.get("motivo")
                    or "a OS não tem telefone do cliente, nem o cadastro",
                    "porque": _PORQUE["telefone"]}
    rastreio = (campo_etapa.atuais(numero_os).get("rastreio") or {}).get("valor")
    ctx = _contexto(numero_os, ficha or {}, rastreio)
    etapas = []
    for e in ligadas:
        sid = int(e["situacao_id"])
        _, faltando = _resolver(e["texto"], ctx, OPCIONAIS_POR_ETAPA.get(sid, frozenset()))
        dados = sorted({c for c in faltando if c in VARIAVEIS})
        if dados:
            etapas.append({"situacao_id": sid, "nome": e.get("nome"), "faltando": dados})
    return {"vai_falhar": bool(telefone or etapas), "telefone": telefone,
            "etapas": etapas, "porque_dado": _PORQUE["dado_da_os"]}


def etapas_que_exigem_termo() -> list[int]:
    """As etapas LIGADAS cujo texto usa `{{Termo}}` como OBRIGATÓRIO (fora as
    `OPCIONAIS_POR_ETAPA`) — é delas que o selo "sem termo" do quadro fala."""
    return sorted(
        int(e["situacao_id"]) for e in todos()
        if e["ativo"] and "{{Termo}}" in (e["texto"] or "")
        and "{{Termo}}" not in OPCIONAIS_POR_ETAPA.get(int(e["situacao_id"]), frozenset()))


def preparar_da_etapa(numero_os: int, situacao_id: int) -> dict:
    """Monta a mensagem da etapa e **não envia nada**. Devolve o que mostrar.

    🚨 ESTA FUNÇÃO NÃO FALA COM O CLIENTE, e é por isso que ela existe: quem a
    chama é o `passagem.mover`, e depois de 17/11 **mover não avisa ninguém**.
    O retorno alimenta a caixa de diálogo; o envio é outro clique, outra rota.

    🚨 AS CHAVES SÃO RESOLVIDAS AQUI, NO SERVIDOR, ANTES DE MOSTRAR. O operador
    lê exatamente o que vai sair, e nenhuma `{{...}}` crua pode chegar ao
    cliente por edição.

    ⚠️ `pergunta: False` NÃO É ERRO -- é "não há o que perguntar", e o `motivo`
    diz por quê. O caminho mais comum depois de "desligado" é a ficha da OS não
    responder: **3 de 6 leituras falharam** na amostra de 17/11 (pool do
    Harmonit). A tela mostra o motivo no lugar da caixa, e nada é enviado.
    """
    conf = da_etapa(situacao_id)
    if not conf or not conf["ativo"] or not (conf["texto"] or "").strip():
        return {"pergunta": False, "motivo": "desligado"}

    canal = _canal_de_atendimento()
    if not canal:
        log.warning("disparo da etapa %s: nenhum canal de atendimento conectado",
                    situacao_id)
        return _sem_pergunta("sem_canal", "sem canal de atendimento conectado")

    from . import campo_etapa, fpsl_ponte
    try:
        ficha = fpsl_ponte.ficha_da_os(numero_os)
    except Exception as e:  # noqa: BLE001
        log.warning("disparo da etapa %s: nao li a OS %s: %s",
                    situacao_id, numero_os, e)
        return _sem_pergunta("ficha", f"não consegui ler a OS: {e}")

    destino = telefone_da_os(ficha)
    if not destino["telefone"]:
        # 🆕 04/12: O MOTIVO VEM DO `telefone_da_os`, não mais uma frase fixa.
        # 🔵 *"se faltar o + ou ddi ou ddd ou digitos, informar na caixa"*. O
        # `numero_bruto` vai junto para a caixa poder mostrar o que está na OS
        # -- quem vai corrigir precisa ver o que está errado.
        return _sem_pergunta(
            "telefone",
            destino.get("motivo")
            or "a OS não tem telefone do cliente, nem o cadastro",
            numero_bruto=destino.get("bruto"))

    rastreio = (campo_etapa.atuais(numero_os).get("rastreio") or {}).get("valor")
    texto, faltando = _resolver(conf["texto"], _contexto(numero_os, ficha, rastreio),
                                OPCIONAIS_POR_ETAPA.get(int(situacao_id), frozenset()))
    if not texto:
        return _sem_pergunta("texto_vazio", "a mensagem ficou vazia")

    # 🚨 CHAVE SEM VALOR BARRA O ENVIO (04/12), e é o que fecha as quatro
    # classes de defeito de uma vez. Até aqui a chave virava vazio e a frase
    # saía com buraco -- *"Olá tudo bem, tudo bem..."*, *"O serviço  está"* --
    # com `log.warning` que ninguém lê. 🔵 Ele autorizou: *"se tiver correçõs
    # das chaves, pode propor ja tbm e entra nesse"*.
    # ⚠️ `pergunta: False` e NÃO uma caixa de envio: a decisão é do operador,
    # mas a opção de mandar frase furada não é oferecida.
    if faltando:
        quais = ", ".join(sorted(set(faltando)))
        # 🆕 16/12: a CAUSA vai na frase (não está escrito × está fora do formato).
        causa = _porque_faltou(ficha.get("descricao"), faltando)
        motivo = (f"a mensagem desta etapa usa {quais}, e a OS "
                  f"{numero_os} não tem esse dado. "
                  + (causa + " " if causa else "")
                  + "Não enviei — "
                  "corrija a OS ou fale com o cliente pela conversa.")
        # 🆕 10/12: variável que NÃO EXISTE é texto da etapa errado (Iago);
        # variável que existe e veio vazia é dado da OS (operador).
        if any(c not in VARIAVEIS for c in faltando):
            return _sem_pergunta("texto_da_etapa", motivo,
                                 chaves_sem_valor=sorted(set(faltando)))
        r = _sem_pergunta("dado_da_os", motivo,
                          chaves_sem_valor=sorted(set(faltando)))
        r["quem_resolve"] = "operador"
        r["como"] = (f"Complete na OS {numero_os}: {quais}. Depois mova de "
                     "novo, ou fale com o cliente pela conversa.")
        return r

    # ⚠️ RASTREIO VAZIO NÃO BARRA, MAS SE DIZ (ver `VARIAVEIS_OPCIONAIS`): a
    # frase vai sem o código, e quem envia precisa saber que vai assim.
    avisos = []
    if ("{{Código de envio/acompanhamento transporte}}" in (conf["texto"] or "")
            and not (rastreio or "").strip()):
        avisos.append("o código de transporte desta OS está em branco, então a "
                      "mensagem vai sem ele")

    return {"pergunta": True, "situacao_id": int(situacao_id),
            "texto": texto, "telefone": destino["telefone"],
            "destinatario": destino["de_onde"], "motivo": None,
            "avisos": avisos}


# ===========================================================================
# MOVER EM GRUPO (10/12, dele) — UMA mensagem por cliente, com as OS e placas
# ---------------------------------------------------------------------------
# 🔵 *"mover tickets em grupo a partir do filtro de número de termo ou cliente e
# a mensagem enviada ser somente referente ao grupo, mas informando as placas e
# OS envolvidas"*. Mesmas regras do card sozinho (desligado, canal, ficha,
# telefone, chave sem valor), só que agrupadas pelo TELEFONE de destino: o que
# vai para o mesmo número vira UMA mensagem. 🚨 Não envia nada, como o
# `preparar_da_etapa`; quem envia é `mover_grupo`, depois do clique.
# ===========================================================================
def preparar_do_grupo(numeros: list[int], situacao_id: int) -> dict:
    """`{"motivo", "grupos": [...], "fora": [...]}`. `fora` = as OS que não
    entram em mensagem nenhuma (ficha não lida, sem telefone), com a causa."""
    conf = da_etapa(situacao_id)
    if not conf or not conf["ativo"] or not (conf["texto"] or "").strip():
        return {"motivo": "desligado", "grupos": [], "fora": []}
    canal = _canal_de_atendimento()
    if not canal:
        return {"motivo": None, "fora": [],
                "grupos": [{**_sem_pergunta("sem_canal", "sem canal de atendimento conectado"),
                            "numeros": list(numeros), "itens": []}]}

    from . import campo_etapa, fpsl_ponte
    por_telefone: dict[str, dict] = {}
    fora: list[dict] = []
    descricoes: dict[int, str | None] = {}   # a descrição de cada OS, para dizer a causa
    for numero in numeros:
        try:
            ficha = fpsl_ponte.ficha_da_os(numero)
        except Exception as e:  # noqa: BLE001
            fora.append({"numero_os": numero,
                         **_sem_pergunta("ficha", f"não consegui ler a OS: {e}")})
            continue
        descricoes[numero] = ficha.get("descricao")
        destino = telefone_da_os(ficha)
        if not destino["telefone"]:
            fora.append({"numero_os": numero, **_sem_pergunta(
                "telefone", destino.get("motivo")
                or "a OS não tem telefone do cliente, nem o cadastro",
                numero_bruto=destino.get("bruto"))})
            continue
        g = por_telefone.setdefault(destino["telefone"], {
            "destino": destino, "primeira": (numero, ficha), "itens": []})
        g["itens"].append({"numero_os": numero, **_da_descricao(ficha.get("descricao")),
                           "tipo": ficha.get("produto_descricao") or ""})

    grupos = []
    for telefone_, g in por_telefone.items():
        numero1, ficha1 = g["primeira"]
        rastreio = (campo_etapa.atuais(numero1).get("rastreio") or {}).get("valor")
        ctx = {**_contexto(numero1, ficha1, rastreio), "grupo_itens": g["itens"]}
        texto, faltando = _resolver(conf["texto"], ctx,
                                    OPCIONAIS_POR_ETAPA.get(int(situacao_id), frozenset()))
        base = {"numeros": [i["numero_os"] for i in g["itens"]],
                "itens": [{"numero_os": i["numero_os"], "placa": i["placa"]} for i in g["itens"]],
                "telefone": telefone_, "destinatario": g["destino"]["de_onde"]}
        if not texto:
            grupos.append({**base, **_sem_pergunta("texto_vazio", "a mensagem ficou vazia")})
            continue
        if faltando:
            quais = ", ".join(sorted(set(faltando)))
            # As chaves vazias de CADA OS (a mesma conta de antes, guardada por OS).
            vazias = {i["numero_os"]: {
                chave for chave, campo in (("{{Termo}}", "termo"), ("{{Serviço Técnico}}", "servico"),
                                           ("{{Veículo e Placa}}", "placa"), ("{{Tipo de Solicitação}}", "tipo"))
                if chave in faltando and not str(i.get(campo) or "").strip()}
                for i in g["itens"]}
            sem = sorted(n for n, chaves in vazias.items() if chaves)
            onde = f"a OS {', '.join(map(str, sem))}" if sem else "o grupo"
            # 🆕 16/12 (dele: *"informar já na mensagem do erro"*): a CAUSA de cada OS, pela
            # MESMA função do card sozinho (`_porque_faltou`), lendo a descrição DAQUELA OS.
            causas = []
            for n in sem:
                frase = _porque_faltou(descricoes.get(n), vazias[n])
                if frase:
                    causas.append(f"OS {n}: {frase}")
            motivo = (f"a mensagem desta etapa usa {quais}, e {onde} não tem esse dado. "
                      + (" ".join(causas) + " " if causas else "")
                      + "Não enviei — corrija a OS ou fale com o cliente pela conversa.")
            if any(c not in VARIAVEIS for c in faltando):
                grupos.append({**base, **_sem_pergunta("texto_da_etapa", motivo)})
                continue
            r = _sem_pergunta("dado_da_os", motivo, chaves_sem_valor=sorted(set(faltando)))
            r["quem_resolve"] = "operador"
            r["como"] = (f"Complete na OS: {quais}. Depois mova o card dela, ou "
                         "fale com o cliente pela conversa.")
            grupos.append({**base, **r})
            continue
        grupos.append({**base, "pergunta": True, "situacao_id": int(situacao_id),
                       "texto": texto, "motivo": None})
    return {"motivo": None, "grupos": grupos, "fora": fora}


def _falha_envio(causa: str, motivo: str, como: str | None = None) -> dict:
    """🆕 10/12: a falha DEPOIS do clique em Enviar, com quem resolve."""
    quem, padrao = _COMO.get(causa, ("operador" if como else "iago", "Chame o Iago."))
    return {"enviou": False, "motivo": motivo, "causa": causa,
            "quem_resolve": quem, "como": como or padrao,
            "porque": _PORQUE.get(causa, "")}

def enviar_preparado(numero_os: int, situacao_id: int, texto: str,
                     atendente_id: int | None = None) -> dict:
    """Manda o texto que o operador confirmou na caixa de diálogo.

    🚨 NÃO LEVANTA, como a função que ela substituiu: quem chama é a rota, e o
    card já mudou de situação no ERP. Todo retorno é um dicionário com `enviou`
    e `motivo`.

    🚨 O DESTINATÁRIO E O CANAL SÃO REDERIVADOS AQUI, e nunca vêm da tela: o
    texto é do operador, o número não. Aceitar número da tela abriria o caminho
    para mandar mensagem de operação para qualquer um -- inclusive o técnico,
    que o *"por enquanto somente cliente"* proíbe.

    🚨 O INTERRUPTOR É CONFERIDO DE NOVO. Entre a pergunta e o clique alguém
    pode ter desligado a etapa, e desligar é dizer *"pare de falar com os
    clientes"*: a decisão mais nova ganha.

    ⚠️ E NÃO FALA COM O `evolution` CRU: o envio passa pelo
    `conversas.iniciar_conversa`, que valida se o número tem WhatsApp, reusa a
    conversa aberta e **grava a mensagem na conversa**. Enviar por fora deixaria
    o cliente com uma mensagem que a operação não vê.
    """
    limpo = (texto or "").strip()
    if not limpo:
        return _falha_envio("operador_texto", "a mensagem está vazia", "Escreva a mensagem antes de enviar.")
    if len(limpo) > TETO_TEXTO:
        return _falha_envio("operador_texto", f"a mensagem passa de {TETO_TEXTO} caracteres", f"Encurte a mensagem para até {TETO_TEXTO} caracteres.")
    # 🚨 Nenhuma chave crua sai daqui, nem por edição do operador: ele pode ter
    # colado `{{...}}` na caixa, e o cliente não tem o que fazer com a chave.
    if re.search(r"\{\{[^}]*\}\}", limpo):
        limpo = resolver(limpo, {})

    conf = da_etapa(situacao_id)
    if not conf or not conf["ativo"]:
        return _falha_envio("desligado_agora", "o disparo desta etapa está desligado", "O disparo desta etapa foi desligado agora; nada foi enviado.")

    canal = _canal_de_atendimento()
    if not canal:
        return _falha_envio("sem_canal", "sem canal de atendimento conectado")

    from . import fpsl_ponte
    try:
        ficha = fpsl_ponte.ficha_da_os(numero_os)
    except Exception as e:  # noqa: BLE001
        return _falha_envio("ficha", f"não consegui ler a OS: {e}")
    destino = telefone_da_os(ficha)
    if not destino["telefone"]:
        return _falha_envio("telefone", "a OS não tem telefone do cliente, nem o cadastro")

    from . import conversas
    tentou_de_novo = False
    try:
        r = conversas.iniciar_conversa(canal["id"], destino["telefone"], limpo,
                                       atendente_id)
    except Exception as e:  # noqa: BLE001
        log.warning("disparo da etapa %s: nao enviei para a OS %s: %s",
                    situacao_id, numero_os, e)
        # 🆕 10/12 (preventivo 3, dele): *"avisando na tela e tentando e depois
        # logo desistindo, para evitar envio em massa por erro coletivo -
        # importante que antes de tentar novamente, verificar se permanece
        # conectado"*.
        decisao = _pode_tentar_envio_de_novo(canal["id"])
        if decisao is not None:
            return _falha_envio("envio", str(e), decisao)
        time.sleep(PAUSA_ANTES_DE_TENTAR_S)
        try:
            r = conversas.iniciar_conversa(canal["id"], destino["telefone"], limpo,
                                           atendente_id)
            tentou_de_novo = True
        except Exception as e2:  # noqa: BLE001
            _FALHAS_DE_ENVIO.append(time.monotonic())
            log.warning("disparo da etapa %s: 2a tentativa falhou na OS %s: %s",
                        situacao_id, numero_os, e2)
            return _falha_envio(
                "envio", str(e2),
                "O WhatsApp recusou duas vezes. Conferi que o canal segue "
                "conectado e tentei de novo depois de alguns segundos; desisti "
                "para não insistir. Chame o Iago.")

    # 🚨 10/12: `iniciar_conversa` RECUSA sem levantar (`ok: False`): número sem
    # WhatsApp, trava de ritmo, número inválido. Antes daqui não se olhava o
    # `ok`, e o card dizia "aviso enviado" sem nada ter saído (4 vezes, medido).
    if not (r or {}).get("ok"):
        motivo = (r or {}).get("motivo") or "o WhatsApp não aceitou o envio"
        if (r or {}).get("sem_whatsapp"):
            return _falha_envio("telefone", f"o número do cliente não tem WhatsApp: {motivo}")
        if (r or {}).get("trava_disparo"):
            return _falha_envio("trava_ritmo", motivo,
                                "A trava de ritmo segurou este envio. Espere um pouco e "
                                "use \"Tentar de novo\", ou fale com o cliente pela conversa.")
        return _falha_envio("envio", motivo)
    log.info("disparo da etapa %s enviado para a OS %s por %s (conversa %s%s)",
             situacao_id, numero_os, atendente_id, (r or {}).get("conversa_id"),
             ", na 2a tentativa" if tentou_de_novo else "")
    return {"enviou": True, "motivo": None, "telefone": destino["telefone"],
            "destinatario": destino["de_onde"], "tentou_de_novo": tentou_de_novo,
            "conversa_id": (r or {}).get("conversa_id"), "texto": limpo}


# ===========================================================================
# NOVA TENTATIVA DE ENVIO (10/12, preventivo 3)
# ---------------------------------------------------------------------------
# UMA tentativa a mais, e só quando: (1) o canal segue CONECTADO (`open` no
# Evolution — conferido na hora, não suposto); (2) não há ERRO COLETIVO, isto
# é, menos de `TETO_FALHAS_COLETIVAS` recusas do WhatsApp nos últimos
# `JANELA_COLETIVA_S` — várias recusas seguidas são o canal ou a conta, e
# insistir viraria envio em massa.
# ⚠️ Memória do PROCESSO: reiniciar zera a contagem, e isso é aceitável (o
# reinício leva segundos; a janela é de 10 min).
# ===========================================================================
PAUSA_ANTES_DE_TENTAR_S = 5
JANELA_COLETIVA_S = 600
TETO_FALHAS_COLETIVAS = 3
_FALHAS_DE_ENVIO: list[float] = []


def _pode_tentar_envio_de_novo(canal_id: int) -> str | None:
    """`None` = pode tentar de novo; texto = por que NÃO (vai na tela)."""
    agora = time.monotonic()
    _FALHAS_DE_ENVIO.append(agora)
    _FALHAS_DE_ENVIO[:] = [t for t in _FALHAS_DE_ENVIO if agora - t < JANELA_COLETIVA_S]
    if len(_FALHAS_DE_ENVIO) >= TETO_FALHAS_COLETIVAS:
        return (f"O WhatsApp recusou {len(_FALHAS_DE_ENVIO)} envios nos últimos "
                f"{JANELA_COLETIVA_S // 60} minutos. Para não disparar em massa, "
                "NÃO tentei de novo. Chame o Iago.")
    try:
        from . import evolution
        linha = banco.um("SELECT instancia FROM canal WHERE id = %s", (canal_id,))
        estado = evolution.estado((linha or {}).get("instancia") or "")
    except Exception as e:  # noqa: BLE001
        log.warning("disparo da etapa: nao consegui conferir a conexao: %s", e)
        estado = "desconhecido"
    if estado != "open":
        return ("O WhatsApp do atendimento não está conectado agora "
                f"({estado}), então NÃO tentei de novo. Chame o Iago.")
    return None
