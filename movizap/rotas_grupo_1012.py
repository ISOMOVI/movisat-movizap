"""F13 — mover cards em GRUPO (filtro por termo ou cliente), uma mensagem só para o grupo (10/12).

Rotas SÓ desta frente. Incluído no `main.py` antes do curinga da SPA.
A regra mora em `movizap/mover_grupo.py`; a permissão é a do mover de um card
(`PNL_1.1`): quem move um, move vários.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth, mover_grupo, visita_improdutiva
from .operacao import DadoInvalido

router = APIRouter()


class PreviaDoGrupo(BaseModel):
    numeros: list[int] = Field(..., min_length=1, max_length=200)
    para_situacao: int


class CardDoGrupo(BaseModel):
    numero_os: int
    situacao_esperada: int | None = None


class MoverGrupo(BaseModel):
    cards: list[CardDoGrupo] = Field(..., min_length=1, max_length=200)
    para_situacao: int
    avisar: bool = False


@router.post("/api/paineis/operacao/grupo/previa")
def previa_do_grupo(dados: PreviaDoGrupo,
                    usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """O que vai acontecer: as mensagens (uma por cliente) e as OS sem aviso.
    ⚠️ POST porque leva a lista no corpo; NÃO escreve nem envia nada."""
    try:
        return mover_grupo.previa(dados.numeros, dados.para_situacao)
    except DadoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/api/paineis/operacao/grupo/mover")
def mover_em_grupo(dados: MoverGrupo,
                   usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Move os cards (as regras do mover de um card) e decide o aviso de uma vez."""
    try:
        return mover_grupo.mover([c.model_dump() for c in dados.cards],
                                 dados.para_situacao, usuario.get("id"), dados.avisar)
    except DadoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))


# ---------------------------------------------------------------------------
# 🆕 18/12 — VISITA IMPRODUTIVA (lista dele de 17/12)
# ---------------------------------------------------------------------------
class VisitaImprodutiva(BaseModel):
    numeros: list[int] = Field(..., min_length=1, max_length=200)
    observacao: str = Field(default="", max_length=4000)
    cliente: str = Field(default="", max_length=400)


@router.post("/api/paineis/operacao/visita-improdutiva", status_code=201)
def abrir_visita_improdutiva(dados: VisitaImprodutiva,
                             usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Abre o card "Visita Improdutiva" na "Nova solicitação" do Financeiro.

    ⚠️ `PNL_1.1`, e não a tela do Financeiro: quem aponta a visita improdutiva
    é quem opera o quadro, e essa pessoa pode não ter o painel Financeiro.
    🚨 Não escreve no Harmonit: a regra mora em `movizap/visita_improdutiva.py`.
    """
    try:
        return visita_improdutiva.abrir(dados.numeros, dados.observacao,
                                        dados.cliente, usuario)
    except DadoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))
