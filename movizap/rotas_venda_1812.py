"""VENDA DE EQUIPAMENTO (18/12) — as rotas do "Venda lançada" e do "Gerar Venda".

Rotas SÓ desta frente. Incluído no `main.py` antes do curinga da SPA.
A regra mora em `movizap/venda_equipamento.py`; aqui só a porta (permissão da
aba do CARD, como as rotas vizinhas do chamado) e a tradução de erro.
"""
import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import auth, pipeline, venda_equipamento
from . import telas as registro_telas
from .operacao import DadoInvalido

router = APIRouter()
BASE_VENDA = "/api/paineis/operacao/chamado/{card_id}/gerar-venda"


def _exigir_aba_do_card(card_id: int, usuario: dict) -> None:
    codigo = (pipeline.aba_do_card(card_id) or {}).get("codigo_tela")
    if not codigo or not registro_telas.pode_acessar(usuario, codigo):
        raise HTTPException(status_code=403, detail="Sem permissão para este card.")


def _traduzir(e: Exception):
    if isinstance(e, DadoInvalido):
        raise HTTPException(status_code=422, detail=str(e))
    if isinstance(e, httpx.TimeoutException):
        raise HTTPException(status_code=504, detail="O FPSL não respondeu no tempo.")
    if isinstance(e, httpx.HTTPError):
        raise HTTPException(status_code=502, detail="Não foi possível falar com o FPSL.")
    raise e


@router.post("/api/paineis/contratual/chamado/{card_id}/venda-lancada", status_code=201)
async def venda_lancada(card_id: int, arquivo: UploadFile = File(...),
                        usuario: dict = Depends(auth.get_usuario)):
    """O PDF da venda entra, o card do Contratual finaliza e nasce o chamado."""
    _exigir_aba_do_card(card_id, usuario)
    dados = await arquivo.read()
    try:
        return await run_in_threadpool(
            venda_equipamento.venda_lancada, card_id, arquivo.filename or "",
            dados, arquivo.content_type, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


class EscolhaDaVenda(BaseModel):
    cliente_id: int
    produto_servico_id: int
    numero: str
    item: dict = {}


@router.get(BASE_VENDA)
async def ler_venda(card_id: int, usuario: dict = Depends(auth.get_usuario)):
    """Passos 1 e 2: o FPSL lê o PDF e confere o cliente. Não escreve."""
    _exigir_aba_do_card(card_id, usuario)
    try:
        return await run_in_threadpool(venda_equipamento.ler, card_id, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE_VENDA + "/previa")
async def previa_da_venda(card_id: int, dados: EscolhaDaVenda,
                          usuario: dict = Depends(auth.get_usuario)):
    """Passo 3 sem gravar: a prévia do FPSL."""
    _exigir_aba_do_card(card_id, usuario)
    try:
        return await run_in_threadpool(venda_equipamento.previa, card_id, usuario,
                                       dados.model_dump())
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE_VENDA + "/gerar")
async def gerar_venda(card_id: int, dados: EscolhaDaVenda,
                      usuario: dict = Depends(auth.get_usuario)):
    """Passos 3 e 4: grava a OS no FPSL e abre o card do Financeiro. ESCREVE."""
    _exigir_aba_do_card(card_id, usuario)
    try:
        return await run_in_threadpool(venda_equipamento.gerar, card_id, usuario,
                                       dados.model_dump())
    except Exception as e:  # noqa: BLE001
        _traduzir(e)
