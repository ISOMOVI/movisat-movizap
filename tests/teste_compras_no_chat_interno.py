# -*- coding: utf-8 -*-
r"""O FORMULÁRIO DE COMPRAS NO CHAT INTERNO — 02/12/2026.

🔵 Ele, 02/12: *"no chat interno o botão para enviar o formulário de compras
não está aparecendo - deve aparecer e veja se já está funcionando com o card do
compras"*. E depois, lida a medição: *"ok, falta ele, não aparece no chat
interno, é um aviso"*.

📏 **O ACHADO É MAIOR QUE O PEDIDO: a lista estava VAZIA para todo mundo.**
`formularios.internos()` é `WHERE ativo AND interno`, e o `COMPRAS` era o
**único** formulário com `interno = true` — com `ativo = false`. Então não era
"o botão do Compras some": era **a lista inteira com zero linhas**, e qualquer
outro formulário interno que nascesse amanhã herdaria o mesmo nada.

🚨 **E POR ISSO A TRAVA PRENDE OS DOIS LADOS.** Pedir só *"compras está na
lista"* ficaria verde no dia em que alguém desligasse o `interno` dos outros; a
régua é a condição da consulta, não a linha de hoje.

⚠️ **O QUE ESTA TRAVA NÃO PROVA:** que o envio funciona. Isso é o
`teste_painel_compras.py` mais o exercício do caminho inteiro, feito à mão em
02/12 — 📏 até aquele dia o `COMPRAS` tinha **0 solicitações** e a aba de
Compras **0 cards**, ou seja: nunca foi exercido uma vez.

Roda:  venv/bin/python -m pytest tests/teste_compras_no_chat_interno.py
Só leitura.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

pytest.importorskip("psycopg")

from movizap import banco, formularios  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    yield


def test_o_compras_aparece_na_lista_do_botao():
    """🔴 VERMELHO ANTES DO CONSERTO: a lista voltava **vazia**."""
    lista = formularios.internos()
    slugs = [f["slug"] for f in lista]
    assert "compras" in slugs, (
        "o formulário de compras não está na lista do chat interno: %r" % slugs)


def test_a_lista_nao_vem_vazia():
    """🚨 A régua é a LISTA, não a linha.

    ⚠️ Se um dia o Compras sair e nada entrar, o botão volta a abrir um menu
    com nada dentro — e o caso acima não veria, porque ele falaria de um
    formulário que não existe mais.
    """
    assert formularios.internos(), (
        "nenhum formulário interno e ativo: o botão do chat abre um menu vazio")


def test_todo_interno_da_lista_esta_ativo_e_tem_rotulo_de_botao():
    """⚠️ Formulário desligado nesta lista abriria um modal que recusa o envio
    **depois** de a pessoa preencher — e o rótulo do botão é o que o modal
    escreve no lugar de "Enviar".
    """
    for f in formularios.internos():
        linha = banco.um("""SELECT ativo, interno FROM formulario
                             WHERE slug = %s""", (f["slug"],))
        assert linha["ativo"] and linha["interno"], (f["slug"], linha)
        assert f["titulo"] and f["botao"], f


def test_o_compras_tem_destino_no_pipeline():
    """🚨 SEM DESTINO, O ENVIO GRAVA E NENHUM CARD NASCE — e em silêncio.

    A rota interna cria o card dentro de um `try` que **nunca derruba o
    envio** (de propósito: o pior caso é *"está no banco e não aparece na
    coluna"*). O preço é que destino faltando não levanta erro nenhum: só não
    aparece card. Então o destino se mede aqui.
    """
    destino = formularios.etapa_de_destino("compras")
    assert destino, "o formulário de compras não tem etapa de destino"
    linha = banco.um("""SELECT e.titulo, a.titulo AS aba, a.painel
                          FROM pipeline_etapa e
                          JOIN painel_aba a ON a.id = e.aba_id
                         WHERE e.id = %s""", (destino["id"],))
    # 🆕 18/12 (migração 163, dele: *"Compras vira aba do Financeiro, mantendo funcionamento e amarrações"*):
    # a coluna é a mesma ("Nova solicitação" da aba Compras), e a aba agora
    # mora no painel Financeiro.
    assert linha["titulo"] == "Nova solicitação", linha
    assert linha["aba"] == "Compras", linha
    assert linha["painel"] == "financeiro", linha


# ============================================================================
# O `painel` que a definição não lia — achado EXERCITANDO, não lendo
# ============================================================================
def test_a_definicao_traz_o_painel():
    """🔴 **O DEFEITO.** A rota de envio interno devolve `"painel":
    d.get("painel")` com o comentário *"o modal diz isso à pessoa, senão ela
    envia e não tem como saber se a sugestão chegou a algum lugar"* — e
    `definicao()` **não lia a coluna**. Vinha `None` em todo envio.

    🚨 **E A TELA NÃO RECLAMAVA.** O modal escreve *"Nasceu o card 5729"* e o
    *"no painel Compras"* mora num `v-if` do `painelPorExtenso`: com `None`,
    ele simplesmente não desenha. Promessa de dizer onde o card foi, cumprida
    pela metade e sem erro nenhum — a `M12` na sua forma mais barata.

    ⚠️ **ISTO NÃO SAIU DE LEITURA DE CÓDIGO.** Saiu de mandar um envio de
    verdade em 02/12 e ler a resposta: `{"card_id":5729,"painel":null}`. É a
    sexta linha do `M17` pegando o que cinco linhas de suíte verde não pegam.
    """
    d = formularios.definicao("compras")
    assert d.get("painel") == "compras", (
        "a definição não traz o painel: o modal não diz onde o card nasceu")
