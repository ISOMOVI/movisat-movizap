"""F14 — Finalizar do chamado com "Gerar OS" (3 manutenções do FPSL) (10/12).

Rotas SÓ desta frente. Incluído no `main.py` antes do curinga da SPA.
A regra está em `movizap/chamado_gera_os.py`; aqui só a porta (permissão da aba do
CARD, como as rotas vizinhas do chamado) e a tradução de erro.
"""
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from . import auth, chamado_gera_os as chamado_os, pipeline
from . import telas as registro_telas

router = APIRouter()
BASE = "/api/paineis/operacao/chamado/{card_id}/gerar-os"


def _exigir_aba_do_card(card_id: int, usuario: dict) -> None:
    """403 se quem pede não tem a tela da aba do card (o mesmo `_exigir_aba`
    das rotas do chamado). Aba desconhecida é 403, não 404."""
    codigo = (pipeline.aba_do_card(card_id) or {}).get("codigo_tela")
    if not codigo or not registro_telas.pode_acessar(usuario, codigo):
        raise HTTPException(status_code=403, detail="Sem permissão para este card.")


def _traduzir(e: Exception):
    if isinstance(e, chamado_os.Fechado):
        raise HTTPException(status_code=404, detail="Caminho fora da geração de OS do chamado.")
    if isinstance(e, chamado_os.Recusado):
        raise HTTPException(status_code=422, detail=str(e))
    if isinstance(e, httpx.TimeoutException):
        raise HTTPException(status_code=504, detail="O FPSL não respondeu no tempo.")
    if isinstance(e, httpx.HTTPError):
        raise HTTPException(status_code=502, detail="Não foi possível falar com o FPSL.")
    raise e


@router.get(BASE)
async def dados_para_gerar_os(card_id: int, usuario: dict = Depends(auth.get_usuario)):
    """O que o chamado já sabe, convertido para as etapas do FPSL."""
    _exigir_aba_do_card(card_id, usuario)
    try:
        return await run_in_threadpool(chamado_os.dados_do_chamado, card_id)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE + "/gerar")
async def gerar_os_do_chamado(card_id: int, request: Request,
                              usuario: dict = Depends(auth.get_usuario)):
    """Gera no FPSL (MESMA rota e mesmas travas da tela Operações) e, se a OS
    nasceu, finaliza o chamado como "Virou OS"."""
    _exigir_aba_do_card(card_id, usuario)
    corpo = await request.body()
    try:
        status, d = await run_in_threadpool(chamado_os.gerar, card_id, usuario, corpo)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)
    return JSONResponse(d, status_code=status)


@router.api_route(BASE + "/fpsl/{sub:path}", methods=["GET", "POST"])
async def etapas_do_fpsl(card_id: int, sub: str, request: Request,
                         usuario: dict = Depends(auth.get_usuario)):
    """As etapas 1 a 4 da tela Operações do FPSL, pela LISTA FECHADA."""
    _exigir_aba_do_card(card_id, usuario)
    corpo = await request.body()
    try:
        await run_in_threadpool(chamado_os.card_da_operacao, card_id)
        status, r = await run_in_threadpool(
            chamado_os.repassar, usuario, request.method, sub, request.url.query,
            corpo, request.headers.get("content-type"))
    except Exception as e:  # noqa: BLE001
        _traduzir(e)
    if isinstance(r, dict):
        return JSONResponse(r, status_code=status)
    return Response(content=r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type"))
