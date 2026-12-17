"""Rotas do Estoque › Resumo, Base tecnológica e Relatórios na base nova (16/12/2026).
Só HTTP e só LEITURA; a conta mora em `estoque_base.py`. Telas EST_1.1, EST_1.4 e EST_1.5.
Incluído no `main.py` antes do curinga da SPA.
"""
from fastapi import APIRouter, Depends, HTTPException

from . import auth, estoque_base as eb
from . import telas as registro_telas

router = APIRouter()
BASE = "/api/estoque"


def _ler(fn, *args):
    try:
        return fn(*args)
    except eb.BaseIndisponivel as e:
        raise HTTPException(status_code=502, detail=f"Não deu para ler: {e}.")


@router.get(BASE + "/resumo")
def resumo(usuario: dict = Depends(auth.requer_tela("EST_1.1"))):
    return _ler(eb.resumo)


@router.get(BASE + "/base")
def base(tipo: str = "rastreador", usuario: dict = Depends(auth.get_usuario)):
    # A lista por série serve a Base tecnológica e a ficha dos Relatórios: vale quem tem UMA das duas.
    if not any(registro_telas.pode_acessar(usuario, t) for t in ("EST_1.4", "EST_1.5")):
        raise HTTPException(status_code=403, detail="Sem permissão para esta tela.")
    if tipo not in ("rastreador", "chip"):
        raise HTTPException(status_code=400, detail="Tipo desconhecido.")
    return _ler(eb.base, tipo)


@router.get(BASE + "/relatorios")
def relatorios(usuario: dict = Depends(auth.requer_tela("EST_1.5"))):
    return _ler(eb.relatorios)
