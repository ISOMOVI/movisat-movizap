"""Compras: do card do painel até o gasto do Financeiro e o saldo do estoque (15/12/2026, migração 151).

🔵 Dele, 15/12: *"para a coluna de comprado e botão final de vincular a compra
a qual item do inventário, adicionar comprovante e depois entra como gasto no
financeiro e entra no estoque de compras como registro e por fim como saldo"*.

O caminho:
  1. o card está na coluna "Comprado" do painel Compras (PNL_1.7);
  2. "Registrar compra" grava a COMPRA (item do inventário ou "sem item",
     quantidade, valor, fornecedor, data e o COMPROVANTE, obrigatório);
  3. o GASTO é lançado no Financeiro (FPSL, pela MESMA rota da tela Gastos);
  4. "Receber", na tela Estoque › Compras, dá a entrada no saldo do item.

🚨 O GASTO PODE FALHAR E A COMPRA FICA. A compra é gravada antes de falar com o
FPSL; se o lançamento não sair, `gasto_erro` guarda a frase e a tela oferece
"Tentar o gasto de novo". NUNCA se diz "lançado" sem o número do gasto (o caso
do `ok` de 10/12: aviso que dizia "enviado" sem ter enviado).

🚨 A REGRA DO GASTO NÃO É COPIADA: categoria, centro de custo e a conversão do
valor são do FPSL. Daqui vai o valor em reais escrito ("1234,56"), como a tela
Gastos manda, e as listas vêm de `gastos/categorias`.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import pathlib
import uuid

import psycopg

from . import banco, ponte_painel_fpsl
from . import estoque_inventario as inv

log = logging.getLogger("movizap.estoque_compras")

ABA = "PNL_1.7"
ETAPA = "comprado"
PASTA = pathlib.Path("/home/claude/movizap_compra_comprovantes")
TETO = 75 * 1024 * 1024
TEXTO_MAX = 200


class Recusa(ValueError):
    """Recusa de regra: 400, com a frase."""


class Conflito(ValueError):
    """Já foi feito e não se repete: 409."""


class FinanceiroForaDoAr(RuntimeError):
    """O FPSL não respondeu ao pedir as listas do gasto: 502."""


# ── a borda (o teste troca SÓ isto) ───────────────────────────────────────
def _fpsl(usuario: dict, metodo: str, caminho: str, corpo: dict | None = None):
    return ponte_painel_fpsl.repassar(
        usuario, metodo, caminho, "",
        json.dumps(corpo).encode() if corpo is not None else b"",
        "application/json" if corpo is not None else None)


def opcoes_do_gasto(usuario: dict) -> dict:
    try:
        r = _fpsl(usuario, "GET", "gastos/categorias")
        if r.status_code != 200:
            raise FinanceiroForaDoAr("O Financeiro não devolveu as categorias do gasto.")
        d = r.json() or {}
    except FinanceiroForaDoAr:
        raise
    except Exception as e:  # noqa: BLE001 -- rede, JSON
        raise FinanceiroForaDoAr("Não foi possível falar com o Financeiro.") from e
    return {"categorias": d.get("categorias") or [], "centros_custo": d.get("centros_custo") or [],
            "formas_pagamento": d.get("formas_pagamento") or []}


# ── leitura ───────────────────────────────────────────────────────────────
_COMPRA = """c.id, c.card_id, c.solicitacao_id, c.item_id, c.descricao, c.fornecedor, c.quantidade,
             c.valor_total_centavos, c.data, c.categoria, c.centro_custo, c.forma_pagamento,
             c.comprovante_nome, c.comprovante_bytes, c.gasto_id, c.gasto_erro, c.gasto_tentado_em,
             c.recebida_em, c.recebida_estado, rp.nome AS recebida_por_nome,
             c.anulada_em, c.anulada_motivo, c.criado_em, cp.nome AS criado_por_nome,
             k.codigo AS item_codigo, k.nome AS item_nome, k.unidade AS item_unidade"""
_DE = """FROM estoque_compra c
         LEFT JOIN estoque_item i ON i.id = c.item_id
         LEFT JOIN catalogo_item k ON k.id = i.catalogo_id
         LEFT JOIN atendente cp ON cp.id = c.criado_por
         LEFT JOIN atendente rp ON rp.id = c.recebida_por"""


def _situacao(c: dict) -> str:
    if c["anulada_em"]:
        return "anulada"
    if c["recebida_em"]:
        return "recebida"
    return "sem_item" if c["item_id"] is None else "a_receber"


def _compra(c: dict | None) -> dict | None:
    if c is None:
        return None
    c["situacao"] = _situacao(c)
    c["data"] = c["data"].isoformat() if hasattr(c["data"], "isoformat") else c["data"]
    return c


def obter(compra_id: int) -> dict | None:
    return _compra(banco.um(f"SELECT {_COMPRA} {_DE} WHERE c.id = %s", (int(compra_id),)))


def listar(incluir_anuladas: bool = False) -> list[dict]:
    onde = "" if incluir_anuladas else "WHERE c.anulada_em IS NULL"
    return [_compra(c) for c in banco.varios(f"SELECT {_COMPRA} {_DE} {onde} ORDER BY c.id DESC")]


def do_card(card_id: int) -> dict | None:
    return _compra(banco.um(
        f"SELECT {_COMPRA} {_DE} WHERE c.card_id = %s AND c.anulada_em IS NULL", (int(card_id),)))


def comprovante(compra_id: int) -> dict | None:
    return banco.um(
        "SELECT comprovante_nome AS nome, comprovante_caminho AS caminho, comprovante_mime AS mime "
        "FROM estoque_compra WHERE id = %s", (int(compra_id),))


# ── o card ────────────────────────────────────────────────────────────────
def card_de_compra(card_id: int) -> dict:
    """O card, se ele pode registrar compra: do painel Compras e na coluna Comprado."""
    card = banco.um(
        """SELECT c.id, c.solicitacao_id, a.codigo_tela, e.titulo AS etapa
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
             JOIN pipeline_etapa e ON e.id = c.etapa_id
            WHERE c.id = %s""", (int(card_id),))
    if not card:
        raise Recusa("Este card não existe.")
    if card["codigo_tela"] != ABA:
        raise Recusa("Só os cards do painel Compras registram compra.")
    if (card["etapa"] or "").strip().lower() != ETAPA:
        raise Recusa("A compra se registra com o card na coluna Comprado.")
    return card


def dados_para_nova(usuario: dict) -> dict:
    """🆕 16/12: o passo a passo da "Nova compra" direto pelo Estoque (sem card e sem pedido)."""
    return {"card_id": None, "pedido": {}, "compra": None,
            "itens": [{"id": i["id"], "codigo": i["codigo"], "nome": i["nome"], "unidade": i["unidade"],
             "grupo": i["grupo"]} for i in inv.listar() if i["ativo"]],
            "opcoes": opcoes_do_gasto(usuario),
            "estados": [{"estado": e, "rotulo": r} for e, r, _ in inv.ESTADOS]}


def dados_do_card(card_id: int, usuario: dict) -> dict:
    """O que o passo a passo precisa: o que o pedido já diz, a compra (se houver) e as listas do gasto."""
    card = card_de_compra(card_id)
    pedido = {}
    if card.get("solicitacao_id"):
        s = banco.um("SELECT valores FROM formulario_solicitacao WHERE id = %s", (card["solicitacao_id"],))
        v = (s or {}).get("valores") or {}
        pedido = {"justificativa": str(v.get("SUGESTAO") or "").strip(),
                  "valor_estimado": str(v.get("VALOR") or "").strip(),
                  "solicitante": str(v.get("CONTACT_NAME") or "").strip(),
                  # 🆕 16/12: o item que o pedido já escolheu (campo "Item do inventário").
                  "item_codigo": str(v.get("ITEM_DO_INVENTARIO") or "").strip()}
    compra = do_card(card_id)
    # ⚠️ Os itens vêm AQUI, e não de `/api/estoque/inventario`: quem tem o painel Compras pode não ter a
    # tela do Inventário, e o botão do card pediria uma lista que a pessoa não pode ler.
    itens = [] if compra else [{"id": i["id"], "codigo": i["codigo"], "nome": i["nome"], "unidade": i["unidade"],
                                 "grupo": i["grupo"]} for i in inv.listar() if i["ativo"]]
    return {"card_id": card["id"], "pedido": pedido, "compra": compra, "itens": itens,
            "opcoes": None if compra else opcoes_do_gasto(usuario),
            "estados": [{"estado": e, "rotulo": r} for e, r, _ in inv.ESTADOS]}


# ── registrar ─────────────────────────────────────────────────────────────
def _texto(valor, rotulo: str, maximo: int = TEXTO_MAX) -> str:
    texto = " ".join(str(valor or "").split())
    if not texto:
        raise Recusa(f"{rotulo} é obrigatório.")
    if len(texto) > maximo:
        raise Recusa(f"{rotulo} passa de {maximo} caracteres.")
    return texto


def _inteiro(valor, rotulo: str) -> int:
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        raise Recusa(f"{rotulo}: informe um número inteiro maior que zero.") from None
    if n <= 0 or str(valor).strip() != str(n):
        raise Recusa(f"{rotulo}: informe um número inteiro maior que zero.")
    return n


def _data(valor) -> dt.date:
    try:
        d = dt.date.fromisoformat(str(valor or "").strip())
    except ValueError:
        raise Recusa("Data inválida (use AAAA-MM-DD).") from None
    if d > dt.date.today():
        raise Recusa("A data da compra não pode ser no futuro.")
    return d


def reais(centavos: int) -> str:
    """Centavos inteiros -> "1234,56", o formato que a tela Gastos manda ao FPSL."""
    return f"{centavos // 100},{centavos % 100:02d}"


def _guardar_comprovante(nome: str, dados: bytes) -> tuple[str, str]:
    limpo = pathlib.Path(nome or "").name.strip() or "comprovante"
    pasta = PASTA / uuid.uuid4().hex
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / limpo
    destino.write_bytes(dados)
    return limpo, str(destino)


def _observar(solicitacao_id, texto: str, atendente_id) -> None:
    if not solicitacao_id:
        return
    banco.executar(
        "INSERT INTO os_observacao (solicitacao_id, texto, atendente_id) VALUES (%s, %s, %s)",
        (solicitacao_id, texto, atendente_id))


def _gasto_ja_lancado(usuario: dict, compra_id: int) -> tuple[int | None, str | None]:
    """🚨 CHAVE CONTRA GASTO EM DOBRO (16/12, dele: "ok"). Procura no Financeiro o gasto vivo que
    leva a marca desta compra na observação (é o que `lancar_gasto` escreve lá).
    Devolve (número do gasto, None) se achou; (None, None) se conferiu e não há;
    (None, frase) se NÃO deu para conferir -- e aí nada se lança."""
    marca = f"MoviZap · compra #{int(compra_id)}"
    dados = None
    try:
        r = _fpsl(usuario, "GET", "gastos")
        if r.status_code == 200:
            dados = r.json()
    except Exception:  # noqa: BLE001 -- rede, tempo, corpo que não é JSON
        log.exception("compra %s: não deu para conferir o gasto no Financeiro", compra_id)
    if not isinstance(dados, dict) or not isinstance(dados.get("gastos"), list):
        return None, ("Não deu para conferir no Financeiro se o gasto desta compra já existe; "
                      "nada foi lançado. Tente de novo.")
    for g in dados["gastos"]:
        if g.get("anulado") or g.get("anulado_em"):
            continue
        obs = str(g.get("observacao") or "")
        if (obs == marca or obs.startswith(marca + " ")) and g.get("id"):
            return int(g["id"]), None
    return None, None


def lancar_gasto(compra_id: int, usuario: dict) -> dict:
    """Lança o gasto da compra no Financeiro e grava o resultado. Devolve a compra."""
    c = obter(compra_id)
    if c is None:
        raise Recusa("Compra não encontrada.")
    if c["anulada_em"]:
        raise Conflito("Compra anulada não lança gasto.")
    if c["gasto_id"]:
        raise Conflito(f"O gasto desta compra já foi lançado (nº {c['gasto_id']}).")
    corpo = {
        "data": c["data"],
        "descricao": (f"Compra #{c['id']}: " + (f"{c['item_codigo']} " if c["item_codigo"] else "") + c["descricao"])[:300],
        "valor": reais(c["valor_total_centavos"]),
        "categoria": c["categoria"],
        "centro_custo": c["centro_custo"],
        "fornecedor": c["fornecedor"],
        "forma_pagamento": c["forma_pagamento"] or None,
        "observacao": f"MoviZap · compra #{c['id']}" + (f" · card #{c['card_id']}" if c["card_id"] else "")
                      + f" · {c['quantidade']} {c['item_unidade'] or 'un'}",
    }
    gasto_id, erro = None, None
    if c["gasto_tentado_em"]:
        # Já houve tentativa: o gasto pode ter sido gravado lá e a resposta se perdido.
        achado, sem_conferir = _gasto_ja_lancado(usuario, c["id"])
        if achado or sem_conferir:
            banco.executar(
                "UPDATE estoque_compra SET gasto_id = %s, gasto_erro = %s, gasto_tentado_em = now() WHERE id = %s",
                (achado, sem_conferir, int(compra_id)))
            return obter(compra_id)
    try:
        r = _fpsl(usuario, "POST", "gastos", corpo)
        try:
            d = r.json()
        except ValueError:
            d = None
        if r.status_code == 200 and isinstance(d, dict) and d.get("id"):
            gasto_id = int(d["id"])
        else:
            detalhe = d.get("detail") if isinstance(d, dict) else None
            erro = str(detalhe) if detalhe else f"O Financeiro respondeu {r.status_code} sem número de gasto."
    except Exception as e:  # noqa: BLE001 -- rede, tempo
        log.exception("compra %s: o gasto não saiu", compra_id)
        erro = f"Não foi possível falar com o Financeiro ({type(e).__name__})."
    banco.executar(
        "UPDATE estoque_compra SET gasto_id = %s, gasto_erro = %s, gasto_tentado_em = now() WHERE id = %s",
        (gasto_id, erro[:500] if erro else None, int(compra_id)))
    return obter(compra_id)


def registrar(card_id: int, usuario: dict, campos: dict, arquivo_nome: str | None,
              arquivo_dados: bytes | None, arquivo_mime: str | None = None) -> dict:
    if card_id is None:
        # 🆕 16/12 (dele: "ok"): "Nova compra" direto pelo Estoque -- compra sem card.
        card = {"id": None, "solicitacao_id": None}
    else:
        card = card_de_compra(card_id)
        if do_card(card_id):
            raise Conflito("Este card já tem compra registrada.")
    descricao = _texto(campos.get("descricao"), "Descrição", 300)
    fornecedor = _texto(campos.get("fornecedor"), "Fornecedor")
    quantidade = _inteiro(campos.get("quantidade"), "Quantidade")
    valor = _inteiro(campos.get("valor_total_centavos"), "Valor total")
    data = _data(campos.get("data"))
    categoria = _texto(campos.get("categoria"), "Categoria")
    centro = _texto(campos.get("centro_custo"), "Centro de custo")
    forma = " ".join(str(campos.get("forma_pagamento") or "").split()) or None
    item_id = None
    if str(campos.get("item_id") or "").strip():
        item_id = _inteiro(campos.get("item_id"), "Item")
        if not banco.um("SELECT 1 AS ok FROM estoque_item WHERE id = %s", (item_id,)):
            raise Recusa("Item do inventário não encontrado.")
    if card_id is None:
        # 🚨 CHAVE CONTRA COMPRA (E GASTO) EM DOBRO: o card tem o índice único; a compra sem card
        # não tem. A mesma compra, da mesma pessoa, repetida em 2 minutos é duplo clique.
        repetida = banco.um(
            """SELECT id FROM estoque_compra
                WHERE card_id IS NULL AND anulada_em IS NULL AND criado_por IS NOT DISTINCT FROM %s
                  AND descricao = %s AND fornecedor = %s AND quantidade = %s
                  AND valor_total_centavos = %s AND data = %s
                  AND criado_em > now() - interval '2 minutes' LIMIT 1""",
            (usuario.get("id"), descricao, fornecedor, quantidade, valor, data))
        if repetida:
            raise Conflito(f"Esta compra acabou de ser registrada (compra #{repetida['id']}).")
    # 🚨 RECUSA ANTES DE ESCREVER NO DISCO: sem comprovante não há compra.
    if not arquivo_dados:
        raise Recusa("O comprovante é obrigatório.")
    if len(arquivo_dados) > TETO:
        raise Recusa(f"O comprovante passa de {TETO // 1024 // 1024} MB.")
    nome, caminho = _guardar_comprovante(arquivo_nome or "comprovante", arquivo_dados)
    try:
        nova = banco.um(
            """INSERT INTO estoque_compra
                   (card_id, solicitacao_id, item_id, descricao, fornecedor, quantidade, valor_total_centavos,
                    data, categoria, centro_custo, forma_pagamento, comprovante_nome, comprovante_caminho,
                    comprovante_bytes, comprovante_mime, criado_por)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (card["id"], card.get("solicitacao_id"), item_id, descricao, fornecedor, quantidade, valor, data,
             categoria, centro, forma, nome, caminho, len(arquivo_dados), arquivo_mime, usuario.get("id")))
    except psycopg.errors.UniqueViolation:
        pathlib.Path(caminho).unlink(missing_ok=True)
        raise Conflito("Este card já tem compra registrada.") from None
    except Exception:
        pathlib.Path(caminho).unlink(missing_ok=True)
        raise
    c = lancar_gasto(nova["id"], usuario)
    item = f"{c['item_codigo']} {c['item_nome']}" if c["item_codigo"] else "sem item de estoque"
    gasto = f"gasto nº {c['gasto_id']} lançado no Financeiro" if c["gasto_id"] else f"o gasto NÃO foi lançado: {c['gasto_erro']}"
    _observar(card.get("solicitacao_id"),
              f"[sistema] compra #{c['id']} registrada: {item} · {c['quantidade']} × total R$ {reais(c['valor_total_centavos'])}"
              f" · {c['fornecedor']} · {gasto}.", usuario.get("id"))
    log.info("card %s: compra %s registrada por %s (gasto %s)", card_id, c["id"], usuario.get("nome"), c["gasto_id"] or "NAO LANCADO")
    return c


def tentar_gasto(compra_id: int, usuario: dict) -> dict:
    c = lancar_gasto(compra_id, usuario)
    if c["gasto_id"]:
        _observar(c["solicitacao_id"], f"[sistema] compra #{c['id']}: gasto nº {c['gasto_id']} lançado no Financeiro.", usuario.get("id"))
    return c


# ── receber e anular ──────────────────────────────────────────────────────
def receber(compra_id: int, estado: str | None, usuario: dict) -> dict:
    estado = estado or "novo"
    if estado not in inv._ESTADOS:
        raise Recusa("Estado desconhecido.")
    with banco.cursor() as cur:
        cur.execute("SELECT id, item_id, quantidade, fornecedor, recebida_em, anulada_em FROM estoque_compra WHERE id = %s FOR UPDATE",
                    (int(compra_id),))
        c = cur.fetchone()
        if not c:
            raise Recusa("Compra não encontrada.")
        if c["anulada_em"]:
            raise Conflito("Compra anulada não se recebe.")
        if c["recebida_em"]:
            raise Conflito("Esta compra já foi recebida.")
        if c["item_id"] is None:
            raise Recusa("Compra sem item de estoque não tem recebimento.")
        cur.execute("SELECT id FROM estoque_item WHERE id = %s FOR UPDATE", (c["item_id"],))
        cur.execute("SELECT quantidade FROM estoque_item_saldo WHERE item_id = %s AND estado = %s", (c["item_id"], estado))
        s = cur.fetchone()
        depois = (s["quantidade"] if s else 0) + c["quantidade"]
        cur.execute(
            """INSERT INTO estoque_item_saldo (item_id, estado, quantidade) VALUES (%s, %s, %s)
               ON CONFLICT (item_id, estado) DO UPDATE SET quantidade = EXCLUDED.quantidade""",
            (c["item_id"], estado, depois))
        cur.execute(
            """INSERT INTO estoque_item_movimento (item_id, estado, delta, saldo_depois, origem, motivo, criado_por)
               VALUES (%s, %s, %s, %s, 'compra', %s, %s)""",
            (c["item_id"], estado, c["quantidade"], depois, f"compra #{c['id']} · {c['fornecedor']}", usuario.get("id")))
        cur.execute("UPDATE estoque_compra SET recebida_em = now(), recebida_por = %s, recebida_estado = %s WHERE id = %s",
                    (usuario.get("id"), estado, c["id"]))
    return obter(compra_id)


def anular(compra_id: int, motivo: str | None, usuario: dict) -> dict:
    motivo = _texto(motivo, "Motivo")
    with banco.cursor() as cur:
        cur.execute("SELECT id, recebida_em, anulada_em FROM estoque_compra WHERE id = %s FOR UPDATE", (int(compra_id),))
        c = cur.fetchone()
        if not c:
            raise Recusa("Compra não encontrada.")
        if c["anulada_em"]:
            raise Conflito("Esta compra já está anulada.")
        if c["recebida_em"]:
            raise Conflito("Compra recebida não se anula: o ajuste do saldo é pela Contagem do Inventário.")
        cur.execute("UPDATE estoque_compra SET anulada_em = now(), anulada_por = %s, anulada_motivo = %s WHERE id = %s",
                    (usuario.get("id"), motivo, c["id"]))
    c = obter(compra_id)
    _observar(c["solicitacao_id"], f"[sistema] compra #{c['id']} anulada: {motivo}."
              + (f" O gasto nº {c['gasto_id']} continua no Financeiro (anula-se lá)." if c["gasto_id"] else ""),
              usuario.get("id"))
    return c
