"""Orçamento de serviço técnico — numeração, documento e PDF.

🔵 Decisão 9 dele (19/10): numeração **própria** do MoviZap, com aba de
configuração exclusiva do owner. 🔵 Decisão 12: o catálogo sai dos itens de
serviço do Harmonit, **uma vez**, só para a nomenclatura bater, e fica
limitado a **deslocamento** e **pagamento de técnico** -- sem API fixa, para
emitir orçamento não depender do Harmonit estar no ar. 🔵 Decisão 13:
deslocamento é **por km**.

🚨 O NÚMERO SÓ SE GASTA QUANDO O PDF EXISTE. Reservar antes deixa buraco na
sequência toda vez que alguém abre o modal e desiste -- e buraco em documento
numerado é o tipo de coisa que aparece numa conferência meses depois, sem
ninguém saber explicar.

⚠️ O documento de hoje (modelo `Orçamento Parceiros 1668.pdf`) imprime
"77.7 un" na linha de deslocamento. É isso que faz a coluna parecer trocada:
são 77,7 **km** a R$ 1,00. Aqui a unidade é dado da linha, e o PDF imprime
"77,7 km".

🚨 DINHEIRO EM CENTAVOS, INTEIRO, do começo ao fim. Entra em centavos, soma em
centavos, e só vira texto na hora de imprimir.
"""
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from . import banco

log = logging.getLogger(__name__)

CHAVE_NUMERO = "orcamento_proximo_numero"

# O logo que o painel já usa. Mesmo arquivo do menu -- lá ele é invertido por
# CSS porque o menu é escuro; no papel vai como é.
LOGO = Path(__file__).parent.parent / "frontend" / "public" / "movisat-logo.png"

# 🔵 Decisão 12 dele. Os nomes foram tirados do Harmonit em 21/10, UMA VEZ,
# por `/Produto/ObterServicos` -- e os ids são os mesmos que o Painel
# Financeiro do FPSL já usa (PAGAMENTO=653939, KM=6971). Ficam gravados aqui
# de propósito: emitir orçamento não pode depender do Harmonit responder.
#
# 🚨 CHAMAVA-SE `CATALOGO` ATÉ 04/11, e o nome mudou porque ele deixou de ser o
# catálogo todo: agora é a parte FIXA, e os serviços da ficha do técnico entram
# por cima (ver `catalogo()`). Renomear foi deliberado -- um `CATALOGO` que não
# é o catálogo seria a próxima pessoa lendo errado.
#
# ⚠️ ESTES DOIS NUNCA SAEM DA LISTA, e é decisão dele: *"os da ficha + as duas de
# sempre"*. Quem não tem preço cadastrado continua emitindo exatamente como
# emitia -- e em 04/11 isso valia para TODOS os técnicos (287 fichas, 0 preços).
CATALOGO_FIXO = [
    {"servico": "KM DESLOCAMENTO", "harmonit_id": 6971, "unidade": "km"},
    {"servico": "PAGAMENTO DE TECNICO", "harmonit_id": 653939, "unidade": "un"},
]
UNIDADES = ("un", "km")


class SemNumeracao(RuntimeError):
    """A chave da numeração sumiu do `config`. Não se inventa número."""


def catalogo(tecnico_contato_id: int | None = None) -> list[dict]:
    """Os serviços que o modal oferece: as duas fixas + os da ficha do técnico.

    🔵 04/11. A premissa que destravou isto é dele: *"o orçamento não vai ao
    cliente, somente ao técnico."* Então o papel é o acerto do que será pago, e o
    custo cadastrado na ficha pode preencher a linha -- não há margem a proteger.

    🚨 AS DUAS FIXAS VÊM PRIMEIRO, E SEMPRE. `linhaNova()` no modal usa
    `catalogo[0]`, então a primeira linha continua nascendo `KM DESLOCAMENTO`
    como antes. E é isto que garante que ninguém perca a capacidade de emitir:
    técnico sem preço na ficha -- que em 04/11 eram todos -- recebe a mesma lista
    de sempre.

    ⚠️ SEM `tecnico_contato_id`, A RESPOSTA É IDÊNTICA À DE ANTES de 04/11. A
    rota passa a conversa quando a tem; não ter conversa não é erro.

    ⚠️ A FALHA DE LEITURA DA FICHA NÃO DERRUBA O CATÁLOGO. Se a consulta dos
    preços estourar, o modal ainda abre com as duas fixas: perder o atalho é
    aceitável, não poder emitir não é.
    """
    itens = [dict(i) for i in CATALOGO_FIXO]
    if not tecnico_contato_id:
        return itens

    # Import tardio para não acoplar o módulo do documento ao da ficha no
    # carregamento -- e porque só este caminho precisa dela.
    from . import tecnico_ficha

    try:
        da_ficha = tecnico_ficha.precos_para_orcamento(tecnico_contato_id)
    except Exception:
        log.exception("catalogo: nao consegui ler os precos do tecnico %s",
                      tecnico_contato_id)
        return itens

    fixos = {i["servico"] for i in itens}
    for item in da_ficha:
        # ⚠️ Serviço da ficha com o MESMO nome de uma linha fixa não duplica a
        # opção: o `<select>` casa por nome, e dois iguais fariam a escolha
        # depender da ordem. A fixa ganha, porque é a que tem procedência.
        if item["servico"] in fixos:
            continue
        itens.append({"servico": item["servico"],
                      "unidade": item["unidade"],
                      "preco_unit_centavos": item["preco_unit_centavos"],
                      # O valor já escrito, pela mesma régua da aba de
                      # orçamentos: dividir por 100 na tela seria um segundo
                      # lugar com outro arredondamento.
                      "preco_unit": reais(item["preco_unit_centavos"]),
                      "da_ficha": True})
    return itens


def proximo_numero() -> int:
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_NUMERO,))
    if not linha:
        raise SemNumeracao(
            f"a chave {CHAVE_NUMERO} não está no config -- ver migração 069")
    return int(linha["valor"])


def definir_proximo_numero(numero: int, *, cur=None) -> None:
    """Muda o próximo número. **Só o owner chega aqui** (aba do /config).

    ⚠️ A aba avisa, em texto, que isto pode repetir documento já emitido pelo
    sistema atual, que segue existindo fora desta VPS.
    """
    if numero < 1:
        raise ValueError("número de orçamento começa em 1")
    sql = ("UPDATE config SET valor = %s, atualizado_em = now() WHERE chave = %s")
    if cur is not None:
        cur.execute(sql, (str(int(numero)), CHAVE_NUMERO))
        return
    if banco.executar(sql, (str(int(numero)), CHAVE_NUMERO)) == 0:
        raise SemNumeracao(f"a chave {CHAVE_NUMERO} não está no config")


def _em_decimal(valor, oque: str) -> Decimal:
    """Texto, float ou Decimal -> Decimal, ou `ValueError` dizendo o que faltou.

    🚨 POR QUE ESTA FUNÇÃO EXISTE, medido em 26/11. A Aline emitiu um
    orçamento digitando `60,00` -- a vírgula que todo brasileiro escreve -- e
    leu *"Erro interno"* duas vezes. `Decimal("60,00")` levanta
    `decimal.InvalidOperation`, que herda de `ArithmeticError` e **não** de
    `ValueError`: escapava do `except ValueError -> 400` da rota de emitir e
    chegava como 500. O defeito não era a conta, era a herança.

    ⚠️ E ELA NÃO ADIVINHA O FORMATO. `"1.000"` é mil reais para quem digita e
    **1** para o `Decimal`; aceitar o palpite trocaria um 500 por um orçamento
    com valor errado, em silêncio -- que é pior. Quem normaliza é a tela, onde
    se sabe que o campo é pt-BR (`util/dinheiro.js`); aqui entra o formato
    canônico, e o que não entra é recusado por extenso.
    """
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ArithmeticError, TypeError, ValueError):
        raise ValueError(
            f"{oque} não é um número ({valor!r}). O separador decimal aqui é o "
            "ponto (1.5), e não a vírgula (1,5).") from None


def centavos(valor, oque: str = "o valor") -> int:
    """Reais (texto, float ou Decimal) -> centavos inteiros, meio pra cima."""
    return int((_em_decimal(valor, oque) * 100)
               .quantize(Decimal("1"), ROUND_HALF_UP))


def reais(valor_centavos: int) -> str:
    """Centavos -> "1.234,56", do jeito que se lê em português."""
    inteiro, resto = divmod(abs(int(valor_centavos)), 100)
    sinal = "-" if valor_centavos < 0 else ""
    return f"{sinal}{inteiro:,}".replace(",", ".") + f",{resto:02d}"


def _quantidade_texto(quantidade, unidade: str) -> str:
    """"77,7 km" e "1 un" -- sem casa decimal à toa, e com vírgula."""
    q = Decimal(str(quantidade)).normalize()
    texto = format(q, "f")
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    return f"{texto.replace('.', ',')} {unidade}"


def calcular(itens: list[dict]) -> tuple[list[dict], int]:
    """Normaliza as linhas e soma. Devolve (itens, total em centavos).

    🚨 O VALOR DA LINHA É CALCULADO AQUI, não aceito da tela: preço x
    quantidade é conta, e conta que chega pronta do navegador é conta que
    alguém pode ter editado.
    """
    if not itens:
        raise ValueError("orçamento sem nenhuma linha não é orçamento")
    normalizados, total = [], 0
    for ordem, item in enumerate(itens, start=1):
        servico = (item.get("servico") or "").strip()
        if not servico:
            raise ValueError(f"a linha {ordem} está sem serviço")
        unidade = (item.get("unidade") or "un").strip()
        if unidade not in UNIDADES:
            raise ValueError(f"unidade inválida na linha {ordem}: {unidade!r}")
        # ⚠️ A FRASE DIZ A LINHA. Com 30 linhas no máximo por documento,
        # "o preço não é um número" obrigaria a pessoa a conferir todas.
        oque_preco = f"o preço da linha {ordem}"
        if "preco_unit" in item:
            preco = centavos(item["preco_unit"], oque_preco)
        else:
            # ⚠️ A divisão por 100 FICA, e a conta continua a mesma de antes:
            # este ramo recebe centavos inteiros (o que a ficha do técnico
            # manda), e o `centavos` acima volta a multiplicar.
            preco = centavos(
                _em_decimal(item["preco_unit_centavos"], oque_preco) / 100,
                oque_preco)
        quantidade = _em_decimal(item.get("quantidade", 1),
                                 f"a quantidade da linha {ordem}")
        if quantidade <= 0:
            raise ValueError(f"quantidade tem de ser positiva na linha {ordem}")
        valor = int((Decimal(preco) * quantidade).quantize(Decimal("1"), ROUND_HALF_UP))
        total += valor
        normalizados.append({
            "ordem": ordem, "servico": servico, "unidade": unidade,
            "preco_unit_centavos": preco, "quantidade": quantidade,
            "valor_centavos": valor,
        })
    return normalizados, total


# ---------------------------------------------------------------------------
# O PDF
# ---------------------------------------------------------------------------
def montar_pdf(*, numero: int, tecnico: str, ordens: list[int],
               itens: list[dict], total_centavos: int, data=None) -> bytes:
    """O documento, no layout do modelo que ele mandou.

    `fpdf2` de propósito: é a única biblioteca de PDF sem dependência de
    sistema -- nada de `wkhtmltopdf` nem de navegador headless num servidor
    que também atende WhatsApp.
    """
    from fpdf import FPDF  # tardio: só quem emite orçamento paga o import

    data = data or datetime.now()
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    if LOGO.exists():
        # Centralizado, como no modelo. 52 mm mantém a proporção 732x252.
        pdf.image(str(LOGO), x=(210 - 52) / 2, y=12, w=52)
        pdf.ln(26)
    else:
        # 🚨 Sem logo o documento SAI MESMO ASSIM. Orçamento preso por causa
        # de uma imagem seria o pior dos dois mundos.
        log.warning("logo não encontrado em %s -- PDF sai sem ele", LOGO)
        pdf.ln(6)

    pdf.set_font("helvetica", "B", 11)
    pdf.cell(0, 7, f"Orçamento nº {numero}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 11)
    pdf.cell(0, 7, f"Data: {data:%d/%m/%Y}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_font("helvetica", "B", 18)
    pdf.cell(0, 12, "ORÇAMENTO DE SERVIÇO TÉCNICO", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    largura = 190

    def faixa(titulo: str, conteudo: str):
        pdf.set_font("helvetica", "B", 10)
        pdf.set_fill_color(235, 235, 235)
        pdf.cell(largura, 8, titulo, border=1, align="C", fill=True,
                 new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("helvetica", "", 10)
        pdf.cell(largura, 10, conteudo, border=1, align="C",
                 new_x="LMARGIN", new_y="NEXT")

    faixa("Técnico responsável:", tecnico or "-")
    faixa("Ordem(ns) de serviço(s):",
          ", ".join(str(o) for o in ordens) if ordens else "-")
    pdf.ln(8)

    colunas = (60, 35, 45, 50)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_fill_color(245, 245, 245)
    for rotulo, largura_col, alinhamento in zip(
            ("SERVIÇO", "PREÇO UNIT.", "QTDE.", "VALOR"), colunas,
            ("L", "R", "R", "R")):
        pdf.cell(largura_col, 9, rotulo, border=1, align=alinhamento, fill=True)
    pdf.ln()

    pdf.set_font("helvetica", "", 10)
    for item in itens:
        pdf.cell(colunas[0], 9, item["servico"], border=1)
        pdf.cell(colunas[1], 9, reais(item["preco_unit_centavos"]), border=1, align="R")
        # ⚠️ AQUI MORA O CONSERTO: "77,7 km", e não "77.7 un".
        pdf.cell(colunas[2], 9,
                 _quantidade_texto(item["quantidade"], item["unidade"]),
                 border=1, align="R")
        pdf.cell(colunas[3], 9, reais(item["valor_centavos"]), border=1, align="R")
        pdf.ln()

    pdf.set_font("helvetica", "B", 10)
    pdf.cell(largura, 9, f"Total do orçamento: R${reais(total_centavos)}",
             border=1, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")

    saida = pdf.output()
    return bytes(saida)


def nome_do_arquivo(numero: int) -> str:
    return f"Orcamento_{numero}.pdf"


# ---------------------------------------------------------------------------
# Emissão
# ---------------------------------------------------------------------------
def emitir(*, conversa_id: int, tecnico_contato_id: int, tecnico_nome: str,
           ordens: list[int], itens: list[dict], criado_por: int,
           enviar_na_conversa=None) -> dict:
    """Gera o PDF, gasta o número e grava — nesta ordem.

    `enviar_na_conversa(dados, mime, nome, legenda)` é injetado por quem chama
    (o `main.py` embrulha `conversas.responder_com_arquivo`). Fica como
    parâmetro para o teste poder emitir sem mandar nada a ninguém: **teste não
    fala com o WhatsApp**.

    🚨 A ORDEM É O DESENHO. O PDF é montado ANTES de o número ser gasto, e o
    número é gasto na MESMA transação em que o orçamento é gravado. Assim:
    modal fechado no meio não consome número, e número consumido sempre tem
    documento do lado.
    """
    linhas, total = calcular(itens)

    with banco.cursor() as cur:
        # `FOR UPDATE` na linha do config: dois operadores emitindo no mesmo
        # segundo não podem receber o mesmo número.
        cur.execute("SELECT valor FROM config WHERE chave = %s FOR UPDATE",
                    (CHAVE_NUMERO,))
        linha = cur.fetchone()
        if not linha:
            raise SemNumeracao(
                f"a chave {CHAVE_NUMERO} não está no config -- ver migração 069")
        numero = int(linha["valor"])

        pdf = montar_pdf(numero=numero, tecnico=tecnico_nome, ordens=ordens,
                         itens=linhas, total_centavos=total)

        cur.execute(
            "INSERT INTO orcamento (numero, tecnico_contato_id, conversa_id, "
            "    total_centavos, criado_por, ordens_os) "
            "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
            (numero, tecnico_contato_id, conversa_id, total, criado_por,
             [int(o) for o in ordens]))
        orcamento_id = cur.fetchone()["id"]
        for item in linhas:
            cur.execute(
                "INSERT INTO orcamento_item (orcamento_id, ordem, servico, "
                "    preco_unit_centavos, quantidade, unidade, valor_centavos) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (orcamento_id, item["ordem"], item["servico"],
                 item["preco_unit_centavos"], item["quantidade"],
                 item["unidade"], item["valor_centavos"]))
        cur.execute("UPDATE config SET valor = %s, atualizado_em = now() "
                    " WHERE chave = %s", (str(numero + 1), CHAVE_NUMERO))

    resultado = {"id": orcamento_id, "numero": numero,
                 "total_centavos": total, "itens": linhas,
                 "arquivo": nome_do_arquivo(numero), "enviado": None}

    if enviar_na_conversa is not None:
        # 🚨 O ENVIO É DEPOIS DO COMMIT, e a falha dele NÃO desfaz o
        # orçamento: o documento existe, está numerado, e o atendente pode
        # reenviar. Desfazer aqui abriria buraco na sequência.
        #
        # 🚨 E A FALHA NÃO PODE VIRAR ERRO DA EMISSÃO. Em 21/10, no primeiro
        # uso real dele, um erro meu na chamada do envio estourou DEPOIS do
        # commit: o orçamento nº 1 existia, o número já tinha sido gasto, e a
        # tela só disse "erro ao gerar PDF". Quem emite tem de receber o
        # documento que existe, e o aviso de que o envio não foi.
        resultado["enviado"] = _enviar(pdf, numero, orcamento_id,
                                       enviar_na_conversa)
        if resultado["enviado"].get("midia_id"):
            resultado["midia_id"] = resultado["enviado"]["midia_id"]
    return resultado


def _enviar(pdf: bytes, numero: int, orcamento_id: int, enviar_na_conversa) -> dict:
    """Manda o PDF e amarra a mídia ao orçamento. Nunca estoura."""
    try:
        envio = enviar_na_conversa(pdf, "application/pdf",
                                   nome_do_arquivo(numero),
                                   f"Orçamento nº {numero}")
    except Exception as e:  # noqa: BLE001 -- aqui engolir é o comportamento certo
        log.exception("orçamento %s emitido, e o envio falhou", numero)
        return {"ok": False, "motivo": f"O documento foi gerado, mas o envio "
                                       f"falhou: {type(e).__name__}: {e}"}
    if envio and envio.get("ok") and envio.get("midia_id"):
        banco.executar("UPDATE orcamento SET midia_id = %s WHERE id = %s",
                       (envio["midia_id"], orcamento_id))
    return envio or {"ok": False, "motivo": "o envio não respondeu nada"}


def reenviar(orcamento_id: int, enviar_na_conversa) -> dict:
    """Remonta o PDF de um orçamento já emitido e manda de novo.

    🚨 NÃO GASTA NÚMERO NOVO. É o conserto para o caso em que o documento
    existe e o envio falhou -- emitir outro deixaria dois números para o mesmo
    serviço, que é exatamente o buraco que a numeração tenta evitar.
    """
    guardado = por_id(orcamento_id)
    if not guardado:
        raise ValueError("orçamento não encontrado")
    pdf = montar_pdf(
        numero=guardado["numero"],
        tecnico=guardado.get("tecnico_nome") or "",
        # As OS vêm da própria linha: é o que faz o reenvio ser o MESMO papel.
        ordens=list(guardado.get("ordens_os") or []),
        itens=guardado["itens"],
        total_centavos=guardado["total_centavos"],
        data=guardado.get("criado_em"),
    )
    envio = _enviar(pdf, guardado["numero"], orcamento_id, enviar_na_conversa)
    return {"id": orcamento_id, "numero": guardado["numero"], "enviado": envio}


class JaCancelado(RuntimeError):
    """Cancelar duas vezes: 409 na rota."""


_TEM_CANCELAMENTO = False


def tem_cancelamento() -> bool:
    """A migração 140 (`orcamento.cancelado_*`) já foi aplicada?

    ⚠️ EXISTE PARA A PUBLICAÇÃO NÃO DERRUBAR NADA: se o código subir antes da
    migração, as leituras (lista da aba, mapa OS -> orçamento do card) seguem
    como antes em vez de estourar por coluna que não existe. Guarda só o SIM
    (depois de aplicada, não volta a perguntar)."""
    global _TEM_CANCELAMENTO
    if not _TEM_CANCELAMENTO:
        _TEM_CANCELAMENTO = bool(banco.um(
            "SELECT 1 AS x FROM information_schema.columns "
            " WHERE table_name = 'orcamento' AND column_name = 'cancelado_em'"))
    return _TEM_CANCELAMENTO


def cancelar(orcamento_id: int, *, motivo: str, atendente_id: int | None) -> dict:
    """🆕 09/12 (M9), dele: "3 sim" -- MARCA como cancelado, com motivo.

    🚨 NÃO APAGA: o número continua gasto e o documento continua existindo
    (pode já ter ido ao cliente -- isso NÃO é desfeito; só fica registrado).
    Cancelado sai da soma/contagem de emitidos da aba e do vínculo OS ->
    orçamento do card (`fpsl_ponte._orcamento_por_os`): o anterior válido da
    mesma OS volta a valer. Reemitir é emitir de novo, com número novo.
    """
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("diga o motivo do cancelamento")
    if len(motivo) > 500:
        raise ValueError("motivo longo demais (até 500 caracteres)")
    linha = banco.um(
        "UPDATE orcamento SET cancelado_em = now(), cancelado_por = %s, "
        "       cancelado_motivo = %s "
        " WHERE id = %s AND cancelado_em IS NULL "
        "RETURNING id, numero, midia_id",
        (atendente_id, motivo, orcamento_id))
    if not linha:
        if banco.um("SELECT 1 AS x FROM orcamento WHERE id = %s", (orcamento_id,)):
            raise JaCancelado("este orçamento já está cancelado")
        raise LookupError("orçamento não encontrado")
    log.info("orçamento nº %s cancelado por %s (%s)%s", linha["numero"],
             atendente_id, motivo,
             " -- o PDF já tinha ido na conversa e continua lá" if linha["midia_id"] else "")
    return por_id(orcamento_id)


def por_id(orcamento_id: int) -> dict | None:
    extra = (", ca.nome AS cancelado_por_nome" if tem_cancelamento() else "")
    junta = (" LEFT JOIN atendente ca ON ca.id = o.cancelado_por "
             if tem_cancelamento() else "")
    linha = banco.um(
        "SELECT o.*, c.nome AS tecnico_nome" + extra + " FROM orcamento o "
        "  LEFT JOIN contato c ON c.id = o.tecnico_contato_id " + junta +
        " WHERE o.id = %s", (orcamento_id,))
    if not linha:
        return None
    linha["itens"] = banco.varios(
        "SELECT ordem, servico, preco_unit_centavos, quantidade, unidade, "
        "       valor_centavos FROM orcamento_item "
        " WHERE orcamento_id = %s ORDER BY ordem", (orcamento_id,))
    return linha


def da_conversa(conversa_id: int) -> list[dict]:
    """Os orçamentos já emitidos nesta conversa — o modal mostra para não
    emitir dois iguais sem querer."""
    # 🆕 09/12: o cancelado vem marcado (o modal não o conta como emitido).
    extra = (", cancelado_em, cancelado_motivo" if tem_cancelamento() else "")
    return banco.varios(
        "SELECT id, numero, total_centavos, midia_id, criado_em" + extra +
        " FROM orcamento WHERE conversa_id = %s ORDER BY numero DESC", (conversa_id,))
