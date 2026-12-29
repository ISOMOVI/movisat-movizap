"""17/12, dele: *"não pode aprovar técnico sem cadastro na etapa anterior"* e *"quando o pedido é aprovado, o
pedido é aprovado portanto o dele segue"*.

🚨 NENHUM TESTE AQUI FALA COM O FPSL: `fpsl_ponte.gravar_valores_de_servico` e `trazer_os_do_pedido` são sempre
trocados. Gravar valor em OS de verdade a partir de teste seria mexer no dinheiro de um técnico.

O caso medido naquele dia: Bruno de Góis, sem cadastro no Harmonit, pedido #10445 de R$ 54,70 (orçamento nº 53:
pagamento 40,00 + km 14,70, OS 17239), OS no ERP com 80,00 + 33,81 = R$ 113,81.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import banco, fpsl_ponte, pagamento_tecnicos as pt  # noqa: E402

OS = 17239
ORC_53 = {"id": 3310, "numero": 53, "cancelado_em": None, "ordens_os": [OS], "total_centavos": 5470,
          "itens": [{"servico": "PAGAMENTO DE TECNICO", "valor_centavos": 4000, "unidade": "un", "quantidade": 1, "ordens_os": None},
                    {"servico": "KM DESLOCAMENTO", "valor_centavos": 1470, "unidade": "km", "quantidade": 14.7, "ordens_os": None}]}


def _linha(**extra):
    return {"id": 10445, "estado": "aberto", "conferido": False, "pode_desfazer": True, "ja_seguiu": [],
            "valor_centavos": 5470, "erp_centavos": 11381, "orcamentos": [53], "os": [OS],
            "divergencias": [{"campo": "valor", "texto": "pedido R$ 54,70, ERP R$ 113,81"}], **extra}


def _ler(orc=ORC_53):
    return lambda n: orc if n == 53 else None


# ── o plano (função pura) ────────────────────────────────────────────────
def teste_pedido_que_bate_com_o_erp_nao_grava_nada():
    assert pt.plano_do_valor_aprovado(_linha(erp_centavos=5470), ler_orcamento=_ler()) == {"precisa": False}


def teste_sem_valor_do_erp_nao_ha_o_que_comparar():
    assert pt.plano_do_valor_aprovado(_linha(erp_centavos=None), ler_orcamento=_ler()) == {"precisa": False}


def teste_o_valor_do_pedido_se_reparte_pelo_orcamento_dele():
    plano = pt.plano_do_valor_aprovado(_linha(), ler_orcamento=_ler())
    assert plano["por_os"] == {OS: {"pagamento": 4000, "km": 1470}}
    assert plano["detalhe"] == "pedido #10445 aprovado (orçamento nº 53)"


@pytest.mark.parametrize("linha, orc, trecho", [
    (_linha(orcamentos=[]), ORC_53, "não cita orçamento"),
    (_linha(orcamentos=[99]), ORC_53, "orçamento 99 não está no MoviZap"),
    (_linha(), {**ORC_53, "cancelado_em": "2026-12-16"}, "foi cancelado"),
    (_linha(valor_centavos=6000), ORC_53, "O orçamento soma R$ 54,70"),
    (_linha(os=[OS, 17240]), ORC_53, "não são as mesmas do pedido"),
])
def teste_quando_nao_da_para_repartir_recusa_e_diz_o_que_fazer(linha, orc, trecho):
    plano = pt.plano_do_valor_aprovado(linha, ler_orcamento=_ler(orc))
    assert plano["precisa"] and "por_os" not in plano
    assert trecho in plano["recusa"] and "devolva ao técnico" in plano["recusa"]


# ── a aprovação ──────────────────────────────────────────────────────────
@pytest.fixture
def cena(monkeypatch):
    """Um grupo com um pedido, e tudo o que grava trocado por lista."""
    banco.abrir()
    c = {"registrados": [], "gravadas": [], "relidas": [], "ordem": [],
         "grupo": {"tecnico": "Franck | Campinas - SP", "tecnico_contato_id": 9, "harmonit_tecnico_id": 14262},
         "linha": _linha(), "resposta": {"ok": True, "mudou": True}, "sem_tecnico": []}

    def grupos(hoje=None, de=None, ate=None):
        g = [] if c["grupo"] is None else [{**c["grupo"], "pedidos": [c["linha"]]}]
        return {"grupos": g, "sem_tecnico": {"pedidos": c["sem_tecnico"]}}

    def registrar(cur, sid, estado, motivo, por, substituido_por=None):
        c["ordem"].append("registrar")
        c["registrados"].append((sid, estado, motivo))

    def gravar(numero_os, pagamento, km, *, por=None, detalhe=None, conferir=False):
        c["ordem"].append("gravar")
        c["gravadas"].append((numero_os, pagamento, km, detalhe))
        return c["resposta"]

    monkeypatch.setattr(pt, "grupos", grupos)
    monkeypatch.setattr(pt, "_pedido_da_coluna", lambda sid: {"id": sid, "card_id": 1, "etapa_id": 77, "desfecho": None})
    monkeypatch.setattr(pt, "_registrar", registrar)
    monkeypatch.setattr(pt, "_orcamento_por_numero", _ler())
    monkeypatch.setattr(pt, "valor_aprovado_grava_na_os", lambda: True)
    monkeypatch.setattr(fpsl_ponte, "gravar_valores_de_servico", gravar)
    monkeypatch.setattr(fpsl_ponte, "trazer_os_do_pedido", lambda numeros, **k: c["relidas"].append(list(numeros)) or {"ok": True})
    return c


def teste_tecnico_sem_vinculo_no_harmonit_se_aprova_pelo_cadastro_daqui_2812(cena):
    """🔵 28/12, dele: *"Não há trava, o cadastro fica aqui ... não precisamos mais do harmonit"*. O técnico tem
    ficha no MoviZap (é isso que dá um grupo ao pedido) e não tem vínculo com o Harmonit: aprova."""
    cena["grupo"] = {"tecnico": "Bruno de Góis | Barueri - SP", "tecnico_contato_id": 7, "harmonit_tecnico_id": None}
    try:
        pt.mudar_estado(10445, "aprovado", "Foi dado visita improdutiva", None)
    except pt.Recusa as e:
        assert "Harmonit" not in str(e) or "cadastro de técnico" not in str(e), str(e)
    pt._exigir_cadastro_do_tecnico(cena["grupo"])          # não levanta
    with pytest.raises(pt.Recusa):
        pt._exigir_cadastro_do_tecnico(None)               # sem técnico identificado continua recusado


def teste_pedido_sem_tecnico_identificado_nao_se_aprova(cena):
    cena["grupo"], cena["sem_tecnico"] = None, [cena["linha"]]
    with pytest.raises(pt.Recusa) as e:
        pt.mudar_estado(10445, "aprovado", "justificado", None)
    assert "não tem técnico identificado" in str(e.value) and cena["registrados"] == []


def teste_aprovar_os_conferidos_nao_exige_mais_o_vinculo_com_o_harmonit_2812(cena):
    """28/12: o técnico tem ficha aqui e não tem vínculo com o Harmonit -- os conferidos são aprovados."""
    cena["grupo"] = {"tecnico": "Bruno", "tecnico_contato_id": 7, "harmonit_tecnico_id": None}
    cena["linha"] = _linha(conferido=True, divergencias=[], erp_centavos=5470)
    pt.aprovar_conferidos(7, None)
    assert [r[:2] for r in cena["registrados"]] == [(10445, "aprovado")]


def teste_descartar_e_devolver_continuam_valendo_para_quem_nao_tem_cadastro(cena, monkeypatch):
    cena["grupo"] = {"tecnico": "Bruno", "tecnico_contato_id": 7, "harmonit_tecnico_id": None}
    assert pt.mudar_estado(10445, "devolvido", "falta cadastro", None)["estado"] == "devolvido"
    assert cena["registrados"] == [(10445, "devolvido", "falta cadastro")]


def teste_aprovado_com_valor_diferente_grava_na_os_antes_de_registrar(cena):
    r = pt.mudar_estado(10445, "aprovado", "visita improdutiva", None)
    assert cena["gravadas"] == [(OS, 40.0, 14.7, "pedido #10445 aprovado (orçamento nº 53)")]
    assert cena["ordem"] == ["gravar", "registrar"]
    assert cena["registrados"] == [(10445, "aprovado", "visita improdutiva")]
    assert r["valor_na_os"]["os"] == [{"numero_os": OS, "pagamento_centavos": 4000, "km_centavos": 1470, "mudou": True}]
    assert cena["relidas"] == [[OS]]


def teste_se_a_os_nao_aceita_o_pedido_nao_fica_aprovado(cena):
    cena["resposta"] = {"ok": False, "motivo": "a OS já entrou em lote"}
    with pytest.raises(pt.Recusa) as e:
        pt.mudar_estado(10445, "aprovado", "visita improdutiva", None)
    assert "a OS já entrou em lote" in str(e.value) and "O pedido não foi aprovado" in str(e.value)
    assert cena["registrados"] == []


def teste_sem_como_repartir_a_aprovacao_e_recusada_e_nada_se_grava(cena):
    cena["linha"] = _linha(orcamentos=[])
    with pytest.raises(pt.Recusa) as e:
        pt.mudar_estado(10445, "aprovado", "visita improdutiva", None)
    assert "não cita orçamento" in str(e.value)
    assert cena["gravadas"] == [] and cena["registrados"] == []


def teste_pedido_que_confere_aprova_sem_tocar_na_os(cena):
    cena["linha"] = _linha(conferido=True, divergencias=[], erp_centavos=5470)
    r = pt.mudar_estado(10445, "aprovado", None, None)
    assert cena["gravadas"] == [] and r["valor_na_os"] is None
    assert cena["registrados"] == [(10445, "aprovado", None)]


def teste_interruptor_desligado_aprova_como_antes_sem_gravar(cena, monkeypatch):
    monkeypatch.setattr(pt, "valor_aprovado_grava_na_os", lambda: False)
    r = pt.mudar_estado(10445, "aprovado", "visita improdutiva", None)
    assert cena["gravadas"] == [] and r["valor_na_os"] is None
    assert cena["registrados"] == [(10445, "aprovado", "visita improdutiva")]


def teste_desfazer_a_aprovacao_nao_grava_nada(cena):
    cena["linha"] = _linha(estado="aprovado")
    assert pt.mudar_estado(10445, "aberto", None, None)["estado"] == "aberto"
    assert cena["gravadas"] == []
