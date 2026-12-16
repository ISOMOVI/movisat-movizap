"""Inventário do estoque no MoviZap (15/12/2026, tela EST_1.3, migração 150).

🔵 Dele, 15/12: *"o catálogo deve ser movido para esse grupo do estoque e
certificar que todo produto ou serviço mapeado tenha um código, cadastre os
itens no inventário e use o mesmo código"* · *"toda base de estoque sai daqui"*
· *"o inventário cuida de itens tangíveis, então serviços não entram aqui"* ·
*"todos eles podem nascer com a quantidade 1 para termos validação na tela"*.

Regras:
  · O ITEM do estoque É o produto do catálogo (`catalogo_id` único). Código e
    nome moram no catálogo: item novo nasce AQUI e entra no catálogo na MESMA
    transação, como produto. Serviço e adicional não têm item de estoque.
  · tipo › grupo › subgrupo; o item aponta para o subgrupo. Desativa-se, não se
    apaga; quem tem item ativo embaixo não se desativa.
  · Saldo por (item, estado). Todo saldo muda por uma linha de movimento. O item
    nasce com 1 em "novo", marcado provisório até a primeira contagem.
  · A contagem grava o CONTADO como saldo novo, com motivo obrigatório.
"""
from __future__ import annotations

import psycopg

from . import banco, catalogo

ESTADOS = (("novo", "Novo", "Novos"), ("rotativo", "Rotativo", "Rotativo"),
           ("reutilizavel", "Reutilizável", "Reutilizaveis"),
           ("danificado", "Danificado", "Equipamentos danificados"))
_ESTADOS = tuple(e[0] for e in ESTADOS)
CONTROLES = ("serie", "quantidade")
NOME_MAX = 80
MOTIVO_MAX = 200
CADASTROS = {"tipos": "estoque_tipo", "grupos": "estoque_grupo", "subgrupos": "estoque_subgrupo"}


class Recusa(ValueError):
    """Recusa de regra, com a frase que a tela mostra."""


def _texto(valor, rotulo: str, maximo: int) -> str:
    texto = " ".join(str(valor or "").split())
    if not texto:
        raise Recusa(f"{rotulo} é obrigatório.")
    if len(texto) > maximo:
        raise Recusa(f"{rotulo} passa de {maximo} caracteres.")
    return texto


def _natural(valor, rotulo: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise Recusa(f"{rotulo}: informe um número inteiro, zero ou maior.")
    return valor


# ── leitura ───────────────────────────────────────────────────────────────
_ITEM = """i.id, c.codigo, c.nome, c.unidade, c.ativo, c.id AS catalogo_id,
           t.id AS tipo_id, t.nome AS tipo, g.id AS grupo_id, g.nome AS grupo,
           s.id AS subgrupo_id, s.nome AS subgrupo, i.controle, i.minimo,
           i.provisorio, i.revisar, i.harmonit_modelo_id, i.harmonit_operadora_id,
           i.harmonit_produtos, i.ref_total, i.ref_fora,
           COALESCE((SELECT jsonb_object_agg(x.estado, x.quantidade)
                       FROM estoque_item_saldo x WHERE x.item_id = i.id), '{}'::jsonb) AS saldos"""
_DE = """FROM estoque_item i
         JOIN catalogo_item c ON c.id = i.catalogo_id
         JOIN estoque_subgrupo s ON s.id = i.subgrupo_id
         JOIN estoque_grupo g ON g.id = s.grupo_id
         JOIN estoque_tipo t ON t.id = g.tipo_id"""


def _item(r: dict) -> dict:
    r["saldos"] = {e: int((r.get("saldos") or {}).get(e, 0)) for e in _ESTADOS}
    r["saldo"] = sum(r["saldos"].values())
    return r


def listar() -> list[dict]:
    return [_item(r) for r in banco.varios(
        f"SELECT {_ITEM} {_DE} ORDER BY t.ordem, t.nome, g.nome, s.nome, c.nome")]


def cadastros() -> dict:
    return {
        "tipos": banco.varios(
            """SELECT t.id, t.nome, t.controle, t.ativo,
                      (SELECT count(*) FROM estoque_grupo g WHERE g.tipo_id = t.id) AS grupos,
                      (SELECT count(*) FROM estoque_item i JOIN estoque_subgrupo s ON s.id = i.subgrupo_id
                         JOIN estoque_grupo g ON g.id = s.grupo_id WHERE g.tipo_id = t.id) AS itens
                 FROM estoque_tipo t ORDER BY t.ordem, t.nome"""),
        "grupos": banco.varios(
            """SELECT g.id, g.nome, g.ativo, g.tipo_id, t.nome AS tipo,
                      (SELECT count(*) FROM estoque_subgrupo s WHERE s.grupo_id = g.id) AS subgrupos,
                      (SELECT count(*) FROM estoque_item i JOIN estoque_subgrupo s ON s.id = i.subgrupo_id
                        WHERE s.grupo_id = g.id) AS itens
                 FROM estoque_grupo g JOIN estoque_tipo t ON t.id = g.tipo_id
                ORDER BY t.ordem, t.nome, g.nome"""),
        "subgrupos": banco.varios(
            """SELECT s.id, s.nome, s.ativo, s.grupo_id, g.nome AS grupo, g.tipo_id, t.nome AS tipo,
                      (SELECT count(*) FROM estoque_item i WHERE i.subgrupo_id = s.id) AS itens
                 FROM estoque_subgrupo s JOIN estoque_grupo g ON g.id = s.grupo_id
                 JOIN estoque_tipo t ON t.id = g.tipo_id
                ORDER BY t.ordem, t.nome, g.nome, s.nome"""),
        "estados": [{"estado": e, "rotulo": r, "local": l} for e, r, l in ESTADOS],
    }


def tudo() -> dict:
    return {"itens": listar(), **cadastros()}


_MOV = """m.id, m.item_id, m.estado, m.delta, m.saldo_depois, m.origem, m.motivo,
          m.criado_em, a.nome AS quem, c.codigo, c.nome
     FROM estoque_item_movimento m
     JOIN estoque_item i ON i.id = m.item_id
     JOIN catalogo_item c ON c.id = i.catalogo_id
     LEFT JOIN atendente a ON a.id = m.criado_por"""


def obter(item_id: int) -> dict | None:
    r = banco.um(f"SELECT {_ITEM} {_DE} WHERE i.id = %s", (int(item_id),))
    if not r:
        return None
    item = _item(r)
    item["movimentos"] = banco.varios(
        f"SELECT {_MOV} WHERE m.item_id = %s ORDER BY m.id DESC LIMIT 200", (int(item_id),))
    return item


def movimentos(busca: str | None = None, origem: str | None = None, limite: int = 500) -> list[dict]:
    onde, params = [], []
    termo = (busca or "").strip()
    if termo:
        onde.append("(c.nome ILIKE %s OR c.codigo ILIKE %s)")
        params += [f"%{termo}%", f"%{termo}%"]
    if origem:
        if origem not in ("nascimento", "contagem", "compra"):
            raise Recusa("Origem desconhecida.")
        onde.append("m.origem = %s")
        params.append(origem)
    sql = f"SELECT {_MOV}"
    if onde:
        sql += " WHERE " + " AND ".join(onde)
    sql += " ORDER BY m.id DESC LIMIT %s"
    return banco.varios(sql, tuple(params + [max(1, min(int(limite), 2000))]))


# ── o item ────────────────────────────────────────────────────────────────
def _subgrupo_ativo(cur, subgrupo_id) -> dict:
    if isinstance(subgrupo_id, bool) or not isinstance(subgrupo_id, int):
        raise Recusa("Escolha o subgrupo.")
    cur.execute(
        """SELECT s.id, s.ativo AND g.ativo AND t.ativo AS ativo, t.controle
             FROM estoque_subgrupo s JOIN estoque_grupo g ON g.id = s.grupo_id
             JOIN estoque_tipo t ON t.id = g.tipo_id WHERE s.id = %s""", (subgrupo_id,))
    s = cur.fetchone()
    if not s:
        raise Recusa("Subgrupo não encontrado.")
    return s


def _nascer(cur, item_id: int, atendente_id: int | None) -> None:
    """O saldo de nascimento: 1 em "novo", com a linha de movimento."""
    cur.execute("INSERT INTO estoque_item_saldo (item_id, estado, quantidade) VALUES (%s, 'novo', 1)", (item_id,))
    cur.execute(
        """INSERT INTO estoque_item_movimento (item_id, estado, delta, saldo_depois, origem, motivo, criado_por)
           VALUES (%s, 'novo', 1, 1, 'nascimento', 'saldo de nascimento', %s)""", (item_id, atendente_id))


def criar_item(dados: dict, atendente_id: int | None) -> dict:
    """Item novo: entra no catálogo como PRODUTO e no estoque, na mesma transação."""
    campos = catalogo._validar({"nome": dados.get("nome"), "unidade": dados.get("unidade")}, "produto")
    controle = dados.get("controle")
    minimo = _natural(dados.get("minimo") or 0, "Estoque mínimo")
    try:
        with banco.cursor() as cur:
            sub = _subgrupo_ativo(cur, dados.get("subgrupo_id"))
            if not sub["ativo"]:
                raise Recusa("Este subgrupo está inativo.")
            if controle is None:
                controle = sub["controle"]
            if controle not in CONTROLES:
                raise Recusa("Controle: por série ou por quantidade.")
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('catalogo_item_codigo'))")
            codigo = catalogo._proximo_codigo(cur, "produto")
            cur.execute(
                """INSERT INTO catalogo_item (codigo, nome, tipo, unidade, origem, criado_por)
                   VALUES (%s, %s, 'produto', %s, 'estoque', %s) RETURNING id""",
                (codigo, campos["nome"], campos["unidade"], atendente_id))
            catalogo_id = cur.fetchone()["id"]
            cur.execute(
                """INSERT INTO estoque_item (catalogo_id, subgrupo_id, controle, minimo, criado_por)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (catalogo_id, sub["id"], controle, minimo, atendente_id))
            novo = cur.fetchone()["id"]
            _nascer(cur, novo, atendente_id)
    except psycopg.errors.UniqueViolation:
        raise Recusa("Já existe um produto com este nome no catálogo.") from None
    return obter(novo)


def atualizar_item(item_id: int, dados: dict, atendente_id: int | None) -> dict | None:
    atual = obter(item_id)
    if atual is None:
        return None
    campos = catalogo._validar({"nome": dados.get("nome", atual["nome"]),
                                "unidade": dados.get("unidade", atual["unidade"])}, "produto")
    controle = dados.get("controle", atual["controle"])
    if controle not in CONTROLES:
        raise Recusa("Controle: por série ou por quantidade.")
    minimo = _natural(dados.get("minimo", atual["minimo"]), "Estoque mínimo")
    ativo = dados.get("ativo", atual["ativo"])
    if not isinstance(ativo, bool):
        raise Recusa("Situação inválida.")
    subgrupo_id = dados.get("subgrupo_id", atual["subgrupo_id"])
    try:
        with banco.cursor() as cur:
            sub = _subgrupo_ativo(cur, subgrupo_id)
            if subgrupo_id != atual["subgrupo_id"] and not sub["ativo"]:
                raise Recusa("Este subgrupo está inativo.")
            cur.execute(
                """UPDATE catalogo_item SET nome = %s, unidade = %s, ativo = %s,
                          atualizado_em = now(), atualizado_por = %s WHERE id = %s""",
                (campos["nome"], campos["unidade"], ativo, atendente_id, atual["catalogo_id"]))
            cur.execute(
                """UPDATE estoque_item SET subgrupo_id = %s, controle = %s, minimo = %s,
                          atualizado_em = now(), atualizado_por = %s WHERE id = %s""",
                (sub["id"], controle, minimo, atendente_id, int(item_id)))
    except psycopg.errors.UniqueViolation:
        raise Recusa("Já existe um produto com este nome no catálogo.") from None
    return obter(item_id)


def resolver(item_id: int, ponto: str, atendente_id: int | None) -> dict | None:
    """Tira um ponto do "a revisar" do item (ele conferiu)."""
    n = banco.executar(
        """UPDATE estoque_item SET revisar = array_remove(revisar, %s),
                  atualizado_em = now(), atualizado_por = %s WHERE id = %s""",
        (str(ponto or ""), atendente_id, int(item_id)))
    return obter(item_id) if n else None


# ── a contagem ────────────────────────────────────────────────────────────
def contar(dados: dict, atendente_id: int | None) -> dict:
    estado = dados.get("estado")
    if estado not in _ESTADOS:
        raise Recusa("Estado desconhecido.")
    motivo = _texto(dados.get("motivo"), "Motivo", MOTIVO_MAX)
    linhas = dados.get("itens") or []
    if not isinstance(linhas, list) or not linhas:
        raise Recusa("Nenhum item na contagem.")
    contado: dict[int, int] = {}
    for l in linhas:
        iid = l.get("item_id") if isinstance(l, dict) else None
        if isinstance(iid, bool) or not isinstance(iid, int):
            raise Recusa("Item inválido na contagem.")
        if iid in contado:
            raise Recusa("O mesmo item aparece duas vezes na contagem.")
        contado[iid] = _natural(l.get("contado"), "Contado")
    ajustes = 0
    with banco.cursor() as cur:
        cur.execute("SELECT id FROM estoque_item WHERE id = ANY(%s) ORDER BY id FOR UPDATE", (list(contado),))
        if len(cur.fetchall()) != len(contado):
            raise Recusa("Há item que não existe na contagem.")
        cur.execute("INSERT INTO estoque_contagem (estado, motivo, criado_por) VALUES (%s, %s, %s) RETURNING id",
                    (estado, motivo, atendente_id))
        contagem_id = cur.fetchone()["id"]
        for iid, novo in contado.items():
            cur.execute("SELECT quantidade FROM estoque_item_saldo WHERE item_id = %s AND estado = %s", (iid, estado))
            r = cur.fetchone()
            antes = r["quantidade"] if r else 0
            cur.execute(
                """INSERT INTO estoque_item_saldo (item_id, estado, quantidade) VALUES (%s, %s, %s)
                   ON CONFLICT (item_id, estado) DO UPDATE SET quantidade = EXCLUDED.quantidade""",
                (iid, estado, novo))
            cur.execute(
                """INSERT INTO estoque_item_movimento
                          (item_id, estado, delta, saldo_depois, origem, contagem_id, motivo, criado_por)
                   VALUES (%s, %s, %s, %s, 'contagem', %s, %s, %s)""",
                (iid, estado, novo - antes, novo, contagem_id, motivo, atendente_id))
            if novo != antes:
                ajustes += 1
        cur.execute("UPDATE estoque_item SET provisorio = false WHERE id = ANY(%s)", (list(contado),))
    return {"contagem_id": contagem_id, "itens": len(contado), "ajustes": ajustes}


# ── cadastros: tipos, grupos e subgrupos ──────────────────────────────────
def _tabela(qual: str) -> str:
    if qual not in CADASTROS:
        raise Recusa("Cadastro desconhecido.")
    return CADASTROS[qual]


def criar_cadastro(qual: str, dados: dict) -> dict:
    tabela = _tabela(qual)
    nome = _texto(dados.get("nome"), "Nome", NOME_MAX)
    try:
        if qual == "tipos":
            controle = dados.get("controle") or "quantidade"
            if controle not in CONTROLES:
                raise Recusa("Controle: por série ou por quantidade.")
            novo = banco.um(
                """INSERT INTO estoque_tipo (nome, controle, ordem)
                   VALUES (%s, %s, (SELECT COALESCE(max(ordem), 0) + 1 FROM estoque_tipo)) RETURNING id""",
                (nome, controle))
        else:
            pai_tabela, pai_coluna = (("estoque_tipo", "tipo_id") if qual == "grupos"
                                      else ("estoque_grupo", "grupo_id"))
            pai = dados.get(pai_coluna)
            if isinstance(pai, bool) or not isinstance(pai, int) or not banco.um(
                    f"SELECT 1 AS ok FROM {pai_tabela} WHERE id = %s AND ativo", (pai,)):
                raise Recusa("Escolha o tipo." if qual == "grupos" else "Escolha o grupo.")
            novo = banco.um(f"INSERT INTO {tabela} ({pai_coluna}, nome) VALUES (%s, %s) RETURNING id", (pai, nome))
    except psycopg.errors.UniqueViolation:
        raise Recusa("Já existe um com este nome.") from None
    return {"id": novo["id"], "nome": nome}


_ITENS_ATIVOS_DE = {
    "tipos": """SELECT count(*) AS n FROM estoque_item i JOIN catalogo_item c ON c.id = i.catalogo_id
                  JOIN estoque_subgrupo s ON s.id = i.subgrupo_id JOIN estoque_grupo g ON g.id = s.grupo_id
                 WHERE g.tipo_id = %s AND c.ativo""",
    "grupos": """SELECT count(*) AS n FROM estoque_item i JOIN catalogo_item c ON c.id = i.catalogo_id
                   JOIN estoque_subgrupo s ON s.id = i.subgrupo_id WHERE s.grupo_id = %s AND c.ativo""",
    "subgrupos": """SELECT count(*) AS n FROM estoque_item i JOIN catalogo_item c ON c.id = i.catalogo_id
                     WHERE i.subgrupo_id = %s AND c.ativo""",
}


def atualizar_cadastro(qual: str, cadastro_id: int, dados: dict) -> dict | None:
    tabela = _tabela(qual)
    atual = banco.um(f"SELECT id, nome, ativo FROM {tabela} WHERE id = %s", (int(cadastro_id),))
    if not atual:
        return None
    nome = _texto(dados.get("nome", atual["nome"]), "Nome", NOME_MAX)
    ativo = dados.get("ativo", atual["ativo"])
    if not isinstance(ativo, bool):
        raise Recusa("Situação inválida.")
    if atual["ativo"] and not ativo:
        n = banco.um(_ITENS_ATIVOS_DE[qual], (int(cadastro_id),))["n"]
        if n:
            raise Recusa(f"Tem {n} item(ns) ativo(s): mova os itens antes de inativar.")
    try:
        banco.executar(f"UPDATE {tabela} SET nome = %s, ativo = %s WHERE id = %s", (nome, ativo, int(cadastro_id)))
    except psycopg.errors.UniqueViolation:
        raise Recusa("Já existe um com este nome.") from None
    return {"id": int(cadastro_id), "nome": nome, "ativo": ativo}
