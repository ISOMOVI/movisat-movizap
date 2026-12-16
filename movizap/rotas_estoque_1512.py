"""Rotas do Inventário do estoque (15/12/2026). Só HTTP; a regra mora em
`estoque_inventario.py`. Tela EST_1.3. Incluído no `main.py` antes do curinga
da SPA.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import auth, estoque_inventario as inv

router = APIRouter()
TELA = "EST_1.3"
BASE = "/api/estoque/inventario"


class Item(BaseModel):
    nome: str | None = None
    unidade: str | None = None
    subgrupo_id: int | None = None
    controle: str | None = None
    minimo: int | None = None
    ativo: bool | None = None


class Ponto(BaseModel):
    ponto: str


class LinhaContada(BaseModel):
    item_id: int
    contado: int


class Contagem(BaseModel):
    estado: str
    motivo: str = ""
    itens: list[LinhaContada] = []


class Cadastro(BaseModel):
    nome: str | None = None
    controle: str | None = None
    tipo_id: int | None = None
    grupo_id: int | None = None
    ativo: bool | None = None


def _dados(corpo: BaseModel) -> dict:
    return {k: v for k, v in corpo.model_dump().items() if v is not None}


def _recusa(e: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(e))


@router.get(BASE)
def inventario(usuario: dict = Depends(auth.requer_tela(TELA))):
    return inv.tudo()


@router.get(BASE + "/movimentos")
def movimentos(busca: str | None = None, origem: str | None = None,
               usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return {"movimentos": inv.movimentos(busca, origem)}
    except inv.Recusa as e:
        raise _recusa(e) from None


@router.get(BASE + "/item/{item_id}")
def um_item(item_id: int, usuario: dict = Depends(auth.requer_tela(TELA))):
    item = inv.obter(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item não encontrado.")
    return item


@router.post(BASE + "/item", status_code=201)
def criar_item(corpo: Item, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return inv.criar_item(_dados(corpo), usuario.get("id"))
    except (inv.Recusa, inv.catalogo.ItemInvalido) as e:
        raise _recusa(e) from None


@router.put(BASE + "/item/{item_id}")
def atualizar_item(item_id: int, corpo: Item, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        item = inv.atualizar_item(item_id, _dados(corpo), usuario.get("id"))
    except (inv.Recusa, inv.catalogo.ItemInvalido) as e:
        raise _recusa(e) from None
    if item is None:
        raise HTTPException(status_code=404, detail="Item não encontrado.")
    return item


@router.post(BASE + "/item/{item_id}/resolver")
def resolver(item_id: int, corpo: Ponto, usuario: dict = Depends(auth.requer_tela(TELA))):
    item = inv.resolver(item_id, corpo.ponto, usuario.get("id"))
    if item is None:
        raise HTTPException(status_code=404, detail="Item não encontrado.")
    return item


@router.post(BASE + "/contagem", status_code=201)
def contar(corpo: Contagem, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return inv.contar(corpo.model_dump(), usuario.get("id"))
    except inv.Recusa as e:
        raise _recusa(e) from None


@router.post(BASE + "/cadastro/{qual}", status_code=201)
def criar_cadastro(qual: str, corpo: Cadastro, usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        return inv.criar_cadastro(qual, _dados(corpo))
    except inv.Recusa as e:
        raise _recusa(e) from None


@router.put(BASE + "/cadastro/{qual}/{cadastro_id}")
def atualizar_cadastro(qual: str, cadastro_id: int, corpo: Cadastro,
                       usuario: dict = Depends(auth.requer_tela(TELA))):
    try:
        r = inv.atualizar_cadastro(qual, cadastro_id, _dados(corpo))
    except inv.Recusa as e:
        raise _recusa(e) from None
    if r is None:
        raise HTTPException(status_code=404, detail="Não encontrado.")
    return r
