"""O escopo de problema no destino do card, SEM banco. 2026-12-04.

🔵 Decisão dele, 04/12: o ressarcimento *"nasce nos dois"* -- card no painel
Financeiro e card no da Operação --, e a OS passa a nascer na situação 16487.

🚨 O QUE ESTA TRAVA IMPEDE, e é o estrago que o escopo evita: a etapa "Nova
solicitação" do Financeiro ouvia a situação 15746. Apontá-la para 16487 **sem
escopo** faria toda OS que passa por "Pendente de ação da Movisat" --
instalação, manutenção, rescisão, qualquer uma -- nascer um card no Financeiro.

🚨 E `recebe_problema` NULO NÃO É CURINGA: é "toda OS desta situação". Tratar
nulo como curinga daria o card do ressarcimento a qualquer OS cuja origem não
soubesse informar o problema -- a mesma lição que a migração 128 escreveu para
o checklist.
"""
from movizap import pipeline

FINANCEIRO = {"id": 875, "aba_id": 301, "titulo": "Nova solicitação",
              "recebe_situacao": 16487, "recebe_problema": 7524}
SEM_ESCOPO = {"id": 469, "aba_id": 302, "titulo": "Nova solicitação",
              "recebe_situacao": 15695, "recebe_problema": None}
OUTRO_ESCOPO = {"id": 999, "aba_id": 303, "titulo": "Outra",
                "recebe_situacao": 16487, "recebe_problema": 7384}


def _destinos():
    d = {}
    for e in (FINANCEIRO, SEM_ESCOPO, OUTRO_ESCOPO):
        d.setdefault(e["recebe_situacao"], []).append(e)
    return d


def test_o_ressarcimento_acha_o_destino_dele():
    achados = pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 16487, "problema": 7524})
    assert [d["id"] for d in achados] == [875]


def test_outra_OS_da_MESMA_coluna_nao_vira_card_no_financeiro():
    """🚨 O estrago que o escopo evita: uma manutenção em 16487 não pode
    nascer no Financeiro."""
    achados = pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 16487, "problema": 7384})
    assert [d["id"] for d in achados] == [999]


def test_OS_de_16487_com_problema_qualquer_nao_acha_ninguem():
    achados = pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 16487, "problema": 7502})
    assert achados == []


def test_destino_SEM_escopo_continua_pegando_toda_OS_da_situacao():
    """⚠️ O comportamento da 106 não mudou para quem não tem escopo."""
    for problema in (7524, 7384, None):
        achados = pipeline._destinos_da_os(
            _destinos(), {"situacao_id": 15695, "problema": problema})
        assert [d["id"] for d in achados] == [469], problema


def test_problema_DESCONHECIDO_nao_e_curinga():
    """🚨 Nulo alcança só os destinos SEM escopo."""
    achados = pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 16487, "problema": None})
    assert achados == []


def test_problema_que_vem_TEXTO_tambem_casa():
    """⚠️ A ponte já devolveu número como texto antes. Comparar `"7524" ==
    7524` daria False e o card do Financeiro sumiria, calado."""
    achados = pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 16487, "problema": "7524"})
    assert [d["id"] for d in achados] == [875]


def test_situacao_sem_destino_nenhum():
    assert pipeline._destinos_da_os(
        _destinos(), {"situacao_id": 38, "problema": 7524}) == []
