"""Pagamento técnicos (10/12) — a coluna do Financeiro e o aviso do Preparar.

🚨 Prefixo `/api/pagamento-tecnicos/`, e NÃO `/api/paineis/...`: lá mora o
curinga `/api/paineis/{painel}`, que engoliria o GET desta coluna (o mesmo
cuidado do `servico-dos-tecnicos`, guardado por teste). Permissões: desde 16/12
(migração 157, pedido dele) a coluna mora na aba Serviço dos técnicos, e TODAS as
rotas pedem a tela dela (`PNL_1.6`). Regra inteira em `movizap/pagamento_tecnicos.py`.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth
from . import pagamento_tecnicos as pt

router = APIRouter()
_SERV = auth.requer_tela("PNL_1.6")


class Estado(BaseModel):
    estado: str
    motivo: str | None = Field(None, max_length=500)


class DoTecnico(BaseModel):
    tecnico_contato_id: int
    de: str | None = None      # 16/12: o período do card aberto (AAAA-MM-DD)
    ate: str | None = None


class Substituir(BaseModel):
    anterior_id: int


class Artefatos(BaseModel):
    artefatos: list[int] = Field(..., min_length=1, max_length=500)


def _recusa(e: pt.Recusa):
    return HTTPException(400, str(e))


def _periodo(de: str | None, ate: str | None):
    import datetime as dt
    try:
        d1 = dt.date.fromisoformat(de) if de else None
        d2 = dt.date.fromisoformat(ate) if ate else None
    except ValueError:
        raise HTTPException(400, "Data inválida: use AAAA-MM-DD.")
    if d1 and d2 and d1 > d2:
        raise HTTPException(400, "O período está invertido: a data inicial vem depois da final.")
    return d1, d2


@router.get("/api/pagamento-tecnicos/grupos")
def grupos(de: str | None = None, ate: str | None = None, usuario: dict = Depends(_SERV)):
    """`de`/`ate` (AAAA-MM-DD) filtram pela data do pedido. A tela filtra DENTRO do card aberto de cada
    técnico (16/12, dele); o parâmetro fica para quem precisar do recorte pronto."""
    d1, d2 = _periodo(de, ate)
    return pt.grupos(de=d1, ate=d2)


@router.post("/api/pagamento-tecnicos/pedido/{solicitacao_id}/estado")
def estado(solicitacao_id: int, corpo: Estado, usuario: dict = Depends(_SERV)):
    try:
        return pt.mudar_estado(solicitacao_id, corpo.estado, corpo.motivo, usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/aprovar-conferidos")
def aprovar_conferidos(corpo: DoTecnico, usuario: dict = Depends(_SERV)):
    try:
        d1, d2 = _periodo(corpo.de, corpo.ate)
        return pt.aprovar_conferidos(corpo.tecnico_contato_id, usuario.get("id"), de=d1, ate=d2)
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/pedido/{solicitacao_id}/substituir")
def substituir(solicitacao_id: int, corpo: Substituir, usuario: dict = Depends(_SERV)):
    try:
        return pt.substituir(solicitacao_id, corpo.anterior_id, usuario.get("id"))
    except pt.Recusa as e:
        raise _recusa(e)


@router.post("/api/pagamento-tecnicos/concluir-pagos")
def concluir_pagos(usuario: dict = Depends(_SERV)):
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
