# -*- coding: utf-8 -*-
"""O destino do card em tabela (migração 130, 04/12).

🚨 ESTE ARQUIVO NASCEU DE UM DEFEITO QUE EU IA EMBARCAR. A migração 129
repontou a "Nova solicitação" do Financeiro de 15746 para 16487+7524 e deixou a
15746 **sem destino nenhum** -- e 15746 não é uma das 17 colunas do painel da
Operação, então a OS dela desapareceria de TODAS as telas, calada. Quem pegou
foi a trava de 11/11 (`teste_destino_do_card.py`), na suíte, antes de subir.

🔵 E a razão de a tabela existir é frase dele: *"deveria ter nascido no painel
Financeiro, na etapa correta 'Nova solicitação'"* -- UMA coluna --, somada a
*"nasce nos dois ja disse, é hibirda"*. A mesma coluna recebendo duas situações
não cabia no modelo de uma situação por etapa.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from movizap import banco, pipeline  # noqa: E402


@pytest.fixture(autouse=True)
def base():
    banco.abrir()
    yield


class TestAsDuasFontesNaoDivergem:
    """🚨 `pipeline_etapa.recebe_situacao` ficou sendo o que a TELA lê, e
    `pipeline_destino` é o que o SEMEADOR lê. Duas fontes para o mesmo fato é
    convite a divergir -- e divergência aqui é coluna que diz "recebo" e não
    recebe, ou que recebe sem dizer."""

    def test_toda_coluna_que_diz_RECEBER_tem_linha_na_tabela(self):
        orfas = banco.varios("""
            SELECT e.id, e.titulo, e.recebe_situacao
              FROM pipeline_etapa e
             WHERE e.recebe_situacao IS NOT NULL
               AND NOT EXISTS (SELECT 1 FROM pipeline_destino d
                                WHERE d.etapa_id = e.id
                                  AND d.situacao = e.recebe_situacao)""")
        assert orfas == [], f"coluna diz receber e nao tem destino: {orfas}"

    def test_toda_linha_da_tabela_aponta_para_coluna_que_existe(self):
        """⚠️ A chave estrangeira já garante a etapa; isto garante a ABA, que é
        o que decide em que PAINEL o card aparece."""
        soltas = banco.varios("""
            SELECT d.id, d.situacao FROM pipeline_destino d
             WHERE NOT EXISTS (SELECT 1 FROM pipeline_etapa e
                                JOIN painel_aba a ON a.id = e.aba_id
                               WHERE e.id = d.etapa_id)""")
        assert soltas == []


class TestAsSituacoesREENDERECADASTodasTemDestino:
    """🚨 A MESMA TRAVA DE 11/11, DITA NA FONTE NOVA. A de lá lê
    `etapas_que_recebem()`, que agora sai desta tabela -- então ela continua
    valendo. Esta aqui diz a mesma coisa olhando o banco direto, porque uma
    verdade desse tamanho merece as duas perguntas."""

    def test_as_reenderecadas_tem_destino(self):
        """🔵 15/12: eram três. A 15695 saiu com a eliminação do painel
        Pós-venda (migração 154) -- e NÃO pode sobrar destino dela."""
        tem = {r["situacao"] for r in
               banco.varios("SELECT DISTINCT situacao FROM pipeline_destino")}
        faltam = sorted({15746, 16492} - tem)
        assert faltam == [], f"situacao sem destino: {faltam}"
        assert 15695 not in tem


class TestORessarcimentoNaMesmaColuna:
    """🔵 04/12: *"como tem OS, a do OP deve ir para 'pendente movisat'"*."""

    def test_16487_com_7524_cai_na_NOVA_SOLICITACAO_do_financeiro(self):
        d = banco.um("""
            SELECT e.titulo, a.painel FROM pipeline_destino d
              JOIN pipeline_etapa e ON e.id = d.etapa_id
              JOIN painel_aba a ON a.id = e.aba_id
             WHERE d.situacao = 16487 AND d.problema = 7524""")
        assert d, "o ressarcimento perdeu o card do Financeiro"
        assert d["titulo"] == "Nova solicitação"
        assert d["painel"] == "financeiro"

    def test_e_e_a_MESMA_coluna_que_recebe_15746(self):
        """🚨 O PONTO TODO DA MIGRAÇÃO 130. Se forem etapas diferentes, a fila
        que ele nomeou foi partida em duas, e a correção virou outro defeito."""
        linhas = banco.varios("""
            SELECT etapa_id FROM pipeline_destino
             WHERE situacao IN (15746, 16487)""")
        ids = {r["etapa_id"] for r in linhas}
        assert len(ids) == 1, f"a fila foi partida: etapas {sorted(ids)}"

    def test_16487_SEM_problema_nao_tem_destino(self):
        """🚨 O ESTRAGO QUE O ESCOPO EVITA: destino sem problema em 16487 daria
        card no Financeiro para TODA OS que passa por "Pendente de ação da
        Movisat" -- instalação, manutenção, rescisão, qualquer uma."""
        aberto = banco.varios(
            "SELECT id FROM pipeline_destino "
            " WHERE situacao = 16487 AND problema IS NULL")
        assert aberto == []


class TestUmaSituacaoNaoSemeiaDuasVezes:
    def test_o_par_situacao_problema_e_unico(self):
        """🚨 Par repetido faria `semear_os` criar card duas vezes para a mesma
        OS, em abas diferentes, sem ninguém pedir."""
        repetidos = banco.varios("""
            SELECT situacao, coalesce(problema, -1) p, count(*) n
              FROM pipeline_destino
             GROUP BY 1, 2 HAVING count(*) > 1""")
        assert repetidos == []

    def test_a_lista_que_o_semeador_le_nao_tem_par_repetido(self):
        """⚠️ Pergunta pela porta por onde o semeador entra, não pela tabela:
        a consulta junta ABA e ETAPA e filtra por `ativo`, e é ali que um
        duplicado apareceria mesmo com a tabela limpa."""
        vistos = set()
        for e in pipeline.etapas_que_recebem():
            par = (e["recebe_situacao"], e["recebe_problema"])
            assert par not in vistos, f"destino repetido: {par}"
            vistos.add(par)
