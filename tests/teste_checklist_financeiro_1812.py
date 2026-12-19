# -*- coding: utf-8 -*-
r"""O CARD DO FINANCEIRO (18/12, item 30 c e e).

Parte 1 (sem banco): a dedução do tipo, o prazo do aviso, Oficina, DataScope,
WESO e o assunto, com os dados medidos em 18/12 (termos 8956, 8976, 8985).
Parte 2 (com a migração 164): o catálogo, a marca por card, o tipo à mão e as
rotas. 🚨 Usa card de SENTINELA no Financeiro (OS 99.919.xxx), apagado antes e
depois; nada fala com o Harmonit.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from movizap import checklist_financeiro as cf  # noqa: E402

TIPOS = [
    {"chave": "ressarcimento", "titulo": "Ressarcimento – Manutenção",
     "palavras": ["RESSARC"], "problemas": [7524], "ordem": 1, "ativo": True},
    {"chave": "transferencia", "titulo": "Transferência de titularidade",
     "palavras": ["TRANSFER", "TITULAR"], "problemas": [], "ordem": 2, "ativo": True},
    {"chave": "rescisao", "titulo": "Rescisão imediata / Aviso prévio",
     "palavras": ["RESCIS", "AVISO PREVIO", "CANCELAMENT", "RETIRADA"],
     "problemas": [], "ordem": 3, "ativo": True},
    {"chave": "aditivo", "titulo": "Aditivo contratual / Contrato novo",
     "palavras": ["ADITIVO", "CONTRATO NOVO", "ADESAO", "INSTALACAO", "UPGRADE"],
     "problemas": [], "ordem": 4, "ativo": True},
]

# O retrato de 18/12 (ponte, so_abertas=False), reduzido ao que importa.
TODAS = [
    {"numero_os": 17147, "situacao_id": 15746, "tipo_nome": "Contrato", "termo": "8956",
     "problema": 11701, "n_oficinas": 0, "placas": [], "data_previsao": "23/11/2026 11:47:00"},
    {"numero_os": 17146, "situacao_id": 890, "tipo_nome": "Instalação rastreador", "termo": "8956",
     "problema": 7372, "n_oficinas": 0, "placas": [{"placa": "RUJ 8D32"}], "data_previsao": "23/11/2026 11:47:00"},
    {"numero_os": 17227, "situacao_id": 15746, "tipo_nome": "Contrato", "termo": "8976",
     "problema": 11701, "n_oficinas": 0, "placas": [], "data_previsao": "10/12/2026 12:58:32"},
    {"numero_os": 17226, "situacao_id": 15797, "tipo_nome": "Retirada", "termo": "8976",
     "problema": 7502, "n_oficinas": 0, "placas": [], "data_previsao": "09/03/2027 08:00:00"},
    {"numero_os": 17242, "situacao_id": 15746, "tipo_nome": "Contrato", "termo": "8985",
     "problema": 11701, "n_oficinas": 0, "placas": [], "data_previsao": "16/12/2026 11:15:00"},
    {"numero_os": 17241, "situacao_id": 15696, "tipo_nome": "Retirada", "termo": "8985",
     "problema": 7502, "n_oficinas": 1, "placas": [{"placa": "GHA 0188"}], "data_previsao": "16/12/2026 11:15:00"},
]
POR_OS = {o["numero_os"]: o for o in TODAS}
POR_TERMO = cf._por_termo(TODAS)


def _extras(numero, ds=None, weso=None, **card):
    c = {"numero_os": numero, "termo": None, "titulo": None, "formulario": None, **card}
    return cf.extras(c, POR_OS.get(numero), POR_TERMO, ds or {}, weso or {}, TIPOS)


# ------------------------------------------------------------- parte 1 (puro)
def test_normal_tira_acento_e_poe_maiuscula():
    assert cf.normal("Instalação rastreador") == "INSTALACAO RASTREADOR"


@pytest.mark.parametrize("bruto,iso", [
    ("09/03/2027 08:00:00", "2027-03-09T08:00:00-03:00"),
    ("16/12/2026", "2026-12-16T00:00:00-03:00"),
    ("", None), (None, None), ("2026-12-16", None)])
def test_iso_da_data_leva_o_fuso(bruto, iso):
    assert cf.iso_da_data(bruto) == iso


def test_curto():
    assert cf.curto("Rescisão imediata / Aviso prévio") == "Rescisão imediata"
    assert cf.curto("Ressarcimento – Manutenção") == "Ressarcimento"
    assert cf.curto("Transferência de titularidade") == "Transferência de titularidade"
    assert cf.curto(None) is None


def test_o_termo_da_os_financeira_entra_no_card_que_nao_tinha():
    assert _extras(17147)["termo"] == "8956"
    assert "termo" not in _extras(17147, termo="8956")   # já tinha: não reescreve


def test_aditivo_pela_instalacao_do_mesmo_termo():
    assert _extras(17147)["tipo_deduzido"] == "aditivo"


def test_rescisao_pela_retirada_e_o_prazo_do_aviso_e_o_da_OS_em_15797():
    e = _extras(17227)
    assert e["tipo_deduzido"] == "rescisao"
    assert e["aviso_ate"] == "2027-03-09T08:00:00-03:00"


def test_sem_OS_em_15797_nao_ha_prazo_do_aviso():
    assert "aviso_ate" not in _extras(17242)


def test_oficina_conta_so_as_operacionais():
    e = _extras(17242)
    assert e["oficina"]["com"] == 1 and e["oficina"]["total"] == 1
    assert e["oficina"]["os"][0]["numero_os"] == 17241


def test_datascope_so_quando_ha_estado_medido():
    assert "datascope" not in _extras(17242)
    e = _extras(17242, ds={17241: "Finalizado"})
    assert e["datascope"] == {"estados": ["Finalizado"],
                              "os": [{"numero_os": 17241, "estado": "Finalizado"}]}


def test_weso_so_para_placa_que_a_WESO_respondeu():
    assert "weso" not in _extras(17242)   # sem resposta: não diz nada
    e = _extras(17242, weso={"GHA 0188": {"ativa": True}})
    assert e["weso"] == {"ativas": 1, "total": 1, "placas": [{"placa": "GHA 0188", "ativa": True}]}


def test_ressarcimento_pelo_problema_ganha_da_palavra():
    c = {"numero_os": 1, "termo": None, "titulo": None, "formulario": None}
    da_os = {"tipo_nome": "Instalação rastreador", "problema": 7524}
    assert cf.extras(c, da_os, {}, {}, {}, TIPOS)["tipo_deduzido"] == "ressarcimento"


def test_card_de_formulario_sem_OS_sem_palavra_fica_sem_tipo():
    c = {"numero_os": None, "termo": None, "titulo": None, "formulario": "Visita Improdutiva"}
    assert "tipo_deduzido" not in cf.extras(c, None, {}, {}, {}, TIPOS)


def test_tipo_desligado_nao_deduz():
    desligado = [dict(t, ativo=(t["chave"] != "aditivo")) for t in TIPOS]
    c = {"numero_os": 17147, "termo": None, "titulo": None, "formulario": None}
    assert "tipo_deduzido" not in cf.extras(c, POR_OS[17147], POR_TERMO, {}, {}, desligado)


# ------------------------------------------------- parte 2 (migração 164)
def _tem_164():
    from movizap import banco
    try:
        banco.abrir()
        return bool(banco.um("SELECT 1 FROM information_schema.tables "
                             "WHERE table_name = 'checklist_fin_tipo'"))
    except Exception:  # noqa: BLE001
        return False


precisa_164 = pytest.mark.skipif(not _tem_164(), reason="migração 164 não aplicada")
SENTINELA = 99_919_001


@pytest.fixture
def card_fin():
    from movizap import banco, pipeline
    banco.abrir()

    def limpar():
        banco.executar("DELETE FROM pipeline_card WHERE numero_os = %s", (SENTINELA,))
    limpar()
    aba = pipeline.aba_por_codigo("PNL_1.4")
    etapa = next(e for e in pipeline.etapas(aba["id"]) if e["titulo"] == "Nova solicitação")
    linha = banco.um("""INSERT INTO pipeline_card (aba_id, etapa_id, numero_os, titulo)
                        VALUES (%s, %s, %s, 'Zz RESCISÃO teste 1812') RETURNING id""",
                     (aba["id"], etapa["id"], SENTINELA))
    yield linha["id"]
    limpar()


@precisa_164
def test_catalogo_tem_os_4_tipos_do_docx():
    cfg = cf.config()
    por = {t["chave"]: len([i for i in t["itens"] if i["ativo"]]) for t in cfg["tipos"]}
    assert por == {"ressarcimento": 4, "transferencia": 5, "rescisao": 4, "aditivo": 4}


@precisa_164
def test_o_card_deduz_pelo_titulo_e_marca_por_card(card_fin):
    ck = cf.checklist_do_card(card_fin, todas=[])
    assert ck["tipo"]["chave"] == "rescisao" and not ck["a_mao"]
    assert ck["total"] == 4 and ck["feitos"] == 0
    item = ck["itens"][0]["id"]
    cf.marcar(card_fin, item, True, None, None)
    ck = cf.checklist_do_card(card_fin, todas=[])
    assert ck["feitos"] == 1 and ck["itens"][0]["feito"]
    assert cf.contagens({card_fin: "rescisao"}) == {card_fin: {"feitos": 1, "total": 4}}


@precisa_164
def test_tipo_a_mao_vale_sobre_a_deducao_e_volta(card_fin):
    cf.escolher_tipo(card_fin, "ressarcimento", None)
    ck = cf.checklist_do_card(card_fin, todas=[])
    assert ck["tipo"]["chave"] == "ressarcimento" and ck["a_mao"]
    escolha = next(i for i in ck["itens"] if i["forma"] == "escolha")
    with pytest.raises(cf.DadoInvalido):
        cf.marcar(card_fin, escolha["id"], None, "não existe", None)
    r = cf.marcar(card_fin, escolha["id"], None, escolha["opcoes"][0], None)
    assert r["feito"] and r["valor"] == escolha["opcoes"][0]
    cf.escolher_tipo(card_fin, None, None)
    assert cf.checklist_do_card(card_fin, todas=[])["tipo"]["chave"] == "rescisao"


@precisa_164
def test_card_de_outro_painel_e_recusado():
    from movizap import banco
    banco.abrir()
    outro = banco.um("""SELECT c.id FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
                         WHERE a.codigo_tela <> 'PNL_1.4' LIMIT 1""")
    if outro:
        with pytest.raises(cf.DadoInvalido):
            cf.checklist_do_card(outro["id"], todas=[])


@precisa_164
def test_rotas_pedem_login():
    from fastapi.testclient import TestClient
    from movizap import main
    caminhos = {getattr(r, "path", "") for r in main.app.routes}
    if "/api/config/checklist-financeiro" not in caminhos:
        pytest.skip("rotas_checklist_fin_1812 ainda nao incluido no main.py")
    c = TestClient(main.app)
    assert c.get("/api/config/checklist-financeiro").status_code in (401, 403)
    assert c.get("/api/paineis/financeiro/card/1/checklist").status_code in (401, 403)
