# -*- coding: utf-8 -*-
r"""O TERMO FOI ENVIADO PELO PAINEL? — o diálogo do Financeiro. 02/12/2026.

🔵 Ele, 02/12: *"No financeiro, depois de abrir a outra aba do FPSL para subir o
termo, abrir na tela do Movizap uma caixa de diálogo que pergunta: 'O termo foi
enviado pelo painel?' SIM = move para coluna de finalizado / NÃO = gera um card
de nova solicitação para o Operacional chamado 'Termo assinado', ali proponha os
dados do card para que a operação passe ele no painel"*.

🚨 **AS CINCO REGRAS QUE ESTE ARQUIVO PRENDE:**

1. **O SIM MOVE E NÃO FINALIZA.** "Atendimento feito" já é coluna `final`.
   Gravar desfecho junto escolheria, no lugar dele, QUAL desfecho um termo
   enviado tem — e os dois que existem são *Resolvido* e *Virou OS*, nenhum
   deles "termo enviado". A escolha está na lista de decisões dele.
2. **O NÃO NÃO FECHA O CARD DO FINANCEIRO.** Gerar a tarefa da Operação **e**
   arquivar o pedido tiraria do radar de quem pediu justamente o pedido que
   ainda não foi atendido.
3. **O CARD GERADO TEM NOME PRÓPRIO.** Ele nasce **sem solicitação** porque
   `ux_pipeline_card_solicitacao` é UNIQUE (📏 medido antes de escrever), e card
   sem solicitação apareceria como *"Card 5731"* — por isso a migração 124.
4. 🚨 **DOIS CLIQUES NÃO GERAM DOIS CARDS.** O "Não" é idempotente pelo
   `origem_card_id`: a pergunta vive num modal, e modal com rede lenta leva
   clique duplo.
5. 🚨 **A PERGUNTA É DO FINANCEIRO.** Sem a recusa, a mesma rota moveria card de
   qualquer aba para uma coluna que talvez não exista nela.

⚠️ Escreve em tabela de produção e **apaga o que criou** no `finally`.

Roda:  venv/bin/python -m pytest tests/teste_termo_enviado_pelo_painel.py
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

pytest.importorskip("psycopg")

from movizap import banco, paineis, pipeline  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

ABA_DO_FINANCEIRO = "PNL_1.4"

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth  # noqa: E402
from movizap.config import settings  # noqa: E402
from movizap import main as app_main  # noqa: E402


@pytest.fixture(scope="module")
def cliente():
    return TestClient(app_main.app)


from movizap import telas as _telas  # noqa: E402


@pytest.fixture
def quem_pode(monkeypatch):
    """Troca o oráculo da permissão, como no `teste_anexo_do_formulario_no_card`."""
    estado = {"perguntados": [], "permitidas": set()}

    def _pode(usuario, codigo):
        estado["perguntados"].append(codigo)
        return codigo in estado["permitidas"]

    monkeypatch.setattr(_telas, "pode_acessar", _pode)
    return estado


@pytest.fixture(scope="module")
def cab():
    return {"Authorization":
            "Bearer " + auth.criar_token(settings.admin_login)}



@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    yield


@pytest.fixture
def card_do_financeiro():
    """Um card novo na PRIMEIRA coluna do Financeiro, com número de termo.

    🚨 Criado por este teste, nunca emprestado da produção: a trava move e
    arquiva, e fazer isso num card de verdade mexeria na fila de quem trabalha.
    """
    aba = pipeline.aba_por_codigo(ABA_DO_FINANCEIRO)
    etapas = pipeline.etapas(aba["id"])
    primeira = etapas[0]
    card = pipeline.criar(aba["id"], primeira["id"], atendente_id=None,
                          termo="zz9999")
    criados = [card["id"]]
    yield {"card": card, "aba": aba, "primeira": primeira, "criados": criados}
    for linha in banco.varios(
            "SELECT id FROM pipeline_card WHERE origem_card_id = %s",
            (card["id"],)):
        criados.append(linha["id"])
    for cid in criados:
        banco.executar("DELETE FROM pipeline_passagem WHERE card_id = %s", (cid,))
    for cid in criados:
        banco.executar("DELETE FROM pipeline_card WHERE id = %s", (cid,))


# ============================================================================
# 1 — O SIM
# ============================================================================
def test_o_sim_move_para_atendimento_feito_e_NAO_grava_desfecho(card_do_financeiro):
    """🚨 As duas metades, e a segunda é a que ninguém pediria sozinha."""
    cid = card_do_financeiro["card"]["id"]
    r = pipeline.termo_enviado(cid, True, atendente_id=None)
    assert r["etapa_titulo"] == "Atendimento feito"
    assert r["card_gerado"] is None
    linha = banco.um("""SELECT c.etapa_id, c.desfecho, e.titulo, e.final
                          FROM pipeline_card c
                          JOIN pipeline_etapa e ON e.id = c.etapa_id
                         WHERE c.id = %s""", (cid,))
    assert linha["titulo"] == "Atendimento feito"
    assert linha["final"] is True, "a coluna do SIM deixou de ser final"
    assert linha["desfecho"] is None, (
        "o SIM gravou desfecho: qual desfecho um termo enviado tem é decisão "
        "dele, e hoje só existem Resolvido e Virou OS")


def test_o_sim_repetido_nao_estoura(card_do_financeiro):
    """⚠️ Já na coluna, responder de novo é inócuo — e não erro vermelho.

    `pipeline.mover` recusa mover para a etapa em que o card já está, então sem
    este atalho o segundo Sim viraria uma falha numa ação que não tem nada de
    errado.
    """
    cid = card_do_financeiro["card"]["id"]
    pipeline.termo_enviado(cid, True, atendente_id=None)
    r = pipeline.termo_enviado(cid, True, atendente_id=None)
    assert r["ok"] and r["etapa_titulo"] == "Atendimento feito"


# ============================================================================
# 2 — O NÃO
# ============================================================================
def test_o_nao_gera_o_card_termo_assinado_na_operacao(card_do_financeiro):
    """🔵 *"gera um card de nova solicitação para o Operacional chamado 'Termo
    assinado'"* — e os dados que a Operação precisa vão com ele.
    """
    cid = card_do_financeiro["card"]["id"]
    r = pipeline.termo_enviado(cid, False, atendente_id=None)
    assert r["card_gerado"], "o NÃO não gerou card"
    novo = banco.um("""SELECT c.titulo, c.origem_card_id, c.termo, c.cliente_id,
                              c.solicitacao_id, e.titulo AS etapa,
                              a.painel, a.codigo_tela
                         FROM pipeline_card c
                         JOIN pipeline_etapa e ON e.id = c.etapa_id
                         JOIN painel_aba a ON a.id = c.aba_id
                        WHERE c.id = %s""", (r["card_gerado"],))
    assert novo["titulo"] == "Termo assinado"
    assert novo["painel"] == "operacao"
    assert novo["etapa"] == "Chamados"
    assert novo["origem_card_id"] == cid, "sem o ponteiro, é bilhete anônimo"
    # 🚨 O NÚMERO DO TERMO VAI JUNTO: é com ele que a Operação acha o contrato
    # no painel do FPSL. Sem isto o card diz "Termo assinado" e não diz qual.
    assert novo["termo"] == "zz9999"
    # ⚠️ E sem solicitação, porque `solicitacao_id` é UNIQUE.
    assert novo["solicitacao_id"] is None


def test_o_nao_deixa_o_card_do_financeiro_ABERTO_e_onde_estava(card_do_financeiro):
    """🚨 Regra 2. O pedido que não foi atendido não pode sair do radar."""
    cid = card_do_financeiro["card"]["id"]
    antes = banco.um("SELECT etapa_id FROM pipeline_card WHERE id = %s", (cid,))
    pipeline.termo_enviado(cid, False, atendente_id=None)
    depois = banco.um("""SELECT etapa_id, desfecho FROM pipeline_card
                          WHERE id = %s""", (cid,))
    assert depois["etapa_id"] == antes["etapa_id"]
    assert depois["desfecho"] is None


def test_dois_cliques_no_nao_geram_UM_card(card_do_financeiro):
    """🚨 Regra 4: modal com rede lenta leva clique duplo."""
    cid = card_do_financeiro["card"]["id"]
    a = pipeline.termo_enviado(cid, False, atendente_id=None)
    b = pipeline.termo_enviado(cid, False, atendente_id=None)
    assert a["card_gerado"] == b["card_gerado"]
    assert b.get("repetido") is True
    n = banco.um("""SELECT count(*) n FROM pipeline_card
                     WHERE origem_card_id = %s""", (cid,))
    assert n["n"] == 1, "o NÃO gerou %s cards" % n["n"]


# ============================================================================
# 3 — O PAR DE PONTEIROS, nos dois sentidos
# ============================================================================
def test_o_par_se_le_dos_dois_lados(card_do_financeiro):
    """⚠️ UM ponteiro no banco, dois sentidos na leitura.

    Dois ponteiros a manter em sincronia divergem na primeira exceção; o de
    volta se **descobre** com `WHERE origem_card_id = N`.
    """
    cid = card_do_financeiro["card"]["id"]
    novo = pipeline.termo_enviado(cid, False, atendente_id=None)["card_gerado"]

    daqui = pipeline.par_do_card(cid)
    assert daqui["origem"] is None
    assert daqui["gerado"]["id"] == novo
    assert daqui["gerado"]["titulo"] == "Termo assinado"
    assert daqui["gerado"]["painel"] == "operacao"

    dela = pipeline.par_do_card(novo)
    assert dela["gerado"] is None
    assert dela["origem"]["id"] == cid
    assert dela["origem"]["painel"] == "financeiro"


def test_o_card_gerado_aparece_no_quadro_COM_O_NOME(card_do_financeiro):
    """🚨 Campo novo não entra sozinho: quem devolve → quem grava → quem lê.

    A migração deu a coluna, o `criar` grava, e esta é a terceira ponta — sem
    ela o quadro desenharia *"Card 5731"*.
    """
    cid = card_do_financeiro["card"]["id"]
    novo = pipeline.termo_enviado(cid, False, atendente_id=None)["card_gerado"]
    q = paineis.quadro_da_aba("PNL_1.1", so_abertas=True)
    achado = [c for col in q["colunas"] for c in col["cards"]
              if c["id"] == novo]
    assert achado, "o card gerado não aparece no quadro da Operação"
    assert achado[0]["titulo"] == "Termo assinado"
    assert achado[0]["origem_card_id"] == cid


# ============================================================================
# 4 — A PORTA: a pergunta é do Financeiro
# ============================================================================
def test_card_de_outra_aba_e_recusado():
    """🚨 Regra 5. Sem isto, a rota moveria card do Contratual para uma coluna
    que o Contratual não tem — ou, pior, para a "Atendimento feito" de outra
    aba, levando o card para fora da pipeline do setor dele.
    """
    linha = banco.um("""SELECT c.id FROM pipeline_card c
                          JOIN painel_aba a ON a.id = c.aba_id
                         WHERE a.painel <> 'financeiro' AND c.desfecho IS NULL
                         ORDER BY c.id DESC LIMIT 1""")
    if not linha:
        pytest.skip("nenhum card aberto fora do Financeiro")
    with pytest.raises(DadoInvalido) as e:
        pipeline.termo_enviado(linha["id"], True, atendente_id=None)
    assert "Financeiro" in str(e.value)


def test_um_card_nao_e_origem_de_si_mesmo():
    """⚠️ O CHECK da migração 124, medido no banco.

    Laço de um nó faria a ficha desenhar *"gerou o card 4303"* dentro do card
    4303 — barato de prender, impossível de achar depois.
    """
    linha = banco.um("""SELECT conname FROM pg_constraint
                         WHERE conrelid = 'pipeline_card'::regclass
                           AND conname = 'pipeline_card_origem_nao_e_ela_mesma'""")
    assert linha, "o CHECK do laço de um nó saiu do banco"


# ============================================================================
# 5 — A ROTA, POR REQUISIÇÃO
# ============================================================================
# 🚨 **ROTA NOVA PEDE REQUISIÇÃO.** Contar `@app.post` provaria que eu escrevi
# o decorador. O que precisa de prova é outra coisa: que a porta está trancada,
# que o corpo é exigido, e que a resposta diz o que a tela precisa dizer.
class TestAPorHTTP:
    def test_sem_token_e_401(self, cliente):
        """⚠️ A porta antes do dado: 401 vem **antes** de ler o card."""
        r = cliente.post("/api/paineis/financeiro/chamado/1/termo-enviado",
                         json={"enviado": True})
        assert r.status_code == 401, r.text[:200]

    def test_sem_corpo_e_422_e_nao_um_default_perigoso(self, cliente, cab):
        """🚨 `enviado` NÃO TEM PADRÃO, de propósito.

        Com `enviado: bool = False`, um corpo vazio por engano **geraria um
        card na Operação** — a pergunta tem duas respostas e nenhuma delas é a
        provável.
        """
        r = cliente.post("/api/paineis/financeiro/chamado/1/termo-enviado",
                         json={}, headers=cab)
        assert r.status_code == 422, r.text[:200]

    def test_o_nao_responde_com_o_numero_do_card_gerado(self, cliente, cab,
                                                        card_do_financeiro):
        """⚠️ A tela escreve *"Nasceu o card N na Operação"*. Sem o número na
        resposta ela diria *"pronto"*, e a pessoa não saberia se a tarefa
        nasceu nem onde procurá-la."""
        cid = card_do_financeiro["card"]["id"]
        r = cliente.post(
            "/api/paineis/financeiro/chamado/%d/termo-enviado" % cid,
            json={"enviado": False}, headers=cab)
        assert r.status_code == 200, r.text[:300]
        corpo = r.json()
        assert corpo["ok"] is True
        assert isinstance(corpo["card_gerado"], int)
        # ⚠️ E a ficha do card gerado volta pelo ponteiro, pela mesma rota que
        # a tela usa — é o par que a faixa de medidas desenha.
        f = cliente.get("/api/paineis/operacao/chamado/%d" % corpo["card_gerado"],
                        headers=cab)
        assert f.status_code == 200, f.text[:200]
        assert (f.json().get("par") or {}).get("origem", {}).get("id") == cid

    def test_o_sim_responde_com_a_coluna_e_nao_com_desfecho(self, cliente, cab,
                                                            card_do_financeiro):
        cid = card_do_financeiro["card"]["id"]
        r = cliente.post(
            "/api/paineis/financeiro/chamado/%d/termo-enviado" % cid,
            json={"enviado": True}, headers=cab)
        assert r.status_code == 200, r.text[:300]
        assert r.json()["etapa_titulo"] == "Atendimento feito"
        assert r.json()["card_gerado"] is None
        f = cliente.get("/api/paineis/operacao/chamado/%d" % cid, headers=cab)
        assert (f.json().get("card") or {}).get("desfecho") is None


# ============================================================================
# 6 — 02/12: O ANEXO ABRE **DENTRO** DO CARD GERADO
# ============================================================================
# 🔵 Ele, corrigindo a primeira entrega: *"negativo, abre dentro do card ou com
# o link, como pedi"*.
#
# 🔴 **O QUE ESTAVA ERRADO.** O card *"Termo assinado"* nasce **sem
# solicitação** (`ux_pipeline_card_solicitacao` é UNIQUE), então a ficha dele
# vinha com `chamado: null`: nenhuma resposta, nenhum anexo, nenhuma placa. A
# Operação via só o número do card de origem e tinha de **abrir o outro card**
# para chegar ao PDF do termo. Ponteiro não é link.
#
# 🚨 **E HAVIA UMA SEGUNDA METADE, que é porta trancada.** Mesmo mostrando o
# anexo, o download pendurava a permissão na aba do card que **tem** a
# solicitação — o Financeiro. Quem tem só a Operação levaria **403** no arquivo
# que o próprio card dele desenha.
class TestOCardGeradoAbreOAnexo:
    @pytest.fixture
    def par_com_anexo(self):
        """Um card do Financeiro **com anexo** e o *"Termo assinado"* dele.

        🚨 Medido, nunca id escrito à mão: pega uma solicitação que tenha anexo
        de verdade e cria o par em cima dela.
        """
        linha = banco.um(
            """SELECT c.id AS card_id, c.solicitacao_id, a.painel
                 FROM pipeline_card c
                 JOIN painel_aba a ON a.id = c.aba_id
                WHERE a.painel = 'financeiro'
                  AND c.solicitacao_id IS NOT NULL
                  AND EXISTS (SELECT 1 FROM formulario_arquivo x
                               WHERE x.solicitacao_id = c.solicitacao_id)
                ORDER BY c.id DESC LIMIT 1""")
        if not linha:
            pytest.skip("nenhum card do Financeiro com anexo de formulario")
        # ⚠️ O card pode já estar finalizado (eles andaram em 02/12). O gesto
        # exige card aberto, então reabre e devolve o estado no fim.
        antes = banco.um("""SELECT etapa_id, desfecho, desfecho_em, desfecho_por
                              FROM pipeline_card WHERE id = %s""",
                         (linha["card_id"],))
        banco.executar("""UPDATE pipeline_card SET desfecho = NULL,
                             desfecho_em = NULL, desfecho_por = NULL
                           WHERE id = %s""", (linha["card_id"],))
        gerado = pipeline.termo_enviado(linha["card_id"], False,
                                        atendente_id=None)["card_gerado"]
        yield {"origem": linha["card_id"], "gerado": gerado,
               "solicitacao_id": linha["solicitacao_id"]}
        banco.executar("DELETE FROM pipeline_passagem WHERE card_id = %s",
                       (gerado,))
        banco.executar("DELETE FROM pipeline_card WHERE id = %s", (gerado,))
        banco.executar(
            """UPDATE pipeline_card SET etapa_id = %s, desfecho = %s,
                      desfecho_em = %s, desfecho_por = %s WHERE id = %s""",
            (antes["etapa_id"], antes["desfecho"], antes["desfecho_em"],
             antes["desfecho_por"], linha["card_id"]))

    def test_a_ficha_do_card_gerado_traz_respostas_e_anexos(self, cliente, cab,
                                                            par_com_anexo):
        """🚨 Dentro do card, não no card ao lado."""
        r = cliente.get("/api/paineis/operacao/chamado/%d" % par_com_anexo["gerado"],
                        headers=cab)
        assert r.status_code == 200, r.text[:300]
        ch = r.json().get("chamado")
        assert ch, "a ficha do card gerado veio sem `chamado`"
        assert ch["anexos"], "o card gerado nao mostra anexo nenhum"
        assert ch["respostas"], "o card gerado nao mostra as respostas"
        assert ch["solicitacao_id"] == par_com_anexo["solicitacao_id"]

    def test_e_a_tela_DIZ_que_as_respostas_sao_de_outro_card(self, cliente, cab,
                                                             par_com_anexo):
        """⚠️ Procedência. Desenhar as respostas do Financeiro caladas faria
        parecer que alguém respondeu o formulário na Operação (`M12`)."""
        r = cliente.get("/api/paineis/operacao/chamado/%d" % par_com_anexo["gerado"],
                        headers=cab)
        de_outro = (r.json().get("chamado") or {}).get("de_outro_card")
        assert de_outro, "a ficha nao diz de onde vieram as respostas"
        assert de_outro["id"] == par_com_anexo["origem"]
        assert de_outro["aba_titulo"]

    def test_o_card_de_origem_continua_dizendo_que_as_respostas_sao_DELE(
            self, cliente, cab, par_com_anexo):
        """⚠️ A outra metade: o card que TEM a solicitação não ganhou o aviso.

        Se `de_outro_card` viesse preenchido nele também, a tela passaria a
        dizer que as respostas do Financeiro vêm de outro lugar.
        """
        r = cliente.get("/api/paineis/operacao/chamado/%d" % par_com_anexo["origem"],
                        headers=cab)
        ch = r.json().get("chamado") or {}
        assert ch.get("anexos")
        assert ch.get("de_outro_card") is None

    def test_quem_tem_a_OPERACAO_baixa_o_anexo_do_card_gerado(
            self, cliente, cab, quem_pode, par_com_anexo):
        """🚨 A PORTA. Vermelho antes: a permissão saía só da aba do card que
        **tem** a solicitação (o Financeiro).

        ⚠️ O que se mede é o portão: 410 (arquivo fora do disco) é passar,
        403 é reprovar.
        """
        quem_pode["permitidas"] = {"PNL_1.1"}
        r = cliente.get("/api/solicitacoes/%d/arquivo/%d" % (
            par_com_anexo["solicitacao_id"],
            banco.um("""SELECT min(id) i FROM formulario_arquivo
                         WHERE solicitacao_id = %s""",
                     (par_com_anexo["solicitacao_id"],))["i"]), headers=cab)
        assert r.status_code != 403, r.text[:200]

    def test_quem_nao_tem_NENHUMA_das_abas_continua_de_fora(
            self, cliente, cab, quem_pode, par_com_anexo):
        """⚠️ O alcance sai do PARENTESCO entre cards, não de um curinga."""
        quem_pode["permitidas"] = {"PNL_1.3"}
        r = cliente.get("/api/solicitacoes/%d/arquivo/1"
                        % par_com_anexo["solicitacao_id"], headers=cab)
        assert r.status_code == 403, r.text[:200]
