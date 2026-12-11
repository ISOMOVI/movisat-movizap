"""Catálogo de produtos e serviços — fase 1 (10/12/2026, tela CAD_3.5).

🔵 Dele, 10/12: *"uma base de produtos e serviços para relacionar aos contratos
como vínculo de inventário ... como a do Harmonit, só que aqui no MoviZap, pois
em breve o Harmonit não existirá mais"*. Mockup 4 aprovado no mesmo dia.

Regras (migração 144):
  · o CÓDIGO nasce aqui (P-001 produto, S-001 serviço, A-001 adicional) e não
    muda -- por isso o TIPO também não muda depois de criado;
  · `cobranca` nula = ainda não definida; preço nulo = sem preço. Nada se
    adivinha;
  · desativa-se, não se apaga (a fase 2 liga a linha do contrato ao item).
"""
from __future__ import annotations

import psycopg

from . import banco

TIPOS = ("produto", "servico", "adicional")
COBRANCAS = ("mensal", "unica", "por_unidade")
PREFIXO = {"produto": "P", "servico": "S", "adicional": "A"}
NOME_MAX = 160
UNIDADE_MAX = 12

_CAMPOS = """c.id, c.codigo, c.nome, c.tipo, c.cobranca, c.unidade,
             c.preco_centavos, c.valor_patrimonial_centavos,
             c.harmonit_id, c.harmonit_tipo, c.origem, c.ativo,
             c.criado_em, cp.nome AS criado_por_nome,
             c.atualizado_em, ap.nome AS atualizado_por_nome"""
_DE = """FROM catalogo_item c
         LEFT JOIN atendente cp ON cp.id = c.criado_por
         LEFT JOIN atendente ap ON ap.id = c.atualizado_por"""


class ItemInvalido(ValueError):
    """Recusa de regra, com a frase que a tela mostra."""


def listar(tipo: str | None = None, cobranca: str | None = None,
           busca: str | None = None, incluir_inativos: bool = False) -> list[dict]:
    onde, params = [], []
    if tipo:
        if tipo not in TIPOS:
            raise ItemInvalido("Tipo desconhecido.")
        onde.append("c.tipo = %s")
        params.append(tipo)
    if cobranca:
        if cobranca == "a_definir":
            onde.append("c.cobranca IS NULL")
        elif cobranca in COBRANCAS:
            onde.append("c.cobranca = %s")
            params.append(cobranca)
        else:
            raise ItemInvalido("Cobrança desconhecida.")
    termo = (busca or "").strip()
    if termo:
        onde.append("(c.nome ILIKE %s OR c.codigo ILIKE %s OR c.harmonit_id::text = %s)")
        params += [f"%{termo}%", f"%{termo}%", termo]
    if not incluir_inativos:
        onde.append("c.ativo")
    sql = f"SELECT {_CAMPOS} {_DE}"
    if onde:
        sql += " WHERE " + " AND ".join(onde)
    sql += " ORDER BY c.codigo"
    return banco.varios(sql, tuple(params))


def obter(item_id: int) -> dict | None:
    return banco.um(f"SELECT {_CAMPOS} {_DE} WHERE c.id = %s", (item_id,))


def _texto(valor, rotulo: str, maximo: int, obrigatorio: bool = False) -> str | None:
    texto = " ".join(str(valor or "").split())
    if not texto:
        if obrigatorio:
            raise ItemInvalido(f"{rotulo} é obrigatório.")
        return None
    if len(texto) > maximo:
        raise ItemInvalido(f"{rotulo} passa de {maximo} caracteres.")
    return texto


def _centavos(valor, rotulo: str) -> int | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ItemInvalido(f"{rotulo}: valor inválido.")
    if valor < 0:
        raise ItemInvalido(f"{rotulo} não pode ser negativo.")
    return valor


def _inteiro(valor, rotulo: str) -> int | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        raise ItemInvalido(f"{rotulo}: número inválido.")
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise ItemInvalido(f"{rotulo}: número inválido.") from None
    if numero <= 0:
        raise ItemInvalido(f"{rotulo}: número inválido.")
    return numero


def _validar(dados: dict, tipo: str) -> dict:
    cobranca = dados.get("cobranca") or None
    if cobranca is not None and cobranca not in COBRANCAS:
        raise ItemInvalido("Cobrança desconhecida.")
    unidade = _texto(dados.get("unidade"), "Unidade", UNIDADE_MAX) or "un"
    harmonit_id = _inteiro(dados.get("harmonit_id"), "Código no Harmonit")
    harmonit_tipo = dados.get("harmonit_tipo") or None
    if harmonit_tipo is not None and harmonit_tipo not in ("produto", "servico"):
        raise ItemInvalido("Tipo no Harmonit desconhecido.")
    if harmonit_id is not None and harmonit_tipo is None:
        harmonit_tipo = "produto" if tipo == "produto" else "servico"
    if harmonit_id is None:
        harmonit_tipo = None
    patrimonial = _centavos(dados.get("valor_patrimonial_centavos"), "Valor patrimonial")
    if tipo != "produto":
        patrimonial = None
    return {
        "nome": _texto(dados.get("nome"), "Nome", NOME_MAX, obrigatorio=True),
        "cobranca": cobranca,
        "unidade": unidade,
        "preco_centavos": _centavos(dados.get("preco_centavos"), "Preço padrão"),
        "valor_patrimonial_centavos": patrimonial,
        "harmonit_id": harmonit_id,
        "harmonit_tipo": harmonit_tipo,
    }


def _proximo_codigo(cur, tipo: str) -> str:
    letra = PREFIXO[tipo]
    cur.execute(
        """SELECT COALESCE(MAX(substring(codigo FROM 3)::int), 0) AS n
             FROM catalogo_item
            WHERE codigo ~ %s""", (f"^{letra}-[0-9]+$",))
    return f"{letra}-{cur.fetchone()['n'] + 1:03d}"


def _nome_repetido(e: psycopg.errors.UniqueViolation) -> ItemInvalido:
    if "catalogo_item_tipo_nome" in str(e):
        return ItemInvalido("Já existe um item com este nome neste tipo.")
    return ItemInvalido("Não consegui gerar o código; tente de novo.")


def criar(dados: dict, atendente_id: int | None, origem: str = "manual") -> dict:
    tipo = dados.get("tipo")
    if tipo not in TIPOS:
        raise ItemInvalido("Escolha o tipo: produto, serviço ou adicional.")
    campos = _validar(dados, tipo)
    try:
        with banco.cursor() as cur:
            # Trava curta só no gerador do código: dois "Novo item" ao mesmo
            # tempo não podem sair com o mesmo número.
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('catalogo_item_codigo'))")
            codigo = _proximo_codigo(cur, tipo)
            cur.execute(
                """INSERT INTO catalogo_item
                       (codigo, nome, tipo, cobranca, unidade, preco_centavos,
                        valor_patrimonial_centavos, harmonit_id, harmonit_tipo,
                        origem, criado_por)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   RETURNING id""",
                (codigo, campos["nome"], tipo, campos["cobranca"], campos["unidade"],
                 campos["preco_centavos"], campos["valor_patrimonial_centavos"],
                 campos["harmonit_id"], campos["harmonit_tipo"], origem, atendente_id))
            novo = cur.fetchone()["id"]
    except psycopg.errors.UniqueViolation as e:
        raise _nome_repetido(e) from None
    return obter(novo)


def atualizar(item_id: int, dados: dict, atendente_id: int | None) -> dict | None:
    atual = obter(item_id)
    if atual is None:
        return None
    if dados.get("tipo") not in (None, atual["tipo"]):
        raise ItemInvalido("O tipo não muda depois de criado (o código depende dele).")
    campos = _validar(dados, atual["tipo"])
    ativo = dados.get("ativo", atual["ativo"])
    if not isinstance(ativo, bool):
        raise ItemInvalido("Situação inválida.")
    try:
        banco.executar(
            """UPDATE catalogo_item
                  SET nome = %s, cobranca = %s, unidade = %s, preco_centavos = %s,
                      valor_patrimonial_centavos = %s, harmonit_id = %s,
                      harmonit_tipo = %s, ativo = %s,
                      atualizado_em = now(), atualizado_por = %s
                WHERE id = %s""",
            (campos["nome"], campos["cobranca"], campos["unidade"], campos["preco_centavos"],
             campos["valor_patrimonial_centavos"], campos["harmonit_id"],
             campos["harmonit_tipo"], ativo, atendente_id, item_id))
    except psycopg.errors.UniqueViolation as e:
        raise _nome_repetido(e) from None
    return obter(item_id)
