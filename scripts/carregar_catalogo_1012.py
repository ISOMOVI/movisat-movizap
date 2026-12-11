"""Semente do catálogo de produtos e serviços (CAD_3.5, migração 144) — 10/12.

    venv/bin/python scripts/carregar_catalogo_1012.py           # SIMULA (padrão)
    venv/bin/python scripts/carregar_catalogo_1012.py --gravar  # grava

🚨 SÓ LEITURA DO HARMONIT (GET `/Produto/ObterProdutos` e `/ObterServicos`).
Grava só no `catalogo_item` do MoviZap, pelo `catalogo.criar` (as mesmas
regras da tela). Roda de novo sem duplicar: nome já existente no tipo é pulado.

De onde vem cada item (proposta 3 de 10/12, medida no mesmo dia):
  · PRODUTO: os produtos do Harmonit (situação ativa). Valor patrimonial =
    `painel_modelos_produto` do FPSL pelo id do produto (é o valor do
    aparelho, NÃO preço de venda: vai para `valor_patrimonial_centavos`).
  · SERVIÇO: "Mensalidade de rastreamento" (mensal, preço = o valor MAIS
    COMUM das linhas COBRÁVEIS da planilha do FPSL); os 15 serviços do técnico
    (`servico_tecnico`, cobrança única); KM deslocamento (por km); e os
    serviços do Harmonit que sobrarem (cobrança a definir).
    ⚠️ SEM PREÇO a partir do `orcamento_item`: o orçamento do MoviZap é o
    documento para o PARCEIRO (o que se paga ao técnico), não preço de venda.
  · ADICIONAL: os nomes de item de contrato "ADICIONAL ..." e "MENSALIDADE ..."
    do FPSL (`painel_vinculos_itens`), mensais, sem preço (nenhuma tabela
    guarda o valor do adicional hoje).
"""
import argparse
import collections
import sqlite3
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from movizap import banco, catalogo, harmonit  # noqa: E402

FPSL_DB = "file:/home/claude/fpsl_weso/data/fpsl.db?mode=ro"
TAKE = harmonit.TAKE_MAX


def chave(nome: str) -> str:
    sem = unicodedata.normalize("NFKD", nome or "")
    sem = "".join(c for c in sem if not unicodedata.combining(c))
    return " ".join(sem.upper().split())


def _lista(corpo):
    d = corpo.get("data", corpo) if isinstance(corpo, dict) else corpo
    if isinstance(d, dict):
        for k in ("data", "lista", "itens"):
            if isinstance(d.get(k), list):
                return d[k]
        return []
    return d if isinstance(d, list) else []


def ler_harmonit(caminho: str) -> list[dict]:
    todos, skip = [], 0
    with harmonit.abrir_sessao() as c:
        while True:
            pagina = _lista(harmonit._get(c, caminho, {"skip": skip, "take": TAKE}))
            todos += pagina
            skip += TAKE
            if len(pagina) < TAKE or skip >= 5000:
                return todos


def _centavos_texto(valor) -> int | None:
    try:
        return int((Decimal(str(valor).replace(".", "").replace(",", "."))
                    * 100).quantize(Decimal("1")))
    except (InvalidOperation, ValueError):
        return None


def ler_fpsl():
    db = sqlite3.connect(FPSL_DB, uri=True)
    patrimonial = {}
    for pid, valor in db.execute(
            "SELECT harmonit_produto_id, MAX(valor_patrimonial) FROM painel_modelos_produto "
            "WHERE harmonit_produto_id IS NOT NULL AND valor_patrimonial IS NOT NULL GROUP BY 1"):
        patrimonial[int(pid)] = int(round(float(valor) * 100))
    # A planilha guarda dinheiro como TEXTO ("79,9", "82,7706"): conta-se o
    # texto, e só o vencedor vira centavos.
    contagem = collections.Counter(
        v for (v,) in db.execute("SELECT valor_vigente FROM carteira_placa "
                                 "WHERE situacao = 'COBRAVEL' AND valor_vigente IS NOT NULL"))
    mensal = None
    if contagem:
        texto, n = contagem.most_common(1)[0]
        mensal = (_centavos_texto(texto), n, sum(contagem.values()))
    adicionais = sorted({nome.strip() for (nome,) in db.execute(
        "SELECT nome_contrato FROM painel_vinculos_itens")
        if chave(nome).startswith(("ADICIONAL ", "MENSALIDADE "))})
    return patrimonial, mensal, adicionais


def _ativo_no_harmonit(p: dict) -> bool:
    situacao = chave(str(p.get("situacaoStr") or p.get("situacao") or ""))
    return not situacao.startswith("INATIV")


def montar() -> tuple[list[dict], dict]:
    patrimonial, mensal, adicionais = ler_fpsl()
    produtos_h = ler_harmonit("/Produto/ObterProdutos")
    servicos_h = ler_harmonit("/Produto/ObterServicos")
    medida = {
        "harmonit_produtos": len(produtos_h),
        "harmonit_produtos_por_situacao": collections.Counter(
            str(p.get("situacaoStr") or p.get("situacao")) for p in produtos_h),
        "harmonit_servicos": len(servicos_h),
        "mensalidade": mensal,
    }
    plano = []

    for p in sorted((p for p in produtos_h if _ativo_no_harmonit(p) and p.get("descricao")),
                    key=lambda p: chave(p["descricao"])):
        pid = int(p["id"])
        plano.append({"tipo": "produto", "nome": p["descricao"], "cobranca": "unica",
                      "unidade": "un", "harmonit_id": pid, "harmonit_tipo": "produto",
                      "valor_patrimonial_centavos": patrimonial.get(pid),
                      "_origem": "harmonit"})

    if mensal and mensal[0] is not None:
        plano.append({"tipo": "servico", "nome": "Mensalidade de rastreamento",
                      "cobranca": "mensal", "unidade": "un", "preco_centavos": mensal[0],
                      "_origem": "planilha"})
    h_por_nome = {chave(s.get("descricao") or ""): s for s in servicos_h if s.get("id")}
    usados = set()
    for s in banco.varios("SELECT nome FROM servico_tecnico WHERE ativo ORDER BY ordem, id"):
        h = h_por_nome.get(chave(s["nome"]))
        if h:
            usados.add(chave(s["nome"]))
        plano.append({"tipo": "servico", "nome": s["nome"], "cobranca": "unica", "unidade": "un",
                      "harmonit_id": int(h["id"]) if h else None,
                      "harmonit_tipo": "servico" if h else None,
                      "_origem": "servico_tecnico"})
    plano.append({"tipo": "servico", "nome": "KM deslocamento", "cobranca": "por_unidade",
                  "unidade": "km", "_origem": "orcamento"})
    for k, s in sorted(h_por_nome.items()):
        if k and k not in usados and k != chave("KM deslocamento"):
            plano.append({"tipo": "servico", "nome": s["descricao"], "cobranca": None,
                          "unidade": "un", "harmonit_id": int(s["id"]),
                          "harmonit_tipo": "servico", "_origem": "harmonit"})

    for nome in adicionais:
        plano.append({"tipo": "adicional", "nome": nome, "cobranca": "mensal", "unidade": "un",
                      "_origem": "contrato"})
    return plano, medida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gravar", action="store_true", help="grava (sem isto, só simula)")
    gravar = ap.parse_args().gravar
    banco.abrir()
    existentes = {(r["tipo"], chave(r["nome"]))
                  for r in banco.varios("SELECT tipo, nome FROM catalogo_item")}
    plano, medida = montar()

    print("== medido")
    for k, v in medida.items():
        print(f"  {k}: {dict(v) if isinstance(v, collections.Counter) else v}")
    vistos, novos, ja, recusados = set(), [], 0, []
    for item in plano:
        k = (item["tipo"], chave(item["nome"]))
        if k in existentes or k in vistos:
            ja += 1
            continue
        vistos.add(k)
        novos.append(item)
    por = collections.Counter((i["tipo"], i["_origem"]) for i in novos)
    print(f"== {'GRAVANDO' if gravar else 'SIMULAÇÃO'}: {len(novos)} itens novos, "
          f"{ja} já existiam ou repetidos")
    for (tipo, origem), n in sorted(por.items()):
        exemplos = [i["nome"] for i in novos if (i["tipo"], i["_origem"]) == (tipo, origem)][:4]
        print(f"  {tipo:9} {origem:15} {n:5}  ex.: {' | '.join(exemplos)}")
    if not gravar:
        print("nada gravado (use --gravar)")
        return
    for item in novos:
        origem = item.pop("_origem")
        try:
            catalogo.criar(item, None, origem=origem)
        except catalogo.ItemInvalido as e:
            recusados.append((item["nome"], str(e)))
    print(f"gravados: {len(novos) - len(recusados)} · recusados: {len(recusados)}")
    for nome, motivo in recusados[:20]:
        print(f"  recusado: {nome[:60]} -- {motivo}")


if __name__ == "__main__":
    main()
