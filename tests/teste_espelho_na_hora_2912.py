"""29/12/2026 -- depois de gravar a situação da OS pela ponte, a OS interna é relida NA HORA.
Sem banco e sem rede: a ponte, o interruptor e o processo são dublês na borda."""
import sys

sys.path.insert(0, "/home/claude/movizap_painel")
from movizap import fpsl_ponte  # noqa: E402


class _Processos:
    def __init__(self, estoura=False):
        self.chamadas, self.estoura = [], estoura

    def __call__(self, argv, **kw):
        if self.estoura:
            raise OSError("sem processo")
        self.chamadas.append((argv, kw))


def _montar(monkeypatch, tmp_path, ligado, resposta, estoura=False):
    proc = _Processos(estoura)
    monkeypatch.setattr(fpsl_ponte.subprocess, "Popen", proc)
    monkeypatch.setattr(fpsl_ponte, "_espelho_na_hora_ligado", lambda: ligado)
    monkeypatch.setattr(fpsl_ponte, "_ESPELHO_LOG", str(tmp_path / "espelho.log"))
    monkeypatch.setattr(fpsl_ponte, "_postar", lambda caminho, corpo: dict(resposta))
    return proc


def test_gravou_e_ligado_pede_o_espelho_so_daquela_os(monkeypatch, tmp_path):
    proc = _montar(monkeypatch, tmp_path, True, {"ok": True, "gravou": True})
    r = fpsl_ponte.gravar_situacao_da_os(17259, 16488)
    assert r["ok"] is True
    assert len(proc.chamadas) == 1
    argv, kw = proc.chamadas[0]
    assert argv[1:] == ["deploy/espelhar_os_harmonit.py", "uma", "17259"]
    assert kw["cwd"].endswith("fpsl_interno") and kw["start_new_session"] is True


def test_desligado_nao_pede(monkeypatch, tmp_path):
    proc = _montar(monkeypatch, tmp_path, False, {"ok": True})
    assert fpsl_ponte.gravar_situacao_da_os(17259, 16488)["ok"] is True
    assert proc.chamadas == []


def test_escrita_recusada_nao_pede(monkeypatch, tmp_path):
    proc = _montar(monkeypatch, tmp_path, True, {"ok": False, "motivo": "recusou"})
    assert fpsl_ponte.gravar_situacao_da_os(17259, 16488)["ok"] is False
    assert proc.chamadas == []


def test_falha_do_espelho_nao_derruba_a_escrita(monkeypatch, tmp_path):
    _montar(monkeypatch, tmp_path, True, {"ok": True}, estoura=True)
    assert fpsl_ponte.gravar_situacao_da_os(17259, 16488)["ok"] is True


def test_dentro_de_teste_o_interruptor_real_fica_desligado(monkeypatch):
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda *a, **k: {"valor": "true"})
    assert fpsl_ponte._espelho_na_hora_ligado() is False


def test_sem_linha_no_config_fica_desligado(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda *a, **k: None)
    assert fpsl_ponte._espelho_na_hora_ligado() is False
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda *a, **k: {"valor": "true"})
    assert fpsl_ponte._espelho_na_hora_ligado() is True


def test_as_outras_escritas_tambem_pedem_e_o_ensaio_nao(monkeypatch, tmp_path):
    proc = _montar(monkeypatch, tmp_path, True, {"ok": True, "numero_os": 17400})
    fpsl_ponte.gravar_prioridade_da_os(17259, 3)
    fpsl_ponte.agendar_tecnico(numero_os=17260, inicio="2026-12-30T09:00")
    fpsl_ponte.reagendar_tecnico(numero_os=17261, inicio="2026-12-30T09:00", agendamento_id_antigo=1, vinculo_id_antigo=2, vinculo_criado=False)
    fpsl_ponte.cancelar_agendamento(numero_os=17262, agendamento_id=1, vinculo_id=2, vinculo_criado=False)
    fpsl_ponte.gravar_endereco_da_os(17263, {"cep": "13000000"})
    fpsl_ponte.gravar_valores_de_servico(17264, 100.0, 10.0)
    fpsl_ponte.criar_os(cliente_id=1, tipo_id=1, problema_id=1, situacao_id=1, prioridade_id=1, descricao="x")
    assert [c[0][3] for c in proc.chamadas] == ["17259", "17260", "17261", "17262", "17263", "17264", "17400"]
    proc.chamadas.clear()
    fpsl_ponte.gravar_endereco_da_os(17263, {"cep": "13000000"}, conferir=True)
    fpsl_ponte.gravar_valores_de_servico(17264, 100.0, 10.0, conferir=True)
    fpsl_ponte.criar_os(cliente_id=1, tipo_id=1, problema_id=1, situacao_id=1, prioridade_id=1, descricao="x", conferir=True)
    assert proc.chamadas == []
