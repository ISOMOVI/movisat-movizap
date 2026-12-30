"""Passo 3 da saída do Harmonit (29/12/2026): as outras leituras da OS vêm da OS interna.

Dele: "siga pelos que faltam". Interruptor `config.os_leituras_fonte` = 'interna';
a interna falhando, cai para o FPSL atual. A ficha do disparo (`ficha_da_os`)
não muda; a da tela lê ao vivo logo depois de uma gravação.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import fpsl_ponte  # noqa: E402


def _duplos(monkeypatch, ligado, interna):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "_leituras_da_interna", lambda: ligado)

    def atual(caminho, params=None):
        chamadas.append(("atual", caminho))
        return {"os": [{"numero_os": 1}], "clientes": [{"cliente_id": 7, "quantas": 1}],
                "endereco": {"cep": "1"}, "numero_os": 1, "fonte": "atual"}

    def da_interna(caminho, params, chave):
        chamadas.append(("interna", caminho, dict(params)))
        if isinstance(interna, Exception):
            raise interna
        return interna
    monkeypatch.setattr(fpsl_ponte, "_pedir", atual)
    monkeypatch.setattr(fpsl_ponte, "_ler_da_interna", da_interna)
    monkeypatch.setattr(fpsl_ponte, "_gravadas_agora", {})
    return chamadas


INTERNA = {"os": [{"numero_os": 2}], "clientes": [{"cliente_id": 9, "quantas": 3}],
           "endereco": {"cep": "2"}, "numero_os": 2, "fonte": "os_interna"}


def test_desligado_tudo_le_do_fpsl_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, False, INTERNA)
    assert fpsl_ponte.os_do_cliente("55") == [{"numero_os": 1}]
    assert fpsl_ponte.clientes_com_os() == {"7": 1}
    assert fpsl_ponte.endereco_da_os(10)["fonte"] == "atual"
    assert fpsl_ponte.ficha_da_os_da_tela(10)["fonte"] == "atual"
    assert [c[0] for c in chamadas] == ["atual"] * 4


def test_ligado_le_da_os_interna_com_os_mesmos_argumentos(monkeypatch):
    chamadas = _duplos(monkeypatch, True, INTERNA)
    assert fpsl_ponte.os_do_cliente("55", meses=3, abertas=False) == [{"numero_os": 2}]
    assert fpsl_ponte.clientes_com_os(meses=2) == {"9": 3}
    assert fpsl_ponte.endereco_da_os(10)["endereco"] == {"cep": "2"}
    assert fpsl_ponte.ficha_da_os_da_tela(10)["fonte"] == "os_interna"
    assert chamadas == [
        ("interna", "/api/os/por-cliente", {"cliente_id": 55, "meses": 3, "abertas": 0}),
        ("interna", "/api/os/clientes-com-os", {"meses": 2, "abertas": 1}),
        ("interna", "/api/os/endereco", {"numero_os": 10}),
        ("interna", "/api/os/ficha", {"numero_os": 10}),
    ]


def test_interna_fora_do_ar_cai_para_o_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, True, RuntimeError("fora do ar"))
    assert fpsl_ponte.os_do_cliente("55") == [{"numero_os": 1}]
    assert fpsl_ponte.clientes_com_os() == {"7": 1}
    assert fpsl_ponte.endereco_da_os(10)["fonte"] == "atual"
    assert fpsl_ponte.ficha_da_os_da_tela(10)["fonte"] == "atual"
    assert [c[0] for c in chamadas] == ["interna", "atual"] * 4


def test_ficha_do_disparo_segue_ao_vivo(monkeypatch):
    chamadas = _duplos(monkeypatch, True, INTERNA)
    assert fpsl_ponte.ficha_da_os(10)["fonte"] == "atual"
    assert chamadas == [("atual", "/api/os/ficha")]


def test_ficha_da_tela_le_ao_vivo_logo_depois_de_gravar(monkeypatch):
    chamadas = _duplos(monkeypatch, True, INTERNA)
    monkeypatch.setattr(fpsl_ponte, "_espelho_na_hora_ligado", lambda: False)
    fpsl_ponte.espelhar_na_hora(10)
    assert fpsl_ponte.ficha_da_os_da_tela(10)["fonte"] == "atual"
    assert fpsl_ponte.ficha_da_os_da_tela(11)["fonte"] == "os_interna"
    assert [c[0] for c in chamadas] == ["atual", "interna"]


def test_cliente_sem_vinculo_nao_consulta_ninguem(monkeypatch):
    chamadas = _duplos(monkeypatch, True, INTERNA)
    assert fpsl_ponte.os_do_cliente("") == []
    assert chamadas == []


def test_dentro_de_teste_o_interruptor_real_fica_desligado():
    assert fpsl_ponte._leituras_da_interna() is False
