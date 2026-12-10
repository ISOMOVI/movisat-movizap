"""A avaliação de "Atendimento finalizado" (15694) volta a sair -- 09/12/2026.

📏 O defeito: o texto dele usava `{{ID}}` e `{{Tipo de Solicitação}}`, chaves
que o MoviZap não conhecia, e chave desconhecida BARRA o envio (regra de 04/12).
14 avaliações barradas de 02/12 a 08/12; nenhuma saiu.

🔵 O conserto dele (09/12): `{{ID}}` → `{{Nome}}` no texto; `{{Tipo de
Solicitação}}` passa a existir (serviço do cabeçalho); `{{Termo}}` opcional
SÓ nesta mensagem, e a linha some quando vazio.

🚨 Escrito ANTES do conserto (M17.1). Não fala com o banco nem com a ponte.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import disparo_etapa as d  # noqa: E402

TEXTO = (
    "Olá {{Contato: Primeiro nome}}, tudo bem?\n"
    "Informamos que a solicitação #{{Nome}} foi marcada como finalizada pela nossa equipe.\n"
    "\n"
    "Tipo de solicitação: {{Tipo de Solicitação}}\n"
    "Termo: {{Termo}}\n"
    "Veiculo/Placa: {{Veículo e Placa}}\n"
    "\n"
    "Por gentileza avalie como foi nosso atendimento:")

COM_TERMO = ("Retirada: UDI 2C30 | HYUNDAI/HB20 10M LIMITED | 1610046028 "
             "(Suntech ST4305) | TERMO 8965 | O.S: 17216")
SEM_TERMO = "MANUTENÇÃO NO LOCAL: ABC 1D23 | FIAT/STRADA | O.S: 17200"


def _ctx(descricao, tipo="RETIRADA CLIENTE"):
    return {"contato_fantasia": "BANANAS MAGARIO", "numero_os": 17216,
            "descricao": descricao, "tipo_solicitacao": tipo}


def test_a_chave_tipo_de_solicitacao_existe():
    assert "{{Tipo de Solicitação}}" in d.VARIAVEIS


def test_avaliacao_com_termo_sai_inteira():
    saida, faltando = d._resolver(TEXTO, _ctx(COM_TERMO),
                                  d.OPCIONAIS_POR_ETAPA.get(15694, set()))
    assert faltando == []
    assert "Tipo de solicitação: RETIRADA CLIENTE" in saida
    assert "Termo: 8965" in saida
    assert "#17216" in saida
    assert "{{" not in saida


def test_avaliacao_sem_termo_sai_sem_a_linha_do_termo():
    saida, faltando = d._resolver(TEXTO, _ctx(SEM_TERMO, "MANUTENÇÃO"),
                                  d.OPCIONAIS_POR_ETAPA.get(15694, set()))
    assert faltando == [], faltando
    assert "Termo:" not in saida
    assert "Tipo de solicitação: MANUTENÇÃO" in saida


def test_noutra_etapa_o_termo_vazio_continua_barrando():
    _, faltando = d._resolver(TEXTO, _ctx(SEM_TERMO))
    assert "{{Termo}}" in faltando


def test_chave_desconhecida_continua_barrando():
    _, faltando = d._resolver("Pedido #{{ID}}", _ctx(COM_TERMO))
    assert "{{ID}}" in faltando


def test_tipo_vazio_barra():
    _, faltando = d._resolver(TEXTO, _ctx(COM_TERMO, tipo=""),
                              d.OPCIONAIS_POR_ETAPA.get(15694, set()))
    assert "{{Tipo de Solicitação}}" in faltando
