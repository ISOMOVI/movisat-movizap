"""🆕 18/12 — o PERFIL DE CORES da pessoa (Minha conta).

Rotas SÓ desta frente. Incluído no `main.py` antes do curinga da SPA. A conta
mora em `movizap/cores.py`; a gravação em `movizap/preferencia.py`.

Sem `requer_tela`: é a pessoa mexendo nela mesma, como a escala da fonte e a
aparência. ⚠️ SEM a trava "com tema aplicado as cores não mudam": ele a trocou
em 18/12 (*"permitindo a troca de cor"*). A rota antiga `PUT /api/eu/aparencia`
(fundo + letra de 09/12) continua no `main.py`, com a trava, mas a Minha conta
não a usa mais.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth, cores, preferencia

router = APIRouter()


def _eu(usuario: dict) -> int:
    # ⚠️ Import tardio: o `main` inclui este router, então no topo seria ciclo.
    from . import main
    return main._meu_atendente(usuario)


class EscolhaDeCores(BaseModel):
    menu: str = Field(max_length=9)
    destaque: str = Field(max_length=9)
    acabamento: str = Field(max_length=12)


class MeuPerfilDeCores(BaseModel):
    """`cores` nulo = o perfil Movisat (o painel de sempre)."""
    cores: EscolhaDeCores | None = None
    fonte: str = Field(max_length=20)


@router.get("/api/eu/cores")
def meu_perfil_de_cores(usuario: dict = Depends(auth.get_usuario)):
    eu = _eu(usuario)
    ap = preferencia.aparencia(eu)
    calculado = cores.calcular(ap["cores"]) if ap["cores"] else None
    return {"aparencia": ap, "linhas": (calculado or {}).get("linhas", [])}


@router.put("/api/eu/cores")
def definir_meu_perfil_de_cores(dados: MeuPerfilDeCores,
                                usuario: dict = Depends(auth.get_usuario)):
    eu = _eu(usuario)
    escolha = dados.cores.model_dump() if dados.cores else None
    r = preferencia.definir_cores(eu, escolha, dados.fonte)
    if not r["ok"]:
        raise HTTPException(status_code=422, detail=r["motivo"])
    return r
