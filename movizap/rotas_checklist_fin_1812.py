"""Checklist por tipo de card do Financeiro (18/12) -- rotas SÓ desta frente.

Incluído no `main.py` antes do curinga da SPA, como as outras `rotas_*`.
A regra mora em `movizap/checklist_financeiro.py`.

⚠️ Duas permissões, como o checklist da Operação: marcar e escolher o tipo é de
quem tem o painel Financeiro (`PNL_1.4`); mudar a LISTA muda o card de todo
mundo, então é da aba Checklist de Cards (`CFG_17.1`).
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth, checklist_financeiro as cf
from .operacao import DadoInvalido

router = APIRouter()
PAINEL = auth.requer_tela("PNL_1.4")
CONFIG = auth.requer_tela("CFG_17.1")


def _ou_422(funcao, *args):
    try:
        return funcao(*args)
    except DadoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))


class Marca(BaseModel):
    feito: bool | None = None
    valor: str | None = Field(default=None, max_length=4000)


class TipoDoCard(BaseModel):
    tipo_chave: str | None = None


class Tipo(BaseModel):
    titulo: str = Field(..., max_length=200)
    palavras: list[str] = Field(default_factory=list, max_length=60)
    problemas: list[int] = Field(default_factory=list, max_length=60)
    nota: str | None = Field(default=None, max_length=1000)
    ativo: bool = True


class ItemNovo(BaseModel):
    tipo_chave: str
    texto: str = Field(..., max_length=300)
    forma: str = "marcar"
    opcoes: list[str] = Field(default_factory=list, max_length=30)


class Item(BaseModel):
    texto: str = Field(..., max_length=300)
    opcoes: list[str] = Field(default_factory=list, max_length=30)
    ordem: int | None = None
    ativo: bool = True


@router.get("/api/paineis/financeiro/card/{card_id}/checklist")
def checklist_do_card(card_id: int, usuario: dict = Depends(PAINEL)):
    return _ou_422(cf.checklist_do_card, card_id)


@router.post("/api/paineis/financeiro/card/{card_id}/checklist/item/{item_id}")
def marcar_item(card_id: int, item_id: int, dados: Marca,
                usuario: dict = Depends(PAINEL)):
    return _ou_422(cf.marcar, card_id, item_id, dados.feito, dados.valor,
                   usuario.get("id"))


@router.post("/api/paineis/financeiro/card/{card_id}/checklist/tipo")
def escolher_tipo(card_id: int, dados: TipoDoCard,
                  usuario: dict = Depends(PAINEL)):
    return _ou_422(cf.escolher_tipo, card_id, dados.tipo_chave,
                   usuario.get("id"))


@router.get("/api/config/checklist-financeiro")
def ver_config(usuario: dict = Depends(CONFIG)):
    return cf.config()


@router.put("/api/config/checklist-financeiro/tipo/{chave}")
def salvar_tipo(chave: str, dados: Tipo, usuario: dict = Depends(CONFIG)):
    return _ou_422(cf.salvar_tipo, chave, dados.titulo, dados.palavras,
                   dados.problemas, dados.nota, dados.ativo)


@router.post("/api/config/checklist-financeiro/item", status_code=201)
def criar_item(dados: ItemNovo, usuario: dict = Depends(CONFIG)):
    return _ou_422(cf.criar_item, dados.tipo_chave, dados.texto, dados.forma,
                   dados.opcoes)


@router.put("/api/config/checklist-financeiro/item/{item_id}")
def salvar_item(item_id: int, dados: Item, usuario: dict = Depends(CONFIG)):
    return _ou_422(cf.salvar_item, item_id, dados.texto, dados.opcoes,
                   dados.ordem, dados.ativo)
