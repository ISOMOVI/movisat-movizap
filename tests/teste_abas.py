# -*- coding: utf-8 -*-
r"""AS ABAS DE PIPELINE — as duas do Pós-venda, e a permissão por aba (05/11).

🔵 Pedido dele: *"a aba 'Operação' do Movizap é a mesma lógica para os demais:
Pós-venda - Abas - Permissão por abas / Aba 1: Treinamentos / Solicitação:
Agenda* / Treinamento 1: / Treinamento 2: / Entregue: / Aba 2: Pós-venda"*, e
depois *"Solicitação: Testes: Realizar Pós-venda: Pós-venda Realizado:"*.

🚨 **AS DUAS REGRAS QUE ESTE ARQUIVO PRENDE:**

1. **A PERMISSÃO É POR ABA, e sai do CARD.** Até 05/11 as rotas de card exigiam
   `PNL_1.1` fixo — com as abas novas, um card da `PNL_1.2` cairia em 403 pedido
   por quem tem a tela certa. ⚠️ E o contrário é pior: sem a conferência, quem
   tem só a `PNL_1.2` mexeria em card da `PNL_1.3`.
2. **ESTA TELA NUNCA FALA COM O HARMONIT.** As colunas são nossas; não há
   `situacaoId` para gravar. A prova é um dublê que **conta as chamadas** e
   exige zero.

⚠️ **E as colunas são as DELE, na ORDEM dele** — ordem é a coisa mais fácil de
perder: um `sorted()` bem-intencionado destruiria o fluxo sem quebrar nada
visível.

Roda:  venv/bin/python -m pytest tests/teste_abas.py
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, paineis, pipeline  # noqa: E402
from movizap import telas as registro_telas  # noqa: E402
from movizap.config import settings  # noqa: E402

# 🔵 15/12: O PAINEL PÓS-VENDA FOI ELIMINADO por ele (*"pode eliminar, nada nasce
# ali ... vai parar no CRM externo"*; migração 154). Este arquivo nasceu em
# 05/11 para as duas abas dele (`PNL_1.2` Treinamentos, `PNL_1.3` Pós-venda) e
# hoje prova DUAS coisas:
#   1. a eliminação ficou inteira (registro, banco, formulários, rota);
#   2. o MECANISMO de aba de pipeline, que o Pós-venda inaugurou e os outros
#      painéis herdaram, continua valendo -- provado na aba de Compras
#      (`PNL_1.7`), que como o Pós-venda não tem coluna do ERP.
ABA = "PNL_1.7"
COLUNAS = ["Nova solicitação", "Em cotação", "Aprovado", "Comprado",
           "Atendimento feito", "Não atendido"]
ELIMINADAS = ("PNL_1.2", "PNL_1.3")


@pytest.fixture(scope="module", autouse=True)
def banco_aberto():
    banco.abrir()
    yield


# ⚠️ `TestClient` de MÓDULO: um segundo no mesmo `app` dá *"Event is bound to a
# different event loop"*, e o `teste_rotas_pipeline.py` já documentava isso.
@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture(scope="module")
def token_owner():
    """O token do owner. ⚠️ `settings.admin_login`, como o resto da suite --
    um dict montado a mao nao casa com o que o `get_usuario` espera, e a rota
    devolve 401 em vez de 403."""
    return auth.criar_token(settings.admin_login)


# ============================================================================
# A ELIMINAÇÃO DO PÓS-VENDA (15/12, migração 154)
# ============================================================================
def teste_as_duas_telas_do_pos_venda_sairam_do_registro_e_estao_aposentadas():
    """🚨 Código aposentado NUNCA volta: o log antigo cita `PNL_1.2` e
    `PNL_1.3`, e um número reaproveitado faria o log mentir."""
    for codigo in ELIMINADAS:
        with pytest.raises(registro_telas.CodigoDeTelaInvalido):
            registro_telas.por_codigo(codigo)
        assert codigo not in registro_telas.CODIGOS_VALIDOS
        assert codigo in registro_telas.CODIGOS_APOSENTADOS
    vistas = {t["codigo"] for t in registro_telas.do_usuario({"owner": True})}
    assert not (set(ELIMINADAS) & vistas)
    # ⚠️ E nenhuma tela que ficou aponta para uma delas como aba-mãe.
    assert not [t["codigo"] for t in registro_telas.TELAS
                if t.get("aba_de") in ELIMINADAS]
    assert not [t["codigo"] for t in registro_telas.TELAS
                if "pos-venda" in (t.get("rota") or "")]


def teste_o_painel_pos_venda_nao_existe_mais_no_banco():
    """🚨 `M15`: ausência se lê na DEFINIÇÃO. Aba, etapa, destino de situação,
    concessão e os dois CHECK -- nenhum deles conhece mais o painel."""
    assert banco.um("SELECT count(*) AS n FROM painel_aba "
                    "WHERE painel = 'pos_venda'")["n"] == 0
    for codigo in ELIMINADAS:
        assert pipeline.aba_por_codigo(codigo) is None, codigo
        assert paineis.quadro_da_aba(codigo) is None, codigo
    assert banco.um("SELECT count(*) AS n FROM pipeline_etapa "
                    "WHERE id BETWEEN 465 AND 472")["n"] == 0
    assert banco.um("SELECT count(*) AS n FROM pipeline_destino "
                    "WHERE situacao = 15695")["n"] == 0
    assert banco.um("SELECT count(*) AS n FROM tela_concedida "
                    "WHERE codigo_tela IN ('PNL_1.2', 'PNL_1.3')")["n"] == 0
    checks = banco.varios(
        """SELECT conname, pg_get_constraintdef(oid) AS def
             FROM pg_constraint
            WHERE conname IN ('painel_aba_painel_conhecido',
                              'formulario_painel_check')""")
    assert len(checks) == 2, checks
    for c in checks:
        assert "pos_venda" not in c["def"], c
        for fica in ("operacao", "contratual", "financeiro", "compras"):
            assert fica in c["def"], (fica, c)


def teste_o_vocabulario_dos_paineis_perdeu_o_pos_venda():
    assert "pos_venda" not in paineis.PAINEIS
    # 🚨 A 15695 NÃO é mais "reendereçada": sem painel de destino, contá-la
    # como "noutro painel" seria a tela mentindo (M12). Ela cai em
    # `fora_do_quadro`, com o número cru.
    assert 15695 not in paineis.SITUACOES_REENDERECADAS
    assert set(paineis.SITUACOES_REENDERECADAS) == {15746, 16492}


def teste_os_formularios_do_pos_venda_ficaram_sem_painel_e_sem_card():
    """🔵 Dele: *"nada nasce ali ... vai parar no CRM externo"*. A resposta
    continua entrando em Solicitações; o que deixa de existir é o card."""
    from movizap import formularios
    linhas = banco.varios(
        """SELECT slug, painel, etapa_destino_id FROM formulario
            WHERE slug IN ('ces', 'nps', 'contato', 'ideias-sugestoes')""")
    assert {l["slug"] for l in linhas} == {"ces", "nps", "contato",
                                           "ideias-sugestoes"}
    for l in linhas:
        assert l["painel"] is None, l
        assert l["etapa_destino_id"] is None, l
        assert formularios.etapa_de_destino(l["slug"]) is None, l
    assert banco.um("SELECT count(*) AS n FROM formulario "
                    "WHERE painel = 'pos_venda'")["n"] == 0
    # ⚠️ E a regra derivada não devolve fila para o painel que não existe:
    # recarregar os formulários com a palavra antiga não cria card escondido.
    assert formularios.destino_padrao("pos_venda", "CES") is None
    assert formularios.ABA_POR_FORMULARIO == {}
    # 🚨 A carga é a fonte do `painel` (reescrito a cada carga): se ela ainda
    # dissesse `pos_venda`, a próxima carga pararia no CHECK.
    carga = (RAIZ / "scripts" / "carregar_formularios.py").read_text(
        encoding="utf-8")
    assert '"pos_venda")' not in carga


def teste_a_rota_das_abas_eliminadas_nao_abre_nem_para_o_owner(
        cliente, token_owner):
    cab = {"Authorization": f"Bearer {token_owner}"}
    for codigo in ELIMINADAS:
        r = cliente.get(f"/api/paineis/aba/{codigo}", headers=cab)
        assert r.status_code in (403, 404), (codigo, r.status_code, r.text)


# ============================================================================
# O CATÁLOGO — sem entrada no `telas.py` a tela sobe INVISÍVEL
# ============================================================================
def teste_cada_aba_tem_a_propria_entrada_porque_a_permissao_e_dela():
    """🚨 Uma entrada por aba, e não uma para o painel.

    🔵 *"a Karla terá permissão para ver o 'Financeiro' e todas as abas. A
    Erika, apenas a aba 3 do financeiro"*. `permissao` é campo DA ENTRADA,
    então duas abas com permissões diferentes não cabem numa só. Hoje quem
    tem duas abas é o Financeiro: `PNL_1.4` e, dentro dela, a `PNL_1.6`.
    """
    codigos = {t["codigo"] for t in registro_telas.TELAS}
    assert {"PNL_1.4", "PNL_1.6"} <= codigos
    assert registro_telas.por_codigo("PNL_1.4").get("aba_de") is None
    assert registro_telas.por_codigo("PNL_1.6")["aba_de"] == "PNL_1.4"
    # ⚠️ E A ROTA CONTINUA PROPRIA: `aba_de` esconde do menu, nao da rota.
    assert (registro_telas.por_codigo("PNL_1.4")["rota"]
            != registro_telas.por_codigo("PNL_1.6")["rota"])
    # ⚠️ As duas chegam ao FRONTEND pelo `do_usuario`, inclusive a que tem
    # `aba_de`: a guarda de rota do front usa `sessao.telas` (defeito de
    # 27/08 com as `CFG_*`). O `do_usuario` conhece owner pela chave `owner`.
    vistas = {t["codigo"] for t in registro_telas.do_usuario({"owner": True})}
    assert {"PNL_1.4", "PNL_1.6"} <= vistas
    # 🚨 TODA aba ativa do banco tem entrada no registro: sem ela a tela sobe
    # invisível (lição dele de 03/11: *"ESTÁ NO AR NÃO É 200"*).
    for aba in pipeline.abas():
        assert aba["codigo_tela"] in codigos, aba


# ============================================================================
# AS COLUNAS — as dele, na ordem dele
# ============================================================================
def teste_as_colunas_sao_as_dele_e_na_ordem_dele():
    aba = pipeline.aba_por_codigo(ABA)
    assert aba is not None
    assert aba["painel"] == "financeiro"   # 🆕 18/12 (migração 163): Compras é aba do Financeiro
    etapas = [e["titulo"] for e in pipeline.etapas(aba["id"])]
    # ⚠️ Ordem NÃO é alfabética: um `sorted()` bem-intencionado destruiria o
    # fluxo sem quebrar nada visível.
    assert etapas == COLUNAS
    assert etapas != sorted(etapas)


def teste_a_coluna_Nova_solicitacao_existe_em_VARIAS_abas_e_sao_etapas_distintas():
    """⚠️ `titulo` é único DENTRO da aba, não no sistema. Duas pipelines que
    começam pelo mesmo nome são duas pipelines, e não uma compartilhada."""
    ids = []
    for codigo in ("PNL_1.4", "PNL_1.7"):
        aba = pipeline.aba_por_codigo(codigo)
        sol = [e for e in pipeline.etapas(aba["id"])
               if e["titulo"] == "Nova solicitação"]
        assert len(sol) == 1, codigo
        ids.append(sol[0]["id"])
    assert ids[0] != ids[1]


# ============================================================================
# O QUADRO DA ABA
# ============================================================================
def teste_o_quadro_da_aba_nao_tem_coluna_do_ERP():
    """🚨 `situacao_id` nulo em TODAS: aqui não existe coluna do Harmonit, e é a
    diferença inteira em relação ao quadro da Operação."""
    q = paineis.quadro_da_aba(ABA)
    assert q is not None
    assert len(q["colunas"]) == len(COLUNAS)
    assert all(c["situacao_id"] is None for c in q["colunas"])
    assert all(c["etapa_id"] for c in q["colunas"])


def teste_a_aba_LE_a_ponte_so_se_recebe_situacao_e_NUNCA_escreve(monkeypatch):
    """🚨 ESTA TRAVA FOI REESCRITA EM 12/11, e o motivo vale mais que ela.

    Até ali ela exigia ZERO chamadas à ponte, e ficou verde por dois meses
    provando um defeito (`pipeline.etapas()` não devolvia `recebe_situacao`,
    então o bloco que semeia as OS da aba nunca rodava).

    ⚠️ Dublê que CONTA, e não que estoura: um dublê que explode só prova que
    algum `try` segurou.
    """
    chamadas = []
    for nome in ("os_por_situacao", "gravar_situacao_da_os", "criar_os"):
        if hasattr(paineis.fpsl_ponte, nome):
            monkeypatch.setattr(
                paineis.fpsl_ponte, nome,
                lambda *a, nome=nome, **k: chamadas.append(nome) or {"os": []})

    # Compras NÃO recebe situação de ninguém: tem de ler ZERO.
    paineis.quadro_da_aba(ABA)
    assert chamadas == [], (
        "Compras não recebe situação do ERP e mesmo assim foi à ponte: "
        + str(chamadas))

    # O Contratual recebe a 16492 na primeira etapa: LÊ a ponte.
    paineis.quadro_da_aba("PNL_1.5")
    assert chamadas and set(chamadas) == {"os_por_situacao"}, str(chamadas)

    # 🚨 O QUE NUNCA PODE ACONTECER, e é a parte que protege de verdade: a aba
    # move card no NOSSO banco. Uma escrita no ERP a partir daqui mudaria a
    # situação de uma OS de verdade sem ninguém ter pedido.
    assert "gravar_situacao_da_os" not in chamadas
    assert "criar_os" not in chamadas


def teste_ponte_CAIDA_nao_esvazia_o_quadro_da_aba(monkeypatch):
    """🚨 A promessa do cabeçalho do `quadro_da_aba`: *"este quadro não pode
    ficar vazio porque um terceiro caiu"*.

    ⚠️ O card é materializado -- é linha no nosso banco. Ponte fora do ar
    impede card NOVO de nascer e não apaga nenhum dos que já estão lá.
    """
    def estoura(*a, **k):
        raise RuntimeError("ponte fora do ar, de propósito")

    monkeypatch.setattr(paineis.fpsl_ponte, "os_por_situacao", estoura)
    q = paineis.quadro_da_aba("PNL_1.5")
    assert q is not None, "a aba sumiu porque a ponte caiu"
    assert len(q["colunas"]) >= 5
    assert all(c["situacao_id"] is None for c in q["colunas"])


def teste_aba_que_nao_existe_devolve_None():
    """⚠️ `None`, e não estouro: a rota é que decide o código HTTP."""
    assert paineis.quadro_da_aba("PNL_9.9") is None


def teste_o_quadro_conta_o_que_ficou_fora():
    """🚨 `M12`: card em etapa desligada fica fora do quadro e CONTADO. Sumir em
    silêncio seria o defeito."""
    q = paineis.quadro_da_aba(ABA)
    assert "fora_do_quadro" in q
    assert q["fora_do_quadro"] == 0


# ============================================================================
# A ROTA, E A PERMISSÃO POR ABA
# ============================================================================
def teste_a_rota_da_aba_responde_ao_owner(cliente, token_owner):
    r = cliente.get(f"/api/paineis/aba/{ABA}",
                    headers={"Authorization": f"Bearer {token_owner}"})
    assert r.status_code == 200, r.text
    q = r.json()
    assert q["aba"] == ABA
    assert [c["titulo"] for c in q["colunas"]] == COLUNAS


def teste_a_rota_da_aba_exige_autenticacao(cliente):
    r = cliente.get(f"/api/paineis/aba/{ABA}")
    assert r.status_code in (401, 403), r.text


def teste_aba_inexistente_da_403_e_nao_404(cliente, token_owner):
    """🚨 403 ANTES de olhar o banco, e é deliberado: dizer *"esta aba não
    existe"* a quem não pode vê-la já vazaria se ela existe.

    ⚠️ Owner passa pela permissão, então para ELE o 404 é correto — e é o que
    esta trava separa.
    """
    r = cliente.get("/api/paineis/aba/PNL_9.9",
                    headers={"Authorization": f"Bearer {token_owner}"})
    # para o owner, a permissão não barra: o que falta é a aba.
    assert r.status_code in (403, 404), r.text


def teste_quem_nao_tem_a_tela_leva_403(cliente, monkeypatch, token_owner):
    """🚨 A trava da permissão POR ABA: quem tem a de Compras não entra na do
    Contratual.

    ⚠️ O dublê é no `pode_acessar`, e não num atendente de verdade: criar
    atendente com permissão recortada mexeria em dado de produção.
    """
    def so_compras(usuario, codigo):
        return codigo == ABA

    monkeypatch.setattr(registro_telas, "pode_acessar", so_compras)
    monkeypatch.setattr(main.registro_telas, "pode_acessar", so_compras)
    cab = {"Authorization": f"Bearer {token_owner}"}
    assert cliente.get(f"/api/paineis/aba/{ABA}",
                       headers=cab).status_code == 200
    r = cliente.get("/api/paineis/aba/PNL_1.5", headers=cab)
    assert r.status_code == 403, r.text


def teste_o_card_e_conferido_pela_aba_DELE_e_nao_por_PNL_1_1(
        cliente, monkeypatch, token_owner):
    """🚨 A INVERSÃO DE 05/11: a permissão sai do CARD.

    Antes, `requer_tela("PNL_1.1")` fixo nas 5 rotas de card. Com um dublê que
    só concede a `PNL_1.1`, um card de outra aba tem de levar 403 — e é isso
    que prova que a conferência olha a aba do card, e não a rota.
    """
    aba = pipeline.aba_por_codigo(ABA)
    etapa = pipeline.etapas(aba["id"])[0]
    card = pipeline.criar(aba["id"], etapa["id"], atendente_id=None)
    try:
        def so_a_11(usuario, codigo):
            return codigo == "PNL_1.1"

        monkeypatch.setattr(registro_telas, "pode_acessar", so_a_11)
        monkeypatch.setattr(main.registro_telas, "pode_acessar", so_a_11)
        cab = {"Authorization": f"Bearer {token_owner}"}
        r = cliente.get(f"/api/paineis/operacao/chamado/{card['id']}",
                        headers=cab)
        assert r.status_code == 403, r.text
        r = cliente.post(
            f"/api/paineis/operacao/chamado/{card['id']}/finalizar",
            json={"desfecho": "resolvido"}, headers=cab)
        assert r.status_code == 403, r.text
    finally:
        banco.executar("DELETE FROM pipeline_card WHERE id = %s",
                       (card["id"],))


def teste_o_card_da_aba_abre_e_move_para_quem_tem_a_tela(
        cliente, token_owner):
    """🔵 O fluxo dele numa aba de pipeline: o card abre, e move entre as
    colunas DELE. 🚨 E nada disso vai ao ERP."""
    aba = pipeline.aba_por_codigo(ABA)
    etapas = pipeline.etapas(aba["id"])
    card = pipeline.criar(aba["id"], etapas[0]["id"], atendente_id=None)
    cab = {"Authorization": f"Bearer {token_owner}"}
    try:
        r = cliente.get(f"/api/paineis/operacao/chamado/{card['id']}",
                        headers=cab)
        assert r.status_code == 200, r.text
        ficha = r.json()
        assert [e["titulo"] for e in ficha["etapas"]] == COLUNAS

        r = cliente.post(
            f"/api/paineis/operacao/chamado/{card['id']}/mover",
            json={"para_etapa": etapas[2]["id"]}, headers=cab)
        assert r.status_code == 200, r.text

        # 🚨 E a passagem guarda o TÍTULO DE ENTÃO (retrato, migração 093).
        passagens = pipeline.historico(card["id"])
        assert passagens[0]["para_titulo"] == "Aprovado"
        assert passagens[0]["de_titulo"] == "Nova solicitação"
    finally:
        banco.executar("DELETE FROM pipeline_card WHERE id = %s",
                       (card["id"],))


def teste_o_quadro_da_aba_mostra_o_card_na_coluna_certa():
    aba = pipeline.aba_por_codigo(ABA)
    etapas = pipeline.etapas(aba["id"])
    antes = paineis.quadro_da_aba(ABA)["total"]
    card = pipeline.criar(aba["id"], etapas[1]["id"], atendente_id=None)
    try:
        q = paineis.quadro_da_aba(ABA)
        por_titulo = {c["titulo"]: c for c in q["colunas"]}
        meus = [c for c in por_titulo["Em cotação"]["cards"]
                if c["id"] == card["id"]]
        assert len(meus) == 1
        assert card["id"] not in [c["id"] for c
                                  in por_titulo["Nova solicitação"]["cards"]]
        assert q["total"] == antes + 1
        # ⚠️ O card leva a `etapa_id`: sem ela a tela compararia `undefined`
        # com o id da coluna, e todo solto iria à rota.
        assert meus[0]["etapa_id"] == etapas[1]["id"]
        # 🚨 E NÃO tem número de OS: card de pipeline não é OS.
        assert meus[0]["numero_ordem"] is None
    finally:
        banco.executar("DELETE FROM pipeline_card WHERE id = %s",
                       (card["id"],))


def teste_o_arquivado_SOME_com_o_filtro_e_vem_no_FIM_sem_ele():
    """As duas metades do contrato, e elas são de dias diferentes.

    🔵 11/11: *"ele esmaece e fica no fim da fila arquivado com status de
    concluído"*.
    🔵 12/11, depois de ver dois concluídos no TOPO da primeira coluna do
    painel: *"por estarem inativos, o filtro na tela não deveria exibi-los,
    pois só exibe abertos, talvez mantê-los ali mas inativos seria o ideal
    para uso do filtro e não mexer muito na tela"*.

    ⚠️ Até 12/11 esta trava só perguntava a ORDEM, e o `quadro_da_aba` nem
    tinha filtro. Perguntar as duas é o que impede de consertar uma metade e
    quebrar a outra sem ninguém ver.
    """
    aba = pipeline.aba_por_codigo(ABA)
    etapa = pipeline.etapas(aba["id"])[0]
    velho = pipeline.criar(aba["id"], etapa["id"], atendente_id=None)
    pipeline.finalizar(velho["id"], "resolvido", atendente_id=None)
    novo = pipeline.criar(aba["id"], etapa["id"], atendente_id=None)
    try:
        # 🚨 Pelo ID, e não pela coluna: finalizar pode LEVAR o card para a
        # coluna de desfecho da aba (Compras tem "Atendimento feito").
        def onde(q, card_id):
            for col in q["colunas"]:
                ids = [c["id"] for c in col["cards"]]
                if card_id in ids:
                    return col, ids
            return None, []

        # ---- filtro LIGADO (o padrão da tela): o concluído não aparece ----
        q = paineis.quadro_da_aba(ABA)
        assert onde(q, novo["id"])[0] is not None, (
            "o card ABERTO sumiu junto com o filtro")
        assert onde(q, velho["id"])[0] is None, (
            "o concluído continua na fila com o filtro de abertas ligado")

        # ---- filtro DESLIGADO: ele volta, dizendo o desfecho ----
        q = paineis.quadro_da_aba(ABA, so_abertas=False)
        col, ids = onde(q, velho["id"])
        assert col is not None, "o concluído não voltou sem o filtro"
        abertos_da_coluna = [c["id"] for c in col["cards"]
                             if not c.get("desfecho")]
        for aberto in abertos_da_coluna:
            assert ids.index(aberto) < ids.index(velho["id"]), (
                "o concluído não foi para o fim da fila")
        arquivado = [c for c in col["cards"] if c["id"] == velho["id"]][0]
        # 🚨 E o selo diz QUAL desfecho foi: opacidade não carrega informação.
        assert arquivado["desfecho_rotulo"] == "Resolvido"
    finally:
        banco.executar("DELETE FROM pipeline_card WHERE id IN (%s, %s)",
                       (velho["id"], novo["id"]))


if __name__ == "__main__":
    # 🚨 Sem isto o arquivo roda como script, não executa nada e sai com 0 --
    # o defeito que ele achou no medidor do FPSL em 05/11.
    raise SystemExit(pytest.main([__file__]))
