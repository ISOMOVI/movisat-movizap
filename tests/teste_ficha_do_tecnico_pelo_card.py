# -*- coding: utf-8 -*-
"""O botão "Enviar para ficha": comparar, não apagar, e guardar o de antes.

🔵 Dele, 04/12: *"via botão do card aberto, um modal em tela pode rodar
comparação no ato, se tiver em branco nada faz com o campo da ficha interna"* ·
*"formulario permitir apenas 1 valor por serviço e dados bancários tbm"* ·
*"esse historico de dados do campo não deve ser perdido, deve ficar
internalizado na VPS, em breve puxaremos ele para outro a fazer"* ·
*"se não tiver cadastrado ja para e avisa operador"*.

🚨 A TRAVA MAIS IMPORTANTE DESTE ARQUIVO É A DO CONVERSOR DE DINHEIRO, e ela
nasceu de um defeito que passou pela primeira versão: o formulário responde em
REAIS e `_centavos` espera CENTAVOS. `120` -- que o técnico escreveu querendo
dizer R$ 120,00 -- virava **R$ 1,20**. Cem vezes menos, gravado como custo, numa
tabela que ninguém reconfere.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from movizap import banco, tecnico_ficha as tf  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402


@pytest.fixture(autouse=True)
def base():
    banco.abrir()
    yield


class TestOConversorDeDinheiroDoFormulario:
    """📏 A NORMA, MEDIDA nas 4 solicitações reais (todas as que existem) e nos
    7 campos de preço -- 28 respostas. Não é um exemplo: é a lista inteira.

    🚨 Ler UM exemplo e escrever a regex dele é como 37% dos vCards ficaram
    invisíveis por dois meses e meio.
    """

    @pytest.mark.parametrize("escrito,centavos", [
        # inteiro sem decimal -- 5 das 28 respostas reais
        ("100", 10_000), ("120", 12_000), ("80", 8_000),
        ("70", 7_000), ("150", 15_000),
        # vírgula decimal -- 4 das 28
        ("180,00", 18_000), ("80,00", 8_000), ("1,00", 100), ("1,50", 150),
        # número com unidade COLADA -- 1 das 28
        ("1,50km", 150),
        # formas que não apareceram mas o campo aceita
        ("R$ 120,00", 12_000), ("1.500,00", 150_000), ("120,5", 12_050),
    ])
    def test_le_em_REAIS_e_nao_em_centavos(self, escrito, centavos):
        assert tf._centavos_ou_none(escrito) == centavos

    def test_o_DEFEITO_DE_CEM_VEZES_nao_volta(self):
        """🚨 A LÁPIDE. `_centavos` é o contrato da TELA (manda centavos); o
        formulário é de gente escrevendo reais. Misturar os dois foi o defeito,
        e esta trava afirma a diferença entre os dois contratos."""
        assert tf._centavos("120", "x") == 120          # a tela: 120 centavos
        assert tf._centavos_ou_none("120") == 12_000    # o formulário: R$ 120

    @pytest.mark.parametrize("prosa", [
        "1 real por km",   # resposta REAL, medida na solicitação 7536
        "a combinar", "depende da distancia", "", None, "-", "sob consulta",
    ])
    def test_prosa_devolve_NONE_e_nao_adivinha(self, prosa):
        """🚨 Decidir que *"1 real por km"* são 100 centavos é eu adivinhando a
        intenção de quem escreveu, num campo de dinheiro. `None` manda o valor
        para a lista do que a tela MOSTRA e quem credencia digita."""
        assert tf._centavos_ou_none(prosa) is None

    def test_nao_estoura_nunca(self):
        """⚠️ Estourar impediria o botão inteiro por causa de um campo entre
        dezesseis."""
        for lixo in ({}, [], object(), "1,2,3", "12.34.56"):
            assert tf._centavos_ou_none(lixo) is None


class TestOsPrecosQueGravamSaemPorNOME:
    """🚨 📏 MEDIDO EM 04/12, e é o motivo de não haver id em código: o catálogo
    vivo diz `INSTALAÇÃO COM BLOQUEIO = 262` e `RETIRADA SIMPLES = 2`. O plano
    desta entrega trazia `2` para o bloqueio e `6` para a remoção -- plausíveis
    e errados. Com eles o preço do bloqueio iria para RETIRADA SIMPLES e o da
    remoção para SUBSTITUIÇÃO - INSTALAÇÃO. Preço de custo no serviço errado,
    calado."""

    def test_os_tres_nomes_existem_no_catalogo(self):
        for nosso, nome in tf.PRECOS_QUE_GRAVAM.items():
            assert tf._servico_por_nome(nome) is not None, (
                f"{nome!r} nao esta no catalogo -- o de-para de {nosso} aponta "
                "para servico que nao existe")

    def test_sao_TRES_que_gravam_e_TRES_que_so_mostram(self):
        """🔵 *"Deixar os 3 fora da comparação"*. Os 7 do formulário se partem
        em 3 que gravam preço, 3 que só mostram, e o deslocamento, que vai para
        o campo de km e não para o catálogo."""
        assert len(tf.PRECOS_QUE_GRAVAM) == 3
        assert len(tf.PRECOS_SO_MOSTRA) == 3
        assert tf.PRECO_QUE_VAI_PARA_KM in tf.PRECOS_DO_FORMULARIO
        assert len(tf.PRECOS_DO_FORMULARIO) == 7
        # 🚨 Nenhuma pergunta em dois grupos, e nenhuma esquecida.
        grupos = (set(tf.PRECOS_QUE_GRAVAM) | set(tf.PRECOS_SO_MOSTRA)
                  | {tf.PRECO_QUE_VAI_PARA_KM})
        assert grupos == set(tf.PRECOS_DO_FORMULARIO)
        assert not (set(tf.PRECOS_QUE_GRAVAM) & set(tf.PRECOS_SO_MOSTRA))

    def test_cada_um_dos_tres_de_fora_tem_MOTIVO_escrito(self):
        """⚠️ "fora da comparação" sem motivo na tela parece esquecimento."""
        for nosso, motivo in tf.PRECOS_SO_MOSTRA.items():
            assert len(motivo) > 30, nosso

    def test_os_oito_servicos_que_o_formulario_NAO_PERGUNTA_ficam_de_fora(self):
        """🔵 *"das que ele não enviar nada, não mexer"*. O catálogo tem 15
        serviços e o formulário pergunta 6 deles -- os outros não podem ser
        tocados por um botão que o técnico nunca respondeu."""
        do_catalogo = {s["nome"] for s in tf.servicos(incluir_inativos=True)}
        gravam = set(tf.PRECOS_QUE_GRAVAM.values())
        assert gravam < do_catalogo
        assert len(do_catalogo - gravam) >= 8


class TestAComparacaoNaoApaga:
    def _uma_com_contato(self):
        f = banco.um("SELECT id FROM formulario WHERE codigo = %s",
                     (tf.CODIGO_DO_FORMULARIO,))
        linha = banco.um(
            """SELECT id FROM formulario_solicitacao
                WHERE formulario_id = %s AND contato_id IS NOT NULL
                ORDER BY id DESC LIMIT 1""", (f["id"],))
        if not linha:
            pytest.skip("nenhuma solicitacao de credenciamento com contato")
        return linha["id"]

    def test_campo_EM_BRANCO_nunca_muda(self):
        """🔵 *"se tiver em branco nada faz com o campo da ficha interna"*.

        🚨 SEM ESTA REGRA O BOTÃO APAGARIA DADO BOM com o silêncio de quem não
        respondeu uma pergunta opcional."""
        d = tf.diff_da_solicitacao(self._uma_com_contato())
        for c in d["campos"]:
            if c["em_branco"]:
                assert c["muda"] is False, c["campo"]

    def test_a_comparacao_NAO_ESCREVE(self):
        """🚨 `diff` é leitura. Duas chamadas seguidas não podem mudar nada --
        nem a ficha, nem o histórico."""
        sid = self._uma_com_contato()
        antes = banco.um("SELECT count(*) n FROM tecnico_ficha_historico")["n"]
        tf.diff_da_solicitacao(sid)
        tf.diff_da_solicitacao(sid)
        assert banco.um("SELECT count(*) n FROM tecnico_ficha_historico")["n"] == antes

    def test_todo_campo_traz_ROTULO_legivel(self):
        """⚠️ O modal mostra o rótulo, não o nome de coluna: "pagamento_dados"
        na tela é a tela falando com ela mesma."""
        d = tf.diff_da_solicitacao(self._uma_com_contato())
        for c in d["campos"]:
            assert c["rotulo"] != c["campo"], c["campo"]

    def test_tecnico_SEM_contato_para_e_diz_por_que(self):
        """🔵 *"se não tiver cadastrado ja para e avisa operador"*.
        🚨 E NÃO CRIA FICHA: devolve `cadastrado: False` com o motivo."""
        f = banco.um("SELECT id FROM formulario WHERE codigo = %s",
                     (tf.CODIGO_DO_FORMULARIO,))
        linha = banco.um(
            """SELECT id FROM formulario_solicitacao
                WHERE formulario_id = %s AND contato_id IS NULL LIMIT 1""",
            (f["id"],))
        if not linha:
            pytest.skip("todas as solicitacoes ja tem contato")
        d = tf.diff_da_solicitacao(linha["id"])
        assert d["cadastrado"] is False
        assert d["motivo"]
        assert d["campos"] == [] and d["precos"] == []


class TestSoGravaOQueFoiMARCADO:
    def test_lista_vazia_e_recusada(self):
        with pytest.raises(DadoInvalido):
            tf.aplicar_da_solicitacao(1, [])

    def test_campo_fora_da_comparacao_e_recusado(self):
        """🚨 Campo que o modal não ofereceu chegando na chamada é tela
        desatualizada ou chamada feita à mão -- gravar seria escrever o que
        ninguém viu."""
        f = banco.um("SELECT id FROM formulario WHERE codigo = %s",
                     (tf.CODIGO_DO_FORMULARIO,))
        linha = banco.um(
            """SELECT id FROM formulario_solicitacao
                WHERE formulario_id = %s AND contato_id IS NOT NULL
                ORDER BY id DESC LIMIT 1""", (f["id"],))
        if not linha:
            pytest.skip("nenhuma solicitacao com contato")
        with pytest.raises(DadoInvalido) as e:
            tf.aplicar_da_solicitacao(linha["id"], ["campo_inventado"])
        assert "nao faz parte" in str(e.value) or "não faz parte" in str(e.value)


class TestOHistoricoGuardaODeAntes:
    def test_a_tabela_aceita_de_NULO(self):
        """🚨 `de` nulo é UM FATO -- primeira vez que o campo é preenchido não
        tem valor anterior. String vazia no lugar misturaria "não havia" com
        "havia e era vazio"."""
        col = banco.um(
            """SELECT is_nullable FROM information_schema.columns
                WHERE table_name = 'tecnico_ficha_historico' AND column_name = 'de'""")
        assert col["is_nullable"] == "YES"

    def test_para_NAO_aceita_nulo(self):
        col = banco.um(
            """SELECT is_nullable FROM information_schema.columns
                WHERE table_name = 'tecnico_ficha_historico' AND column_name = 'para'""")
        assert col["is_nullable"] == "NO"

    def test_preco_entra_como_preco_dois_pontos_id(self):
        """🚨 Uma tabela só para texto e preço: ele disse que o histórico será
        PUXADO DEPOIS para outra coisa, e uma linha por mudança é o formato que
        serve a qualquer leitor."""
        assert all(p["campo"].startswith("preco:")
                   for p in tf.diff_da_solicitacao(
                       banco.um("""SELECT id FROM formulario_solicitacao
                                    WHERE contato_id IS NOT NULL
                                      AND formulario_id = (SELECT id FROM formulario
                                                            WHERE codigo = %s)
                                    ORDER BY id DESC LIMIT 1""",
                                (tf.CODIGO_DO_FORMULARIO,))["id"])["precos"])

    def test_a_gravacao_e_o_historico_estao_na_MESMA_transacao(self):
        """🚨 Histórico escrito DEPOIS pode faltar se o processo cair no meio, e
        aí o valor antigo some sem registro -- exatamente o que ele pediu para
        não acontecer. A prova é estrutural: um `with banco.cursor()` só,
        contendo as duas escritas."""
        import inspect
        fonte = inspect.getsource(tf.aplicar_da_solicitacao)
        assert fonte.count("with banco.cursor()") == 1
        corpo = fonte.split("with banco.cursor()", 1)[1]
        assert "tecnico_ficha_historico" in corpo
        assert "tecnico_preco" in corpo
        assert "INSERT INTO tecnico_ficha" in corpo

    def test_a_leitura_do_historico_traduz_o_rotulo(self):
        """🔵 *"em breve puxaremos ele para outro a fazer"* -- quem vier puxar
        não precisa conhecer `preco:<id>` nem nome de coluna."""
        linhas = tf.historico_da_ficha(1)
        assert isinstance(linhas, list)
        for l in linhas:
            assert l.get("rotulo")


class TestCampoNovoNaoEntraSemROTULO:
    def test_todo_campo_da_ficha_tem_rotulo(self):
        """🚨 CAMPO NOVO NÃO ENTRA SOZINHO. Quatro campos (`numero`, `bairro`,
        `complemento`, `preenche_os`) chegaram ao modal sem rótulo na primeira
        versão -- a tela mostraria nome de coluna para quem credencia. Esta
        trava é o portão: coluna nova em `tecnico_ficha` tem de ganhar rótulo no
        mesmo dia, ou a suíte reprova."""
        faltam = sorted(c for c in tf.CAMPOS if c not in tf.ROTULOS_DA_FICHA)
        assert faltam == [], (
            f"campos sem rotulo no modal: {faltam}. Acrescente em "
            "ROTULOS_DA_FICHA -- a tela nao mostra nome de coluna.")

    def test_nao_ha_rotulo_para_campo_que_nao_existe(self):
        """⚠️ O contrário também: rótulo órfão é campo renomeado sem ninguém
        notar, e o modal deixaria de mostrar o nome do que mudou."""
        orfaos = sorted(k for k in tf.ROTULOS_DA_FICHA if k not in tf.CAMPOS)
        assert orfaos == []
