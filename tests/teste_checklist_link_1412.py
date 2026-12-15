# -*- coding: utf-8 -*-
r"""O checklist do técnico pelo LINK da OS (14/12) -- por HTTP, no app de verdade.

🔵 Dele, 14/12: o técnico preenche no navegador por um link *"específico para aquela OS"* que
*"depois expirará"*; o operador gera o link e *"abre a conversa dele do movizap já com o link no
corpo de texto"*. O que se protege:
  · as duas rotas `/api/publico/checklist/<token>` NÃO pedem login (o token é o segredo), e link
    inválido, vencido, usado ou cancelado devolve 404 com a MESMA frase;
  · token fora do formato nem chega ao FPSL interno;
  · o envio é repassado como chegou (multipart), com teto de tamanho; a recusa do FPSL interno
    (o que falta) volta com a frase dele; serviço fora do ar vira 502, não 500;
  · a rota do operador exige a tela OPE_1.1; devolve o link público, a validade, o telefone do
    técnico pela ficha dele e o texto pronto;
  · as rotas ficam antes do curinga da SPA e dentro de `/api/publico/` (o único caminho de API
    que o domínio público deixa passar).
🚨 Os duplos ficam NA BORDA: a rede do FPSL interno e o banco do MoviZap.
"""
import json
import pathlib
import sys

import httpx
import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, checklist_link, main  # noqa: E402
from movizap import ponte_fpsl_interno as ponte  # noqa: E402

TOKEN = "Xk3vQ0aB1cD2eF3gH4iJ5kL6mN7oP8qR"
OWNER = {"id": 1, "nome": "Dono de Teste", "owner": True, "permissoes": []}
COMUM = {"id": 2, "nome": "Atendente de Teste", "owner": False, "permissoes": ["atendimento"], "telas_concedidas": []}
CONTEXTO = {"os": {"numero": 17251, "servico": "INSTALAÇÃO", "cliente": "Pastelaria Velasco", "cidade": "Campinas/SP", "placa": "ABC1D23", "veiculo": "FIAT/STRADA", "descricao": None},
            "tecnico": "Franck Silva", "agendada_para": "2026-12-15T09:00", "expira_em": "2026-12-17T18:30:00+00:00", "modelo": {"slug": "checklist-servico", "titulo": "Checklist do serviço", "campos": []}}
FICHA = {"os": {"numero": 17251, "produto_descricao": "INSTALAÇÃO", "placa": "ABC1D23", "cliente_nome": "Pastelaria Velasco"},
         "tecnicos": [{"nome": "Outro", "tecnico_id": 5, "responsavel": 0}, {"nome": "Franck Silva", "tecnico_id": 12, "responsavel": 1}]}


class _Resp:
    def __init__(self, status, corpo): self.status_code, self._c = status, corpo
    def json(self):
        if self._c is None: raise ValueError("sem corpo")
        return self._c


@pytest.fixture()
def borda(monkeypatch):
    b = {"pedidos": [], "respostas": {}, "erro": None, "telefone": "+5519999990000", "consultas": []}

    def repassar(usuario, metodo, caminho, query, corpo, tipo):
        b["pedidos"].append({"quem": usuario.get("nome"), "metodo": metodo, "caminho": caminho, "corpo": corpo, "tipo": tipo})
        if b["erro"]: raise b["erro"]
        return b["respostas"].get((metodo, caminho), _Resp(404, {"detail": "Este link não vale mais."}))

    def um(sql, params=()):
        b["consultas"].append(params)
        return {"telefone": b["telefone"]}

    monkeypatch.setattr(ponte, "repassar", repassar)
    monkeypatch.setattr(banco, "um", um)
    return b


@pytest.fixture()
def como():
    def entrar(usuario):
        main.app.dependency_overrides[auth.get_usuario] = lambda: usuario
    yield entrar
    main.app.dependency_overrides.pop(auth.get_usuario, None)


cli = TestClient(main.app)
MULTI = {"valores": (None, "{}"), "arquivos": ("foto__foto.jpg", b"\xff\xd8\xffabc", "image/jpeg")}


def test_abrir_nao_pede_login_e_devolve_o_contexto(borda):
    borda["respostas"][("GET", f"checklist/link/{TOKEN}")] = _Resp(200, CONTEXTO)
    r = cli.get(f"/api/publico/checklist/{TOKEN}")
    assert r.status_code == 200 and r.json() == CONTEXTO
    assert borda["pedidos"][0]["caminho"] == f"checklist/link/{TOKEN}" and borda["pedidos"][0]["quem"] == "link do checklist"


@pytest.mark.parametrize("status", [404])
def test_link_que_nao_vale_e_404_com_a_frase_unica(borda, status):
    r = cli.get(f"/api/publico/checklist/{TOKEN}")
    assert r.status_code == 404 and r.json()["detail"] == "Este link não vale mais."
    r = cli.post(f"/api/publico/checklist/{TOKEN}", files=MULTI)
    assert r.status_code == 404 and r.json()["detail"] == "Este link não vale mais."


@pytest.mark.parametrize("ruim", ["curto", "com espaco dentro do token aqui", "a" * 90, "..%2F..%2Fos%2F1"])
def test_token_fora_do_formato_nem_chega_ao_servico(borda, ruim):
    assert cli.get(f"/api/publico/checklist/{ruim}").status_code == 404
    assert cli.post(f"/api/publico/checklist/{ruim}", files=MULTI).status_code in (404, 405)      # com barra no meio, nem casa com a rota
    assert borda["pedidos"] == []


def test_responder_repassa_o_multipart_como_chegou(borda):
    borda["respostas"][("POST", f"checklist/link/{TOKEN}/resposta")] = _Resp(200, {"id": 9})
    r = cli.post(f"/api/publico/checklist/{TOKEN}", files=MULTI)
    assert r.status_code == 200 and r.json() == {"id": 9}
    p = borda["pedidos"][0]
    assert p["metodo"] == "POST" and p["tipo"].startswith("multipart/form-data; boundary=") and b"\xff\xd8\xffabc" in p["corpo"] and b'name="valores"' in p["corpo"]


def test_a_recusa_do_checklist_volta_com_a_frase_do_servico(borda):
    borda["respostas"][("POST", f"checklist/link/{TOKEN}/resposta")] = _Resp(422, {"detail": "Assinatura do técnico: falta."})
    r = cli.post(f"/api/publico/checklist/{TOKEN}", files=MULTI)
    assert r.status_code == 422 and r.json()["detail"] == "Assinatura do técnico: falta."


def test_envio_que_nao_e_multipart_ou_passa_do_teto_e_recusado(borda, monkeypatch):
    assert cli.post(f"/api/publico/checklist/{TOKEN}", json={"valores": "{}"}).status_code == 422
    monkeypatch.setattr(checklist_link, "TETO_DO_ENVIO", 10)
    r = cli.post(f"/api/publico/checklist/{TOKEN}", files=MULTI)
    assert r.status_code == 422 and "28 MB" in r.json()["detail"] and borda["pedidos"] == []


def test_servico_fora_do_ar_e_502_nao_500(borda):
    borda["erro"] = httpx.ConnectError("fora")
    assert cli.get(f"/api/publico/checklist/{TOKEN}").status_code == 502
    assert cli.post(f"/api/publico/checklist/{TOKEN}", files=MULTI).status_code == 502


def test_para_o_tecnico_exige_login_e_a_tela(borda, como):
    assert cli.post("/api/operacional/os/17251/checklist/para-o-tecnico").status_code == 401
    como(COMUM)
    assert cli.post("/api/operacional/os/17251/checklist/para-o-tecnico").status_code == 403
    assert borda["pedidos"] == []


def test_para_o_tecnico_devolve_link_validade_telefone_e_texto(borda, como):
    como(OWNER)
    borda["respostas"][("POST", "os/17251/checklist/link")] = _Resp(200, {"token": TOKEN, "expira_em": "2026-12-17T18:30:00+00:00", "criado_por": "movizap:Dono de Teste"})
    borda["respostas"][("GET", "os/17251")] = _Resp(200, FICHA)
    r = cli.post("/api/operacional/os/17251/checklist/para-o-tecnico")
    j = r.json()
    assert r.status_code == 200 and j["link"] == f"https://forms.movisat.com.br/f/checklist?c={TOKEN}" and j["tecnico"] == "Franck Silva" and j["telefone"] == "+5519999990000"
    assert j["texto"] == f"Olá, Franck! Segue o checklist da OS 17251 (INSTALAÇÃO · ABC1D23 · Pastelaria Velasco).\nPreencha pelo link, que vale até 17/12 15:30:\n{j['link']}"
    assert borda["consultas"] == [(12,)]                                   # o telefone é o do técnico RESPONSÁVEL
    assert [p["quem"] for p in borda["pedidos"]] == ["Dono de Teste", "Dono de Teste"]


def test_para_o_tecnico_repassa_a_recusa_de_gerar(borda, como):
    como(OWNER)
    borda["respostas"][("POST", "os/17251/checklist/link")] = _Resp(422, {"detail": "Agende o técnico na OS antes de gerar o link do checklist."})
    r = cli.post("/api/operacional/os/17251/checklist/para-o-tecnico")
    assert r.status_code == 422 and "Agende o técnico" in r.json()["detail"]


def test_tecnico_sem_telefone_na_ficha_devolve_vazio(borda, como):
    como(OWNER); borda["telefone"] = None
    borda["respostas"][("POST", "os/17251/checklist/link")] = _Resp(200, {"token": TOKEN, "expira_em": "2026-12-17T18:30:00+00:00"})
    borda["respostas"][("GET", "os/17251")] = _Resp(200, FICHA)
    assert cli.post("/api/operacional/os/17251/checklist/para-o-tecnico").json()["telefone"] is None


def test_as_rotas_ficam_antes_do_curinga_e_no_caminho_que_o_dominio_publico_deixa_passar():
    caminhos = [getattr(r, "path", "") for r in main.app.routes]
    for c in ("/api/publico/checklist/{token}", "/api/operacional/os/{numero}/checklist/para-o-tecnico"):
        assert caminhos.index(c) < caminhos.index("/{caminho:path}")
    assert caminhos.count("/api/publico/checklist/{token}") == 2            # GET e POST


def test_para_o_tecnico_leva_o_tipo_de_checklist_escolhido(borda, como):
    """🔵 Dele, 14/12: as perguntas são salvas *"por tipo de OS"*; o operador pode escolher o tipo ao gerar o link."""
    como(OWNER)
    borda["respostas"][("POST", "os/17251/checklist/link")] = _Resp(200, {"token": TOKEN, "expira_em": "2026-12-17T18:30:00+00:00", "modelo": "retirada", "modelo_titulo": "Retirada"})
    borda["respostas"][("GET", "os/17251")] = _Resp(200, FICHA)
    consultas = []
    antigo = ponte.repassar
    def espia(usuario, metodo, caminho, query, corpo, tipo):
        consultas.append((caminho, query)); return antigo(usuario, metodo, caminho, query, corpo, tipo)
    import movizap.checklist_link as cl
    cl.ponte.repassar = espia
    try:
        r = cli.post("/api/operacional/os/17251/checklist/para-o-tecnico?modelo=retirada")
        assert r.status_code == 200 and r.json()["modelo"] == "retirada" and r.json()["modelo_titulo"] == "Retirada"
        assert ("os/17251/checklist/link", "modelo=retirada") in consultas
        consultas.clear()
        cli.post("/api/operacional/os/17251/checklist/para-o-tecnico")
        assert ("os/17251/checklist/link", "") in consultas                 # sem escolha: o serviço decide pelo tipo da OS
    finally:
        cl.ponte.repassar = antigo
