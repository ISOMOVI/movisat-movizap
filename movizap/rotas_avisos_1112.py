"""Avisos de evento — a rota que a casca do painel lê (11/12/2026).

🔵 Dele (11/12): aviso no canto superior 30 min e 5 min antes do compromisso,
*"por enquanto suba somente do google agenda"*. A estrutura (fontes, formato e
como entra uma fonte nova) está em `avisos.py` e em `docs/20_Avisos_de_Evento.md`.

🚨 SÓ OS AVISOS DE QUEM PEDE: o dono sai do token, nunca do navegador.
`agora` é o relógio do SERVIDOR -- a tela conta os minutos por ele, e não pelo
relógio do computador da pessoa.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from . import auth, avisos

router = APIRouter()


@router.get("/api/avisos")
def avisos_de_quem_pede(usuario: dict = Depends(auth.get_usuario)):
    return {"agora": datetime.now(timezone.utc).isoformat(),
            "avisos": avisos.da_pessoa(usuario.get("id"))}
