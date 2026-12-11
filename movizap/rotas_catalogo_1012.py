"""C3 — o catálogo de produtos e serviços (mockup 4), fase 1 (10/12).

Rotas SÓ desta frente. Incluído no `main.py` antes do curinga da SPA. A
regra mora em `catalogo.py`; aqui só HTTP. Tela CAD_3.5 (nasce `owner` e entra
na página "Cadastro" da CFG_15.1).
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import auth, catalogo

router = APIRouter()

TELA = "CAD_3.5"


class ItemDoCatalogo(BaseModel):
    nome: str | None = None
    tipo: str | None = None
    cobranca: str | None = None
    unidade: str | None = None
    preco_centavos: int | None = None
    valor_patrimonial_centavos: int | None = None
    harmonit_id: int | None = None
    harmonit_tipo: str | None = None
    ativo: bool | None = None


def _recusa(e: catalogo.ItemInvalido) -> HTTPException:
    return HTTPException(status_code=400, detail=str(e))


@router.get("/api/catalogo")
def listar_catalogo(tipo: str | None = None, cobranca: str | None = None,
                    busca: str | None = None, incluir_inativos: bool = False,
                    usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        itens = catalogo.listar(tipo, cobranca, busca, incluir_inativos)
    except catalogo.ItemInvalido as e:
        raise _recusa(e) from None
    return {"itens": itens}


@router.post("/api/catalogo", status_code=201)
def criar_item(corpo: ItemDoCatalogo,
               usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return catalogo.criar(corpo.model_dump(), usuario.get("id"))
    except catalogo.ItemInvalido as e:
        raise _recusa(e) from None


@router.put("/api/catalogo/{item_id}")
def atualizar_item(item_id: int, corpo: ItemDoCatalogo,
                   usuario: dict = Depends(auth.requer_tela(TELA))):
    dados = corpo.model_dump()
    if dados.get("ativo") is None:
        dados.pop("ativo")
    try:
        item = catalogo.atualizar(item_id, dados, usuario.get("id"))
    except catalogo.ItemInvalido as e:
        raise _recusa(e) from None
    if item is None:
        raise HTTPException(status_code=404, detail="Item não encontrado.")
    return item
