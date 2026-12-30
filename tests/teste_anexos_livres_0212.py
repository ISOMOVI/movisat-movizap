# -*- coding: utf-8 -*-
r"""OS QUATRO DE 02/12 À NOITE: item livre, 75 MB, anexo no Detalhe, formulários.

🔵 Decisões dele, todas na mesma mensagem: *"1 vamos de A que eu ja disse / 2 no
grupo da x3suporte de hoje veio um configurador e não veio para baixar ... arquivo
que vier é para baixar, a responsabilidade é do operador e do navegador dele --
nossas travas de segurança já protegem o Movizap / 3 proponha em todos os campos
de Detalhe ... mesmos limites do Movizap interno que alias o limite do arquivo
video, rar, e pdf deve estar em 75mb / 4 o melhor caminho para chegar aos
existentes que exiba na tela"*.

📏 **O NÚMERO QUE PROVOU O ITEM 2**, lido no log de 02/12 às 15:46:08:
`mídia de 41519314 bytes fora do teto (33554432)`. O
`CONFIGURADOR X3TECH v3.27.rar` tinha **41,5 MB** contra um teto de **32 MB**, e
a mensagem **229916** ficou com `midia_id` NULO — a tela dizia *"sem arquivo
guardado"* e não havia botão de baixar. 🚨 **Não era o tipo: era o peso.** Eu
havia proposto mexer nas listas de extensão, e a lista de extensão não tinha
nada a ver com este caso.

Roda:  venv/bin/python -m pytest tests/teste_anexos_livres_0212.py
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

pytest.importorskip("psycopg")

from movizap import banco, chat, conversas, formularios, midia  # noqa: E402
from movizap import mensagens_rapidas, pagamento_anexo, passagem  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

MB = 1024 * 1024
SETENTA_E_CINCO = 75 * MB


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    yield


# ============================================================================
# 1 — O TETO É 75 MB EM TUDO QUE É NOSSO
# ============================================================================
def test_os_cinco_tetos_sao_75_mb():
    """🚨 OS CINCO JUNTOS, numa lista nominal.

    ⚠️ Cada um vivia num módulo com um número diferente — 32, 25, 25, 10, 10 —
    e era o de **32** que derrubava o arquivo dele. Conferir um por um deixaria
    o próximo divergir em silêncio.
    """
    medidos = {
        "midia recebida (o do configurador)": midia.TETO_BYTES,
        "arquivo enviado na conversa": conversas.TETO_ARQUIVO,
        "arquivo do chat interno": chat.TETO_ARQUIVO,
        "anexo do formulario": formularios.TETO_ARQUIVO,
        "anexo da observacao": passagem.TETO_ANEXO_OBS,
        "comprovante de pagamento": pagamento_anexo.TETO,
    }
    fora = {k: v // MB for k, v in medidos.items() if v != SETENTA_E_CINCO}
    assert not fora, "teto fora dos 75 MB: %r" % fora


def test_o_arquivo_de_41_mb_que_ele_trouxe_PASSA_agora():
    """📏 O caso real, pelo número do log: 41.519.314 bytes.

    ⚠️ Mede o TETO, não o download: o que derrubou o configurador foi esta
    comparação, dentro do `midia.extrair`.
    """
    assert 41519314 <= midia.TETO_BYTES, (
        "o configurador de 41,5 MB continuaria sendo descartado")


def test_o_envelope_do_envio_cabe_mais_de_um_arquivo():
    """⚠️ O total de UM envio de formulário, e ele não falou deste número.

    Precisa ser maior que o de um arquivo, senão dois anexos de 75 MB não
    caberiam — e `multiplo` é justamente o que a migração 126 ligou.
    """
    assert formularios.TETO_ENVIO > formularios.TETO_ARQUIVO


# ============================================================================
# 2 — A EXTENSÃO NÃO RECUSA MAIS, e a lista vazia não recusa TUDO
# ============================================================================
def test_nenhuma_das_tres_listas_recusa_por_extensao():
    """🔵 *"arquivo que vier é para baixar"* · *"mesmos limites do Movizap
    interno"* — e o chat interno nunca teve lista de extensão, só teto."""
    assert formularios.EXTENSOES_PERMITIDAS == ()
    assert passagem.EXTENSOES_DA_OBS == set()
    assert pagamento_anexo.EXTENSOES == set()


def test_a_lista_VAZIA_nao_recusa_tudo_por_acidente():
    """🚨 A ARMADILHA DESTA MUDANÇA, e ela é silenciosa ao contrário.

    `"x.rar".endswith(())` devolve **False**, e `extensao not in set()` devolve
    **True**: sem as guardas `if LISTA and ...`, esvaziar a lista passaria a
    recusar **todo** arquivo — o oposto exato do que ele pediu, e sem erro
    nenhum no caminho.
    """
    assert not "configurador.rar".endswith(formularios.EXTENSOES_PERMITIDAS)
    assert ".rar" not in passagem.EXTENSOES_DA_OBS

    guardado = formularios.guardar_arquivo("CONFIGURADOR X3TECH v3.27.rar",
                                           b"zz conteudo de teste")
    caminho = pathlib.Path(guardado["caminho"])
    try:
        assert caminho.is_file()
        assert guardado["nome_original"].endswith(".rar")
    finally:
        caminho.unlink(missing_ok=True)


def test_o_nome_continua_SANEADO_e_isto_nao_era_limite():
    """🚨 O QUE **NÃO** SAIU, porque é defesa e não limite.

    `fileName` vem do cliente e pode trazer barra. ⚠️ Ele pediu para tirar a
    restrição de **tipo**, não para deixar o nome escolher caminho em disco.
    """
    guardado = formularios.guardar_arquivo("../../etc/passwd.rar", b"zz")
    caminho = pathlib.Path(guardado["caminho"])
    try:
        assert str(formularios.PASTA_ANEXOS) in str(caminho)
        assert "/etc/" not in str(caminho)
    finally:
        caminho.unlink(missing_ok=True)


def test_o_teto_continua_recusando_acima_de_75():
    """⚠️ Tirar a lista de extensão não tirou o teto: ele guarda disco e
    memória, porque o arquivo chega inteiro em base64 no processo."""
    with pytest.raises(DadoInvalido):
        formularios.guardar_arquivo("grande.rar", b"z" * (SETENTA_E_CINCO + 1))


# ============================================================================
# 3 — `list` + `multiplo` ACEITA TEXTO LIVRE (a letra A dele)
# ============================================================================
def _campo_lista(multiplo: bool) -> dict:
    return {"nome": "ZZ", "nosso_nome": "zz", "tipo": "list",
            "rotulo": "zz Solicitação de Produto/Serviço", "validacao": None,
            "obrigatorio": False, "multiplo": multiplo,
            "opcoes": [{"label": "Sirene", "value": "7272"}]}


def test_lista_multipla_aceita_o_que_a_pessoa_digita():
    """🔴 VERMELHO ANTES: *"escolha uma das opções"* em texto que a tela nunca
    deixou escolher — porque o repetidor desenha caixa livre."""
    assert formularios._um_valor(_campo_lista(True), "Antena externa") \
        == "Antena externa"


def test_lista_de_UMA_escolha_continua_presa_a_lista():
    """🚨 A OUTRA METADE. Os 35 campos `list` de escolha única desenham
    `<select>`: ali o valor **é** um id, e aceitar texto deixaria passar
    qualquer coisa em 33 campos que ele não mencionou."""
    with pytest.raises(DadoInvalido):
        formularios._um_valor(_campo_lista(False), "Antena externa")
    assert formularios._um_valor(_campo_lista(False), "7272") == "7272"


def test_o_teto_de_texto_vale_para_a_lista_livre():
    """⚠️ Livre da LISTA, não livre de tudo: o teto do campo curto segue."""
    with pytest.raises(DadoInvalido):
        formularios._um_valor(_campo_lista(True),
                              "z" * (formularios.TETO_CURTO + 1))


def test_os_dois_campos_da_base_sao_os_que_eu_medi():
    """📏 A medição que escolheu o alcance: são **2** campos `list`+`multiplo`.

    ⚠️ Se nascer um terceiro, esta trava avisa — e quem vier depois saberá que
    o alcance foi medido, não chutado.
    """
    achados = banco.varios(
        """SELECT f.slug, c.rotulo FROM formulario_campo c
             JOIN formulario f ON f.id = c.formulario_id
            WHERE c.tipo = 'list' AND c.multiplo ORDER BY f.slug""")
    # 29/12: o "administrativo" deixou de ter campo de lista multipla em 18/12 (migracao 166, pedido dele:
    # o formulario ficou com 11 opcoes de escolha unica). A medida de hoje e 1 campo.
    assert [a["slug"] for a in achados] == ["ficha-cadastral"]


# ============================================================================
# 4 — O CAMPO DE ANEXOS NOS CINCO (migração 126)
# ============================================================================
def test_todo_formulario_com_campo_de_detalhe_tem_como_anexar():
    """🔵 *"proponha em todos os campos de Detalhe, escreva sobre, etc que os
    forms tem"*.

    🚨 A REGRA É MEDIDA, não uma lista de slugs: **todo** formulário ativo que
    pede Detalhe/observação/consideração tem de ter pelo menos um campo de
    arquivo. Prender os 5 nomes deixaria o sexto nascer sem anexo.
    """
    faltam = banco.varios(
        """SELECT f.slug FROM formulario f
            WHERE f.ativo
              AND EXISTS (SELECT 1 FROM formulario_campo c
                           WHERE c.formulario_id = f.id
                             AND (c.rotulo ILIKE %s
                                  OR c.rotulo ILIKE %s
                                  OR c.rotulo ILIKE %s)
                             AND c.tipo <> 'page')
              AND NOT EXISTS (SELECT 1 FROM formulario_campo c
                               WHERE c.formulario_id = f.id AND c.tipo = 'file')
            ORDER BY f.slug""", ("Detalhe%", "%observa%", "%considera%"))
    assert not faltam, "pede Detalhe e nao tem anexo: %r" % [
        f["slug"] for f in faltam]


def test_o_campo_novo_nasce_opcional_multiplo_e_DEPOIS_do_detalhe():
    """⚠️ As três coisas que ele pediu, nas três colunas.

    Obrigatório travaria quem só quer escrever; único contrariaria o Suporte e o
    Aditivo, múltiplos desde que nasceram; e antes do Detalhe pediria o anexo
    antes de a pessoa dizer do que se trata.
    """
    linhas = banco.varios(
        """SELECT f.slug, c.ordem, c.obrigatorio, c.multiplo, c.tipo, c.rotulo,
                  (SELECT max(d.ordem) FROM formulario_campo d
                    WHERE d.formulario_id = f.id
                      AND (d.rotulo ILIKE %s OR d.rotulo ILIKE %s
                           OR d.rotulo ILIKE %s)
                      AND d.tipo <> 'page') AS ordem_do_detalhe
             FROM formulario_campo c JOIN formulario f ON f.id = c.formulario_id
            WHERE c.nome = 'MZ_ANEXOS' ORDER BY f.slug""",
        ("Detalhe%", "%observa%", "%considera%"))
    assert len(linhas) == 5, [l["slug"] for l in linhas]
    for l in linhas:
        assert l["tipo"] == "file" and l["multiplo"] is True
        assert l["obrigatorio"] is False, l["slug"]
        assert l["rotulo"] == "Anexos"
        assert l["ordem"] > l["ordem_do_detalhe"], l["slug"]


def test_pesquisa_e_contato_ficaram_FORA():
    """⚠️ `contato`, `ces` e `nps` não têm campo de Detalhe e não ganharam
    anexo. Entrar ali seria alargar o pedido dele."""
    for slug in ("contato", "ces", "nps"):
        assert not banco.um(
            """SELECT 1 FROM formulario_campo c JOIN formulario f ON f.id=c.formulario_id
                WHERE f.slug = %s AND c.tipo = 'file'""", (slug,)), slug


# ============================================================================
# 5 — A ABA FORMULÁRIOS LÊ OS FORMULÁRIOS QUE EXISTEM (a letra B dele)
# ============================================================================
def test_a_aba_formularios_nao_vem_mais_vazia():
    """🔴 VERMELHO ANTES: `mensagem_rapida` tinha **ZERO** linhas do tipo
    `formulario`, e a aba abria em branco."""
    g = mensagens_rapidas.para_usar(None, "cliente")
    assert g["formulario"], "a aba Formularios voltou a vir vazia"


def test_cada_formulario_ativo_vem_com_apelido_e_LINK():
    """🚨 O link é o que vai para o cliente, então ele é conferido.

    ⚠️ Apelido = título do formulário, não o slug: *"aditivo"* não diz nada a
    quem lê a lista no meio de um atendimento.
    """
    for f in mensagens_rapidas.para_usar(None, "cliente")["formulario"]:
        assert f["apelido"] and f["conteudo"].startswith("https://")
        assert " " not in f["conteudo"]


def test_o_formulario_INTERNO_nao_aparece_na_conversa_com_cliente():
    """🚨 `formulario.interno` existe desde 27/11 e o `COMPRAS` é o único.

    Link de formulário interno na conversa do cliente convidaria o cliente a
    sugerir compras para a nossa área administrativa.
    """
    cliente = mensagens_rapidas.para_usar(None, "cliente")["formulario"]
    interno = mensagens_rapidas.para_usar(None, "interno")["formulario"]
    assert not [f for f in cliente if f.get("interno")]
    assert [f for f in interno if f.get("interno")], (
        "nenhum formulario interno aparece nem no chat interno")
    # 29/12: em 18/12 nasceu o "visita-improdutiva" (migracao 162), que tambem e interno; a conta passa a ser
    # "os do cliente + os internos", sem prender o numero.
    assert len(interno) == len(cliente) + len([f for f in interno if f.get("interno")])


def test_o_formulario_DESLIGADO_nao_aparece():
    """⚠️ A lista sai da tabela, então desligar o formulário o tira da aba no
    mesmo instante — que é o ganho da letra B sobre semear 15 linhas."""
    ativos = {f["conteudo"].rsplit("/", 1)[-1]
              for f in mensagens_rapidas.para_usar(None, "interno")["formulario"]}
    desligados = {r["slug"] for r in banco.varios(
        "SELECT slug FROM formulario WHERE NOT ativo")}
    assert not (ativos & desligados), ativos & desligados


def test_o_cadastro_manual_continua_valendo_e_se_distingue():
    """⚠️ As duas fontes convivem, e a tela precisa saber qual é qual: o que não
    é linha de `mensagem_rapida` vem com `id` nulo e não pode oferecer editar.
    """
    g = mensagens_rapidas.para_usar(None, "cliente")
    for m in g["padrao"]:
        assert m["origem"] == "cadastro" and m["id"]
    for f in g["formulario"]:
        if f["origem"] == "formulario":
            assert f["id"] is None
