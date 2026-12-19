"""17/12, auditoria do Financeiro: `por_tecnico` devolve o pedido POR OS.

Sem isso o card da Movimentacao comparava o total pedido pelo tecnico com o ERP
de uma parte das OS, e o card sem cadastro no Harmonit nao achava o pedido.
Teste puro: `grupos` e trocado por um retorno com os numeros medidos naquele dia.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import pagamento_tecnicos as pt  # noqa: E402


def _pedido(pid, os_, centavos, estado, erp=None, data_iso=None, aprovado_iso=None):
    return {"id": pid, "os": os_, "valor_centavos": centavos, "valor": "x", "estado": estado,
            "erp_centavos": centavos if erp is None else erp,
            "data_iso": data_iso, "aprovado_iso": aprovado_iso}


def _grupos(*_a, **_k):
    franck = {"tecnico": "Franck | Campinas - SP", "harmonit_tecnico_id": 14262,
              "pedido": "R$ 2.126,40", "pedido_centavos": 212640, "aprovado": "R$ 680,00",
              "aprovado_centavos": 68000, "para_resolver": 0, "dia_de_pagamento": "18/12",
              "pedidos": [_pedido(9438, [17180, 17177, 17179], 24000, "aprovado",
                                  data_iso="2026-12-10", aprovado_iso="2026-12-17"),
                          _pedido(8068, [17155, 17156], 49700, "aberto", data_iso="2026-12-04"),
                          _pedido(7000, [17001], 9900, "descartado"),
                          _pedido(7001, [17002], 9900, "substituido")]}
    bruno = {"tecnico": "Bruno de Gois | Barueri - SP", "harmonit_tecnico_id": None,
             "pedido": "R$ 54,70", "pedido_centavos": 5470, "aprovado": "R$ 54,70",
             "aprovado_centavos": 5470, "para_resolver": 0, "dia_de_pagamento": "18/12",
             "pedidos": [_pedido(10445, [17239], 5470, "aprovado", erp=9470)]}
    return {"grupos": [bruno, franck], "dia_de_pagamento": "18/12"}


def test_por_os_traz_cada_pedido_com_o_erp_dele(monkeypatch):
    monkeypatch.setattr(pt, "grupos", _grupos)
    r = pt.por_tecnico()
    assert r["por_os"]["17177"] == [{"id": 9438, "tecnico": "Franck | Campinas - SP",
                                     "os": [17177, 17179, 17180], "estado": "aprovado",
                                     "valor_centavos": 24000, "valor": "x", "erp_centavos": 24000,
                                     # 🆕 18/12 (item 30 b): os dias do pedido e da aprovação, para o
                                     # filtro "pela data do pedido / da aprovação" do card da Movimentação.
                                     "pedido_iso": "2026-12-10", "aprovado_iso": "2026-12-17"}]
    assert r["por_os"]["17155"][0]["estado"] == "aberto"


def test_por_os_traz_os_dias_do_pedido_e_da_aprovacao(monkeypatch):
    """🆕 18/12: pedido ainda aberto tem o dia do pedido e NÃO tem dia de aprovação."""
    monkeypatch.setattr(pt, "grupos", _grupos)
    r = pt.por_tecnico()
    aberto = r["por_os"]["17155"][0]
    assert (aberto["pedido_iso"], aberto["aprovado_iso"]) == ("2026-12-04", None)


def test_por_os_inclui_o_tecnico_sem_cadastro_no_harmonit(monkeypatch):
    monkeypatch.setattr(pt, "grupos", _grupos)
    r = pt.por_tecnico()
    bruno = r["por_os"]["17239"][0]
    assert (bruno["tecnico"], bruno["valor_centavos"], bruno["erp_centavos"]) == (
        "Bruno de Gois | Barueri - SP", 5470, 9470)
    assert list(r["tecnicos"]) == ["14262"]          # o resumo por tecnico segue so com quem tem id


def test_pedido_descartado_ou_substituido_fica_fora(monkeypatch):
    monkeypatch.setattr(pt, "grupos", _grupos)
    r = pt.por_tecnico()
    assert "17001" not in r["por_os"] and "17002" not in r["por_os"]
