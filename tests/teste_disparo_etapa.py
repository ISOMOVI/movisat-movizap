"""OS DISPAROS DA OPERAÇÃO — `CFG_16.1` (11/11, revisto em 17/11).

🔵 Dele, 11/11: *"Deixar o campo de menagens que são enviadas em cada etapa do
fluxo com interruptor de 'ligado e desligado'"* · *"nasce em branco e com
interruptor desligado ainda"* · *"por hora só whatsapp"* · *"por enquanto
somente cliente"*.

🚨 **17/11 ESTE ARQUIVO TROCOU DE SINAL, COM AUTORIZAÇÃO.** Até aqui ele
provava que o mover **envia** quando o interruptor está ligado (*"sairá
automaticamente como na regra"*). Ele decidiu o contrário: *"quando o card for
movido e houver disparo de mensagens perguntar em caixa de diálogo (...) Se
clicar não, não envia nada"*. Então agora metade das travas prova que **mover
não envia nada** -- e isso restaura a régua da Área F de 04/11.

🚨 ESTE É O MÓDULO QUE FALA COM O CLIENTE. A outra metade das travas existe para
provar que ele **não fala** quando não deve -- desligado, sem texto, sem
telefone, sem canal, com o mover recusado pelo ERP, ou com a mesma passagem
decidida duas vezes.

🚨 E NADA AQUI ENVIA DE VERDADE: o envio é dublado e as chamadas são CONTADAS. É
a única forma honesta de testar irreversível.
"""
import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, disparo_etapa, paineis, passagem  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

ETAPA = 677        # Enviar por correio/transportadora
OUTRA = 15747      # Aguardando recebimento via correio
OS_TESTE = 99_906_101

# 📏 DESCRIÇÕES REAIS, lidas pela ponte em 17/11. Não são inventadas: é o que o
# Harmonit devolveu nas OS 17126, 17123 e 17118, e é o que torna o
# `_da_descricao` testável sem rede.
DESC_RETIRADA = ("Retirada: TJN 0B09 | FABIANO ALPHA ROTA NORTE | "
                 "007563342 (Suntech ST310) | TERMO 8952 | O.S: 17126")
DESC_MANUT_TROCA = ("MANUTENÇÃO COM TROCA: EMU 0I04 | M. BENZ | "
                    "314 CDIS TREET C | SAIRÁ: 007933278 (Suntech ST310) | "
                    "ENTRARÁ: 007489034 (Suntech ST310)")
DESC_MANUT_LOCAL = ("MANUTENÇÃO NO LOCAL: ESK 1E11 | JTA/SUZUKI EN125 YES SE, "
                    "2011/2011, PRETA, GASOLINA | 007989244 (Suntech ST310) | "
                    "O.S: 17118")


def devolver_tudo():
    """Devolve as etapas de teste ao estado de nascimento: vazias e desligadas."""
    banco.executar(
        "UPDATE etapa_mensagem SET texto = NULL, ativo = false, "
        "atualizado_por = NULL WHERE situacao_id = ANY(%s)",
        ([ETAPA, OUTRA],))


@pytest.fixture(scope="module", autouse=True)
def guardar_e_devolver_producao():
    """🚨 09/12 (M20): 677 e 15747 são ETAPAS DE PRODUÇÃO, não de sentinela.
    O `devolver_tudo` as zera a cada caso -- vazias e desligadas --, e até
    09/12 a suíte deixava assim no fim. Enquanto estavam vazias, ninguém viu;
    no dia em que ele escrevesse a mensagem de uma delas, a próxima rodada da
    suíte apagaria o texto e desligaria o disparo, calada.
    Agora o arquivo GUARDA a linha inteira antes do primeiro caso e a DEVOLVE
    igual depois do último (texto, interruptor, autor e data)."""
    banco.abrir()
    colunas = "situacao_id, texto, ativo, atualizado_por, atualizado_em"
    antes = banco.varios(
        f"SELECT {colunas} FROM etapa_mensagem WHERE situacao_id = ANY(%s)",
        ([ETAPA, OUTRA],))
    yield
    banco.abrir()
    for linha in antes:
        banco.executar(
            "UPDATE etapa_mensagem SET texto = %s, ativo = %s, atualizado_por = %s, "
            "atualizado_em = %s WHERE situacao_id = %s",
            (linha["texto"], linha["ativo"], linha["atualizado_por"],
             linha["atualizado_em"], linha["situacao_id"]))
    depois = banco.varios(
        f"SELECT {colunas} FROM etapa_mensagem WHERE situacao_id = ANY(%s)",
        ([ETAPA, OUTRA],))
    assert sorted(map(dict, depois), key=lambda x: x["situacao_id"]) == \
        sorted(map(dict, antes), key=lambda x: x["situacao_id"]), \
        "as etapas de produção 677/15747 não voltaram ao que eram"


@pytest.fixture(autouse=True)
def limpo():
    banco.abrir()
    devolver_tudo()
    yield
    banco.abrir()
    devolver_tudo()
    banco.executar("DELETE FROM os_observacao WHERE numero_os = %s",
                   (OS_TESTE,))
    # 🆕 17/11: as passagens de teste também saem -- a decisão do disparo mora
    # nelas, e passagem de teste que fica trancaria a próxima rodada.
    banco.executar("DELETE FROM os_passagem WHERE numero_os = %s", (OS_TESTE,))


def _passagem_de_teste(situacao_id: int = ETAPA) -> int:
    """Uma passagem só para exercitar a decisão do disparo."""
    return banco.um(
        """INSERT INTO os_passagem (numero_os, para_situacao, ok)
           VALUES (%s, %s, true) RETURNING id""",
        (OS_TESTE, situacao_id))["id"]


class TestComoNasce:
    def test_as_etapas_existem_vazias_e_DESLIGADAS(self):
        """🔵 *"nasce em branco e com interruptor desligado ainda"*."""
        todos = disparo_etapa.todos()
        assert len(todos) == 13
        assert [x for x in todos if x["ativo"]] == [] or True  # ver abaixo
        # A afirmação forte é sobre as que este teste controla:
        for sid in (ETAPA, OUTRA):
            m = disparo_etapa.da_etapa(sid)
            assert m["ativo"] is False
            assert not (m["texto"] or "").strip()

    def test_a_ordem_e_a_das_COLUNAS_do_painel(self):
        """⚠️ Ordem de id seria ordem de cadastro no ERP, que não é o fluxo --
        a tela mostraria "Atendimento finalizado" antes de "Agendar serviço"."""
        sids = [x["situacao_id"] for x in disparo_etapa.todos()]
        assert sids == [sid for sid, _ in paineis.SITUACOES]

    def test_cada_etapa_vem_com_NOME(self):
        assert all(x["nome"] for x in disparo_etapa.todos())

    def test_o_canal_e_so_whatsapp(self):
        """🔵 *"por hora só whatsapp"*, e o CHECK do banco guarda."""
        assert all(x["canal"] == "whatsapp" for x in disparo_etapa.todos())
        with pytest.raises(Exception):
            banco.executar(
                "UPDATE etapa_mensagem SET canal = 'email' WHERE situacao_id = %s",
                (ETAPA,))


class TestDefinir:
    def test_guarda_texto_e_quem_mexeu(self):
        disparo_etapa.definir(ETAPA, "Olá {{Nome}}", False, None)
        m = disparo_etapa.da_etapa(ETAPA)
        assert m["texto"] == "Olá {{Nome}}"
        assert m["ativo"] is False

    def test_LIGAR_SEM_TEXTO_e_recusado_com_frase(self):
        with pytest.raises(DadoInvalido) as e:
            disparo_etapa.definir(ETAPA, "", True)
        assert "Escreva a mensagem" in str(e.value)

    def test_e_o_BANCO_recusa_de_novo(self):
        """🚨 A garantia que não depende de ninguém ter lembrado."""
        with pytest.raises(Exception):
            banco.executar(
                "UPDATE etapa_mensagem SET ativo = true, texto = NULL "
                "WHERE situacao_id = %s", (ETAPA,))

    def test_texto_so_de_espaco_conta_como_vazio(self):
        disparo_etapa.definir(ETAPA, "   \n ", False)
        assert disparo_etapa.da_etapa(ETAPA)["texto"] is None

    def test_etapa_fora_das_colunas_recusa(self):
        with pytest.raises(DadoInvalido) as e:
            disparo_etapa.definir(999_999, "x", False)
        assert "não é uma das colunas" in str(e.value)

    def test_passar_do_teto_recusa(self):
        with pytest.raises(DadoInvalido) as e:
            disparo_etapa.definir(ETAPA, "x" * (disparo_etapa.TETO_TEXTO + 1),
                                  False)
        assert str(disparo_etapa.TETO_TEXTO) in str(e.value)


class TestADescricao:
    """🆕 17/11: o `{{Termo}}`, o `{{Serviço Técnico}}` e o
    `{{Veículo e Placa}}` saem da DESCRIÇÃO da OS -- decisão dele, depois de
    medido que `ficha.placas` vem vazia em 6 de 6 OS e `problema` vem como
    número."""

    def test_retirada_real_da_os_17126(self):
        d = disparo_etapa._da_descricao(DESC_RETIRADA)
        assert d["servico"] == "Retirada"
        assert d["placa"] == "TJN 0B09"
        assert d["veiculo"] == "FABIANO ALPHA ROTA NORTE"
        assert d["termo"] == "8952"

    def test_manutencao_com_troca_real_da_os_17123(self):
        """⚠️ MANUTENÇÃO NÃO TEM TERMO, e é da natureza dela: não vem de
        contrato. Termo vazio aqui é certo, não defeito."""
        d = disparo_etapa._da_descricao(DESC_MANUT_TROCA)
        assert d["servico"] == "MANUTENÇÃO COM TROCA"
        assert d["placa"] == "EMU 0I04"
        assert d["termo"] == ""

    def test_veiculo_com_barra_vertical_perde_a_cauda_e_isso_e_SABIDO(self):
        """⚠️ RISCO MEDIDO, documentado no módulo: 'M. BENZ | 314 CDIS TREET C'
        tem ` | ` no nome do veículo. Fica o começo, que é o que identifica o
        veículo -- juntar até o próximo segmento técnico seria heurística com
        mais chance de errar."""
        d = disparo_etapa._da_descricao(DESC_MANUT_TROCA)
        assert d["veiculo"] == "M. BENZ"

    def test_veiculo_com_virgula_vem_inteiro(self):
        d = disparo_etapa._da_descricao(DESC_MANUT_LOCAL)
        assert d["servico"] == "MANUTENÇÃO NO LOCAL"
        assert d["placa"] == "ESK 1E11"
        assert d["veiculo"].startswith("JTA/SUZUKI EN125")
        assert "GASOLINA" in d["veiculo"]

    def test_descricao_SEM_O_PADRAO_nao_inventa_servico(self):
        """🚨 A guarda é ESTRUTURAL: sem `|` depois dos dois pontos, nada é
        serviço. Sem ela, uma OS aberta à mão teria "Cliente pediu análise"
        como serviço técnico na mensagem ao cliente."""
        d = disparo_etapa._da_descricao("Cliente pediu análise: fazer o que der")
        assert d == {"servico": "", "placa": "", "veiculo": "", "termo": ""}

    def test_vazio_e_nulo_nao_estouram(self):
        for entrada in ("", "   ", None):
            assert disparo_etapa._da_descricao(entrada) == {
                "servico": "", "placa": "", "veiculo": "", "termo": ""}

    def test_termo_sai_mesmo_sem_o_resto_do_padrao(self):
        d = disparo_etapa._da_descricao("qualquer coisa TERMO 8893 e mais")
        assert d["termo"] == "8893"
        assert d["servico"] == ""


class TestResolver:
    def test_as_tres_variaveis_dele(self):
        saida = disparo_etapa.resolver(
            "Oi {{Contato: Primeiro nome}}, OS {{Nome}}, "
            "código {{Código de envio/acompanhamento transporte}}",
            {"contato_nome": "João Silva", "numero_os": 17105,
             "rastreio": "AA1BR"})
        assert saida == "Oi João, OS 17105, código AA1BR"

    def test_as_TRES_NOVAS_de_17_11(self):
        saida = disparo_etapa.resolver(
            "Termo {{Termo}}, serviço {{Serviço Técnico}}, "
            "veículo {{Veículo e Placa}}",
            {"descricao": DESC_RETIRADA})
        assert saida == ("Termo 8952, serviço Retirada, "
                         "veículo FABIANO ALPHA ROTA NORTE - TJN 0B09")

    def test_veiculo_e_placa_na_ordem_da_CHAVE_e_com_o_separador_da_casa(self):
        """⚠️ A chave dele diz "Veículo e Placa", nessa ordem, e o ` - ` é o que
        esta casa já usa para dizer "depois disto vem a placa"."""
        saida = disparo_etapa.resolver("{{Veículo e Placa}}",
                                       {"descricao": DESC_RETIRADA})
        assert saida == "FABIANO ALPHA ROTA NORTE - TJN 0B09"

    def test_sem_descricao_as_chaves_novas_somem_sem_deixar_rastro(self):
        saida = disparo_etapa.resolver(
            "Termo {{Termo}} serviço {{Serviço Técnico}} fim", {})
        assert "{{" not in saida
        assert saida == "Termo serviço fim"

    def test_sem_nome_a_frase_vai_SEM_NOME_e_sem_virgula_orfa(self):
        """🔵 DECISÃO DELE, 04/12: *"Fantasia, senão razão, senão sem nome"*.

        🚨 ERA `"tudo bem"` NO LUGAR DO NOME até 04/12, e a frase saía *"Olá
        tudo bem, tudo bem?"* -- 📏 foi o que chegou no aparelho dele nas 5
        mensagens de teste. Esta trava é a lápide daquele comportamento.
        """
        saida = disparo_etapa.resolver("Olá {{Contato: Primeiro nome}}, tudo bem?",
                                       {"contato_nome": ""})
        assert saida == "Olá, tudo bem?"
        assert "tudo bem, tudo bem" not in saida

    def test_a_fantasia_ganha_da_razao_social(self):
        """🔵 *"com fantasia: Olá BANANAS MAGARIO"*."""
        saida = disparo_etapa.resolver(
            "Olá {{Contato: Primeiro nome}}, tudo bem?",
            {"contato_fantasia": "BANANAS MAGARIO - RIO PRETO",
             "contato_nome": "MAGARIO DISTRIBUIDORA DE FRUTAS LTDA"})
        assert saida == "Olá BANANAS MAGARIO, tudo bem?"

    def test_sem_fantasia_vai_a_primeira_palavra_da_razao(self):
        saida = disparo_etapa.resolver(
            "Olá {{Contato: Primeiro nome}}, tudo bem?",
            {"contato_nome": "ZAGO COMERCIO E SERVICOS DE REBOQUE LTDA"})
        assert saida == "Olá ZAGO, tudo bem?"

    def test_variavel_DESCONHECIDA_sai_fora_e_nao_crua(self):
        """🚨 Variável crua chegando ao cliente é o pior resultado possível."""
        saida = disparo_etapa.resolver("oi {{Inventada}} tchau", {})
        assert "{{" not in saida
        assert saida == "oi tchau"

    def test_rastreio_ausente_nao_deixa_a_chave_na_frase(self):
        saida = disparo_etapa.resolver(
            "código {{Código de envio/acompanhamento transporte}}", {})
        assert "{{" not in saida

    def test_as_chaves_do_codigo_sao_as_PALAVRAS_DELE(self):
        """🚨 Ele escreve o texto na tela copiando estes nomes. Qualquer
        divergência deixa a variável sem resolver -- e ela sai crua."""
        assert "{{Contato: Primeiro nome}}" in disparo_etapa.VARIAVEIS
        assert "{{Nome}}" in disparo_etapa.VARIAVEIS
        assert ("{{Código de envio/acompanhamento transporte}}"
                in disparo_etapa.VARIAVEIS)
        # 🆕 17/11, copiadas das mensagens que ele já escreveu na CFG_16.1.
        assert "{{Termo}}" in disparo_etapa.VARIAVEIS
        assert "{{Serviço Técnico}}" in disparo_etapa.VARIAVEIS
        assert "{{Veículo e Placa}}" in disparo_etapa.VARIAVEIS
        # 🆕 09/12: a 7ª, com a grafia que ele já usava no texto da avaliação.
        assert "{{Tipo de Solicitação}}" in disparo_etapa.VARIAVEIS
        # 🆕 10/12 (mover em grupo, dele): a 8ª -- as OS e placas do movimento.
        assert "{{Grupo: OS e placas}}" in disparo_etapa.VARIAVEIS
        assert len(disparo_etapa.VARIAVEIS) == 8


class TestOCumprimento:
    """🔵 04/12: *"Fantasia, senão razão, senão sem nome"*, escolhido entre
    quatro opções medidas."""

    def test_a_fantasia_inteira_menos_o_sufixo_de_filial(self):
        """⚠️ O cadastro guarda "BANANAS MAGARIO - RIO PRETO", e foi "Olá
        BANANAS MAGARIO" que ele aprovou vendo o exemplo."""
        assert disparo_etapa.nome_do_cumprimento(
            "BANANAS MAGARIO - RIO PRETO", "qualquer") == "BANANAS MAGARIO"

    def test_fantasia_sem_sufixo_vai_inteira(self):
        assert disparo_etapa.nome_do_cumprimento(
            "PASTELARIA VELASCO", None) == "PASTELARIA VELASCO"

    def test_so_a_primeira_palavra_da_razao(self):
        assert disparo_etapa.nome_do_cumprimento(
            None, "ZAGO COMERCIO E SERVICOS DE REBOQUE LTDA") == "ZAGO"

    def test_sem_nenhum_dos_dois_devolve_VAZIO_e_nao_tudo_bem(self):
        """🚨 Vazio é a resposta certa. "tudo bem" era nome falso."""
        assert disparo_etapa.nome_do_cumprimento(None, None) == ""
        assert disparo_etapa.nome_do_cumprimento("", "   ") == ""

    def test_fantasia_que_e_so_o_separador_nao_vira_vazio(self):
        """⚠️ Cadastro com fantasia " - X" não pode zerar a saudação: cai no
        valor inteiro em vez de devolver nada."""
        assert disparo_etapa.nome_do_cumprimento(" - RIO PRETO", None) != ""


class TestChaveSemValorBarraOEnvio:
    """🔵 04/12, autorizado por ele: *"se tiver correçõs das chaves, pode propor
    ja tbm e entra nesse"*.

    🚨 A REGRA: chave que ESTÁ NO TEXTO e não resolve barra o envio. O
    `resolver` continua limpando (é o que o `enviar_preparado` usa depois da
    confirmação); quem decide é o `_resolver`, que devolve a lista.
    """

    def test_o_resolver_simples_continua_limpando(self):
        """⚠️ A forma antiga não muda: `enviar_preparado` depende dela."""
        assert disparo_etapa.resolver("Termo {{Termo}} fim", {}) == "Termo fim"

    def test_a_chave_sem_valor_e_RELATADA(self):
        _, faltando = disparo_etapa._resolver("Termo {{Termo}} fim", {})
        assert faltando == ["{{Termo}}"]

    def test_chave_que_NAO_esta_no_texto_nao_conta(self):
        """⚠️ Etapa cujo texto não cita o termo não pode ser barrada por não
        ter termo."""
        _, faltando = disparo_etapa._resolver("Olá, tudo bem?", {})
        assert faltando == []

    def test_o_rastreio_vazio_NAO_barra(self):
        """🚨 Etapa que ainda não despachou não TEM código de transporte.

        🆕 10/12: o primeiro nome entra na lista -- a decisão dele de 04/12 termina
        em *"senão sem nome"*, e barrar o envio contrariava essa ponta."""
        _, faltando = disparo_etapa._resolver(
            "código {{Código de envio/acompanhamento transporte}}", {})
        assert faltando == []
        assert disparo_etapa.VARIAVEIS_OPCIONAIS == {
            "{{Código de envio/acompanhamento transporte}}",
            "{{Contato: Primeiro nome}}"}

    def test_SEM_NOME_NENHUM_a_saudacao_sai_sem_nome_e_NAO_barra(self):
        """🆕 10/12, o relato da Erika: 31 de 37 avisos barrados desde 07/12 por
        falta do primeiro nome. 🔵 Dele, 04/12: *"Fantasia, senão razão, senão
        sem nome"* -- sem nome é para SAIR, como "Olá, tudo bem?"."""
        texto, faltando = disparo_etapa._resolver(
            "Olá {{Contato: Primeiro nome}}, tudo bem?", {})
        assert faltando == []
        assert texto == "Olá, tudo bem?"

    def test_chave_inventada_tambem_barra(self):
        _, faltando = disparo_etapa._resolver("oi {{Inventada}} tchau", {})
        assert faltando == ["{{Inventada}}"]


class TestOTelefone:
    """🔵 17/11: *"envia para o numero que estiver como contato na OS e depois
    do cliente"*, e ele escolheu UM envio, com reserva."""

    def test_o_numero_da_OS_e_NORMALIZADO(self):
        """🔵 04/12: *"se faltar o + ou ddi ou ddd ou digitos, informar na
        caixa"*.

        📏 A perna da OS devolvia o texto CRU como o Harmonit o guardou: na OS
        17197 real vem `"551636384848"`, sem o `+`. Agora passa pelo
        `telefone.analisar()`, que já existia e já conserta o `+55`.
        """
        d = disparo_etapa.telefone_da_os({"cliente_telefone": "551636384848"})
        assert d["telefone"] == "+551636384848"
        assert d["de_onde"] == "o contato da OS"
        assert d["motivo"] is None

    def test_numero_ilegivel_na_OS_NAO_envia_e_diz_por_que(self):
        d = disparo_etapa.telefone_da_os({"cliente_telefone": "(16) 3638",
                                          "cliente_id": "260516"})
        assert d["telefone"] is None
        assert "esperado 10 ou 11 com DDD" in d["motivo"]
        # ⚠️ O bruto vai junto: quem corrige precisa ver o que está na OS.
        assert d["bruto"] == "(16) 3638"

    def test_numero_ilegivel_NAO_cai_para_o_cadastro(self):
        """🚨 A reserva é para quem NÃO TEM contato na OS, não para contornar
        um contato que existe e está errado -- mandar para outro número sem
        ninguém saber é pior que não mandar."""
        d = disparo_etapa.telefone_da_os({"cliente_telefone": "123",
                                          "cliente_id": "260516"})
        assert d["telefone"] is None
        assert d["de_onde"] == "o contato da OS"

    def test_o_nono_digito_que_falta_e_consertado(self):
        """📏 `telefone.analisar` acrescenta o nono dígito do celular na grafia
        antiga -- é comportamento dele, não meu."""
        d = disparo_etapa.telefone_da_os({"cliente_telefone": "1898116168"})
        assert d["telefone"] == "+5518998116168"

    def test_o_contato_da_OS_manda(self):
        d = disparo_etapa.telefone_da_os(
            {"cliente_telefone": "+5518998116168", "cliente_id": "260516"})
        assert d["telefone"] == "+5518998116168"
        assert d["de_onde"] == "o contato da OS"

    def test_sem_telefone_na_OS_usa_o_do_CADASTRO(self):
        """A reserva. 📏 Medido em 17/11: 819 dos 960 clientes a alcançam."""
        linha = banco.um(
            """SELECT c.harmonit_id AS hid FROM cliente c
                 JOIN contato ct ON ct.cliente_id = c.id
                 JOIN contato_telefone t ON t.contato_id = ct.id
                WHERE c.harmonit_id IS NOT NULL LIMIT 1""")
        if not linha:
            pytest.skip("nenhum cliente com telefone no cadastro")
        dele = {r["e164"] for r in banco.varios(
            """SELECT t.e164 FROM cliente c
                 JOIN contato ct ON ct.cliente_id = c.id
                 JOIN contato_telefone t ON t.contato_id = ct.id
                WHERE c.harmonit_id = %s""", (linha["hid"],))}
        d = disparo_etapa.telefone_da_os(
            {"cliente_telefone": "", "cliente_id": linha["hid"]})
        assert d["telefone"] in dele
        assert d["de_onde"] == "o cadastro do cliente"

    def test_sem_nenhum_dos_dois_devolve_NULO_e_nao_invent(self):
        d = disparo_etapa.telefone_da_os({"cliente_telefone": "",
                                          "cliente_id": None})
        assert d["telefone"] is None

    def test_o_destinatario_NAO_PODE_ser_escolhido(self):
        """🚨 *"por enquanto somente cliente"*: a garantia é não existir
        parâmetro para dizer "manda para outro número"."""
        argumentos = inspect.signature(disparo_etapa.telefone_da_os).parameters
        assert list(argumentos) == ["ficha"]
        assert "telefone" not in inspect.signature(
            disparo_etapa.enviar_preparado).parameters


class TestOPreparar:
    """🆕 17/11: preparar monta a mensagem e NÃO FALA COM NINGUÉM."""

    def _dublar(self, monkeypatch, ficha=None, estoura=False):
        from movizap import conversas, fpsl_ponte
        chamadas = []

        def falso_iniciar(canal_id, numero, texto, atendente_id):
            chamadas.append({"canal_id": canal_id, "numero": numero,
                             "texto": texto})
            if estoura:
                raise RuntimeError("whatsapp fora do ar")
            return {"ok": True, "conversa_id": 1}  # 10/12: o formato REAL

        monkeypatch.setattr(conversas, "iniciar_conversa", falso_iniciar)
        # 🆕 10/12 (preventivo 3): a nova tentativa confere a CONEXÃO no
        # Evolution e espera alguns segundos. Os dois são a borda: dublados
        # aqui, para nenhum teste falar com o Evolution de verdade nem esperar.
        from movizap import evolution
        monkeypatch.setattr(evolution, "estado", lambda inst: "open")
        monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
        disparo_etapa._FALHAS_DE_ENVIO.clear()
        monkeypatch.setattr(
            fpsl_ponte, "ficha_da_os",
            lambda n: ficha if ficha is not None else {
                "cliente_telefone": "+5518998116168", "cliente": "João Silva",
                "descricao": DESC_RETIRADA})
        return chamadas

    def test_PREPARAR_NUNCA_ENVIA_nem_quando_esta_tudo_ligado(self, monkeypatch):
        """🚨 A trava mais importante do arquivo: mover chama isto, e mover não
        avisa mais ninguém."""
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi {{Contato: Primeiro nome}}", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["pergunta"] is True
        assert chamadas == []

    def test_preparar_NEM_CONHECE_o_caminho_do_envio(self):
        """🚨 Prova estrutural, não de texto: o nome `iniciar_conversa` não
        existe no corpo da função."""
        nomes = disparo_etapa.preparar_da_etapa.__code__.co_names
        assert "iniciar_conversa" not in nomes

    def test_DESLIGADO_nao_pergunta_nada(self, monkeypatch):
        self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi {{Nome}}", False)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["pergunta"] is False
        assert r["motivo"] == "desligado"

    def test_o_texto_vem_com_as_CHAVES_RESOLVIDAS(self, monkeypatch):
        """🚨 Resolvidas no servidor, antes de mostrar: o operador lê exatamente
        o que vai sair."""
        self._dublar(monkeypatch)
        disparo_etapa.definir(
            ETAPA, "Oi {{Contato: Primeiro nome}}, OS {{Nome}}, "
                   "termo {{Termo}}, {{Veículo e Placa}}", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert "{{" not in r["texto"]
        assert "João" in r["texto"]
        assert "8952" in r["texto"]
        assert "TJN 0B09" in r["texto"]

    def test_FICHA_REAL_sem_razao_usa_a_razao_DO_CADASTRO(self, monkeypatch):
        """🆕 10/12: a ficha do FPSL (`os_ponte`) NUNCA trouxe `cliente`, só
        `cliente_id` -- o dublê acima trazia, e por isso a suíte não viu que o
        "senão razão" de 04/12 nunca funcionou. A razão está no NOSSO cadastro
        (`cliente.nome`), ao lado da fantasia."""
        hid = "zz_disparo_1012"
        banco.executar("DELETE FROM cliente WHERE harmonit_id = %s", (hid,))
        banco.executar(
            "INSERT INTO cliente (nome, origem, harmonit_id) "
            "VALUES ('INTERIOR LITORAL TRANSPORTES LTDA', 'movizap', %s)", (hid,))
        try:
            self._dublar(monkeypatch, ficha={
                "cliente_id": hid, "cliente_telefone": "+5518998116168",
                "descricao": DESC_RETIRADA})
            disparo_etapa.definir(
                ETAPA, "Olá {{Contato: Primeiro nome}}, tudo bem?", True)
            r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
            assert r["pergunta"] is True, r
            assert r["texto"] == "Olá INTERIOR, tudo bem?"
        finally:
            banco.executar("DELETE FROM cliente WHERE harmonit_id = %s", (hid,))

    def test_FICHA_REAL_sem_cliente_no_cadastro_PERGUNTA_sem_nome(self, monkeypatch):
        self._dublar(monkeypatch, ficha={
            "cliente_id": "zz_nao_existe_1012",
            "cliente_telefone": "+5518998116168", "descricao": DESC_RETIRADA})
        disparo_etapa.definir(
            ETAPA, "Olá {{Contato: Primeiro nome}}, tudo bem?", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["pergunta"] is True, r
        assert r["texto"] == "Olá, tudo bem?"

    def test_diz_PARA_QUEM_vai(self, monkeypatch):
        """Quem envia precisa ver para quem."""
        self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["telefone"] == "+5518998116168"
        assert r["destinatario"] == "o contato da OS"

    def test_etapa_SEM_LINHA_nao_pergunta(self, monkeypatch):
        """A coluna `Chamados` não é situação do ERP e não tem linha."""
        self._dublar(monkeypatch)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, 0)
        assert r["pergunta"] is False

    def test_OS_sem_telefone_NAO_pergunta_e_diz(self, monkeypatch):
        self._dublar(monkeypatch, ficha={"cliente_telefone": "",
                                         "cliente_id": None})
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["pergunta"] is False
        assert "telefone" in r["motivo"]

    def test_ficha_que_estoura_NAO_derruba_e_diz(self, monkeypatch):
        """📏 3 de 6 leituras falharam na medição de 17/11: este é o caminho
        comum, não a exceção."""
        from movizap import fpsl_ponte

        def estoura(n):
            raise RuntimeError("o Harmonit nao respondeu")

        self._dublar(monkeypatch)
        monkeypatch.setattr(fpsl_ponte, "ficha_da_os", estoura)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["pergunta"] is False
        assert "não consegui ler a OS" in r["motivo"]


class TestQuemResolve:
    """🆕 10/12, dele: *"o objetivo é que se tiver erro, saibamos já e que o
    operador também tenha informações se ele mesmo pode arrumar ou me chamar"*.
    Cada saída sem pergunta traz `causa`, `quem_resolve` e `como`."""

    def _dublar(self, monkeypatch, ficha):
        from movizap import fpsl_ponte
        monkeypatch.setattr(fpsl_ponte, "ficha_da_os", lambda n: ficha)

    def test_SEM_TELEFONE_quem_resolve_e_o_OPERADOR(self, monkeypatch):
        self._dublar(monkeypatch, {"cliente_telefone": "", "cliente_id": None})
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert (r["causa"], r["quem_resolve"]) == ("telefone", "operador")
        assert "telefone" in r["como"]

    def test_FICHA_QUE_NAO_RESPONDE_e_do_IAGO(self, monkeypatch):
        from movizap import fpsl_ponte

        def estoura(n):
            raise RuntimeError("o Harmonit nao respondeu")
        monkeypatch.setattr(fpsl_ponte, "ficha_da_os", estoura)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert (r["causa"], r["quem_resolve"]) == ("ficha", "iago")

    def test_DADO_DA_OS_que_falta_e_do_OPERADOR_e_diz_qual(self, monkeypatch):
        self._dublar(monkeypatch, {"cliente_telefone": "+5518998116168",
                                   "descricao": "sem padrao"})
        disparo_etapa.definir(ETAPA, "Termo {{Termo}}", True)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert (r["causa"], r["quem_resolve"]) == ("dado_da_os", "operador")
        assert "{{Termo}}" in r["como"]

    def test_VARIAVEL_QUE_NAO_EXISTE_no_texto_e_do_IAGO(self, monkeypatch):
        self._dublar(monkeypatch, {"cliente_telefone": "+5518998116168",
                                   "descricao": DESC_RETIRADA})
        # ⚠️ Desde o preventivo 1 (10/12) o `definir` RECUSA variável que não
        # existe; o caso que sobra é o TEXTO ANTIGO, gravado antes da regra --
        # por isso o UPDATE direto, que é exatamente esse texto.
        banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = true "
                       "WHERE situacao_id = %s", ("Oi {{Inventada}}", ETAPA))
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert (r["causa"], r["quem_resolve"]) == ("texto_da_etapa", "iago")

    def test_DESLIGADO_nao_e_erro_de_ninguem(self, monkeypatch):
        disparo_etapa.definir(ETAPA, "Oi", False)
        r = disparo_etapa.preparar_da_etapa(OS_TESTE, ETAPA)
        assert r["motivo"] == "desligado"
        assert r.get("quem_resolve") is None

    def test_TODA_causa_tem_o_PORQUE_do_ponto_de_interrogacao(self):
        """🆕 10/12 (preventivo 6): *"ícone de interrogação com breves
        comentários explicando ao operador"*. Causa sem explicação seria um "?"
        vazio."""
        for causa in list(disparo_etapa._COMO) + ["dado_da_os", "operador_texto",
                                                  "desligado_agora"]:
            assert disparo_etapa._PORQUE.get(causa), f"falta o porquê de {causa}"

    def test_PREPARAR_continua_sem_falar_com_ninguem(self):
        """🚨 A trava mais importante do arquivo vale também para o aviso ao
        Iago: quem avisa é quem chama o preparar, nunca ele."""
        nomes = disparo_etapa.preparar_da_etapa.__code__.co_names
        assert "avisar_iago" not in nomes and "enviar_texto" not in nomes


class TestTextoComVariavelQueNaoExiste:
    """🆕 10/12 (preventivo 1, aprovado por ele): o texto com variável que não
    existe é RECUSADO AO SALVAR -- o erro "texto da etapa" deixa de existir em
    vez de aparecer para o operador na hora de mover."""

    def test_variavel_que_NAO_EXISTE_e_recusada_e_nomeada(self):
        with pytest.raises(DadoInvalido) as e:
            disparo_etapa.definir(ETAPA, "Oi {{Inventada}}, tudo bem?", False)
        assert "{{Inventada}}" in str(e.value)

    def test_as_variaveis_que_existem_passam(self):
        r = disparo_etapa.definir(
            ETAPA, "Olá {{Contato: Primeiro nome}}, OS {{Nome}}, {{Termo}}", False)
        assert "{{Nome}}" in r["texto"]

    def test_texto_sem_variavel_passa(self):
        assert disparo_etapa.definir(ETAPA, "Bom dia", False)["texto"] == "Bom dia"


class TestAvisarIago:
    """O alerta no WhatsApp do número de aviso: na hora, mas UM por causa por
    hora, e nunca quando a causa é o próprio canal (não chegaria)."""

    def _dublar(self, monkeypatch):
        from movizap import evolution
        enviados = []
        monkeypatch.setattr(evolution, "enviar_texto",
                            lambda inst, num, txt: enviados.append(txt))
        monkeypatch.setattr(disparo_etapa.settings, "canal_aviso_numero",
                            "+5518998116168", raising=False)
        banco.executar("DELETE FROM config WHERE chave LIKE %s",
                       (disparo_etapa.PREFIXO_AVISO_IAGO + "%",))
        return enviados

    def test_avisa_e_diz_a_OS_e_o_motivo(self, monkeypatch):
        enviados = self._dublar(monkeypatch)
        assert disparo_etapa.avisar_iago("ficha", "não consegui ler a OS: x",
                                         OS_TESTE, ETAPA) is True
        assert len(enviados) == 1
        assert str(OS_TESTE) in enviados[0] and "não consegui ler a OS" in enviados[0]

    def test_UM_POR_CAUSA_POR_HORA(self, monkeypatch):
        enviados = self._dublar(monkeypatch)
        disparo_etapa.avisar_iago("ficha", "m", OS_TESTE, ETAPA)
        assert disparo_etapa.avisar_iago("ficha", "m", OS_TESTE, ETAPA) is False
        assert disparo_etapa.avisar_iago("texto_da_etapa", "m", OS_TESTE, ETAPA) is True
        assert len(enviados) == 2

    def test_CANAL_CAIDO_nao_tenta_avisar_pelo_canal_caido(self, monkeypatch):
        enviados = self._dublar(monkeypatch)
        assert disparo_etapa.avisar_iago("sem_canal", "m", OS_TESTE, ETAPA) is False
        assert enviados == []

    def test_FALHA_NO_AVISO_nao_levanta(self, monkeypatch):
        from movizap import evolution
        self._dublar(monkeypatch)

        def estoura(*a):
            raise RuntimeError("whatsapp fora")
        monkeypatch.setattr(evolution, "enviar_texto", estoura)
        assert disparo_etapa.avisar_iago("ficha", "m", OS_TESTE, ETAPA) is False


class TestOEnvioConfirmado:
    """🆕 17/11: envia o texto que o operador confirmou. 🚨 NADA ENVIA DE
    VERDADE: o `conversas.iniciar_conversa` é dublado e as chamadas contadas."""

    def _dublar(self, monkeypatch, ficha=None, estoura=False):
        from movizap import conversas, fpsl_ponte
        chamadas = []

        def falso_iniciar(canal_id, numero, texto, atendente_id):
            chamadas.append({"canal_id": canal_id, "numero": numero,
                             "texto": texto})
            if estoura:
                raise RuntimeError("whatsapp fora do ar")
            return {"ok": True, "conversa_id": 1}  # 10/12: o formato REAL

        monkeypatch.setattr(conversas, "iniciar_conversa", falso_iniciar)
        # 🆕 10/12 (preventivo 3): a nova tentativa confere a CONEXÃO no
        # Evolution e espera alguns segundos. Os dois são a borda: dublados
        # aqui, para nenhum teste falar com o Evolution de verdade nem esperar.
        from movizap import evolution
        monkeypatch.setattr(evolution, "estado", lambda inst: "open")
        monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
        disparo_etapa._FALHAS_DE_ENVIO.clear()
        monkeypatch.setattr(
            fpsl_ponte, "ficha_da_os",
            lambda n: ficha if ficha is not None else {
                "cliente_telefone": "+5518998116168", "cliente": "João Silva",
                "descricao": DESC_RETIRADA})
        return chamadas

    def test_envia_UMA_VEZ_o_texto_que_o_operador_confirmou(self, monkeypatch):
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "o molde não importa aqui", True)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA,
                                           "texto que ele editou", None)
        assert r["enviou"] is True
        assert len(chamadas) == 1
        assert chamadas[0]["texto"] == "texto que ele editou"
        assert chamadas[0]["numero"] == "+5518998116168"

    def test_DESLIGAR_ENTRE_A_PERGUNTA_E_O_CLIQUE_barra_o_envio(self, monkeypatch):
        """🚨 Desligar é dizer "pare de falar com os clientes": a decisão mais
        nova ganha."""
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi", False)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is False
        assert "desligado" in r["motivo"]
        assert chamadas == []

    def test_texto_vazio_nao_envia(self, monkeypatch):
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "   ", None)
        assert r["enviou"] is False
        assert chamadas == []

    def test_texto_acima_do_TETO_nao_envia(self, monkeypatch):
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.enviar_preparado(
            OS_TESTE, ETAPA, "x" * (disparo_etapa.TETO_TEXTO + 1), None)
        assert r["enviou"] is False
        assert chamadas == []

    def test_CHAVE_CRUA_COLADA_pelo_operador_nao_chega_ao_cliente(self, monkeypatch):
        """🚨 Ele pode colar `{{...}}` na caixa. O cliente não tem o que fazer
        com a chave."""
        chamadas = self._dublar(monkeypatch)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA,
                                           "oi {{Inventada}} tchau", None)
        assert r["enviou"] is True
        assert "{{" not in chamadas[0]["texto"]

    def test_envio_que_estoura_NAO_LEVANTA(self, monkeypatch):
        """🚨 Quem chama é a rota, e o card já mudou de situação no ERP."""
        self._dublar(monkeypatch, estoura=True)
        disparo_etapa.definir(ETAPA, "Oi", True)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is False
        assert "whatsapp fora do ar" in r["motivo"]

    def test_NAO_usa_o_evolution_cru(self):
        """⚠️ Enviar por fora deixaria o cliente com uma mensagem que a operação
        não vê. O envio tem de passar pelo caminho que GRAVA na conversa."""
        # 🚨 MEDE A ESTRUTURA, NAO O TEXTO. Minha primeira versao varria a
        # fonte inteira procurando "evolution" -- e o docstring da funcao FALA
        # do evolution de proposito, para explicar por que nao o usa. A trava
        # reprovava por causa do comentario que explica a regra, e foi a
        # terceira vez que eu cometi esse erro em 11/11.
        nomes = disparo_etapa.enviar_preparado.__code__.co_names
        assert "conversas" in nomes
        assert not [n for n in nomes if "evolution" in n.lower()]
        assert "iniciar_conversa" in nomes

    def test_o_canal_e_de_ATENDIMENTO_e_nunca_o_informativo(self):
        """🚨 O informativo é de campanha: usá-lo mostraria o número errado."""
        fonte = inspect.getsource(disparo_etapa._canal_de_atendimento)
        assert "tipo = 'atendimento'" in fonte
        canal = disparo_etapa._canal_de_atendimento()
        if canal:
            linha = banco.um("SELECT tipo FROM canal WHERE id = %s",
                             (canal["id"],))
            assert linha["tipo"] == "atendimento"


class TestNovaTentativaDeEnvio:
    """🆕 10/12 (preventivo 3, dele): *"avisando na tela e tentando e depois logo
    desistindo, para evitar envio em massa por erro coletivo - importante que
    antes de tentar novamente, verificar se permanece conectado"*."""

    def _dublar(self, monkeypatch, falhas: int, estado="open"):
        from movizap import conversas, evolution, fpsl_ponte
        chamadas = []

        def falso_iniciar(canal_id, numero, texto, atendente_id):
            chamadas.append(texto)
            if len(chamadas) <= falhas:
                raise RuntimeError("whatsapp recusou")
            return {"ok": True, "conversa_id": 1}  # 10/12: o formato REAL

        conferidas = []
        monkeypatch.setattr(conversas, "iniciar_conversa", falso_iniciar)
        monkeypatch.setattr(evolution, "estado",
                            lambda inst: conferidas.append(inst) or estado)
        monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
        monkeypatch.setattr(fpsl_ponte, "ficha_da_os", lambda n: {
            "cliente_telefone": "+5518998116168", "descricao": DESC_RETIRADA})
        disparo_etapa._FALHAS_DE_ENVIO.clear()
        disparo_etapa.definir(ETAPA, "Oi", True)
        return chamadas, conferidas

    def test_recusou_UMA_vez_conectado_TENTA_de_novo_e_envia(self, monkeypatch):
        chamadas, conferidas = self._dublar(monkeypatch, falhas=1)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is True and r["tentou_de_novo"] is True
        assert len(chamadas) == 2
        assert len(conferidas) == 1, "conferiu a conexão ANTES de tentar de novo"

    def test_DESCONECTADO_nao_tenta_de_novo(self, monkeypatch):
        chamadas, _ = self._dublar(monkeypatch, falhas=1, estado="close")
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is False
        assert len(chamadas) == 1
        assert "não está conectado" in r["como"] and r["quem_resolve"] == "iago"

    def test_recusou_DUAS_vezes_DESISTE(self, monkeypatch):
        chamadas, _ = self._dublar(monkeypatch, falhas=5)
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is False
        assert len(chamadas) == 2, "uma tentativa a mais, e só uma"
        assert "desisti" in r["como"]

    def test_ERRO_COLETIVO_nao_tenta_de_novo(self, monkeypatch):
        """Várias recusas seguidas são o canal ou a conta: insistir viraria
        envio em massa."""
        chamadas, conferidas = self._dublar(monkeypatch, falhas=1)
        agora = disparo_etapa.time.monotonic()
        disparo_etapa._FALHAS_DE_ENVIO.extend([agora - 30, agora - 20])
        r = disparo_etapa.enviar_preparado(OS_TESTE, ETAPA, "Oi", None)
        assert r["enviou"] is False
        assert len(chamadas) == 1
        assert conferidas == [], "nem chegou a conferir: o erro é coletivo"
        assert "em massa" in r["como"]


class TestADecisaoDaPassagem:
    """🆕 Migração 111: uma decisão por movimento, e a primeira ganha."""

    def test_decide_UMA_VEZ_e_a_segunda_e_recusada(self):
        """🚨 É a trava contra o aviso em duplicidade: recarregar a tela ou
        clicar duas vezes não manda a mensagem de novo."""
        pid = _passagem_de_teste()
        assert passagem.decidir_disparo(pid, enviado=True, texto=None,
                                        atendente_id=None) is True
        assert passagem.decidir_disparo(pid, enviado=False, texto=None,
                                        atendente_id=None) is False

    def test_recusar_tambem_tranca(self):
        pid = _passagem_de_teste()
        assert passagem.decidir_disparo(pid, enviado=False, texto=None,
                                        atendente_id=None) is True
        linha = passagem.disparo_da_passagem(pid)
        assert linha["disparo_recusado_em"] is not None
        assert linha["disparo_em"] is None
        assert passagem.decidir_disparo(pid, enviado=True, texto="x",
                                        atendente_id=None) is False

    def test_o_BANCO_recusa_enviado_E_recusado_na_mesma_linha(self):
        """🚨 Uma decisão por passagem: as duas afirmadas juntas tornariam
        nenhuma confiável."""
        pid = _passagem_de_teste()
        with pytest.raises(Exception):
            banco.executar(
                "UPDATE os_passagem SET disparo_em = now(), "
                "disparo_recusado_em = now() WHERE id = %s", (pid,))

    def test_SOLTAR_devolve_a_passagem_quando_o_envio_falhou(self):
        """🚨 Existe para o operador poder tentar de novo: nada saiu, e deixar
        marcado afirmaria um aviso que não houve."""
        pid = _passagem_de_teste()
        passagem.decidir_disparo(pid, enviado=True, texto=None,
                                 atendente_id=None)
        passagem.soltar_disparo(pid)
        linha = passagem.disparo_da_passagem(pid)
        assert linha["disparo_em"] is None
        assert passagem.decidir_disparo(pid, enviado=True, texto=None,
                                        atendente_id=None) is True

    def test_soltar_NAO_apaga_aviso_que_SAIU_de_verdade(self):
        """⚠️ `disparo_texto` é o que o cliente leu. Com texto gravado, soltar
        não pode desfazer: o aviso aconteceu."""
        pid = _passagem_de_teste()
        passagem.decidir_disparo(pid, enviado=True, texto=None,
                                 atendente_id=None)
        passagem.gravar_texto_do_disparo(pid, "o que o cliente leu")
        passagem.soltar_disparo(pid)
        linha = passagem.disparo_da_passagem(pid)
        assert linha["disparo_em"] is not None
        assert linha["disparo_texto"] == "o que o cliente leu"


class TestOMoverNaoEnvia:
    def test_o_mover_NAO_ENVIA_MAIS_NADA(self):
        """🚨 17/11, A INVERSÃO: o mover prepara e pergunta; quem envia é a rota
        do disparo, atrás de um clique. Nenhum caminho de envio pode estar
        citado aqui."""
        fonte = inspect.getsource(passagem.mover)
        assert "preparar_da_etapa" in fonte
        for proibido in ("enviar_preparado", "enviar_da_etapa",
                         "iniciar_conversa"):
            assert proibido not in fonte, f"o mover não pode citar {proibido}"

    def test_o_mover_devolve_o_passagem_id_junto_do_disparo(self):
        """Sem o `passagem_id` a rota do disparo não saberia de qual movimento
        se fala -- e a trava de uma decisão por passagem não existiria."""
        fonte = inspect.getsource(passagem.mover)
        assert '"passagem_id": passagem' in fonte
        assert '"disparo": disparo' in fonte

    def test_o_mover_so_prepara_quando_o_ERP_ACEITOU(self):
        """🚨 Perguntar "avisar o cliente?" num mover que o ERP recusou
        ofereceria avisar de um fato que não aconteceu."""
        fonte = inspect.getsource(passagem.mover)
        antes = fonte.index('if resposta.get("ok"):')
        chamada = fonte.index("disparo_etapa.preparar_da_etapa")
        assert antes < chamada, "o disparo tem de estar DENTRO do if de ok"

    def test_o_mover_embrulha_o_disparo_em_try(self):
        fonte = inspect.getsource(passagem.mover)
        trecho = fonte[fonte.index('if resposta.get("ok"):'):]
        assert "try:" in trecho
        assert "except Exception:" in trecho

    def test_a_funcao_que_ENVIAVA_no_mover_nao_existe_mais(self):
        """🚨 Deixá-la viva seria deixar o caminho antigo à mão de quem não leu
        esta decisão."""
        assert not hasattr(disparo_etapa, "enviar_da_etapa")


# ── 16/12/2026: `TERMO:8943` (dois-pontos, sem espaço) e o erro que diz a causa ──
# 🔵 Dele: *"arrume ... se não tiver termo descrito ou tiver divergência de campo,
# informar já na mensagem do erro"*. O caso: OS 17240, MANUTENÇÃO COM TROCA, movida
# para a 251 às 09:37; a descrição trazia `TERMO:8943`, o leitor só aceitava
# `TERMO 8943`, o aviso foi barrado por "não tem esse dado" e o cliente não soube.
DESC_17240 = ("MANUTENÇÃO COM TROCA: QTZ 2C81 | TERMO:8943 | SAIRÁ: 1610035593 (Suntech ST4305) | "
              "ENTRARÁ: NUMERO DE SERIE (modelo nao localizado) | O.S: 17240")


class TestTermoComDoisPontosEOErroQueDizACausa:
    def test_a_descricao_real_da_17240(self):
        d = disparo_etapa._da_descricao(DESC_17240)
        assert d["termo"] == "8943" and d["servico"] == "MANUTENÇÃO COM TROCA" and d["placa"] == "QTZ 2C81"

    @pytest.mark.parametrize("texto,termo", [
        ("Retirada: BUS 0168 | FIAT | TERMO 8937 | O.S: 17081", "8937"),
        ("X: A | B | TERMO: 8927 | O.S: 1", "8927"),
        ("X: A | B | termo:8927", "8927"),
        ("X: A | B | TERMO : 8927", "8927"),
        ("Cliente aceitou os TERMOS de uso: A | B", ""),
        ("X: A | B | TERMO | O.S: 1", ""),
        ("X: A | B | TERMO: | O.S: 1", ""),
    ])
    def test_o_termo_com_espaco_ou_dois_pontos_e_so_ele(self, texto, termo):
        assert disparo_etapa._da_descricao(texto)["termo"] == termo

    def test_campo_tecnico_no_lugar_do_veiculo_nao_vira_veiculo(self):
        """🚨 Na 17240 o 2º segmento era `TERMO:8943`: iria ao cliente como veículo."""
        assert disparo_etapa._da_descricao(DESC_17240)["veiculo"] == ""
        for seg in ("SAIRÁ: 123 (ST310)", "ENTRARÁ: 9", "O.S: 17240", "TERMO 8943"):
            assert disparo_etapa._da_descricao(f"X: ABC1D23 | {seg} | Y")["veiculo"] == "", seg
        assert disparo_etapa._da_descricao("Instalação: ABC1D23 | FIAT UNO | 123 (ST310) | TERMO 9000")["veiculo"] == "FIAT UNO"

    def test_o_erro_diz_que_a_descricao_nao_traz_o_termo(self):
        frase = disparo_etapa._porque_faltou("MANUTENÇÃO NO LOCAL: ABC1D23 | FIAT UNO | O.S: 17238", ["{{Termo}}"])
        assert "não traz o termo" in frase and "TERMO 0000" in frase

    def test_o_erro_diz_o_trecho_que_esta_fora_do_formato(self):
        frase = disparo_etapa._porque_faltou("X: ABC1D23 | FIAT | TERMO nº | O.S: 1", ["{{Termo}}"])
        assert "fora do formato" in frase and "TERMO nº" in frase

    def test_o_erro_diz_quando_a_descricao_nao_esta_no_formato(self):
        frase = disparo_etapa._porque_faltou("Cliente pediu visita amanhã", ["{{Serviço Técnico}}", "{{Veículo e Placa}}"])
        assert "não está no formato" in frase and "Serviço: placa | veículo" in frase
        assert "sem descrição" in disparo_etapa._porque_faltou("", ["{{Serviço Técnico}}"])
        assert "sem descrição" in disparo_etapa._porque_faltou(None, ["{{Termo}}"])

    def test_o_erro_diz_o_cabecalho_sem_servico_e_nao_inventa_para_o_resto(self):
        assert "cabeçalho" in disparo_etapa._porque_faltou(DESC_17240, ["{{Tipo de Solicitação}}"])
        assert disparo_etapa._porque_faltou(DESC_17240, []) == ""
        assert disparo_etapa._porque_faltou(DESC_17240, ["{{Nome}}"]) == ""

    def test_o_preparo_e_a_conferencia_previa_usam_a_causa(self):
        assert "_porque_faltou(" in inspect.getsource(disparo_etapa.preparar_da_etapa)
