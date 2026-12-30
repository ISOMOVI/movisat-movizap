"""Passo 3 da saída do Harmonit (29/12/2026): o quadro da Operação lê a OS interna.

Dele: "siga para o passo 3, o quadro da Operação". Interruptor
`config.os_quadro_fonte` = 'interna'; a interna falhando, cai para o FPSL atual.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import fpsl_ponte  # noqa: E402

ATUAL = {"os": [{"numero_os": 1}], "fonte": "atual"}
INTERNA = {"os": [{"numero_os": 2}], "fonte": "os_interna"}


def _duplos(monkeypatch, ligado, interna):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "_quadro_da_interna", lambda: ligado)
    monkeypatch.setattr(fpsl_ponte, "_pedir", lambda caminho, params=None: chamadas.append("atual") or ATUAL)

    def da_interna(desde, so_abertas, teto):
        chamadas.append(("interna", desde, so_abertas, teto))
        if isinstance(interna, Exception):
            raise interna
        return interna
    monkeypatch.setattr(fpsl_ponte, "_por_situacao_da_interna", da_interna)
    return chamadas


def test_desligado_le_do_fpsl_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, False, INTERNA)
    assert fpsl_ponte.os_por_situacao("2026-11-10") == ATUAL
    assert chamadas == ["atual"]


def test_ligado_le_da_os_interna_com_os_mesmos_argumentos(monkeypatch):
    chamadas = _duplos(monkeypatch, True, INTERNA)
    assert fpsl_ponte.os_por_situacao("2026-11-10", so_abertas=False, teto=50) == INTERNA
    assert chamadas == [("interna", "2026-11-10", False, 50)]


def test_interna_fora_do_ar_cai_para_o_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, True, RuntimeError("fora do ar"))
    assert fpsl_ponte.os_por_situacao("2026-11-10") == ATUAL
    assert chamadas == [("interna", "2026-11-10", True, 600), "atual"]


def test_dentro_de_teste_o_interruptor_real_fica_desligado():
    assert fpsl_ponte._quadro_da_interna() is False
