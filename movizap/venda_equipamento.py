"""VENDA DE EQUIPAMENTO (18/12) — o resto do caminho da "Compra de equipamento".

🔵 Dele (lista de 17/12, item 30 d), sobre o mockup aprovado
(`mockup/compra_de_equipamento.html`): *substituir o item do administrativo;
card no Contratual com "Venda lançada" (PDF da venda); "Gerar Venda" no Chamado
da Operação; card "Venda de Equipamento" em "Pendente ação Movisat" e na 1ª
etapa do Financeiro, com "Concluir" direto para "Atendimento feito"*.

O CAMINHO, em três gestos:

1. **Contratual, "Venda lançada"** (`venda_lancada`): o card que nasceu do
   formulário `compra-de-equipamento` recebe o PDF da venda emitido no Harmonit
   (sem PDF não segue). O PDF vira ANEXO DA SOLICITAÇÃO (`formulario_arquivo`,
   campo `PDF_DA_VENDA`), o card é finalizado (`resolvido`, anda para
   "Atendimento feito") e nasce o card "Compra de equipamento" nos Chamados da
   Operação, com `origem_card_id` no do Contratual.
   ⚠️ Anexo da solicitação, e não da observação: a ficha de um card gerado lê
   as respostas e os anexos da solicitação do card de ORIGEM (`main.py`,
   `ficha_do_chamado`), então o PDF aparece no Contratual e na Operação sem
   cópia, e o card fechado conta o anexo.
2. **Operação, "Gerar Venda"** (`ler`, `previa`, `gerar`): o MESMO perfil
   "Venda" da tela Operações do FPSL, pela MESMA ponte das telas que o "Gerar
   OS" do chamado usa (`ponte_painel_fpsl.repassar`). 🚨 Nada da regra é
   copiado: o FPSL lê o PDF (`operacoes/extrair`, um item por venda), confere o
   cliente pelo documento (`operacoes/cliente`), monta a prévia e grava a OS
   (`operacoes/os/gerar`, com as travas de confirmação e de venda repetida
   dele). A OS nasce na situação inicial do perfil (16487, "Pendente de ação da
   Movisat"), como toda OS do FPSL, e por isso aparece sozinha nessa coluna.
3. **Financeiro, "Venda de Equipamento"**: gerada a OS, o chamado é finalizado
   como "Virou OS" e nasce o card "Venda de Equipamento" na "Nova solicitação"
   do Financeiro, com `origem_card_id` no card do CONTRATUAL (o que tem a
   solicitação: respostas e PDF). O "Concluir" desse card vai direto para
   "Atendimento feito" (regra da tela, `DialogoDeChamado.vue`).

🚨 LISTA FECHADA: só `operacoes/extrair`, `operacoes/cliente`,
`operacoes/os/previa` e `operacoes/os/gerar`, e só com `perfil = "venda"`.
⚠️ A borda é UMA função (`_fpsl`); o teste troca só ela. Nada aqui fala com o
Harmonit direto.
"""
from __future__ import annotations

import json
import logging
import uuid

from . import banco, formularios, pipeline, ponte_painel_fpsl
from .operacao import DadoInvalido

log = logging.getLogger("movizap.venda_equipamento")

SLUG_DA_COMPRA = "compra-de-equipamento"
ABA_DO_CONTRATUAL = "PNL_1.5"
ABA_DO_FINANCEIRO = "PNL_1.4"
TITULO_DO_CHAMADO = "Compra de equipamento"
TITULO_DO_FINANCEIRO = "Venda de Equipamento"
ETAPA_DO_FINANCEIRO = "Nova solicitação"
CAMPO_DO_PDF = "PDF_DA_VENDA"
PERFIL = "venda"
TETO_DO_PDF = 20 * 1024 * 1024

ROTAS = {("POST", "extrair"), ("GET", "cliente"),
         ("POST", "os/previa"), ("POST", "os/gerar")}


# ── a borda (o teste troca SÓ isto) ───────────────────────────────────────
def _fpsl(usuario: dict, metodo: str, sub: str, query: str, corpo: bytes,
          tipo: str | None):
    if (metodo, sub) not in ROTAS:
        raise DadoInvalido("Caminho fora da geração de venda.")
    return ponte_painel_fpsl.repassar(usuario, metodo, "operacoes/" + sub,
                                      query, corpo, tipo)


def _json_da(r) -> dict:
    try:
        d = r.json()
    except ValueError:
        d = None
    return d if isinstance(d, dict) else {}


def _recusa_do_fpsl(r, padrao: str) -> str:
    d = _json_da(r)
    detalhe = d.get("detail")
    if isinstance(detalhe, str) and detalhe.strip():
        return detalhe
    return f"{padrao} (FPSL respondeu {r.status_code})."


# ── as leituras de card ───────────────────────────────────────────────────
def _card(card_id: int) -> dict | None:
    return banco.um(
        """SELECT c.id, c.aba_id, c.etapa_id, c.solicitacao_id, c.cliente_id,
                  c.desfecho, c.titulo, c.origem_card_id, a.codigo_tela,
                  f.slug
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
             LEFT JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
             LEFT JOIN formulario f ON f.id = s.formulario_id
            WHERE c.id = %s""", (int(card_id),))


def card_da_compra(card_id: int) -> dict:
    """O card do Contratual que nasceu do formulário de compra, ainda aberto."""
    card = _card(card_id)
    if not card:
        raise DadoInvalido("Este card não existe.")
    if card["codigo_tela"] != ABA_DO_CONTRATUAL or card["slug"] != SLUG_DA_COMPRA:
        raise DadoInvalido(
            "\"Venda lançada\" é do card de Compra de equipamento no Contratual.")
    if card["desfecho"]:
        raise DadoInvalido("Este card já foi finalizado.")
    return card


def chamado_da_venda(card_id: int) -> tuple[dict, dict]:
    """O chamado "Compra de equipamento" da Operação e o card de compra de origem."""
    card = _card(card_id)
    if not card:
        raise DadoInvalido("Este card não existe.")
    if (card["codigo_tela"] != pipeline.ABA_DA_OPERACAO
            or card["titulo"] != TITULO_DO_CHAMADO or not card["origem_card_id"]):
        raise DadoInvalido(
            "\"Gerar Venda\" é do chamado de Compra de equipamento na Operação.")
    if card["desfecho"]:
        raise DadoInvalido("Este chamado já foi finalizado.")
    origem = _card(card["origem_card_id"])
    if not origem or origem["slug"] != SLUG_DA_COMPRA or not origem["solicitacao_id"]:
        raise DadoInvalido("Não achei o pedido de compra de origem deste chamado.")
    return card, origem


def _pdf_da_solicitacao(solicitacao_id: int) -> dict | None:
    return banco.um(
        """SELECT id, nome_original, caminho, bytes FROM formulario_arquivo
            WHERE solicitacao_id = %s AND campo = %s
            ORDER BY id DESC LIMIT 1""", (int(solicitacao_id), CAMPO_DO_PDF))


def _e_pdf(nome: str, dados: bytes) -> bool:
    return (nome or "").lower().endswith(".pdf") and dados[:5] == b"%PDF-"


# ── 1. Contratual: "Venda lançada" ────────────────────────────────────────
def venda_lancada(card_id: int, nome: str, dados: bytes, mime: str | None,
                  usuario: dict) -> dict:
    """Guarda o PDF na solicitação, finaliza o card e abre o chamado na Operação."""
    card = card_da_compra(card_id)
    if not dados:
        raise DadoInvalido("Anexe o PDF da venda emitido no Harmonit.")
    if len(dados) > TETO_DO_PDF:
        raise DadoInvalido(
            f"O PDF passa de {TETO_DO_PDF // (1024 * 1024)} MB.")
    if not _e_pdf(nome, dados):
        raise DadoInvalido("O arquivo da venda tem de ser um PDF.")

    aba_op = pipeline.aba_por_codigo(pipeline.ABA_DA_OPERACAO)
    chamados = pipeline.etapa_dos_chamados()
    if not aba_op or not chamados:
        raise DadoInvalido("A coluna Chamados da Operação não existe.")

    guardado = formularios.guardar_arquivo(nome, dados)
    sid = card["solicitacao_id"]
    with banco.cursor() as cur:
        cur.execute(
            """INSERT INTO formulario_arquivo
                   (solicitacao_id, campo, nome_original, caminho, bytes, mime)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
            (sid, CAMPO_DO_PDF, guardado["nome_original"], guardado["caminho"],
             guardado["bytes"], mime or "application/pdf"))
        anexo_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO os_observacao (solicitacao_id, texto, atendente_id) "
            "VALUES (%s, %s, %s)",
            (sid, f"[sistema] Venda lançada por {usuario.get('nome') or '?'}: "
                  f"PDF da venda anexado ({guardado['nome_original']}).",
             usuario.get("id")))

    fim = pipeline.finalizar(card["id"], "resolvido", atendente_id=usuario.get("id"))

    ja = banco.um(
        "SELECT id FROM pipeline_card WHERE origem_card_id = %s AND titulo = %s",
        (card["id"], TITULO_DO_CHAMADO))
    if ja:
        chamado_id = ja["id"]
    else:
        chamado_id = pipeline.criar(
            aba_op["id"], chamados["id"], solicitacao_id=None,
            cliente_id=card["cliente_id"], atendente_id=usuario.get("id"),
            titulo=TITULO_DO_CHAMADO, origem_card_id=card["id"])["id"]
    log.info("venda lançada: card %s (anexo %s) gerou o chamado %s por %s",
             card["id"], anexo_id, chamado_id, usuario.get("id"))
    return {"ok": True, "anexo_id": anexo_id, "andou_para": fim.get("andou_para"),
            "chamado_id": chamado_id}


# ── 2. Operação: "Gerar Venda" ────────────────────────────────────────────
def _multipart(nome: str, dados: bytes) -> tuple[bytes, str]:
    fronteira = "movizap" + uuid.uuid4().hex
    nome_seguro = (nome or "venda.pdf").replace('"', "")
    corpo = (f"--{fronteira}\r\n"
             f'Content-Disposition: form-data; name="arquivo"; filename="{nome_seguro}"\r\n'
             "Content-Type: application/pdf\r\n\r\n").encode() + dados + \
            f"\r\n--{fronteira}--\r\n".encode()
    return corpo, f"multipart/form-data; boundary={fronteira}"


def _pedido_do_formulario(solicitacao_id: int) -> list[dict]:
    d = formularios.uma(solicitacao_id) or {}
    return [{"rotulo": r.get("rotulo"), "valor": r.get("valor")}
            for r in (d.get("respostas") or [])]


def ler(card_id: int, usuario: dict) -> dict:
    """Passos 1 e 2: o FPSL lê o PDF da venda e confere o cliente pelo documento."""
    _card_op, origem = chamado_da_venda(card_id)
    pdf = _pdf_da_solicitacao(origem["solicitacao_id"])
    if not pdf:
        raise DadoInvalido("O pedido não tem o PDF da venda. Ele entra pelo "
                           "\"Venda lançada\" do Contratual.")
    try:
        with open(pdf["caminho"], "rb") as f:
            dados = f.read()
    except OSError:
        raise DadoInvalido("O PDF da venda não está mais no disco.")

    corpo, tipo = _multipart(pdf["nome_original"], dados)
    r = _fpsl(usuario, "POST", "extrair", f"perfil={PERFIL}", corpo, tipo)
    if r.status_code != 200:
        raise DadoInvalido(_recusa_do_fpsl(r, "O FPSL não leu o PDF da venda"))
    venda = _json_da(r)

    cliente = None
    documento = "".join(c for c in str(venda.get("cliente_documento") or "") if c.isalnum())
    if documento:
        rc = _fpsl(usuario, "GET", "cliente", f"documento={documento}", b"", None)
        cliente = _json_da(rc) if rc.status_code == 200 else {
            "recado": _recusa_do_fpsl(rc, "Não consegui conferir o cliente")}
    return {"pdf": {"id": pdf["id"], "nome": pdf["nome_original"]},
            "venda": {"numero": venda.get("termo"), "data": venda.get("data"),
                      "item": venda.get("item"), "produto": venda.get("produto"),
                      "cliente_documento": documento or None,
                      "avisos": venda.get("avisos") or []},
            "cliente": cliente,
            "pedido": _pedido_do_formulario(origem["solicitacao_id"])}


def _corpo(card: dict, origem: dict, escolha: dict, confirmar: bool) -> bytes:
    """O `MontarInput` do FPSL para o perfil venda (sem placas, um item)."""
    try:
        cliente_id = int(escolha.get("cliente_id"))
        produto = int(escolha.get("produto_servico_id"))
    except (TypeError, ValueError):
        raise DadoInvalido("Falta o cliente no Harmonit ou o produto da venda.")
    numero = str(escolha.get("numero") or "").strip()
    if not numero:
        raise DadoInvalido("Falta o número da venda, que sai do PDF.")
    item = escolha.get("item") or {}
    return json.dumps({
        "perfil": PERFIL, "cliente_id": cliente_id, "termo": numero,
        "produto_servico_id": produto, "placas": [],
        "itens": [{"descricao": str(item.get("descricao") or ""),
                   "quantidade": str(item.get("quantidade") or "")}],
        "observacao": (f"Compra de equipamento: chamado #{card['id']}, pedido "
                       f"nº {origem['solicitacao_id']} do formulário."),
        "confirmar": bool(confirmar),
    }, ensure_ascii=False).encode()


def previa(card_id: int, usuario: dict, escolha: dict) -> dict:
    """Passo 3, sem gravar: o que o FPSL vai escrever."""
    card, origem = chamado_da_venda(card_id)
    r = _fpsl(usuario, "POST", "os/previa", "", _corpo(card, origem, escolha, False),
              "application/json")
    if r.status_code != 200:
        raise DadoInvalido(_recusa_do_fpsl(r, "O FPSL recusou a prévia da venda"))
    return _json_da(r)


def gerar(card_id: int, usuario: dict, escolha: dict) -> dict:
    """Passos 3 e 4: grava a OS no FPSL e, se ela nasceu, abre o card do Financeiro.

    🚨 O "Virou OS" e o card do Financeiro só existem com OS NASCIDA. Se o FPSL
    recusar, o chamado fica como estava e a recusa volta por extenso.
    """
    card, origem = chamado_da_venda(card_id)
    r = _fpsl(usuario, "POST", "os/gerar", "", _corpo(card, origem, escolha, True),
              "application/json")
    if r.status_code != 200:
        raise DadoInvalido(_recusa_do_fpsl(r, "O FPSL não gerou a OS de venda"))
    d = _json_da(r)
    nascidas = [c for c in (d.get("criadas") or []) if c.get("ok") and c.get("numero_ordem")]
    d["os_geradas"] = [c["numero_ordem"] for c in nascidas]
    d["chamado_finalizado"] = False
    d["card_financeiro"] = None
    if not nascidas:
        return d

    numeros = ", ".join(f"nº {n}" for n in d["os_geradas"])
    try:
        pipeline.finalizar(card["id"], "virou_os", atendente_id=usuario.get("id"))
        d["chamado_finalizado"] = True
    except Exception:  # noqa: BLE001 -- a OS já nasceu; o chamado se resolve à mão
        log.exception("chamado %s: OS de venda %s nasceu e o finalizar falhou",
                      card["id"], numeros)

    try:
        d["card_financeiro"] = abrir_no_financeiro(origem, usuario)
    except Exception:  # noqa: BLE001 -- dito na resposta, nunca calado
        log.exception("chamado %s: OS de venda %s nasceu e o card do Financeiro falhou",
                      card["id"], numeros)

    # As observações do pedido e o log de origem vão para a OS, como no "Gerar OS".
    from . import chamado_gera_os
    try:
        chamado_gera_os.levar_ao_nascer(
            {"id": card["id"], "solicitacao_id": origem["solicitacao_id"]},
            d["os_geradas"], usuario)
    except Exception:  # noqa: BLE001
        log.exception("chamado %s: observações não levadas à OS %s", card["id"], numeros)
    banco.executar(
        "INSERT INTO os_observacao (solicitacao_id, texto, atendente_id) VALUES (%s, %s, %s)",
        (origem["solicitacao_id"],
         f"{chamado_gera_os.MARCA_DA_GERADA} {numeros} (Venda de equipamento).",
         usuario.get("id")))
    log.info("chamado %s gerou a OS de venda %s por %s", card["id"], numeros,
             usuario.get("nome"))
    return d


def abrir_no_financeiro(origem: dict, usuario: dict) -> int:
    """O card "Venda de Equipamento" na "Nova solicitação" do Financeiro. Idempotente."""
    ja = banco.um(
        "SELECT id FROM pipeline_card WHERE origem_card_id = %s AND titulo = %s",
        (origem["id"], TITULO_DO_FINANCEIRO))
    if ja:
        return ja["id"]
    aba = pipeline.aba_por_codigo(ABA_DO_FINANCEIRO)
    etapa = pipeline._etapa_por_titulo(aba["id"], ETAPA_DO_FINANCEIRO) if aba else None
    if not etapa:
        raise DadoInvalido("A Nova solicitação do Financeiro não existe.")
    return pipeline.criar(aba["id"], etapa["id"], solicitacao_id=None,
                          cliente_id=origem["cliente_id"],
                          atendente_id=usuario.get("id"),
                          titulo=TITULO_DO_FINANCEIRO,
                          origem_card_id=origem["id"])["id"]
