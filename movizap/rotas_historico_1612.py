"""Histórico de alterações das abas do Financeiro (16/12/2026). Só HTTP e só LEITURA; a regra mora em
`historico_painel.py`. 🚨 Prefixo próprio, e NÃO `/api/paineis/...`: lá mora o curinga `/api/paineis/{painel}`.
Incluído no `main.py` antes do curinga da SPA."""
from fastapi import APIRouter, Depends, HTTPException

from . import auth, historico_painel
from . import telas as registro_telas

router = APIRouter()


@router.get("/api/historico-do-painel/{codigo_tela}")
def historico(codigo_tela: str, usuario: dict = Depends(auth.get_usuario)):
    if codigo_tela not in historico_painel.ABAS:
        raise HTTPException(status_code=404, detail="Esta aba não tem histórico.")
    if not registro_telas.pode_acessar(usuario, codigo_tela):
        raise HTTPException(status_code=403, detail=f"Sem permissão para {codigo_tela}.")
    return historico_painel.do_painel(codigo_tela)


def _ids(texto: str | None) -> list[int]:
    if not (texto or "").strip():
        return []
    try:
        return [int(x) for x in texto.split(",") if x.strip()][:500]
    except ValueError:
        raise HTTPException(status_code=400, detail="Lista inválida: use números separados por vírgula.")


@router.get("/api/historico-do-painel/{codigo_tela}/card")
def historico_do_card(codigo_tela: str, artefatos: str | None = None, pedidos: str | None = None,
                      usuario: dict = Depends(auth.get_usuario)):
    """🆕 16/12: o histórico de UM card da aba do fechamento técnico (os serviços dele, ou os pedidos dele)."""
    if codigo_tela != "PNL_1.6":
        raise HTTPException(status_code=404, detail="Esta aba não tem histórico por card.")
    if not registro_telas.pode_acessar(usuario, codigo_tela):
        raise HTTPException(status_code=403, detail=f"Sem permissão para {codigo_tela}.")
    a, p = _ids(artefatos), _ids(pedidos)
    if not a and not p:
        raise HTTPException(status_code=400, detail="Diga os serviços ou os pedidos do card.")
    return historico_painel.do_card(a, p)
