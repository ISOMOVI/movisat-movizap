# -*- coding: utf-8 -*-
r"""O INTERRUPTOR "só as abertas" NA ABA DE PIPELINE -- a metade da TELA. 02/12.

🔴 **O DEFEITO, achado por ele e não pela suíte** (02/12): *"estão sumindo sim,
principalmente na inicial do financeiro e na do assinado do contratual"*.

🚨 **E A SUÍTE ESTAVA VERDE.** O `teste_abas.py` já prendia as duas metades do
comportamento do SERVIDOR desde 12/11 -- filtro ligado esconde o concluído,
desligado o traz no fim. O que ninguém media era se a **tela** sabia desligar:
a `PainelAba.vue` chamava `/api/paineis/aba/{codigo}` **sem query nenhuma**, e
o padrão do servidor é `so_abertas=1`. Resultado: o filtro existia, a régua
existia, e o operador não tinha como alcançar nenhum dos dois.

⚠️ **POR ISSO ESTA TRAVA LÊ A TELA, e não a função.** Medir
`quadro_da_aba(so_abertas=False)` prova o que o servidor faz quando alguém
pede -- e o defeito era exatamente ninguém pedir (`M13`).

🚨 **O CASO 3 É A ARMADILHA DA `.pilula` VIRADA EM MEDIÇÃO.** O `<style>` desta
tela é `scoped`: a `.painel__interruptor` da Operação **não atravessa**, e
copiar o nome de lá daria marcação sem estilo -- com jsdom nenhum teste de
componente reclamaria, porque jsdom não faz layout. Então a trava exige que a
classe usada na marcação tenha regra **neste mesmo arquivo**.

Roda:  venv/bin/python -m pytest tests/teste_interruptor_na_aba.py
Só leitura: não toca banco, não sobe serviço.
"""
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parent.parent
TELA = RAIZ / "frontend" / "src" / "telas" / "PainelAba.vue"


def _fonte() -> str:
    return TELA.read_text(encoding="utf-8")


def teste_a_tela_manda_so_abertas_na_chamada_da_aba():
    """🚨 O parâmetro vai na chamada, e os dois valores são escritos.

    Não basta o `ref` existir: o que consertou o defeito é ele virar query.
    """
    fonte = _fonte()
    chamada = [ln for ln in fonte.splitlines()
               if "api.get(" in ln and "/api/paineis/aba/" in ln]
    assert chamada, "a chamada da aba desapareceu deste arquivo"
    assert len(chamada) == 1, "mais de uma chamada da aba: %r" % (chamada,)
    assert "?${q}" in chamada[0] or "so_abertas" in chamada[0], (
        "a tela voltou a pedir a aba SEM query -- o servidor assume "
        "so_abertas=1 e o finalizado fica inalcançável: %s" % chamada[0].strip())
    assert "so_abertas: soAbertas.value ? '1' : '0'" in fonte, (
        "os dois valores do interruptor não estão escritos na query")


def teste_existe_a_caixa_e_ela_recarrega():
    """⚠️ Marcar a caixa tem de **pedir outro quadro**.

    Busca e ordem desta tela peneiram o que já está na mão; este não pode --
    o card escondido não está no JSON para ser peneirado. Sem o `@change`
    a caixa marcaria e nada mudaria, que é o `M12` em forma de controle.
    """
    fonte = _fonte()
    caixa = re.search(
        r'<input[^>]*type="checkbox"[^>]*v-model="soAbertas"[^>]*>', fonte)
    assert caixa, "a caixa do interruptor não está na marcação"
    assert '@change="carregar"' in caixa.group(0), (
        "a caixa não recarrega o quadro: %s" % caixa.group(0))


def teste_o_rotulo_e_a_palavra_DELE():
    """🔵 02/12: *"também falta o flag de filtro de 'só ativos'"*.

    ⚠️ **A Operação continua dizendo *"só as abertas"***, e isso é de propósito:
    aquele rótulo é de 12/11, ele não pediu para trocar, e mexer em texto que
    ninguém pediu é o erro de 25/11. A trava prende a palavra **desta** tela.
    """
    fonte = _fonte()
    assert "só ativos" in fonte, (
        "o rótulo do filtro saiu da palavra dele ('só ativos')")


def teste_a_classe_do_interruptor_tem_regra_NESTE_arquivo():
    """🚨 `scoped` não atravessa: nome emprestado = marcação sem estilo."""
    fonte = _fonte()
    caixa = re.search(r'<label class="([^"]+)">\s*\n\s*<input[^>]*'
                      r'v-model="soAbertas"', fonte)
    assert caixa, "não achei o rótulo que embrulha a caixa"
    classes = caixa.group(1).split()
    estilo = fonte.split("<style", 1)
    assert len(estilo) == 2, "esta tela perdeu o bloco <style>"
    estilo = estilo[1]
    sem_regra = [c for c in classes if ("." + c) not in estilo]
    assert not sem_regra, (
        "classe usada na marcação sem regra neste arquivo (o <style> é "
        "scoped, então ela fica SEM ESTILO): %r" % sem_regra)
