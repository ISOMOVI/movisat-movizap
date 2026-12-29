"""Fase 1 (09/12): a permissão de visualização salva POR PÁGINA, por grupo.

🔵 Dele, 09/12: *"abrir inicialmente somente para o owner e depois irem para a
tela de permissões de visualização, que deve ter botão de salvar por página e
não por linha"*. E os grupos que vêm do FPSL (Financeiro, Contratual, Cadastro)
entram nesta mesma tela.

🚨 Escrito ANTES do conserto (M17.1). Pessoas de sentinela, apagadas antes e
depois (a suíte escreve no banco de PRODUÇÃO, que é o desenho da casa).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, permissao_paineis as pp  # noqa: E402
from movizap.config import settings  # noqa: E402

LOGIN = "teste_perm_pagina"
FORA_DO_GRUPO = "ZZ_9.9"   # concessão de OUTRA página: a página Painéis não pode apagá-la


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM tela_concedida WHERE atendente_id IN "
                   "(SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def duas():
    limpar()
    ids = []
    for i in (1, 2):
        ids.append(banco.um(
            "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
            "VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
            (f"Teste Pagina {i}", f"{LOGIN}{i}", f"{LOGIN}{i}@movisat.com.br"))["id"])
    yield ids
    limpar()


def _paineis():
    return sorted(pp.codigos_concediveis("Painéis"))


# 🆕 09/12 (tarde): "Estoque" entrou -- página própria na CFG_15.1 (EST_1.x).
# 🆕 16/12 (dele): *"coloque essa tela [Solicitações] na tela de permissões e
# qualquer outra que esteja faltando também"* -- entram "Atendimento" (só a
# FRM_1.1 é owner lá) e "Operacional" (OPE_1.1, 2.1, 3.1).
def test_os_grupos_concediveis_sao_os_sete():
    assert set(pp.GRUPOS_CONCEDIVEIS) == {"Painéis", "Financeiro", "Contratual", "Cadastro",
                                          "Estoque", "Atendimento", "Operacional"}


def test_solicitacoes_e_o_operacional_entram_na_tela_1612():
    codigos = pp.codigos_concediveis()
    # 28/12: o Hub Técnicos (OPE_2.1) deixou de ser owner (segue a tela Técnicos, `atendimento`):
    # sai daqui, porque só tela owner é concedida página a página.
    assert {"FRM_1.1", "OPE_1.1", "OPE_3.1"} <= codigos and "OPE_2.1" not in codigos
    assert pp.codigos_concediveis("Atendimento") == {"FRM_1.1"}, \
        "do Atendimento só a tela owner entra; as de perfil seguem pelo perfil"
    nomes = [p["nome"] for p in pp.grade()["grupos"]]
    assert "Atendimento" in nomes and "Operacional" in nomes


def test_configuracao_segue_fora_da_concessao_1612():
    # 🚨 A trava que não muda: nenhuma tela de Configuração é concedível --
    # nem os canais (CFG_1.1) nem a própria tela de permissões (CFG_15.1).
    assert not {c for c in pp.codigos_concediveis() if c.startswith("CFG_")}
    assert "Configuração" not in pp.GRUPOS_CONCEDIVEIS


def test_concessao_de_solicitacoes_abre_e_fecha_a_tela_1612(duas):
    a, _ = duas
    quem = banco.um("SELECT * FROM atendente WHERE id = %s", (a,))
    pp.definir_pagina("Atendimento", [{"atendente_id": a, "codigos": ["FRM_1.1"]}])
    assert "FRM_1.1" in pp.do_atendente(a)
    pp.definir_pagina("Atendimento", [{"atendente_id": a, "codigos": []}])
    assert "FRM_1.1" not in pp.do_atendente(a)
    assert quem["perfil"] == "atendimento"


def test_so_tela_owner_e_concedivel():
    # As telas atuais de Cadastro (Clientes, Contatos, Atendentes, Times) têm
    # permissão própria e NÃO entram: a concessão é para a tela que nasce owner.
    for t in pp.concediveis():
        assert t["permissao"] == "owner", t
        assert t["grupo"] in pp.GRUPOS_CONCEDIVEIS


def test_a_grade_traz_as_paginas():
    g = pp.grade()
    nomes = [p["nome"] for p in g["grupos"]]
    assert "Painéis" in nomes
    assert all(p["codigos"] for p in g["grupos"]), "página sem tela não aparece"


def test_salva_a_pagina_inteira_de_uma_vez(duas):
    a, b = duas
    p = _paineis()
    pp.definir_pagina("Painéis", [{"atendente_id": a, "codigos": p[:1]},
                                  {"atendente_id": b, "codigos": p[:2]}])
    assert pp.do_atendente(a) == set(p[:1])
    assert pp.do_atendente(b) == set(p[:2])


def test_uma_linha_invalida_nao_grava_NADA(duas):
    a, b = duas
    with pytest.raises(pp.TelaNaoConcedivel):
        pp.definir_pagina("Painéis", [{"atendente_id": a, "codigos": _paineis()[:1]},
                                      {"atendente_id": b, "codigos": ["CFG_1.1"]}])
    assert pp.do_atendente(a) == set(), "gravou metade da página"


def test_a_pagina_nao_mexe_no_que_e_de_outro_grupo(duas):
    a, _ = duas
    banco.executar("INSERT INTO tela_concedida (atendente_id, codigo_tela) VALUES (%s, %s)",
                   (a, FORA_DO_GRUPO))
    pp.definir_pagina("Painéis", [{"atendente_id": a, "codigos": []}])
    assert FORA_DO_GRUPO in pp.do_atendente(a)


def test_a_rota_da_pagina_devolve_a_grade_relida(duas):
    a, _ = duas
    with TestClient(main.app) as c:
        r = c.put("/api/config/permissao-paineis/pagina",
                  headers={"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"},
                  json={"grupo": "Painéis", "linhas": [{"atendente_id": a, "codigos": _paineis()[:1]}]})
    assert r.status_code == 200, r.text
    linha = next(x for x in r.json()["pessoas"] if x["atendente_id"] == a)
    assert set(linha["concedidas"]) == set(_paineis()[:1])
