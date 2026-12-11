"""Rotas novas do sprint de 10/12 — frente: Operação (preventivos do aviso, card que nasce na etapa, histórico de operação).

Incluído pelo `main.py` ANTES do curinga da SPA (ver o comentário lá). Cada
frente edita SÓ o seu módulo. Rota nova pede teste HTTP (rota antes do curinga,
401 sem login).
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import auth, disparo_etapa, nascimento_card, paineis, ponte_interno

router = APIRouter()


@router.get("/api/paineis/operacao/aviso-previsto")
def conferir_aviso_do_card(
        numero_os: int = Query(..., ge=1),
        cliente_telefone: str | None = Query(None, max_length=60),
        cliente_id: str | None = Query(None, max_length=40),
        cliente: str | None = Query(None, max_length=300),
        descricao: str | None = Query(None, max_length=5000),
        produto_descricao: str | None = Query(None, max_length=300),
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """🆕 10/12 (preventivo 5, dele): o aviso ao cliente vai falhar? Para o selo
    do card aberto, ANTES de mover. Não envia nada e não vai ao Harmonit: confere
    contra a ficha que a tela já leu (os campos vêm na consulta), com as mesmas
    regras do aviso de verdade.
    ⚠️ GET, e não POST: é LEITURA. Os testes do mover contam os POSTs da tela
    ("o mover manda UM pedido") — uma conferência não pode virar escrita lá."""
    ficha = {k: v for k, v in {
        "cliente_telefone": cliente_telefone, "cliente_id": cliente_id,
        "cliente": cliente, "descricao": descricao,
        "produto_descricao": produto_descricao}.items() if v is not None}
    return disparo_etapa.checar_aviso(numero_os, ficha)


@router.get("/api/paineis/operacao/etapas-com-termo")
def etapas_com_termo(usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """🆕 10/12 (preventivo 5): as etapas ligadas que EXIGEM o termo — o selo
    "sem termo" do quadro só aparece se houver alguma."""
    return {"etapas": disparo_etapa.etapas_que_exigem_termo(),
            "porque": ("A mensagem de algumas etapas usa o número do termo, que "
                       "vem da descrição da OS. Sem ele, o aviso ao cliente "
                       "dessas etapas não sai.")}


# ===========================================================================
# O CARD QUE NASCE NA ETAPA (10/12, D21 dele) — ver `nascimento_card`
# ===========================================================================

def _chave_da_ponte(request: Request) -> None:
    """🚨 Sem sessão: quem chama é o FPSL. A mesma chave `X-Ponte-Key` das
    outras rotas `/api/ponte-fpsl/*`, comparada em tempo constante."""
    if not ponte_interno.chave_vale(request.headers.get("x-ponte-key")):
        raise HTTPException(status_code=401, detail="chave da ponte ausente ou errada")


@router.get("/api/ponte-fpsl/etapa-inicial")
def ponte_etapa_inicial(request: Request):
    """O mapa tipo de OS (problema do Harmonit) -> etapa, para o FPSL criar a
    OS já na etapa. Tipo fora do mapa: `padrao`."""
    _chave_da_ponte(request)
    return {"mapa": nascimento_card.mapa_para_o_fpsl(),
            "padrao": nascimento_card.ETAPA_PADRAO}


class Nascimento(BaseModel):
    numero_os: int = Field(..., ge=1)
    situacao_id: int
    problema_id: int | None = None
    os_id: int | None = None


@router.post("/api/ponte-fpsl/nascimento")
def ponte_nascimento(corpo: Nascimento, request: Request):
    """O FPSL criou a OS. Registra o nascimento (uma vez por OS) e, se a etapa
    avisa, o aviso ao cliente sai 5 s depois. Responde na hora."""
    _chave_da_ponte(request)
    return nascimento_card.registrar(corpo.numero_os, corpo.situacao_id,
                                     corpo.problema_id, corpo.os_id)


@router.get("/api/config/etapa-inicial")
def ver_etapa_inicial(usuario: dict = Depends(auth.requer_tela("CFG_16.1"))):
    """Para Configurações › Disparos Operação: o mapa, as etapas possíveis e as
    regras do aviso ao nascer."""
    ligadas = set(nascimento_card._ligadas())
    return {"tipos": nascimento_card.mapa(),
            "etapas": [{"situacao_id": s, "nome": n, "avisa": s in ligadas}
                       for s, n in paineis.SITUACOES],
            "padrao": nascimento_card.ETAPA_PADRAO,
            "atraso_s": nascimento_card.ATRASO_S,
            "teto_por_minuto": nascimento_card.TETO_POR_MINUTO}


class EtapaInicial(BaseModel):
    situacao_id: int


@router.put("/api/config/etapa-inicial/{problema_id}")
def definir_etapa_inicial(problema_id: int, corpo: EtapaInicial,
                          usuario: dict = Depends(auth.requer_tela("CFG_16.1"))):
    return nascimento_card.definir(problema_id, corpo.situacao_id, usuario.get("id"))
