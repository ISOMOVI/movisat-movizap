"""18/12, item 30 (b): a data da APROVAÇÃO do pedido, que o filtro do card da Movimentação usa.

Teste puro do `montar`: o `aprovado_em` vem do estado (que o `carregar` lê do log de estados) e só
vale para o pedido que ESTÁ aprovado. Sem banco, sem ERP.
"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import pagamento_tecnicos as pt  # noqa: E402


def _sol(sid, criada):
    return {"id": sid, "criada_em": criada, "valores": {}, "card_id": sid, "etapa_id": 1,
            "desfecho": None}


def _linhas(estados):
    agora = dt.datetime(2026, 12, 10, 15, 0, tzinfo=dt.timezone.utc)
    sols = [_sol(1, agora), _sol(2, agora)]
    saida = pt.montar(sols, fichas={}, orcamentos={}, artefatos=None, internos=set(),
                      estados=estados, etapa_id=1, hoje=dt.date(2026, 12, 18))
    linhas = [p for g in saida.get("grupos", []) for p in g.get("pedidos", [])]
    linhas += [p for p in saida.get("a_parte", []) or []]
    linhas += list((saida.get("sem_tecnico") or {}).get("pedidos", []) or [])
    return {p["id"]: p for p in linhas}


def test_aprovado_tem_o_dia_da_aprovacao_no_nosso_fuso():
    # 17/12 01:30 UTC = 16/12 22:30 em Brasília: o dia é 16, não 17.
    quando = dt.datetime(2026, 12, 17, 1, 30, tzinfo=dt.timezone.utc)
    linhas = _linhas({1: {"estado": "aprovado", "aprovado_em": quando},
                      2: {"estado": "aberto", "aprovado_em": None}})
    assert linhas, "o montar não devolveu linha de pedido"
    assert linhas[1]["aprovado_iso"] == "2026-12-16"
    assert linhas[1]["data_iso"] == "2026-12-10"
    assert linhas[2]["aprovado_iso"] is None


def test_pedido_que_foi_aprovado_e_voltou_a_aberto_nao_tem_data_de_aprovacao():
    quando = dt.datetime(2026, 12, 12, 12, 0, tzinfo=dt.timezone.utc)
    linhas = _linhas({1: {"estado": "aberto", "aprovado_em": quando}})
    assert linhas[1]["aprovado_iso"] is None
