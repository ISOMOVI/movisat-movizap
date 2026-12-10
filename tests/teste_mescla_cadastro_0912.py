"""A mescla do Cadastro FPSL × MoviZap (09/12/2026): 2.2c, 2.2d e 2.3.

🚨 Escrito ANTES do código (M17.1). As linhas de teste usam documento e
`harmonit_id` próprios (prefixo 9988 / 99770) e são apagadas no fim.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco  # noqa: E402
from movizap.config import settings  # noqa: E402

DOC_NOVO = "99887766000155"
HID = "9977001"
CHAVE = "zz-chave-mescla-0912"


@pytest.fixture(autouse=True)
def limpo():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


def _limpar():
    banco.executar("DELETE FROM cliente WHERE documento = %s OR harmonit_id = %s", (DOC_NOVO, HID))


# ── 2.2c: o plano, sem banco ───────────────────────────────────────────────────

def _e(d, razao, origem="harmonit", **kw):
    return {"documento": d, "razao": razao, "fantasia": kw.get("fantasia"),
            "email": kw.get("email"), "origem": origem, "harmonit_id": kw.get("hid"),
            "tipo_pessoa": 1, "ativo": True}


def _c(i, d, nome, **kw):
    return {"id": i, "documento": d, "nome": nome, "nome_fantasia": kw.get("fantasia"),
            "email": kw.get("email"), "revisar": False, "motivo_revisao": None}


def test_plano_n_para_1_criar_e_a_conferir():
    from movizap import sync_fpsl as s
    ents = [_e("11222333000144", "HORSE LOCADORA", email="h@x.com"),
            _e("55666777000188", "SO NO FPSL", origem="contrato"),
            _e("00000000000000", "ZERADO NAO E DOCUMENTO")]
    cls = [_c(1, "11222333000144", "HORSE LOCADORA LTDA."),           # muda o nome
           _c(2, "11.222.333/0001-44", "HORSE LOCADORA", email="h@x.com"),  # já igual
           _c(3, "", "SEM DOC"),
           _c(4, None, "41.131.669/0001-08"),                          # CNPJ no nome, sem ficha
           _c(5, "00000000000000", "ZERADO")]
    p = s.plano(ents, cls)
    r = p["resumo"]
    assert r["documentos_n_para_1"] == 1 and r["clientes_casados"] == 2
    assert r["criar"] == 1                       # só o SO NO FPSL; zerado não vira entidade
    assert r["a_conferir"] == 3                  # 3, 4 (CNPJ sem ficha) e 5 (zerado)
    att = [a for a in p["acoes"] if a["acao"] == "atualizar"]
    assert [(a["cliente_id"], sorted(a["campos"])) for a in att] == [(1, ["email", "nome"])]


def test_cnpj_no_nome_casa_quando_ha_ficha():
    from movizap import sync_fpsl as s
    p = s.plano([_e("41131669000108", "MELHORES MANIAS")], [_c(9, "", "41.131.669/0001-08")])
    # casa (não cria) e, na mesma rodada, troca o "nome" que era o CNPJ pela razão.
    assert [a["acao"] for a in p["acoes"]] == ["casar_pelo_nome", "atualizar"]
    assert p["acoes"][1]["campos"] == {"nome": "MELHORES MANIAS"}


def test_email_vazio_no_fpsl_nao_apaga_o_do_movizap():
    from movizap import sync_fpsl as s
    p = s.plano([_e("11222333000144", "X")], [_c(1, "11222333000144", "X", email="tem@x.com")])
    assert p["acoes"] == []


# ── 2.2c: gravar (precisa da migração 133) ─────────────────────────────────────

def test_criar_grava_origem_fpsl_sem_mudar_ids():
    from movizap import sync_fpsl as s
    antes = banco.um("SELECT max(id) AS m FROM cliente")["m"]
    msg = s.aplicar({"acao": "criar", "documento": DOC_NOVO,
                     "entidade": _e(DOC_NOVO, "ZZ TESTE MESCLA", origem="contrato")})
    linha = banco.um("SELECT id, origem, nome, harmonit_id FROM cliente WHERE documento = %s", (DOC_NOVO,))
    assert linha["origem"] == "fpsl" and linha["nome"] == "ZZ TESTE MESCLA"
    assert linha["harmonit_id"] is None and linha["id"] > antes
    assert "origem fpsl" in msg


# ── 2.2d: o sync do Harmonit não escreve a identidade com a fonte FPSL ────────

def test_sync_harmonit_nao_sobrescreve_identidade_com_fonte_fpsl():
    from movizap import sync
    bruto = {"id": int(HID), "nome": "ZZ DO HARMONIT", "nomeFantasia": "ZZ H",
             "cnpJ_CPF": DOC_NOVO, "tipoPessoa": 1, "ativo": True,
             "contatoPrincipal": {"email": "h@x.com"}}
    with banco.cursor() as cur:
        cid, _ = sync._gravar_cliente(cur, bruto)
    banco.executar("UPDATE cliente SET nome = 'ZZ DO FPSL', email = 'f@x.com' WHERE id = %s", (cid,))
    with banco.cursor() as cur:
        sync._gravar_cliente(cur, bruto, fonte_fpsl=True)
    l = banco.um("SELECT nome, email FROM cliente WHERE id = %s", (cid,))
    assert (l["nome"], l["email"]) == ("ZZ DO FPSL", "f@x.com")
    with banco.cursor() as cur:
        sync._gravar_cliente(cur, bruto)          # fonte Harmonit: o de sempre
    assert banco.um("SELECT nome FROM cliente WHERE id = %s", (cid,))["nome"] == "ZZ DO HARMONIT"


# ── 2.3: a rota de leitura dos contatos ───────────────────────────────────────

def test_rota_de_contatos_exige_a_chave_e_devolve(monkeypatch):
    from fastapi.testclient import TestClient
    from movizap import main
    monkeypatch.setattr(settings, "ponte_fpsl_segredo", CHAVE)
    cl = TestClient(main.app)
    assert cl.get("/api/ponte-fpsl/contatos?documento=11222333000144").status_code == 401
    real = banco.um("SELECT c.documento FROM cliente c JOIN contato ct ON ct.cliente_id = c.id "
                    "WHERE length(regexp_replace(coalesce(c.documento,''),'[^0-9]','','g')) = 14 "
                    "AND c.documento !~ '^0+$' LIMIT 1")
    r = cl.get(f"/api/ponte-fpsl/contatos?documento={real['documento']}",
               headers={"X-Ponte-Key": CHAVE})
    assert r.status_code == 200
    d = r.json()
    assert d["clientes"] and d["contatos"]
    assert set(d["contatos"][0]) == {"id", "nome", "relacao", "email", "ativo", "telefones"}


def test_duplicado_do_harmonit_recebe_so_a_razao():
    """HORSE (09/12): dois cadastros do ERP com o mesmo CNPJ e fantasias
    diferentes; a ficha do FPSL guarda um só. N→1 na razão; fantasia e
    e-mail do outro cadastro ficam."""
    from movizap import sync_fpsl as s
    e = _e("23076958000161", "HORSE LTDA.", fantasia="UNICAMP", email="u@x.com", hid=90923)
    c1 = {**_c(951, "23076958000161", "HORSE LTDA", fantasia="SANASA", email="s@x.com"), "harmonit_id": "30801"}
    c2 = {**_c(952, "23076958000161", "HORSE LTDA", fantasia="X"), "harmonit_id": "90923"}
    p = s.plano([e], [c1, c2])
    acoes = {a["cliente_id"]: a for a in p["acoes"]}
    assert acoes[951]["campos"] == {"nome": "HORSE LTDA."}
    assert acoes[952]["campos"] == {"nome": "HORSE LTDA.", "nome_fantasia": "UNICAMP", "email": "u@x.com"}
    assert p["resumo"]["duplicado_no_harmonit"] == 1


def test_cpf_em_cadastros_diferentes_nao_renomeia():
    """09/12: o mesmo CPF em dois cadastros do ERP eram pessoas diferentes."""
    from movizap import sync_fpsl as s
    e = _e("76166766858", "THIAGO TECNICO", hid=30705)
    c = {**_c(1392, "76166766858", "RELISON POSSIDONIO"), "harmonit_id": "30665"}
    p = s.plano([e], [c])
    assert [a["acao"] for a in p["acoes"]] == ["cpf_em_cadastros_diferentes"]
    assert s.executar.__code__.co_consts  # o executar existe


def test_entidade_do_erp_ainda_sem_cliente_espera_o_sync_do_harmonit():
    from movizap import sync_fpsl as s
    p = s.plano([_e("11222333000144", "NOVO NO ERP", hid=555)], [])
    assert [a["acao"] for a in p["acoes"]] == ["espera_sync_harmonit"]
    assert p["resumo"]["criar"] == 0
