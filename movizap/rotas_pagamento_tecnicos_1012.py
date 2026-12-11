"""Pagamento técnicos (10/12) — a coluna do Financeiro e o aviso do Preparar.

🚨 Prefixo `/api/pagamento-tecnicos/`, e NÃO `/api/paineis/...`: lá mora o
curinga `/api/paineis/{painel}`, que engoliria o GET desta coluna (o mesmo
cuidado do `servico-dos-tecnicos`, guardado por teste). Permissões: a coluna é
do Financeiro (`PNL_1.4`); o resumo por técnico e a prévia do Preparar são do
Serviço dos técnicos (`PNL_1.6`). Regra inteira em `movizap/pagamento_tecnicos.py`.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth
from . import pagamento_tecnicos as pt

router = APIRouter()
_FIN = auth.requer_tela("PNL_1.4")
_SERV = auth.requer_tela("PNL_1.6")


class Estado(BaseModel):
    estado: str
    motivo: str | None = Field(None, max_length=500)


class DoTecnico(BaseModel):
    tecnico_contato_id: int


class Substituir(BaseModel):
    anterior_id: int


class Artefatos(BaseModel):
    artefatos: list[int] = Field(..., min_length=1, max_length=500)


def _recusa(e: pt.Recusa):
    return HTTPException(400, str(e))


@router.get("/api/pagamento-tecnicos/grupos")
def grupos(usuario: dict = Depends(_FIN)):
    return pt.grupos()


@router.post("/api/pagamento-tecnicos/pedido/{solicitacao_id}/estado")
def estado(solicitacao_id: int, corpo: Estado, usuario: dict = Depends(_FIN)):
    try:
        return pt.mudar_estado(solicitacao_id, corpo.estado, corpo.motivo, usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/aprovar-conferidos")
def aprovar_conferidos(corpo: DoTecnico, usuario: dict = Depends(_FIN)):
    try:
        return pt.aprovar_conferidos(corpo.tecnico_contato_id, usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/pedido/{solicitacao_id}/substituir")
def substituir(solicitacao_id: int, corpo: Substituir, usuario: dict = Depends(_FIN)):
    try:
        return pt.substituir(solicitacao_id, corpo.anterior_id, usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/concluir-pagos")
def concluir_pagos(usuario: dict = Depends(_FIN)):
    try:
        return pt.concluir_pagos(usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.get("/api/pagamento-tecnicos/por-tecnico")
def por_tecnico(usuario: dict = Depends(_SERV)):
    return pt.por_tecnico()


@router.post("/api/pagamento-tecnicos/preparar/previa")
def previa(corpo: Artefatos, usuario: dict = Depends(_SERV)):
    return pt.previa(corpo.artefatos)
