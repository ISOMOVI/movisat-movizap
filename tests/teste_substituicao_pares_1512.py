# -*- coding: utf-8 -*-
r"""O formulário de Substituição grava "Sai: ... → Entra: ..." (15/12, migrações 152 e 153).

🔵 Dele, 15/12: *"formulario de substituição, precisa ter veiculo que saira e que
entrara, pode ser um ao lado do outro ... para quando os dados entrarem ficarem
'sai: -> Entra:'"*. Mockup aprovado no mesmo dia.

O que se protege:
  · o valor gravado é a lista de textos de sempre, uma linha por par, na forma
    `Sai: PLACA · MODELO → Entra: PLACA · MODELO` (placa normalizada; modelo opcional);
  · o servidor recusa: linha fora da forma, placa faltando em qualquer lado, placa
    que entra igual à que sai, e a mesma placa saindo em dois pares;
  · a quantidade é CONTADA pelo servidor -- o que a tela mandar ali não é lido;
  · quem liga é o dado (`validacao` do campo): sem a marca, o campo continua texto livre;
  · a carga (`scripts/carregar_formularios.py`) leva as duas marcas, senão a próxima
    carga devolveria o campo ao texto livre;
  · por HTTP, no app de verdade: 201 com o texto pronto gravado, 400 com a frase.

🚨 O formulário de teste é de SENTINELA (código ZZ_TESTE_SUBST, sem painel: não nasce
card), criado da MESMA definição do Bitrix da Substituição (id 16) e apagado no fim.
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, formularios, main  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

RAIZ = Path("/home/claude/movizap_painel")
MAPA = json.loads((RAIZ / "dados" / "formularios_bitrix" / "mapa_bruto.json").read_text(encoding="utf-8"))
CODIGO, SLUG = "ZZ_TESTE_SUBST", "zz-teste-subst"
PARES, QTD = "substituicao-de-veiculos", "quantidade-de-veiculos-que-serao-substit"
MARCAS = {PARES: formularios.REGRA_PARES, QTD: formularios.REGRA_CONTA}


def apagar():
    banco.executar("DELETE FROM formulario_solicitacao WHERE formulario_id IN "
                   "(SELECT id FROM formulario WHERE codigo = %s)", (CODIGO,))
    banco.executar("DELETE FROM formulario WHERE codigo = %s", (CODIGO,))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    apagar()
    yield
    banco.abrir()
    apagar()


@pytest.fixture(autouse=True)
def contador_limpo():
    """O contador de envios por IP sobrevive ao processo; apaga SÓ a chave do TestClient."""
    import sqlite3
    from movizap import ratelimit

    def zerar():
        try:
            with sqlite3.connect(ratelimit.ARQUIVO) as conn:
                conn.execute("DELETE FROM eventos WHERE chave = ?", ("formulario|testclient",))
        except sqlite3.Error:
            pass
    zerar()
    yield
    zerar()


def criar(validacoes):
    apagar()
    formularios.gravar_definicao(MAPA["16"], codigo=CODIGO, slug=SLUG, setor="Teste",
                                 titulo="zz Teste de substituição", formato="novo", validacoes=validacoes)
    banco.executar("UPDATE formulario SET ativo = true WHERE codigo = %s", (CODIGO,))
    return formularios.definicao(SLUG, so_ativo=False)


@pytest.fixture(scope="module")
def d(pool):
    return criar(MARCAS)


def campo(d, nosso):
    return next(c for c in d["campos"] if c["nosso_nome"] == nosso)


def preenchido(d, pares, **mais):
    """Todos os obrigatórios visíveis com um valor que passa; os pares são os do teste."""
    valores = {campo(d, PARES)["nome"]: pares}
    for _ in range(4):                       # as regras de exibição abrem campos conforme a resposta
        de_pe = formularios.visiveis(d, valores)
        for c in d["campos"]:
            if c["nome"] in valores or c["nome"] not in de_pe or not c["obrigatorio"]:
                continue
            if c["tipo"] in ("file",) or c["tipo"] in formularios.TIPOS_DECORATIVOS:
                continue
            if c["tipo"] == "list":
                valores[c["nome"]] = str(c["opcoes"][0]["value"])
            elif c["tipo"] == "email":
                valores[c["nome"]] = "zz@teste.movisat"
            elif c["tipo"] == "phone":
                valores[c["nome"]] = "11999990000"
            elif c["tipo"] == "double":
                valores[c["nome"]] = "12345678000195"
            else:
                valores[c["nome"]] = "zz teste"
    valores.update(mais)
    return valores


def recusa(d, pares):
    with pytest.raises(DadoInvalido) as e:
        formularios.validar(d, preenchido(d, pares))
    return str(e.value)


# ── a regra, direto no validador ───────────────────────────────────────────
def test_grava_a_linha_pronta_com_a_placa_normalizada(d):
    limpo = formularios.validar(d, preenchido(d, [
        "Sai: abc-1d23 · Fiat/Strada → Entra: xyz 9z99 ·  vw/saveiro ",
        "sai: EYU 1B67 -> entra: FWC5G60"]))
    assert limpo[campo(d, PARES)["nome"]] == [
        "Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO",
        "Sai: EYU1B67 → Entra: FWC5G60"]


def test_a_quantidade_e_contada_pelo_servidor_e_o_que_a_tela_manda_nao_e_lido(d):
    q = campo(d, QTD)["nome"]
    dois = ["Sai: AAA1A11 → Entra: BBB2B22", "Sai: CCC3C33 → Entra: DDD4D44"]
    assert formularios.validar(d, preenchido(d, dois, **{q: "99"}))[q] == "2"
    sem = preenchido(d, dois[:1])
    sem.pop(q, None)
    assert formularios.validar(d, sem)[q] == "1"


@pytest.mark.parametrize("linha,frase", [
    ("DRP3E88", "informe a placa que sai e a placa que entra"),
    ("Sim", "informe a placa que sai e a placa que entra"),
    ("Sai:  → Entra: XYZ9Z99", "informe a placa do veículo que sai"),
    ("Sai: · Fiat Strada → Entra: XYZ9Z99", "informe a placa do veículo que sai"),
    ("Sai: ABC1D23 → Entra: ", "informe a placa do veículo que entra"),
    ("Sai: ABC1D23 → Entra: a definir", "confira a placa do veículo que entra (ADEFINIR)"),
    ("Sai: AB1 → Entra: XYZ9Z99", "confira a placa do veículo que sai (AB1)"),
    ("Sai: ABC-1D23 → Entra: abc 1d23", "é a mesma que sai"),
    ("Sai: " + "A" * 18 + " → Entra: XYZ9Z99", "mais de 17 caracteres"),
])
def test_o_que_o_servidor_recusa_com_a_frase_junto_do_campo(d, linha, frase):
    dita = recusa(d, [linha])
    assert dita.startswith(campo(d, PARES)["rotulo"] + ":") and frase in dita, dita


def test_a_mesma_placa_nao_sai_em_duas_substituicoes(d):
    dita = recusa(d, ["Sai: ABC1D23 → Entra: XYZ9Z99", "Sai: abc 1d23 → Entra: WWW7W77"])
    assert "a placa ABC1D23 sai em mais de uma substituição" in dita


def test_sem_nenhum_par_o_obrigatorio_cobra(d):
    assert "preencha este campo" in recusa(d, ["", "  "])


def test_sem_a_marca_no_campo_continua_texto_livre():
    """Quem liga é o DADO: a mesma definição sem `validacao` aceita o texto de antes."""
    livre = criar(None)
    try:
        v = preenchido(livre, ["DRP3E88"])
        assert formularios.validar(livre, v)[campo(livre, PARES)["nome"]] == ["DRP3E88"]
        assert campo(livre, QTD)["validacao"] is None
    finally:
        criar(MARCAS)


def test_a_carga_leva_as_duas_marcas():
    """🚨 A carga apaga e reescreve os campos: o que não estiver na tabela dela não volta."""
    spec = importlib.util.spec_from_file_location("carregador_1512", RAIZ / "scripts" / "carregar_formularios.py")
    carregador = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(carregador)
    da_carga = carregador.VALIDACOES["SUBSTITUICAO"]
    assert da_carga[PARES] == formularios.REGRA_PARES
    assert da_carga[QTD] == formularios.REGRA_CONTA
    largura = banco.um("""SELECT character_maximum_length n FROM information_schema.columns
                           WHERE table_name = 'formulario_campo' AND column_name = 'validacao'""")["n"]
    assert all(len(v) <= largura for v in da_carga.values()), "marca que não cabe na coluna derruba a carga"
    assert {"cnpj", "cpf", "e-mail", "telefone"} <= set(da_carga), "as quatro de antes continuam"


def test_depois_da_migracao_153_o_formulario_de_verdade_tem_as_duas_marcas():
    marcas = {r["nosso_nome"]: r["validacao"] for r in banco.varios(
        """SELECT c.nosso_nome, c.validacao FROM formulario_campo c JOIN formulario f ON f.id = c.formulario_id
            WHERE f.slug = 'substituicao-veiculos' AND c.nosso_nome IN (%s, %s)""", (PARES, QTD))}
    if not banco.um("SELECT 1 AS ok FROM schema_migracao WHERE versao = '153'"):
        pytest.skip("a migração 153 ainda não foi aplicada (ela é o último passo da publicação)")
    assert marcas == MARCAS


# ── por HTTP, no app de verdade ────────────────────────────────────────────
def abertura_valida():
    velho = int(time.time()) - formularios.SEGUNDOS_MINIMOS - 1
    return formularios._assinar(f"a{velho}")


@pytest.fixture
def cliente():
    with TestClient(main.app) as c:
        yield c


def test_http_a_definicao_publica_traz_as_marcas_e_nao_o_nome_interno(cliente, d):
    r = cliente.get(f"/api/publico/formulario/{SLUG}")
    assert r.status_code == 200
    por_nome = {c["nome"]: c for c in r.json()["campos"]}
    assert por_nome[campo(d, PARES)["nome"]]["validacao"] == formularios.REGRA_PARES
    assert por_nome[campo(d, QTD)["nome"]]["validacao"] == formularios.REGRA_CONTA
    assert "nosso_nome" not in r.text


def test_http_envio_grava_o_texto_pronto_e_a_quantidade_contada(cliente, d):
    v = preenchido(d, ["Sai: abc1d23 · fiat/strada → Entra: xyz9z99", "Sai: EYU1B67 → Entra: FWC5G60"],
                   **{campo(d, QTD)["nome"]: "7"})
    r = cliente.post(f"/api/publico/formulario/{SLUG}", data={"valores": json.dumps(v), "abertura": abertura_valida()})
    assert r.status_code == 201, r.text
    gravado = banco.um("""SELECT s.valores FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id
                           WHERE f.codigo = %s ORDER BY s.id DESC LIMIT 1""", (CODIGO,))["valores"]
    assert gravado[campo(d, PARES)["nome"]] == ["Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99", "Sai: EYU1B67 → Entra: FWC5G60"]
    assert gravado[campo(d, QTD)["nome"]] == "2"


def test_http_recusa_com_400_e_a_frase_e_nada_e_gravado(cliente, d):
    antes = banco.um("SELECT count(*) n FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id WHERE f.codigo = %s", (CODIGO,))["n"]
    v = preenchido(d, ["Sai: ABC1D23 → Entra: ABC1D23"])
    r = cliente.post(f"/api/publico/formulario/{SLUG}", data={"valores": json.dumps(v), "abertura": abertura_valida()})
    assert r.status_code == 400 and "é a mesma que sai" in r.json()["detail"], r.text
    assert banco.um("SELECT count(*) n FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id WHERE f.codigo = %s", (CODIGO,))["n"] == antes
