"""Temas por época (17/12/2026) — regras dele: nascem ligados e automáticos, entram 20 dias antes
da data e saem 1 dia depois; a pessoa pode desligar ou escolher à mão; com tema aplicado as cores
não mudam; winks com moderação (1 por minuto por conversa).

SEM BANCO E SEM SUBIR O APP: `banco` é duplo na borda.
"""
import sys
from datetime import date

sys.path.insert(0, "/home/claude/movizap_painel")

from movizap import banco, chat, main, tema  # noqa: E402


def _janela(dia, tema_id):
    return next((j["inicio"], j["fim"]) for j in tema.janelas(dia) if j["id"] == tema_id and j["fim"] >= dia)


def test_pascoa_e_carnaval_de_2027():
    assert tema.pascoa(2027) == date(2027, 3, 28)
    assert _janela(date(2027, 1, 1), "carnaval") == (date(2027, 1, 20), date(2027, 2, 10))
    assert _janela(date(2027, 3, 1), "pascoa") == (date(2027, 3, 8), date(2027, 3, 29))


def test_vinte_dias_antes_e_um_depois():
    assert _janela(date(2026, 12, 1), "natal") == (date(2026, 12, 5), date(2026, 12, 26))
    assert tema.do_dia(date(2026, 12, 4)) is None
    assert tema.do_dia(date(2026, 12, 5)) == "natal"
    assert tema.do_dia(date(2026, 12, 17)) == "natal"
    assert tema.do_dia(date(2026, 12, 26)) == "natal"


def test_epocas_que_se_cruzam_a_anterior_vai_ate_o_fim():
    assert tema.do_dia(date(2026, 12, 27)) == "ano-novo"                      # e não em 12/12
    assert _janela(date(2026, 12, 27), "ano-novo") == (date(2026, 12, 27), date(2027, 1, 2))
    assert _janela(date(2027, 4, 1), "trabalho") == (date(2027, 4, 23), date(2027, 5, 2))
    assert _janela(date(2027, 11, 1), "consciencia") == (date(2027, 11, 17), date(2027, 11, 21))
    assert tema.do_dia(date(2027, 11, 16)) == "republica"


def test_inicio_de_ano_vai_de_3_de_janeiro_ate_a_vespera_do_seguinte():
    assert tema.do_dia(date(2027, 1, 2)) == "ano-novo"
    assert tema.do_dia(date(2027, 1, 3)) == "inicio"
    assert tema.do_dia(date(2027, 1, 19)) == "inicio"
    assert tema.do_dia(date(2027, 1, 20)) == "carnaval"


def test_finados_e_dia_comum_nao_tem_tema():
    assert tema.do_dia(date(2027, 6, 1)) is None
    assert tema.do_dia(date(2027, 8, 1)) is None
    assert "finados" not in tema.TEMAS and "aniversario" in tema.TEMAS


def test_todos_nascem_no_automatico(monkeypatch):
    monkeypatch.setattr(banco, "um", lambda sql, params=(): None)              # ninguém gravou nada
    assert tema.modo(7) == "auto"
    assert tema.ativo(7, date(2026, 12, 17)) == "natal"
    assert tema.ativo(7, date(2027, 6, 1)) is None


def test_desligado_e_escolhido_a_mao(monkeypatch):
    monkeypatch.setattr(banco, "um", lambda sql, params=(): {"valor": "nenhum"})
    assert tema.ativo(7, date(2026, 12, 17)) is None
    monkeypatch.setattr(banco, "um", lambda sql, params=(): {"valor": "carnaval"})
    assert tema.ativo(7, date(2026, 12, 17)) == "carnaval"
    monkeypatch.setattr(banco, "um", lambda sql, params=(): {"valor": "lixo"})
    assert tema.modo(7) == "auto"


def test_o_tema_de_cada_colega_numa_consulta(monkeypatch):
    monkeypatch.setattr(banco, "varios", lambda sql, params=(): [{"atendente_id": 2, "valor": "nenhum"},
                                                                  {"atendente_id": 3, "valor": "pascoa"}])
    assert tema.de_varios([1, 2, 3, None], date(2026, 12, 17)) == {1: "natal", 2: None, 3: "pascoa"}


def test_definir_recusa_tema_que_nao_existe(monkeypatch):
    gravado = []
    monkeypatch.setattr(banco, "executar", lambda sql, params=(): gravado.append(params) or 1)
    assert tema.definir(7, "halloween")["ok"] is False and gravado == []


def test_wink_so_com_tema_e_um_por_minuto(monkeypatch):
    enviados = []
    monkeypatch.setattr(chat, "escrever", lambda sala, eu, texto, *a, **k: enviados.append(texto) or {"ok": True, "id": 1})
    monkeypatch.setattr(tema, "ativo", lambda aid, dia=None: None)
    assert tema.enviar_wink(55, 7, 0)["status"] == 409 and enviados == []
    monkeypatch.setattr(tema, "ativo", lambda aid, dia=None: "natal")
    monkeypatch.setattr(banco, "um", lambda sql, params=(): {"tem": 1})        # já saiu um há menos de 1 min
    assert tema.enviar_wink(55, 7, 0)["status"] == 429 and enviados == []
    monkeypatch.setattr(banco, "um", lambda sql, params=(): None)
    r = tema.enviar_wink(55, 7, 1)
    assert r["ok"] and r["tema"] == "natal" and enviados == ["[wink] Natal · Presente"]
    assert tema.enviar_wink(55, 7, 9)["status"] == 422


def test_as_rotas_existem():
    caminhos = {(getattr(r, "path", ""), tuple(sorted(getattr(r, "methods", []) or []))) for r in main.app.routes}
    assert ("/api/eu/tema", ("GET",)) in caminhos
    assert ("/api/eu/tema", ("PUT",)) in caminhos
    assert ("/api/chat/salas/{sala_id}/wink", ("POST",)) in caminhos


# ============================================================================
# 🆕 18/12, dele: *"mesmo que a opção esteja desativada, ao chegar na data do tema,
# muda para automático e reativa ele - permitindo a troca de cor"*.
# A escolha à mão ("nenhum" ou um tema) vale até começar a janela de um tema
# DEPOIS do dia em que foi feita; daí vale o automático.
# ============================================================================
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

_SP = ZoneInfo("America/Sao_Paulo")


def _linha(valor, ano, mes, dia):
    return {"valor": valor, "atualizado_em": datetime(ano, mes, dia, 15, 0, tzinfo=_SP)}


def test_sem_tema_volta_ao_automatico_quando_a_janela_comeca_depois(monkeypatch):
    # desligou em 01/12; a janela do Natal começa em 05/12 -> em 17/12 vale o automático (Natal)
    monkeypatch.setattr(banco, "um", lambda sql, params=(): _linha("nenhum", 2026, 12, 1))
    assert tema.modo(7, date(2026, 12, 3)) == "nenhum"
    assert tema.modo(7, date(2026, 12, 17)) == "auto"
    assert tema.ativo(7, date(2026, 12, 17)) == "natal"


def test_desligar_dentro_da_janela_vale_ate_a_proxima(monkeypatch):
    # desligou em 10/12, já dentro do Natal: segue sem tema até começar o Ano novo (27/12)
    monkeypatch.setattr(banco, "um", lambda sql, params=(): _linha("nenhum", 2026, 12, 10))
    assert tema.ativo(7, date(2026, 12, 17)) is None
    assert tema.ativo(7, date(2026, 12, 26)) is None
    assert tema.modo(7, date(2026, 12, 27)) == "auto"
    assert tema.ativo(7, date(2026, 12, 27)) == "ano-novo"


def test_tema_escolhido_a_mao_tambem_volta(monkeypatch):
    monkeypatch.setattr(banco, "um", lambda sql, params=(): _linha("carnaval", 2026, 12, 10))
    assert tema.ativo(7, date(2026, 12, 20)) == "carnaval"
    assert tema.ativo(7, date(2026, 12, 28)) == "ano-novo"


def test_sem_data_da_escolha_vale_como_antes(monkeypatch):
    monkeypatch.setattr(banco, "um", lambda sql, params=(): {"valor": "nenhum", "atualizado_em": None})
    assert tema.ativo(7, date(2026, 12, 17)) is None


def test_colegas_tambem_voltam_ao_automatico(monkeypatch):
    monkeypatch.setattr(banco, "varios", lambda sql, params=(): [
        {"atendente_id": 2, **_linha("nenhum", 2026, 12, 1)},
        {"atendente_id": 3, **_linha("nenhum", 2026, 12, 10)}])
    assert tema.de_varios([2, 3], date(2026, 12, 17)) == {2: "natal", 3: None}

