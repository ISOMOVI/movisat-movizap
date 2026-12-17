"""Rotas das Compras (15/12/2026). Só HTTP; a regra mora em `estoque_compras.py`.

Duas portas:
  · `/api/paineis/compras/card/<id>/compra` -- o botão "Registrar compra" do card
    na coluna Comprado. Permissão: a tela da ABA DO CARD (a régua das rotas do chamado).
  · `/api/estoque/compras...` -- a tela Estoque › Compras (EST_1.2).
Incluído no `main.py` antes do curinga da SPA.
"""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import auth, estoque_compras as compras, pipeline
from . import telas as registro_telas

router = APIRouter()
TELA = "EST_1.2"
DO_CARD = "/api/paineis/compras/card/{card_id}/compra"
BASE = "/api/estoque/compras"


class Recebimento(BaseModel):
    estado: str | None = None


class Anulacao(BaseModel):
    motivo: str = ""


def _exigir_aba_do_card(card_id: int, usuario: dict) -> None:
    """403 se quem pede não tem a tela da aba do card. Aba desconhecida é 403, não 404."""
    codigo = (pipeline.aba_do_card(card_id) or {}).get("codigo_tela")
    if not codigo or not registro_telas.pode_acessar(usuario, codigo):
        raise HTTPException(status_code=403, detail="Sem permissão para este card.")


def _traduzir(e: Exception):
    if isinstance(e, compras.Conflito):
        raise HTTPException(status_code=409, detail=str(e))
    if isinstance(e, compras.Recusa):
        raise HTTPException(status_code=400, detail=str(e))
    if isinstance(e, compras.FinanceiroForaDoAr):
        raise HTTPException(status_code=502, detail=str(e))
    raise e


@router.get(DO_CARD)
async def dados_para_registrar(card_id: int, usuario: dict = Depends(auth.get_usuario)):
    _exigir_aba_do_card(card_id, usuario)
    try:
        return await run_in_threadpool(compras.dados_do_card, card_id, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(DO_CARD, status_code=201)
async def registrar_compra(card_id: int,
                           descricao: str = Form(""), fornecedor: str = Form(""),
                           quantidade: str = Form(""), valor_total_centavos: str = Form(""),
                           data: str = Form(""), categoria: str = Form(""),
                           centro_custo: str = Form(""), forma_pagamento: str = Form(""),
                           item_id: str = Form(""),
                           comprovante: UploadFile | None = File(None),
                           usuario: dict = Depends(auth.get_usuario)):
    """Grava a compra do card (com o comprovante) e lança o gasto no Financeiro."""
    _exigir_aba_do_card(card_id, usuario)
    dados = await comprovante.read() if comprovante is not None else None
    campos = {"descricao": descricao, "fornecedor": fornecedor, "quantidade": quantidade,
              "valor_total_centavos": valor_total_centavos, "data": data, "categoria": categoria,
              "centro_custo": centro_custo, "forma_pagamento": forma_pagamento, "item_id": item_id}
    try:
        return await run_in_threadpool(
            compras.registrar, card_id, usuario, campos,
            comprovante.filename if comprovante is not None else None, dados,
            comprovante.content_type if comprovante is not None else None)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.get(BASE)
def listar(incluir_anuladas: bool = False, usuario: dict = Depends(auth.requer_tela(TELA))):
    from . import estoque_inventario as inv
    return {"compras": compras.listar(incluir_anuladas),
            "estados": [{"estado": e, "rotulo": r} for e, r, _ in inv.ESTADOS]}


# 🆕 16/12: "Nova compra" direto pelo Estoque. 🚨 ANTES da rota do número: `/nova` não é número,
# e depois dela viraria 422.
@router.get(BASE + "/nova")
async def dados_da_nova_compra(usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return await run_in_threadpool(compras.dados_para_nova, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE, status_code=201)
async def nova_compra(descricao: str = Form(""), fornecedor: str = Form(""),
                      quantidade: str = Form(""), valor_total_centavos: str = Form(""),
                      data: str = Form(""), categoria: str = Form(""),
                      centro_custo: str = Form(""), forma_pagamento: str = Form(""),
                      item_id: str = Form(""),
                      comprovante: UploadFile | None = File(None),
                      usuario: dict = Depends(auth.requer_tela(TELA))):
    """Grava a compra sem card (com o comprovante) e lança o gasto no Financeiro."""
    dados = await comprovante.read() if comprovante is not None else None
    campos = {"descricao": descricao, "fornecedor": fornecedor, "quantidade": quantidade,
              "valor_total_centavos": valor_total_centavos, "data": data, "categoria": categoria,
              "centro_custo": centro_custo, "forma_pagamento": forma_pagamento, "item_id": item_id}
    try:
        return await run_in_threadpool(
            compras.registrar, None, usuario, campos,
            comprovante.filename if comprovante is not None else None, dados,
            comprovante.content_type if comprovante is not None else None)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.get(BASE + "/{compra_id}")
def uma(compra_id: int, usuario: dict = Depends(auth.requer_tela(TELA))):
    c = compras.obter(compra_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Compra não encontrada.")
    return c


@router.get(BASE + "/{compra_id}/comprovante")
def baixar_comprovante(compra_id: int, usuario: dict = Depends(auth.requer_tela(TELA))):
    """🚨 A tela manda o ID, nunca o caminho: o caminho do disco não sai daqui."""
    a = compras.comprovante(compra_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Compra não encontrada.")
    return FileResponse(a["caminho"], media_type=a["mime"] or "application/octet-stream", filename=a["nome"])


@router.post(BASE + "/{compra_id}/receber")
async def receber(compra_id: int, corpo: Recebimento, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return await run_in_threadpool(compras.receber, compra_id, corpo.estado, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE + "/{compra_id}/gasto")
async def tentar_o_gasto_de_novo(compra_id: int, usuario: dict = Depends(auth.get_usuario)):
    """Vale para quem tem a tela Compras do Estoque OU a tela da aba do card da compra."""
    c = compras.obter(compra_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Compra não encontrada.")
    if not registro_telas.pode_acessar(usuario, TELA):
        if not c["card_id"]:
            raise HTTPException(status_code=403, detail=f"Sem permissão para {TELA}.")
        _exigir_aba_do_card(c["card_id"], usuario)
    try:
        return await run_in_threadpool(compras.tentar_gasto, compra_id, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)


@router.post(BASE + "/{compra_id}/anular")
async def anular(compra_id: int, corpo: Anulacao, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return await run_in_threadpool(compras.anular, compra_id, corpo.motivo, usuario)
    except Exception as e:  # noqa: BLE001
        _traduzir(e)
