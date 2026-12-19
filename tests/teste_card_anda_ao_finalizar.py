# -*- coding: utf-8 -*-
r"""O CARD FINALIZADO ANDA PARA A COLUNA FINAL — 02/12/2026.

🔵 Ele, 02/12: *"Os painéis de compras, financeiro e contratual, devem ter
aquelas duas colunas finais de 'Atendimento realizado' e 'Não atendido', igual
ao do OP ... Os cards estão só desaparecendo após o finalizar, devem vir para
cá, como no Operacional"*.

🔴 **E EU HAVIA RETIDO ISTO**, alegando que nome de coluna e desfecho novo eram
decisão dele. Ele deu a instrução **e os nomes** na mesma frase: *"foi por
deliberação sua, pois eu pedi elas sim!"*. Fica escrito porque a trava guarda
uma decisão dele, não um gosto meu.

🚨 **AS CINCO REGRAS QUE ESTE ARQUIVO PRENDE:**

1. **ANDA**: finalizado no meio da fila vai para a coluna final do desfecho.
2. 🚨 **MOVE ANTES DE MARCAR.** O `mover` recusa card com desfecho (*"arquivado
   não se move"*, 11/11). Marcar primeiro deixaria o card **parado com
   desfecho** — exatamente o defeito que ele achou.
3. 🔴 **ANDA TAMBÉM QUEM JÁ ESTAVA NUMA COLUNA FINAL** — e esta regra é o
   oposto da que eu escrevi primeiro. Ele corrigiu: *"Os itens finalizados, não
   devem ficar esmaecidos na própria coluna, devem ir para atendimento
   finalizado ou não atendido - em financeiro, contratual e compras"*. O
   *"como terminou"* mora no `desfecho`, no selo e na `pipeline_passagem`.
4. ⚠️ **ABA SEM A COLUNA NÃO ESTOURA.** Treinamentos e Pós-venda não têm o par;
   o desfecho é gravado igual e o card fica onde está.
5. **REABRIR DESANDA**, lendo de onde ele veio na `pipeline_passagem` — senão o
   card volta a aberto **dentro da coluna de concluído**.

⚠️ Escreve em produção e apaga o que criou.

Roda:  venv/bin/python -m pytest tests/teste_card_anda_ao_finalizar.py
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

pytest.importorskip("psycopg")

from movizap import banco, pipeline  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    yield


def _apagar(cid):
    banco.executar("DELETE FROM pipeline_passagem WHERE card_id = %s", (cid,))
    banco.executar("DELETE FROM pipeline_card WHERE id = %s", (cid,))


@pytest.fixture
def card_em(request):
    """Um card numa etapa escolhida pelo título, na aba pedida."""
    criados = []

    def fazer(codigo_tela, titulo_da_etapa):
        aba = pipeline.aba_por_codigo(codigo_tela)
        etapa = [e for e in pipeline.etapas(aba["id"])
                 if e["titulo"] == titulo_da_etapa]
        if not etapa:
            pytest.skip("a aba %s nao tem a coluna %r"
                        % (codigo_tela, titulo_da_etapa))
        c = pipeline.criar(aba["id"], etapa[0]["id"], atendente_id=None)
        criados.append(c["id"])
        return c
    yield fazer
    for cid in criados:
        _apagar(cid)


def _onde(cid):
    return banco.um(
        """SELECT e.titulo, e.final, c.desfecho FROM pipeline_card c
             JOIN pipeline_etapa e ON e.id = c.etapa_id WHERE c.id = %s""",
        (cid,))


# ============================================================================
# 1 — O TERCEIRO DESFECHO EXISTE, nos dois lados
# ============================================================================
def test_sao_tres_desfechos_e_nao_atendido_e_um_deles():
    assert set(pipeline.DESFECHOS) == {"resolvido", "virou_os", "nao_atendido"}
    assert pipeline.DESFECHOS["nao_atendido"] == "Não atendido"


def test_o_banco_aceita_o_terceiro():
    """🚨 O `CHECK` é o outro lado: sem a migração 125 o `UPDATE` é recusado, e
    o teste acima ficaria verde com o gesto quebrado em produção."""
    linha = banco.um("""SELECT pg_get_constraintdef(oid) d FROM pg_constraint
                         WHERE conrelid = 'pipeline_card'::regclass
                           AND conname = 'pipeline_card_desfecho_conhecido'""")
    assert linha and "nao_atendido" in linha["d"], linha


def test_as_duas_colunas_existem_nos_TRES_paineis():
    """🔵 *"compras, financeiro e contratual"* — os três, nominalmente.

    ⚠️ Lista nominal e não varredura: `for aba in todas` acharia Treinamentos e
    Pós-venda e passaria a exigir delas o que ele não pediu.
    """
    # 🆕 18/12 (migração 163): Compras virou aba do Financeiro, e "por
    # painel" juntaria as finais das abas. A lista nominal passa a ser POR ABA:
    # Compras (PNL_1.7), Financeiro (PNL_1.4) e Contratual (PNL_1.5).
    for painel in ("PNL_1.7", "PNL_1.4", "PNL_1.5"):
        titulos = {r["titulo"] for r in banco.varios(
            """SELECT e.titulo FROM pipeline_etapa e
                 JOIN painel_aba a ON a.id = e.aba_id
                WHERE a.codigo_tela = %s AND e.ativo AND e.final""", (painel,))}
        faltam = {"Atendimento feito", "Não atendido"} - titulos
        assert not faltam, "%s nao tem %r (tem %r)" % (painel, faltam, titulos)


def test_o_contratual_nao_perdeu_as_colunas_PROPRIAS():
    """⚠️ As duas genéricas ENTRARAM AO LADO, não no lugar.

    *Assinado*, *Não assinado* e *Desistiu de cancelar* são o vocabulário
    daquele setor; ele não pediu troca, e tirar coluna move card de lugar.
    """
    titulos = {r["titulo"] for r in banco.varios(
        """SELECT e.titulo FROM pipeline_etapa e
             JOIN painel_aba a ON a.id = e.aba_id
            WHERE a.painel = 'contratual' AND e.ativo""")}
    for t in ("Assinado", "Não assinado", "Desistiu de cancelar"):
        assert t in titulos, t


# ============================================================================
# 2 — O CARD ANDA
# ============================================================================
def test_resolvido_leva_para_atendimento_feito(card_em):
    c = card_em("PNL_1.4", "Nova solicitação")
    r = pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
    assert r["andou_para"]["titulo"] == "Atendimento feito"
    d = _onde(c["id"])
    assert d["titulo"] == "Atendimento feito" and d["final"] is True
    assert d["desfecho"] == "resolvido"


def test_nao_atendido_leva_para_nao_atendido(card_em):
    c = card_em("PNL_1.4", "Nova solicitação")
    r = pipeline.finalizar(c["id"], "nao_atendido", atendente_id=None)
    assert r["andou_para"]["titulo"] == "Não atendido"
    assert _onde(c["id"])["titulo"] == "Não atendido"


def test_virou_os_tambem_e_ATENDIDO(card_em):
    """🚨 Os dois primeiros vão para a MESMA coluna, e é proposital.

    *"Virou OS"* **foi atendido** — virou ordem de serviço. O que distingue os
    dois continua no `desfecho` e no selo; a coluna responde outra pergunta,
    que é *"foi atendido ou não?"*.
    """
    c = card_em("PNL_1.4", "Nova solicitação")
    pipeline.finalizar(c["id"], "virou_os", atendente_id=None)
    d = _onde(c["id"])
    assert d["titulo"] == "Atendimento feito"
    assert d["desfecho"] == "virou_os"


def test_o_card_anda_no_compras_e_no_contratual(card_em):
    """🔵 Os três painéis, e não só o que já tinha o par."""
    a = card_em("PNL_1.7", "Em cotação")
    pipeline.finalizar(a["id"], "nao_atendido", atendente_id=None)
    assert _onde(a["id"])["titulo"] == "Não atendido"

    b = card_em("PNL_1.5", "Aguardando assinatura")
    pipeline.finalizar(b["id"], "resolvido", atendente_id=None)
    assert _onde(b["id"])["titulo"] == "Atendimento feito"


# ============================================================================
# 3 — QUEM NÃO ANDA
# ============================================================================
def test_quem_ja_esta_numa_coluna_final_ANDA_TAMBEM(card_em):
    """🔴 **ESTA TRAVA TROCOU DE LADO EM 02/12, por correção dele.**

    A primeira versão exigia o contrário — *Assinado* é conclusão com nome
    próprio, e eu argumentei que mover de lá "apagaria **como** terminou".
    Ele derrubou: *"Os itens finalizados, não devem ficar esmaecidos na própria
    coluna, devem ir para atendimento finalizado ou não atendido - em
    financeiro, contratual e compras"*. Era exatamente o card esmaecido dentro
    de *Assinado* que ele não quer.

    ⚠️ **E o "como terminou" não se perde:** fica no `desfecho`, no selo da tela
    e na `pipeline_passagem` — que é o que o caso do histórico mede.
    """
    c = card_em("PNL_1.5", "Assinado")
    r = pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
    assert r["andou_para"]["titulo"] == "Atendimento feito"
    d = _onde(c["id"])
    assert d["titulo"] == "Atendimento feito"
    assert d["desfecho"] == "resolvido"
    # 🚨 A procedência fica registrada: de ONDE ele saiu é o que diz que o
    # contrato foi assinado antes de terminar.
    passos = [(p["de_titulo"], p["para_titulo"]) for p in banco.varios(
        """SELECT de_titulo, para_titulo FROM pipeline_passagem
            WHERE card_id = %s ORDER BY em, id""", (c["id"],))]
    assert ("Assinado", "Atendimento feito") in passos


def test_aba_sem_a_coluna_grava_o_desfecho_e_nao_estoura(card_em):
    """⚠️ Regra 4: aba sem o par "Atendimento feito"/"Não atendido" finaliza
    sem falhar, e o card fica onde estava.

    🔵 15/12: o exemplo era a aba Treinamentos do Pós-venda, eliminada por ele
    (migração 154). Hoje toda aba de verdade tem o par, então a aba sem ele é
    criada aqui, DESLIGADA (não aparece em tela nenhuma), e apagada no fim.
    """
    aba = banco.um(
        """INSERT INTO painel_aba (painel, codigo_tela, titulo, ordem, ativo)
           VALUES ('compras', 'zz-SEM-PAR', 'zz sem par', 99, false)
           RETURNING id""")
    cid = None
    try:
        banco.executar(
            """INSERT INTO pipeline_etapa (aba_id, titulo, ordem)
               VALUES (%s, 'zz etapa sem par', 0)""", (aba["id"],))
        c = card_em("zz-SEM-PAR", "zz etapa sem par")
        cid = c["id"]
        r = pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
        assert r["andou_para"] is None
        d = _onde(c["id"])
        assert d["titulo"] == "zz etapa sem par"
        assert d["desfecho"] == "resolvido"
    finally:
        if cid:
            _apagar(cid)
        banco.executar("DELETE FROM painel_aba WHERE id = %s", (aba["id"],))


def test_finalizar_duas_vezes_continua_recusado(card_em):
    """⚠️ A regra de 11/11 não foi afrouxada para o card poder andar."""
    c = card_em("PNL_1.4", "Nova solicitação")
    pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
    with pytest.raises(DadoInvalido):
        pipeline.finalizar(c["id"], "resolvido", atendente_id=None)


# ============================================================================
# 4 — REABRIR DESANDA
# ============================================================================
def test_reabrir_devolve_o_card_para_onde_ele_estava(card_em):
    """🚨 Regra 5, e era a pergunta que estava na lista dele.

    Sem desandar, reabrir deixaria o card **aberto dentro da coluna de
    concluído** — e a resposta sai do dado (`pipeline_passagem`), não de palpite.
    """
    c = card_em("PNL_1.4", "Aguardando Datascope + Oficina")
    pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
    assert _onde(c["id"])["titulo"] == "Atendimento feito"

    r = pipeline.reabrir(c["id"], atendente_id=None)
    assert r["voltou_para"]["titulo"] == "Aguardando Datascope + Oficina"
    d = _onde(c["id"])
    assert d["titulo"] == "Aguardando Datascope + Oficina"
    assert d["desfecho"] is None


def test_reabrir_devolve_mesmo_para_coluna_FINAL(card_em):
    """🔴 **TAMBÉM TROCOU DE LADO EM 02/12**, pela mesma correção dele.

    Desde que a exceção caiu, o card finalizado em *Assinado* **anda** — logo
    reabrir tem de devolvê-lo para *Assinado*, que é de onde ele saiu. A versão
    anterior desta trava afirmava que não havia passo para desandar.

    🚨 E a volta sai do DADO (`pipeline_passagem`), não de um palpite sobre
    qual coluna "faz sentido".
    """
    c = card_em("PNL_1.5", "Assinado")
    pipeline.finalizar(c["id"], "resolvido", atendente_id=None)
    assert _onde(c["id"])["titulo"] == "Atendimento feito"
    r = pipeline.reabrir(c["id"], atendente_id=None)
    assert r["voltou_para"]["titulo"] == "Assinado"
    d = _onde(c["id"])
    assert d["titulo"] == "Assinado"
    assert d["desfecho"] is None


def test_o_historico_guarda_as_duas_passagens(card_em):
    """⚠️ Ida e volta FICAM no histórico: é o que aconteceu.

    A `reabrir` nunca apagou passagem (regra de 11/11), e andar/desandar não
    abre exceção — senão o card contaria uma história mais limpa que a real.
    """
    c = card_em("PNL_1.4", "Em tratativa")
    pipeline.finalizar(c["id"], "nao_atendido", atendente_id=None)
    pipeline.reabrir(c["id"], atendente_id=None)
    passos = [(p["de_titulo"], p["para_titulo"]) for p in banco.varios(
        """SELECT de_titulo, para_titulo FROM pipeline_passagem
            WHERE card_id = %s ORDER BY em, id""", (c["id"],))]
    assert ("Em tratativa", "Não atendido") in passos
    assert ("Não atendido", "Em tratativa") in passos
