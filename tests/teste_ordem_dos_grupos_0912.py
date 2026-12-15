"""Fase 0 do menu (09/12): a ordem dos grupos é a declarada, não a da sorte.

📏 Medido em 09/12: `GRUPOS` em `telas.py` era letra morta -- ninguém o lia; a
ordem do menu saía da ordem das telas no registro, e "E-mail" estava declarado
e nunca aparecia. 🚨 Escrito ANTES do conserto (M17.1).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import telas  # noqa: E402

# 🆕 09/12 (tarde): "Estoque" entre Cadastro e Configuração (o grupo do
# Estoque, EST_1.x, telas do FPSL pela ponte).
# 🆕 14/12: "Operacional" depois de Painéis (o grupo do FPSL interno, OPE_1.x).
ORDEM = ["Início", "Atendimento", "Painéis", "Operacional", "Financeiro", "Contratual",
         "Cadastro", "Estoque", "Configuração", "Relatórios"]


def _grupos_na_ordem(lista):
    vistos = []
    for t in lista:
        if t["grupo"] not in vistos:
            vistos.append(t["grupo"])
    return vistos


def test_a_ordem_declarada_e_a_dos_grupos():
    assert list(telas.GRUPOS) == ORDEM


def test_o_email_saiu_da_lista_de_grupos():
    assert "E-mail" not in telas.GRUPOS


def test_o_backend_entrega_as_telas_na_ordem_dos_grupos():
    vistos = _grupos_na_ordem(telas.do_usuario({"owner": True}))
    esperado = [g for g in ORDEM if g in vistos]
    assert vistos == esperado, vistos


def test_dentro_do_grupo_a_ordem_do_registro_fica():
    lista = [t["codigo"] for t in telas.do_usuario({"owner": True}) if t["grupo"] == "Atendimento"]
    no_registro = [t["codigo"] for t in telas.ativas() if telas.grupo_da(t) == "Atendimento"]
    assert lista == no_registro
