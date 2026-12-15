# -*- coding: utf-8 -*-
r"""O chamado leva as observações para a OS que ele gerou (15/12).

🔵 A Erika achou: o chamado 9311 virou a OS 17239 e os prints que o Thiago pôs
nas observações do chamado não apareciam na OS. Dele: *"manter como está mas
trazer o log também, indicando quem colocou e quando, origem também"*.

O que se protege (escrito ANTES do código):
  · cada observação viva do chamado chega a CADA OS nascida com o mesmo texto,
    autor e horário, e com o anexo apontando para o mesmo arquivo;
  · observação apagada e o recado "OS gerada por este chamado" não vão;
  · a OS ganha uma linha `[sistema]` com a origem (chamado, formulário), quem
    gerou e quem colocou cada observação e quando;
  · o formulário ganha o número da OS só se estava vazio;
  · sem OS nascida nada é levado; falha ao levar não derruba a geração e fica dita;
  · a ficha da OS (`passagem.observacoes`) enxerga o que chegou;
  · placa com espaço no CAMPO da placa vale; no texto livre, não.

🚨 O FPSL é fingido NA BORDA (`chamado_os._fpsl`). O banco é o real: card,
formulário e OS (99911/99912, números que não existem) são de sentinela e saem.
"""
import datetime as dt
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from movizap import banco, chamado_gera_os as chamado_os, passagem  # noqa: E402

TITULO = "ZZ-1512-leva-obs-sentinela"
SENTINELA = {"ZZ_SENTINELA": "leva-obs-1512"}
OS_A, OS_B = 99911, 99912
FUSO = dt.timezone(dt.timedelta(hours=-3))


class Resp:
    def __init__(self, status, corpo):
        self.status_code = status
        self._corpo = corpo

    def json(self):
        return self._corpo


def _limpar():
    banco.executar("DELETE FROM pipeline_card WHERE titulo = %s", (TITULO,))
    banco.executar("DELETE FROM os_observacao WHERE numero_os IN (%s, %s)", (OS_A, OS_B))
    banco.executar("DELETE FROM formulario_solicitacao WHERE valores @> %s::jsonb",
                   (json.dumps(SENTINELA),))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


@pytest.fixture
def autor():
    return banco.um("SELECT id, nome FROM atendente WHERE nome IS NOT NULL ORDER BY id LIMIT 1")


@pytest.fixture
def chamado(autor):
    """Card da Operação com formulário e 4 observações: 2 vivas (uma com
    anexo), 1 apagada e o recado de OS gerada de uma rodada anterior."""
    form = banco.um("SELECT id, titulo FROM formulario ORDER BY id LIMIT 1")
    sol = banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores, estado) "
                   "VALUES (%s, %s::jsonb, 'concluida') RETURNING id",
                   (form["id"], json.dumps(SENTINELA)))["id"]
    aba = banco.um("SELECT id FROM painel_aba WHERE codigo_tela = 'PNL_1.1'")
    etapa = banco.um("SELECT id FROM pipeline_etapa WHERE aba_id = %s ORDER BY ordem LIMIT 1",
                     (aba["id"],))
    card = banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo, solicitacao_id) "
                    "VALUES (%s, %s, %s, %s) RETURNING id",
                    (aba["id"], etapa["id"], TITULO, sol))["id"]

    def obs(texto, em, apagada=False):
        return banco.um(
            "INSERT INTO os_observacao (solicitacao_id, texto, atendente_id, em, apagada_em) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (sol, texto, autor["id"], em, em if apagada else None))["id"]

    t1 = dt.datetime(2026, 12, 15, 9, 8, 34, tzinfo=FUSO)
    t2 = dt.datetime(2026, 12, 15, 9, 9, 9, tzinfo=FUSO)
    com_anexo = obs("(anexo) print.png", t1)
    banco.executar("INSERT INTO os_observacao_arquivo (observacao_id, nome_original, caminho, "
                   "bytes, mime) VALUES (%s, 'print.png', '/zz/sentinela/print.png', 10, 'image/png')",
                   (com_anexo,))
    obs("cliente disse que o veículo está na garagem", t2)
    obs("isto foi apagado", t2, apagada=True)
    obs(f"{chamado_os.MARCA_DA_GERADA} nº 1 (Manutenção).", t2)
    yield {"card": card, "sol": sol, "form": form, "t1": t1, "t2": t2}
    _limpar()


def _fpsl(monkeypatch, criadas):
    def falso(usuario, metodo, sub, query, corpo, tipo):
        if sub.startswith("lote/"):
            return Resp(200, {"lote": {"perfil": "manutencao_local"}})
        if sub == "os/gerar":
            return Resp(200, {"criadas": criadas})
        return Resp(200, {"ok": True})
    monkeypatch.setattr(chamado_os, "_fpsl", falso)


def _corpo():
    return json.dumps({"perfil": "manutencao_local", "lote": "a1b2c3d4e5f6",
                       "cliente_id": 1, "confirmar": True, "placas": []}).encode()


def _da_os(numero):
    return banco.varios("SELECT id, texto, atendente_id, em FROM os_observacao "
                        "WHERE numero_os = %s ORDER BY em, id", (numero,))


DUAS = [{"ok": True, "numero_ordem": OS_A}, {"ok": True, "numero_ordem": OS_B}]


def test_cada_os_nascida_recebe_as_vivas_com_autor_horario_e_anexo(monkeypatch, chamado, autor):
    _fpsl(monkeypatch, DUAS)
    usuario = {"id": autor["id"], "nome": "Quem Gerou"}
    st, d = chamado_os.gerar(chamado["card"], usuario, _corpo())
    assert st == 200 and d["os_geradas"] == [OS_A, OS_B] and d["observacoes_levadas"] == 2
    for numero in (OS_A, OS_B):
        linhas = _da_os(numero)
        copias = [x for x in linhas if not x["texto"].startswith("[sistema]")]
        assert [x["texto"] for x in copias] == ["(anexo) print.png",
                                                "cliente disse que o veículo está na garagem"]
        assert [x["em"] for x in copias] == [chamado["t1"], chamado["t2"]]
        assert all(x["atendente_id"] == autor["id"] for x in copias)
        anexo = banco.um("SELECT caminho, nome_original FROM os_observacao_arquivo "
                         "WHERE observacao_id = %s", (copias[0]["id"],))
        assert anexo == {"caminho": "/zz/sentinela/print.png", "nome_original": "print.png"}
        assert not any("apagado" in x["texto"] or chamado_os.MARCA_DA_GERADA in x["texto"]
                       for x in linhas)


def test_o_log_diz_origem_quem_gerou_e_quem_colocou_e_quando(monkeypatch, chamado, autor):
    _fpsl(monkeypatch, [{"ok": True, "numero_ordem": OS_A}])
    chamado_os.gerar(chamado["card"], {"id": autor["id"], "nome": "Quem Gerou"}, _corpo())
    logs = [x["texto"] for x in _da_os(OS_A) if x["texto"].startswith("[sistema]")]
    assert len(logs) == 1
    texto = logs[0]
    assert f"chamado #{chamado['card']}" in texto
    assert f"nº {chamado['sol']}" in texto and (chamado["form"]["titulo"] or "?") in texto
    assert "por Quem Gerou" in texto
    assert f"{autor['nome']} 15/12 09:08" in texto and f"{autor['nome']} 15/12 09:09" in texto


def test_a_ficha_da_os_enxerga_o_que_chegou(monkeypatch, chamado, autor):
    _fpsl(monkeypatch, [{"ok": True, "numero_ordem": OS_A}])
    chamado_os.gerar(chamado["card"], {"id": autor["id"], "nome": "X"}, _corpo())
    vistas = passagem.observacoes(OS_A)
    assert len(vistas) == 3
    assert {v["quem"] for v in vistas} == {autor["nome"]}
    anexos = passagem.anexos_de([v["id"] for v in vistas])
    assert sum(len(a) for a in anexos.values()) == 1


def test_o_formulario_ganha_o_numero_da_primeira_os(monkeypatch, chamado):
    _fpsl(monkeypatch, DUAS)
    chamado_os.gerar(chamado["card"], {"id": None, "nome": "X"}, _corpo())
    assert banco.um("SELECT numero_ordem FROM formulario_solicitacao WHERE id = %s",
                    (chamado["sol"],))["numero_ordem"] == str(OS_A)


def test_numero_ja_gravado_no_formulario_nao_e_trocado(monkeypatch, chamado):
    banco.executar("UPDATE formulario_solicitacao SET numero_ordem = '12345' WHERE id = %s",
                   (chamado["sol"],))
    _fpsl(monkeypatch, [{"ok": True, "numero_ordem": OS_A}])
    chamado_os.gerar(chamado["card"], {"id": None, "nome": "X"}, _corpo())
    assert banco.um("SELECT numero_ordem FROM formulario_solicitacao WHERE id = %s",
                    (chamado["sol"],))["numero_ordem"] == "12345"


def test_sem_os_nascida_nada_e_levado(monkeypatch, chamado):
    _fpsl(monkeypatch, [{"ok": False, "erro": "recusou"}])
    st, d = chamado_os.gerar(chamado["card"], {"id": None, "nome": "X"}, _corpo())
    assert st == 200 and d["chamado_finalizado"] is False
    assert _da_os(OS_A) == [] and "observacoes_levadas" not in d
    assert banco.um("SELECT numero_ordem FROM formulario_solicitacao WHERE id = %s",
                    (chamado["sol"],))["numero_ordem"] is None


def test_falha_ao_levar_nao_derruba_a_geracao_e_fica_dita(monkeypatch, chamado):
    _fpsl(monkeypatch, [{"ok": True, "numero_ordem": OS_A}])

    def quebra(*a, **k):
        raise RuntimeError("banco caiu")
    monkeypatch.setattr(chamado_os, "levar_ao_nascer", quebra)
    st, d = chamado_os.gerar(chamado["card"], {"id": None, "nome": "X"}, _corpo())
    assert st == 200 and d["chamado_finalizado"] is True and d["os_geradas"] == [OS_A]
    assert d["observacoes_levadas"] is None


def test_chamado_sem_formulario_leva_so_o_log(monkeypatch):
    aba = banco.um("SELECT id FROM painel_aba WHERE codigo_tela = 'PNL_1.1'")
    etapa = banco.um("SELECT id FROM pipeline_etapa WHERE aba_id = %s ORDER BY ordem LIMIT 1",
                     (aba["id"],))
    card = banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo) VALUES (%s, %s, %s) "
                    "RETURNING id", (aba["id"], etapa["id"], TITULO))["id"]
    try:
        _fpsl(monkeypatch, [{"ok": True, "numero_ordem": OS_A}])
        st, d = chamado_os.gerar(card, {"id": None, "nome": "X"}, _corpo())
        assert st == 200 and d["observacoes_levadas"] == 0
        textos = [x["texto"] for x in _da_os(OS_A)]
        assert textos == [f"[sistema] OS gerada do chamado #{card} por X."]
    finally:
        _limpar()


@pytest.mark.parametrize("valor,esperado", [
    ("GGA 5B15", ["GGA5B15"]), ("gga-5b15", ["GGA5B15"]), ("GGA5B15", ["GGA5B15"])])
def test_placa_com_espaco_no_campo_da_placa(valor, esperado):
    d = chamado_os.converter({"id": 1}, None,
                             [{"nosso_nome": "veiculo-e-placa-somente-se-for-referente",
                               "valor": [valor]}])
    assert d["placas"] == esperado


def test_espaco_no_texto_livre_nao_vira_placa():
    d = chamado_os.converter({"id": 1}, None,
                             [{"nosso_nome": "detalhe-a-ocorrencia",
                               "valor": "parou no DIA 0912 e voltou"}])
    assert d["placas"] == []
