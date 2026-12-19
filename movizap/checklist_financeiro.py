"""O CARD DO FINANCEIRO (18/12): o assunto, o prazo do aviso, as situações e o
checklist por tipo de card.

🔵 Dele (lista de 17/12, item 30 c e e):
  · *"cards com o assunto (OS · TERMO · tipo)"*;
  · *"'Aguardando Aviso Prévio', com o prazo do aviso no card fechado como no
    card da OP"*;
  · *"as situações Datascope, Oficina e WESO no card"*;
  · *"checklist por TIPO de card do Financeiro (Checklist de processos.docx, 4
    tipos), editável nas Configurações, aba de checklists"*.

🚨 DE ONDE VEM CADA DADO (medido em 18/12, nada inventado):
  · termo, tipo e previsão: `os_por_situacao(so_abertas=False)` da ponte. A OS
    financeira já nasce "Finalizado" no Harmonit, e a leitura com
    `so_abertas=True` (a do semear) não a traz: 6 dos 8 cards abertos chegavam
    sem termo. A leitura completa custa 0,1 s (é o retrato do FPSL);
  · OS do mesmo termo: a mesma lista, agrupada pelo `termo`;
  · prazo do aviso: a `data_previsao` da OS do mesmo termo que está em 15797
    (Rescisão Aguardando Aviso Prévio) -- é a data que o card da OP dessa OS
    mostra, e a que o FPSL empurra no aviso cumprido;
  · Oficina: `n_oficinas` das OS operacionais do termo (não da financeira, que
    nunca tem oficina);
  · DataScope: `datascope_form_state` do quadro de pagamento do FPSL, por OS
    operacional. Só existe para OS que passaram pelo pagamento de técnico (5 de
    80 artefatos com estado em 18/12): sem estado, o card não diz nada;
  · WESO: `conferir_placas` (a placa está na WESO, que é "rastreador
    instalado"). As placas são as das OS do termo.

⚠️ O TIPO DO CARD ("Tipo por título", no docx) é dedução por palavras e
problema, editável na aba Checklist de Cards; o card aberto deixa escolher à
mão, e a escolha vale sobre a dedução.
"""
import json
import logging
import unicodedata
from datetime import datetime

from . import banco
from .operacao import DadoInvalido

log = logging.getLogger("movizap.checklist_financeiro")

ABA = "PNL_1.4"
SITUACAO_AVISO = 15797
FORMAS = ("marcar", "escolha", "texto")
TETO_DO_TEXTO = 2000


# ----------------------------------------------------------------------------
# Utilidades puras (testadas sem banco)
# ----------------------------------------------------------------------------
def normal(texto) -> str:
    """Maiúscula e sem acento: a comparação das palavras do tipo."""
    s = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").upper()


def iso_da_data(bruto) -> str | None:
    """`09/03/2027 08:00:00` -> `2027-03-09T08:00:00-03:00`.

    ⚠️ COM o fuso: `new Date("2027-03-09")` é meia-noite UTC e no Brasil vira
    o dia 08 -- a tela mostraria o prazo um dia antes.
    """
    texto = str(bruto or "").strip()
    for formato in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            d = datetime.strptime(texto, formato)
            return d.strftime("%Y-%m-%dT%H:%M:%S") + "-03:00"
        except ValueError:
            continue
    return None


def curto(titulo: str | None) -> str | None:
    """`Rescisão imediata / Aviso prévio` -> `Rescisão imediata`."""
    if not titulo:
        return None
    for sep in (" / ", " – ", " - "):
        if sep in titulo:
            return titulo.split(sep)[0].strip()
    return titulo.strip()


def classificar(textos, problemas, lista_tipos) -> dict | None:
    """O primeiro tipo ATIVO (pela `ordem`) cujo problema ou palavra aparece.

    🚨 Problema primeiro dentro do tipo: o ressarcimento (7524) é medido, a
    palavra é dedução.
    """
    alvo = " | ".join(normal(t) for t in (textos or []) if t)
    probs = {int(p) for p in (problemas or []) if p not in (None, "")}
    for t in sorted(lista_tipos or [], key=lambda x: (x.get("ordem") or 0)):
        if not t.get("ativo", True):
            continue
        if probs & {int(p) for p in (t.get("problemas") or [])}:
            return t
        for palavra in t.get("palavras") or []:
            if palavra and normal(palavra) in alvo:
                return t
    return None


def _placas_de(o: dict) -> list[str]:
    saida = []
    for p in (o or {}).get("placas") or []:
        placa = p.get("placa") if isinstance(p, dict) else p
        if placa and str(placa).strip():
            saida.append(str(placa).strip().upper())
    return saida


def relacionadas(numero_os, termo, por_termo: dict) -> list[dict]:
    """As OS do MESMO termo, menos a do próprio card."""
    if not termo:
        return []
    return [o for o in por_termo.get(str(termo), [])
            if o.get("numero_os") != numero_os]


def extras(card: dict, da_os: dict | None, por_termo: dict,
           ds_por_os: dict, weso: dict, lista_tipos: list) -> dict:
    """Os campos novos do card do Financeiro. Puro: tudo chega pronto.

    Devolve só as chaves que têm dado -- chave ausente é o card de antes.
    """
    da_os = da_os or {}
    numero = card.get("numero_os")
    termo = da_os.get("termo") or card.get("termo")
    rel = relacionadas(numero, termo, por_termo)
    operacionais = [o for o in rel if normal(o.get("tipo_nome")) != "CONTRATO"]
    saida: dict = {}
    if termo and not card.get("termo"):
        saida["termo"] = str(termo)

    # O prazo do aviso: a previsão da OS do termo que está em 15797.
    prazos = [iso_da_data(o.get("data_previsao")) for o in rel
              if o.get("situacao_id") == SITUACAO_AVISO]
    prazos = sorted(p for p in prazos if p)
    if prazos:
        saida["aviso_ate"] = prazos[0]

    if operacionais:
        com = [o for o in operacionais if (o.get("n_oficinas") or 0) > 0]
        saida["oficina"] = {
            "com": len(com), "total": len(operacionais),
            "os": [{"numero_os": o.get("numero_os"),
                    "oficinas": o.get("n_oficinas") or 0,
                    "tipo": o.get("tipo_nome")} for o in operacionais]}
        estados = [(o.get("numero_os"), ds_por_os.get(o.get("numero_os")))
                   for o in operacionais if ds_por_os.get(o.get("numero_os"))]
        if estados:
            saida["datascope"] = {
                "estados": sorted({e for _, e in estados}),
                "os": [{"numero_os": n, "estado": e} for n, e in estados]}

    placas = []
    for o in [da_os] + rel:
        for p in _placas_de(o):
            if p not in placas:
                placas.append(p)
    conhecidas = [p for p in placas if p in weso]
    if conhecidas:
        saida["weso"] = {
            "ativas": sum(1 for p in conhecidas if weso[p].get("ativa")),
            "total": len(conhecidas),
            "placas": [{"placa": p, "ativa": bool(weso[p].get("ativa"))}
                       for p in conhecidas]}

    textos = [card.get("titulo"), card.get("formulario"),
              da_os.get("tipo_nome")] + [o.get("tipo_nome") for o in rel]
    problemas = [da_os.get("problema")] + [o.get("problema") for o in rel]
    tipo = classificar(textos, problemas, lista_tipos)
    if tipo:
        saida["tipo_deduzido"] = tipo["chave"]
    return saida


# ----------------------------------------------------------------------------
# O catálogo (migração 164)
# ----------------------------------------------------------------------------
def tipos(incluir_inativos: bool = False) -> list[dict]:
    sql = ("SELECT chave, titulo, palavras, problemas, nota, ordem, ativo "
           "FROM checklist_fin_tipo")
    if not incluir_inativos:
        sql += " WHERE ativo"
    return banco.varios(sql + " ORDER BY ordem, chave")


def itens(tipo_chave: str | None = None,
          incluir_inativos: bool = False) -> list[dict]:
    sql = ["SELECT id, tipo_chave, texto, forma, opcoes, ordem, ativo "
           "FROM checklist_fin_item WHERE 1 = 1"]
    p: list = []
    if tipo_chave:
        sql.append("AND tipo_chave = %s")
        p.append(tipo_chave)
    if not incluir_inativos:
        sql.append("AND ativo")
    sql.append("ORDER BY tipo_chave, ordem, id")
    return banco.varios(" ".join(sql), tuple(p))


def config() -> dict:
    """A aba de configuração: os tipos com os itens, desativados inclusive."""
    por_tipo: dict = {}
    for i in itens(incluir_inativos=True):
        por_tipo.setdefault(i["tipo_chave"], []).append(i)
    return {"tipos": [{**t, "itens": por_tipo.get(t["chave"], [])}
                      for t in tipos(incluir_inativos=True)],
            "formas": list(FORMAS)}


def salvar_tipo(chave: str, titulo: str, palavras, problemas,
                nota: str | None, ativo: bool) -> dict:
    titulo = str(titulo or "").strip()
    if not titulo:
        raise DadoInvalido("O tipo precisa de um título.")
    limpas = [str(x).strip() for x in (palavras or []) if str(x).strip()]
    try:
        probs = [int(x) for x in (problemas or []) if str(x).strip()]
    except (TypeError, ValueError):
        raise DadoInvalido("Problema é o número do problema no Harmonit.")
    linha = banco.um(
        """UPDATE checklist_fin_tipo
              SET titulo = %s, palavras = %s, problemas = %s, nota = %s,
                  ativo = %s, atualizado_em = now()
            WHERE chave = %s RETURNING chave""",
        (titulo, limpas, probs, (nota or "").strip() or None, bool(ativo),
         chave))
    if not linha:
        raise DadoInvalido("Este tipo não existe.")
    return {"ok": True, "chave": chave}


def _opcoes_limpas(forma: str, opcoes) -> list[str]:
    limpas = [str(x).strip() for x in (opcoes or []) if str(x).strip()]
    if forma == "escolha" and len(limpas) < 2:
        raise DadoInvalido("Item de escolha precisa de pelo menos duas opções.")
    return limpas if forma == "escolha" else []


def criar_item(tipo_chave: str, texto: str, forma: str = "marcar",
               opcoes=None) -> dict:
    texto = str(texto or "").strip()
    if not texto:
        raise DadoInvalido("O item precisa de texto.")
    if forma not in FORMAS:
        raise DadoInvalido("Forma de item desconhecida.")
    if not banco.um("SELECT 1 FROM checklist_fin_tipo WHERE chave = %s",
                    (tipo_chave,)):
        raise DadoInvalido("Este tipo não existe.")
    limpas = _opcoes_limpas(forma, opcoes)
    linha = banco.um(
        """INSERT INTO checklist_fin_item (tipo_chave, texto, forma, opcoes, ordem)
           VALUES (%s, %s, %s, %s::jsonb,
                   (SELECT COALESCE(max(ordem), 0) + 1 FROM checklist_fin_item
                     WHERE tipo_chave = %s))
        RETURNING id""",
        (tipo_chave, texto, forma, json.dumps(limpas, ensure_ascii=False),
         tipo_chave))
    return {"ok": True, "id": linha["id"]}


def salvar_item(item_id: int, texto: str, opcoes, ordem: int | None,
                ativo: bool) -> dict:
    atual = banco.um("SELECT id, forma, ordem FROM checklist_fin_item WHERE id = %s",
                     (int(item_id),))
    if not atual:
        raise DadoInvalido("Este item não existe.")
    texto = str(texto or "").strip()
    if not texto:
        raise DadoInvalido("O item precisa de texto.")
    limpas = _opcoes_limpas(atual["forma"], opcoes)
    banco.executar(
        """UPDATE checklist_fin_item SET texto = %s, opcoes = %s::jsonb,
                  ordem = %s, ativo = %s WHERE id = %s""",
        (texto, json.dumps(limpas, ensure_ascii=False),
         int(ordem) if ordem is not None else atual["ordem"], bool(ativo),
         int(item_id)))
    return {"ok": True, "id": int(item_id)}


# ----------------------------------------------------------------------------
# O card
# ----------------------------------------------------------------------------
def tipo_a_mao(card_ids) -> dict:
    ids = [int(x) for x in card_ids or []]
    if not ids:
        return {}
    return {r["card_id"]: r["tipo_chave"] for r in banco.varios(
        "SELECT card_id, tipo_chave FROM checklist_fin_card WHERE card_id = ANY(%s)",
        (ids,))}


def contagens(tipo_por_card: dict) -> dict:
    """`{card_id: {feitos, total}}` numa consulta só (itens ATIVOS do tipo)."""
    if not tipo_por_card:
        return {}
    totais: dict = {}
    for i in itens():
        totais.setdefault(i["tipo_chave"], set()).add(i["id"])
    feitos: dict = {}
    for r in banco.varios(
            "SELECT card_id, item_id FROM checklist_fin_marca "
            "WHERE feito AND card_id = ANY(%s)", (list(tipo_por_card),)):
        feitos.setdefault(r["card_id"], set()).add(r["item_id"])
    saida = {}
    for card_id, chave in tipo_por_card.items():
        doTipo = totais.get(chave) or set()
        if doTipo:
            saida[card_id] = {"feitos": len(doTipo & feitos.get(card_id, set())),
                              "total": len(doTipo)}
    return saida


def _ler_weso(placas: list[str]) -> dict:
    from . import fpsl_ponte
    saida: dict = {}
    for i in range(0, len(placas), 50):
        lote = placas[i:i + 50]
        resposta = fpsl_ponte.conferir_placas(lote) or {}
        for p in lote:
            if p in resposta:
                saida[p] = resposta[p]
    return saida


def _ler_datascope() -> dict:
    from . import fpsl_ponte
    q = fpsl_ponte._pagamento_get("/quadro")
    saida: dict = {}
    for col in q.get("colunas") or []:
        for card in col.get("cards") or []:
            for a in card.get("artefatos") or []:
                if a.get("numero_os") and a.get("datascope_form_state"):
                    saida[a["numero_os"]] = a["datascope_form_state"]
    return saida


def _por_termo(todas: list[dict]) -> dict:
    por: dict = {}
    for o in todas or []:
        if o.get("termo"):
            por.setdefault(str(o["termo"]), []).append(o)
    return por


def enriquecer(cards: list[dict], todas: list[dict]) -> None:
    """Põe nos cards do Financeiro o assunto, o prazo, as situações e o
    checklist. Muda os dicionários no lugar.

    🚨 CADA FONTE NUM `try` PRÓPRIO: ponte, WESO, DataScope e banco caem
    sozinhos, e o card fica como era antes -- nunca quadro vazio.
    """
    por_os = {o.get("numero_os"): o for o in todas or [] if o.get("numero_os")}
    por_termo = _por_termo(todas)
    try:
        lista_tipos = tipos()
    except Exception as e:  # noqa: BLE001 -- antes da migração 164
        log.warning("checklist do Financeiro sem tipos: %s", e)
        lista_tipos = []
    placas: list[str] = []
    for c in cards:
        termo = (por_os.get(c.get("numero_os")) or {}).get("termo") or c.get("termo")
        for o in [por_os.get(c.get("numero_os")) or {}] + relacionadas(
                c.get("numero_os"), termo, por_termo):
            for p in _placas_de(o):
                if p not in placas:
                    placas.append(p)
    try:
        weso = _ler_weso(placas) if placas else {}
    except Exception as e:  # noqa: BLE001
        log.warning("WESO nao respondeu para o Financeiro: %s", e)
        weso = {}
    try:
        ds = _ler_datascope()
    except Exception as e:  # noqa: BLE001
        log.warning("DataScope (quadro de pagamento) nao respondeu: %s", e)
        ds = {}

    for c in cards:
        c.update(extras(c, por_os.get(c.get("numero_os")), por_termo, ds,
                        weso, lista_tipos))
    try:
        a_mao = tipo_a_mao([c["id"] for c in cards])
    except Exception as e:  # noqa: BLE001
        log.warning("checklist do Financeiro sem tipo a mao: %s", e)
        a_mao = {}
    titulos = {t["chave"]: t["titulo"] for t in lista_tipos}
    tipo_por_card = {}
    for c in cards:
        chave = a_mao.get(c["id"]) or c.get("tipo_deduzido")
        if chave and chave in titulos:
            c["tipo_card"] = chave
            c["tipo_card_titulo"] = titulos[chave]
            tipo_por_card[c["id"]] = chave
        c["assunto_tipo"] = curto(c.get("tipo_card_titulo")) or c.get("tipo_nome")
    try:
        for card_id, cont in contagens(tipo_por_card).items():
            card = next(x for x in cards if x["id"] == card_id)
            card["checklist"] = cont
    except Exception as e:  # noqa: BLE001
        log.warning("checklist do Financeiro sem contagem: %s", e)


def _card(card_id: int) -> dict:
    c = banco.um(
        """SELECT c.id, c.numero_os, c.titulo, c.termo, c.desfecho,
                  f.titulo AS formulario
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
             LEFT JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
             LEFT JOIN formulario f ON f.id = s.formulario_id
            WHERE c.id = %s AND a.codigo_tela = %s""", (int(card_id), ABA))
    if not c:
        raise DadoInvalido("Este card não é do Financeiro.")
    return c


def checklist_do_card(card_id: int, todas: list[dict] | None = None) -> dict:
    """O checklist do card aberto: o tipo (deduzido ou à mão) e os itens."""
    c = _card(card_id)
    if todas is None:
        from . import fpsl_ponte, paineis
        try:
            todas = fpsl_ponte.os_por_situacao(
                paineis.data_matriz(), so_abertas=False).get("os") or []
        except Exception as e:  # noqa: BLE001
            log.warning("ponte nao respondeu ao checklist do card %s: %s", card_id, e)
            todas = []
    por_os = {o.get("numero_os"): o for o in todas if o.get("numero_os")}
    lista_tipos = tipos()
    ext = extras(c, por_os.get(c.get("numero_os")), _por_termo(todas), {}, {},
                 lista_tipos)
    a_mao = tipo_a_mao([c["id"]]).get(c["id"])
    chave = a_mao or ext.get("tipo_deduzido")
    tipo = next((t for t in lista_tipos if t["chave"] == chave), None)
    marcas = {r["item_id"]: r for r in banco.varios(
        """SELECT m.item_id, m.feito, m.valor, m.em, a.nome AS por_nome
             FROM checklist_fin_marca m LEFT JOIN atendente a ON a.id = m.por
            WHERE m.card_id = %s""", (c["id"],))}
    lista = []
    for i in (itens(tipo["chave"]) if tipo else []):
        m = marcas.get(i["id"]) or {}
        lista.append({**i, "feito": bool(m.get("feito")), "valor": m.get("valor"),
                      "por_nome": m.get("por_nome"), "em": m.get("em")})
    return {
        "card_id": c["id"],
        "tipo": ({"chave": tipo["chave"], "titulo": tipo["titulo"],
                  "nota": tipo.get("nota")} if tipo else None),
        "a_mao": bool(a_mao),
        "deduzido": ext.get("tipo_deduzido"),
        "tipos": [{"chave": t["chave"], "titulo": t["titulo"]} for t in lista_tipos],
        "itens": lista,
        "feitos": sum(1 for x in lista if x["feito"]),
        "total": len(lista),
        "finalizado": bool(c.get("desfecho")),
    }


def escolher_tipo(card_id: int, tipo_chave: str | None,
                  atendente_id: int | None) -> dict:
    """Tipo à mão; `None` volta à dedução."""
    c = _card(card_id)
    if c.get("desfecho"):
        raise DadoInvalido("Card finalizado: reabra para mudar o checklist.")
    if tipo_chave is None:
        banco.executar("DELETE FROM checklist_fin_card WHERE card_id = %s", (c["id"],))
        return {"ok": True, "tipo": None}
    if not banco.um("SELECT 1 FROM checklist_fin_tipo WHERE chave = %s AND ativo",
                    (tipo_chave,)):
        raise DadoInvalido("Este tipo não existe ou está desligado.")
    banco.executar(
        """INSERT INTO checklist_fin_card (card_id, tipo_chave, por, em)
           VALUES (%s, %s, %s, now())
           ON CONFLICT (card_id) DO UPDATE
              SET tipo_chave = EXCLUDED.tipo_chave, por = EXCLUDED.por, em = now()""",
        (c["id"], tipo_chave, atendente_id))
    return {"ok": True, "tipo": tipo_chave}


def marcar(card_id: int, item_id: int, feito: bool | None, valor: str | None,
           atendente_id: int | None) -> dict:
    """Marca um item no card. Escolha e texto contam como feitos com valor."""
    c = _card(card_id)
    if c.get("desfecho"):
        raise DadoInvalido("Card finalizado: reabra para mudar o checklist.")
    item = banco.um("SELECT id, forma, opcoes, ativo FROM checklist_fin_item WHERE id = %s",
                    (int(item_id),))
    if not item or not item["ativo"]:
        raise DadoInvalido("Este item não existe ou está desligado.")
    if item["forma"] == "marcar":
        valor_limpo, feito_final = None, bool(feito)
    else:
        valor_limpo = str(valor or "").strip()[:TETO_DO_TEXTO] or None
        if (item["forma"] == "escolha" and valor_limpo
                and valor_limpo not in (item["opcoes"] or [])):
            raise DadoInvalido("Esta opção não é do item.")
        feito_final = bool(valor_limpo)
    banco.executar(
        """INSERT INTO checklist_fin_marca (card_id, item_id, feito, valor, por, em)
           VALUES (%s, %s, %s, %s, %s, now())
           ON CONFLICT (card_id, item_id) DO UPDATE
              SET feito = EXCLUDED.feito, valor = EXCLUDED.valor,
                  por = EXCLUDED.por, em = now()""",
        (c["id"], int(item_id), feito_final, valor_limpo, atendente_id))
    return {"ok": True, "feito": feito_final, "valor": valor_limpo}
