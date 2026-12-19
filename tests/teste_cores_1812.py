"""O PERFIL DE CORES da pessoa (18/12/2026) — a conta do servidor, a gravação e a rota.

Mockup de 18/12; conta em `movizap/cores.py`, gravação em `movizap/preferencia.py`,
rota em `movizap/rotas_cores_1812.py`. Pessoa de sentinela ("zz_"), apagada antes e depois.
"""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, cores, main, preferencia, rotas_cores_1812  # noqa: E402

LOGIN = "zz_teste_cores_1812"
CASOS = RAIZ / "frontend" / "src" / "util" / "cores_casos_1812.json"


def limpar():
    banco.abrir()
    banco.executar("""DELETE FROM preferencia_atendente WHERE atendente_id IN
                      (SELECT id FROM atendente WHERE login = %s)""", (LOGIN,))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


@pytest.fixture()
def eu():
    limpar()
    aid = banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('Zz Teste Cores', %s, %s, 'x', 'atendimento', true) RETURNING id",
        (LOGIN, LOGIN + "@exemplo.invalid"))["id"]
    yield aid
    limpar()


# ---------------------------------------------------------------- a conta
def test_a_conta_do_servidor_e_a_mesma_da_tela():
    """🚨 Os casos foram gerados pela conta da TELA (`util/cores.js`); o servidor tem de dar o mesmo."""
    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    assert len(casos) >= 40
    for caso in casos:
        r = cores.calcular(caso["entrada"])
        assert r["vars"] == caso["vars"], caso["entrada"]
        for a, b in zip(r["linhas"], caso["linhas"]):
            assert (a["onde"], a["letra"], a["fundo"]) == (b["onde"], b["letra"], b["fundo"]), caso["entrada"]
            assert abs(a["razao"] - b["razao"]) < 0.002, caso["entrada"]


def test_toda_cor_da_roda_passa_4_5_nos_tres_acabamentos():
    pior, pares = 99, 0
    for h in range(0, 360, 15):
        for s in range(0, 101, 20):
            for l in range(0, 101, 8):
                cor = cores.hexa(cores.hsl2rgb(h, s, l))
                outra = cores.hexa(cores.hsl2rgb((h * 7 + 40) % 360, (s + 30) % 101, (l + 37) % 101))
                for a in cores.ACABAMENTOS:
                    for e in ({"menu": cor, "destaque": outra, "acabamento": a},
                              {"menu": outra, "destaque": cor, "acabamento": a}):
                        for linha in cores.calcular(e)["linhas"]:
                            pares += 1
                            pior = min(pior, linha["razao"])
    assert pares > 10000
    assert pior >= 4.5


@pytest.mark.parametrize("ruim", [
    {"menu": "azul", "destaque": "#2563EB", "acabamento": "fosco"},
    {"menu": "#04034D", "destaque": "#12", "acabamento": "fosco"},
    {"menu": "#04034D", "destaque": "#2563EB", "acabamento": "metalico"},
    None, "x",
])
def test_validar_recusa_o_que_nao_e_cor(ruim):
    assert cores.validar(ruim)["ok"] is False


def test_validar_recusa_par_abaixo_de_4_5(monkeypatch):
    """A conta nunca devolve par ruim; se um dia devolver, o servidor recusa em vez de gravar."""
    original = cores.calcular

    def com_par_ruim(e):
        r = original(e)
        r["linhas"][0]["razao"] = 3.9
        return r
    monkeypatch.setattr(cores, "calcular", com_par_ruim)
    r = cores.validar({"menu": "#04034D", "destaque": "#2563EB", "acabamento": "fosco"})
    assert r["ok"] is False and "Pouco contraste" in r["motivo"]


def test_destaque_claro_vira_tom_escuro_e_a_letra_do_botao_e_branca():
    r = cores.calcular({"menu": "#04034D", "destaque": "#FFFF00", "acabamento": "fosco"})
    assert r["vars"]["--acento-texto"] == "#FFFFFF"
    assert cores.contraste(cores.de_hex(r["vars"]["--acento"]), cores.BRANCO) >= 4.5
    assert r["vars"]["--acento"] != "#FFFF00"


# ---------------------------------------------------------------- gravação
def test_sem_perfil_e_o_painel_de_sempre(eu):
    assert preferencia.cores_da_pessoa(eu) is None
    assert preferencia.aparencia(eu)["cores"] is None


def test_gravar_ler_e_voltar_ao_movisat(eu):
    r = preferencia.definir_cores(eu, {"menu": "#e8792b", "destaque": "#2563eb", "acabamento": "brilhante"}, "roboto")
    assert r["ok"], r
    ap = preferencia.aparencia(eu)
    assert ap["cores"] == {"menu": "#E8792B", "destaque": "#2563EB", "acabamento": "brilhante"}
    assert (ap["fundo"], ap["letra"], ap["fonte"]) == ("navy", "branco", "roboto")
    assert preferencia.definir_cores(eu, None, "inter")["ok"]
    assert preferencia.aparencia(eu) == {"fundo": "navy", "letra": "branco", "fonte": "inter", "cores": None}


def test_recusa_sem_gravar(eu):
    assert not preferencia.definir_cores(eu, {"menu": "#XYZ", "destaque": "#2563EB", "acabamento": "fosco"}, "inter")["ok"]
    assert not preferencia.definir_cores(eu, None, "comic")["ok"]
    assert preferencia.cores_da_pessoa(eu) is None


# ---------------------------------------------------------------- a rota
def _app():
    app = FastAPI()
    app.include_router(rotas_cores_1812.router)
    return app


def test_rota_grava_e_recusa(eu):
    cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    c = TestClient(_app())
    ok = c.put("/api/eu/cores", headers=cab, json={
        "cores": {"menu": "#00E5FF", "destaque": "#00B8D9", "acabamento": "neon"}, "fonte": "inter"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["aparencia"]["cores"]["acabamento"] == "neon"
    lido = c.get("/api/eu/cores", headers=cab).json()
    assert lido["aparencia"]["cores"]["menu"] == "#00E5FF"
    assert lido["linhas"] and all(l["razao"] >= 4.5 for l in lido["linhas"])
    ruim = c.put("/api/eu/cores", headers=cab, json={
        "cores": {"menu": "#00E5FF", "destaque": "#00B8D9", "acabamento": "cromado"}, "fonte": "inter"})
    assert ruim.status_code == 422
    assert preferencia.cores_da_pessoa(eu)["acabamento"] == "neon"
    volta = c.put("/api/eu/cores", headers=cab, json={"cores": None, "fonte": "inter"})
    assert volta.status_code == 200 and volta.json()["aparencia"]["cores"] is None
    assert c.put("/api/eu/cores", json={"cores": None, "fonte": "inter"}).status_code in (401, 403)


def test_com_tema_no_ar_a_cor_pode_ser_trocada(eu):
    """🔵 18/12, dele: *"permitindo a troca de cor"* -- a rota nova não tem a trava de 17/12."""
    from movizap import tema
    assert tema.definir(eu, "natal")["ok"]
    assert tema.ativo(eu)
    cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    r = TestClient(_app()).put("/api/eu/cores", headers=cab, json={
        "cores": {"menu": "#141414", "destaque": "#2563EB", "acabamento": "fosco"}, "fonte": "inter"})
    assert r.status_code == 200, r.text


def test_a_rota_esta_no_app():
    """🚨 Só passa depois da linha de inclusão no `main.py` (o router é desta frente)."""
    caminhos = {(getattr(r, "path", ""), tuple(sorted(getattr(r, "methods", []) or []))) for r in main.app.routes}
    assert ("/api/eu/cores", ("PUT",)) in caminhos
    assert ("/api/eu/cores", ("GET",)) in caminhos
