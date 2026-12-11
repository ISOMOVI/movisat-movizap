"""Rotas novas do sprint de 10/12 — frente: Resumos (os cartões das telas de resumo: Financeiro, Contratual, Cadastro).

Incluído pelo `main.py` ANTES do curinga da SPA (ver o comentário lá). Cada
frente edita SÓ o seu módulo. Rota nova pede teste HTTP (rota antes do curinga,
401 sem login).

⚠️ OS NÚMEROS DO FINANCEIRO E DO CONTRATUAL NÃO MORAM AQUI: o FPSL é o dono do
dado (`/painel/api/receita/cartoes` e `/painel/api/contratos/visao/cartoes`,
pela passagem `/api/fpsl`). Aqui só o que é dado do MOVIZAP.
"""
from fastapi import APIRouter, Depends

from . import auth, banco

router = APIRouter()

# A relação que NÃO é tipo: o número chegou e ninguém disse quem é.
SEM_TIPO = ("sem_identificacao",)


@router.get("/api/resumos/cadastro/numeros")
def numeros_por_tipo(usuario: dict = Depends(auth.requer_tela("CAD_3.1"))):
    """🆕 10/12, dele: *"Cadastro deve medir (...) número movizap vinculados com
    tipos e que ainda não tem tipo"*.

    O NÚMERO é o telefone (`contato_telefone.e164`, distinto), não o contato: um
    contato pode ter vários. Só contato ATIVO. Tipo = `contato.relacao`; sem tipo
    = `sem_identificacao` (ou nulo).
    """
    linhas = banco.varios(
        """SELECT COALESCE(c.relacao, 'sem_identificacao') AS tipo,
                  COUNT(DISTINCT ct.e164) AS numeros
             FROM contato_telefone ct
             JOIN contato c ON c.id = ct.contato_id
            WHERE c.ativo AND ct.e164 IS NOT NULL
            GROUP BY 1 ORDER BY 2 DESC""")
    por_tipo = [{"tipo": r["tipo"], "numeros": r["numeros"]} for r in linhas]
    sem = sum(r["numeros"] for r in por_tipo if r["tipo"] in SEM_TIPO)
    com = sum(r["numeros"] for r in por_tipo if r["tipo"] not in SEM_TIPO)
    return {"com_tipo": com, "sem_tipo": sem,
            "por_tipo": [r for r in por_tipo if r["tipo"] not in SEM_TIPO]}
