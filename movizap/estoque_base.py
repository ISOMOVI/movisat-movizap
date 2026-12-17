# -*- coding: utf-8 -*-
r"""Estoque › Resumo, Base tecnológica e Relatórios NA BASE NOVA (16/12/2026).

🔵 Dele, 15/12: trazer Resumo, Base tecnológica e Relatórios para a base nova
do MoviZap -- *"sim"*; 16/12: *"ok"*. Até aqui as três telas liam o estoque do
FPSL atual, que está VAZIO (medido em 16/12: as 9 tabelas `estoque_*` com 0
linha) e é espelho do Harmonit, que vai ser desligado.

DUAS FONTES, e cada número vem de uma só:
  · o que está NO VEÍCULO do cliente (rastreador e chip, com série, placa e o
    código do inventário) vem do FPSL interno (`equipamento_instalado`, a base
    que nasce da planilha da WESO), pela rota `base/equipamentos`;
  · o que está EM ESTOQUE (fora de veículo) é o SALDO do Inventário do MoviZap
    (`estoque_item_saldo`), por item e por estado. A base nova não guarda série
    de aparelho fora de veículo: por isso "fora de veículo" é quantidade por
    item, sem lista de séries.

🚨 SÓ LEITURA. Nenhuma função aqui grava.
⚠️ O tipo "Rastreador" e o tipo "Chip" são reconhecidos pelo NOME do tipo do
cadastro do Inventário (`estoque_tipo.nome`); renomear o tipo lá muda o que
entra nestas contas.
"""
import unicodedata

import httpx

from . import estoque_inventario as inv
from . import ponte_fpsl_interno as ponte

TEMPO_LIMITE = 20.0
EM_ESTOQUE = ("novo", "rotativo", "reutilizavel")     # danificado não é estoque disponível


class BaseIndisponivel(Exception):
    """O FPSL interno não respondeu: a tela mostra o erro, não um zero."""


def _chave_do_nome(nome: str | None) -> str:
    s = unicodedata.normalize("NFD", (nome or "").strip().lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _e_do_tipo(item: dict, tipo: str) -> bool:
    return _chave_do_nome(item.get("tipo")).startswith(tipo)


def _disponivel(item: dict) -> int:
    return sum(int(item["saldos"].get(e, 0)) for e in EM_ESTOQUE)


def equipamentos() -> list[dict]:
    """Rastreador e chip de cada veículo ativo, lidos do FPSL interno."""
    try:
        r = httpx.get(ponte.BASE + "/api/base/equipamentos",
                      headers={"X-Interno-Key": ponte._chave()}, timeout=TEMPO_LIMITE)
    except (httpx.HTTPError, OSError) as e:
        raise BaseIndisponivel(f"a base dos veículos não respondeu ({type(e).__name__})") from e
    if r.status_code != 200:
        raise BaseIndisponivel(f"a base dos veículos respondeu {r.status_code}")
    return r.json().get("itens") or []


def _arvore(itens: list[dict]) -> list[dict]:
    """Tipo › grupo › subgrupo, com a contagem de itens ativos e o saldo."""
    tipos: dict = {}
    for i in itens:
        if not i.get("ativo"):
            continue
        t = tipos.setdefault(i["tipo_id"], {"id": i["tipo_id"], "nome": i["tipo"], "quantidade": 0, "saldo": 0, "_f": {}})
        g = t["_f"].setdefault(i["grupo_id"], {"id": i["grupo_id"], "nome": i["grupo"], "quantidade": 0, "saldo": 0, "_f": {}})
        s = g["_f"].setdefault(i["subgrupo_id"], {"id": i["subgrupo_id"], "nome": i["subgrupo"], "quantidade": 0, "saldo": 0, "filhos": []})
        for no in (t, g, s):
            no["quantidade"] += 1
            no["saldo"] += i["saldo"]
    saida = []
    for t in tipos.values():
        grupos = []
        for g in t.pop("_f").values():
            g["filhos"] = list(g.pop("_f").values())
            grupos.append(g)
        t["filhos"] = grupos
        saida.append(t)
    return saida


def resumo() -> dict:
    itens = inv.listar()
    ativos = [i for i in itens if i.get("ativo")]
    eq = equipamentos()
    return {
        "produtos": {"total": len(ativos)},
        "saldo_total": sum(i["saldo"] for i in ativos),
        "rastreadores": {
            "instalados": sum(1 for e in eq if e.get("rastreador_serie")),
            "em_estoque": sum(_disponivel(i) for i in ativos if _e_do_tipo(i, "rastreador")),
        },
        "chips": {
            "em_rastreador": sum(1 for e in eq if e.get("chip_iccid") or e.get("chip_numero")),
            "em_estoque": sum(_disponivel(i) for i in ativos if _e_do_tipo(i, "chip")),
        },
        "veiculos_lidos_em": max((e.get("lido_em") or "" for e in eq), default="") or None,
        "arvore": {"grupos": _arvore(itens)},
    }


def base(tipo: str = "rastreador") -> dict:
    """A lista por série: só o que está em veículo (é o que a base nova conhece por série)."""
    eq = equipamentos()
    if tipo == "chip":
        return {"tipo": "chip", "itens": [
            {"numero_chip": e.get("chip_iccid") or "", "numero_linha": e.get("chip_numero") or "",
             "operadora": e.get("chip_operadora") or "", "codigo": e.get("chip_codigo") or "",
             "rastreador": e.get("rastreador_serie") or "", "placa": e.get("placa") or ""}
            for e in eq if e.get("chip_iccid") or e.get("chip_numero")]}
    return {"tipo": "rastreador", "itens": [
        {"equipamento": e.get("rastreador_serie") or "", "modelo": e.get("rastreador_modelo") or "",
         "codigo": e.get("rastreador_codigo") or "", "instalado": True, "placa": e.get("placa") or "",
         "numero_chip": e.get("chip_iccid") or ""}
        for e in eq if e.get("rastreador_serie")]}


def relatorios() -> dict:
    itens = [i for i in inv.listar() if i.get("ativo")]
    eq = equipamentos()
    por_modelo: dict[str, int] = {}
    for e in eq:
        if e.get("rastreador_serie"):
            m = e.get("rastreador_modelo") or "(sem modelo)"
            por_modelo[m] = por_modelo.get(m, 0) + 1
    rotulos = {e: r for e, r, _ in inv.ESTADOS}
    return {
        "instalados_por_modelo": [{"modelo": m, "quantidade": n} for m, n in sorted(por_modelo.items())],
        "fora_de_veiculo_por_modelo": [
            {"modelo": f"{i['codigo']} {i['nome']}", "quantidade": _disponivel(i)}
            for i in itens if _e_do_tipo(i, "rastreador") and _disponivel(i) > 0],
        "saldo_por_estado": [
            {"estado": e, "rotulo": rotulos[e], "quantidade": sum(int(i["saldos"].get(e, 0)) for i in itens)}
            for e in rotulos],
        "danificados": [
            {"item_ref": i["codigo"], "descricao": f"{i['codigo']} {i['nome']}", "quantidade": int(i["saldos"].get("danificado", 0))}
            for i in itens if int(i["saldos"].get("danificado", 0)) > 0],
        "chips_em_rastreador": sum(1 for e in eq if e.get("chip_iccid") or e.get("chip_numero")),
        "chips_em_estoque": sum(_disponivel(i) for i in itens if _e_do_tipo(i, "chip")),
    }
