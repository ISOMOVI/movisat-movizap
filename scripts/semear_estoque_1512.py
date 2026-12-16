# -*- coding: utf-8 -*-
"""Carga inicial do Inventário do estoque (15/12/2026). Idempotente.

Lê a base classificada (`itens.json`: 117 produtos do Harmonit, 24 modelos de
rastreador e os chips por fornecedor/plano) e, para cada item:
  · acha o produto no catálogo (pelo código); se não houver, CRIA o produto
    (código P- novo, origem `estoque`) -- todo item fica com código;
  · garante tipo › grupo › subgrupo;
  · cria o item do estoque com saldo 1 em "novo" (provisório) e o movimento.
Item que já existe (mesmo `catalogo_id`) é pulado: rodar de novo não duplica.

Uso:  venv/bin/python scripts/semear_estoque_1512.py itens.json            (ensaio: rollback)
      venv/bin/python scripts/semear_estoque_1512.py itens.json --executar
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from movizap import banco, catalogo, estoque_inventario as inv  # noqa: E402

ORDEM = ["Rastreador", "Chip", "Acessório", "Material de instalação", "Uso interno", "A classificar"]
# Vínculo produto×modelo que o FPSL JÁ tem (`painel_modelos_produto`): não é palpite meu.
CONFIRMADOS = {338502, 327139, 600266, 600267, 499910, 320056, 249778, 233870, 338497, 20314, 7004,
               27241, 7006, 7003, 7001, 27296, 191322, 7007, 13644, 6995}


class Ensaio(Exception):
    pass


def semear(itens: list, executar: bool) -> dict:
    conta = {"itens_novos": 0, "ja_existiam": 0, "catalogo_novos": [], "tipos": 0, "grupos": 0, "subgrupos": 0}
    try:
        with banco.cursor() as cur:
            def garantir(tabela, coluna_pai, pai, nome, extra=None):
                cur.execute(
                    f"SELECT id FROM {tabela} WHERE lower(btrim(nome)) = lower(btrim(%s))"
                    + (f" AND {coluna_pai} = %s" if coluna_pai else ""),
                    (nome, pai) if coluna_pai else (nome,))
                r = cur.fetchone()
                if r:
                    return r["id"]
                colunas, valores = ["nome"], [nome]
                if coluna_pai:
                    colunas.append(coluna_pai); valores.append(pai)
                for k, v in (extra or {}).items():
                    colunas.append(k); valores.append(v)
                cur.execute(f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES ({', '.join(['%s'] * len(valores))}) "
                            "RETURNING id", valores)
                conta[{"estoque_tipo": "tipos", "estoque_grupo": "grupos", "estoque_subgrupo": "subgrupos"}[tabela]] += 1
                return cur.fetchone()["id"]

            cur.execute("SELECT pg_advisory_xact_lock(hashtext('catalogo_item_codigo'))")
            for it in itens:
                controle = "serie" if it["controle"] == "serie" else "quantidade"
                tipo_id = garantir("estoque_tipo", None, None, it["tipo"],
                                   {"controle": "serie" if it["tipo"] in ("Rastreador", "Chip") else "quantidade",
                                    "ordem": ORDEM.index(it["tipo"]) + 1})
                grupo_id = garantir("estoque_grupo", "tipo_id", tipo_id, it["grupo"])
                sub_id = garantir("estoque_subgrupo", "grupo_id", grupo_id, it["sub"])

                revisar = list(it.get("flags") or [])
                if "vínculo sugerido" in revisar and it["h_prod"] and set(it["h_prod"]) <= CONFIRMADOS:
                    revisar.remove("vínculo sugerido")

                cat = None
                if it.get("catalogo"):
                    cur.execute("SELECT id FROM catalogo_item WHERE codigo = %s AND tipo = 'produto'", (it["catalogo"],))
                    cat = cur.fetchone()
                    if not cat:
                        raise RuntimeError(f"código {it['catalogo']} não está no catálogo como produto")
                else:
                    cur.execute("SELECT id, codigo FROM catalogo_item WHERE tipo = 'produto' "
                                "AND lower(btrim(nome)) = lower(btrim(%s))", (it["nome"],))
                    cat = cur.fetchone()
                    if not cat:
                        codigo = catalogo._proximo_codigo(cur, "produto")
                        hid = it["h_prod"][0] if it["h_prod"] else None
                        cur.execute(
                            """INSERT INTO catalogo_item (codigo, nome, tipo, cobranca, unidade, harmonit_id,
                                                          harmonit_tipo, origem, ativo)
                               VALUES (%s, %s, 'produto', NULL, %s, %s, %s, 'estoque', %s) RETURNING id""",
                            (codigo, it["nome"], it.get("un") or "un", hid, "produto" if hid else None,
                             "inativo no Harmonit" not in revisar))
                        cat = cur.fetchone()
                        conta["catalogo_novos"].append(f"{codigo} {it['nome']}")
                cur.execute("SELECT id FROM estoque_item WHERE catalogo_id = %s", (cat["id"],))
                if cur.fetchone():
                    conta["ja_existiam"] += 1
                    continue
                cur.execute(
                    """INSERT INTO estoque_item (catalogo_id, subgrupo_id, controle, harmonit_modelo_id,
                                                 harmonit_operadora_id, harmonit_produtos, ref_total, ref_fora,
                                                 ref_em, revisar)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CASE WHEN %s::int IS NULL THEN NULL ELSE now() END, %s)
                       RETURNING id""",
                    (cat["id"], sub_id, controle, it.get("h_modelo"),
                     it.get("h_operadora_id"),
                     it["h_prod"], it.get("h_total"), it.get("h_fora"), it.get("h_total"), revisar))
                inv._nascer(cur, cur.fetchone()["id"], None)
                conta["itens_novos"] += 1
            if not executar:
                raise Ensaio()
    except Ensaio:
        conta["ensaio"] = True
    return conta


if __name__ == "__main__":
    banco.abrir()
    itens = json.load(open(sys.argv[1], encoding="utf-8"))
    r = semear(itens, "--executar" in sys.argv)
    novos = r.pop("catalogo_novos")
    print(r)
    print(f"produtos criados no catálogo: {len(novos)}")
    for n in novos:
        print("  ", n)
    print("no banco agora:", banco.um("SELECT count(*) n FROM estoque_item")["n"], "itens ·",
          banco.um("SELECT count(*) n FROM catalogo_item WHERE tipo = 'produto'")["n"], "produtos no catálogo ·",
          banco.um("SELECT COALESCE(sum(quantidade), 0) n FROM estoque_item_saldo")["n"], "de saldo")
