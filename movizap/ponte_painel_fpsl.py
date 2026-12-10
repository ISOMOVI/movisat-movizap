"""A passagem para o PAINEL do FPSL (09/12/2026).

🔵 Dele, 09/12: os grupos Financeiro, Contratual e Cadastro do FPSL migram para
o MoviZap, *"no estilo do painel movizap"*, nascendo só para o owner, e com
*"escrita já"* pela ponte.

O DESENHO: a tela Vue do MoviZap chama `/api/fpsl/<caminho>`, e esta passagem
repete o pedido em `<FPSL>/painel/api/<caminho>` -- as MESMAS rotas que o HTML
do FPSL usa. Nada de regra de negócio é copiado: o FPSL continua dono do dado e
da regra; o MoviZap é a tela.

🚨 LISTA FECHADA (`CAMINHOS`): só os prefixos das telas migradas passam, e cada
um exige UMA das telas dele no MoviZap (`pode_acessar`). Caminho fora da lista
é 404 e nada sai daqui -- gestão de usuários, config e operações do FPSL não
ficam ao alcance por acidente.

🚨 QUEM AGE VAI JUNTO: `X-Ponte-Usuario` (nome, URL-encoded). O FPSL grava
`movizap:<nome>` como autor (`fpsl_weso/painel/auth.py::_usuario_da_ponte`).

⚠️ A resposta volta como veio (status, tipo e `content-disposition`): a tela
trata o 422 do FPSL do mesmo jeito que o HTML tratava, e o CSV baixa.
"""
import logging
from urllib.parse import quote

import httpx

from movizap import fpsl_ponte
from movizap import telas as registro_telas
from movizap.config import settings

log = logging.getLogger(__name__)

TEMPO_LIMITE = 120.0   # gerar fechamento e "rodar agora" passam de 30 s

# prefixo (depois de /painel/api/) -> as telas que o alcançam
CAMINHOS: dict[str, tuple[str, ...]] = {
    "receita": ("REC_1.1",),
    "cobranca": ("COB_1.1", "COB_2.1"),
    "gastos": ("FIN_3.1",),
    "estoque": ("EST_1.1", "EST_1.2", "EST_1.3", "EST_1.4", "EST_1.5"),
    "car": ("CAR_1.1", "CAR_1.2", "COB_1.1"),
    "conferencia-fechamento": ("FIN_1.1",),
    "contratos": ("CTR_1.1", "CTR_2.1", "CTR_2.2", "CTR_2.3"),
    "cadastros": ("CAD_3.1", "CAD_3.2", "CAD_3.3", "CAD_3.4"),
}


class CaminhoFechado(Exception):
    """Prefixo fora da lista: 404."""


class SemTela(Exception):
    """A pessoa não tem nenhuma das telas do prefixo: 403."""


def telas_do_caminho(caminho: str) -> tuple[str, ...]:
    primeiro = caminho.strip("/").split("/", 1)[0]
    if primeiro not in CAMINHOS or ".." in caminho:
        raise CaminhoFechado(caminho)
    return CAMINHOS[primeiro]


def conferir(usuario: dict, caminho: str) -> None:
    codigos = telas_do_caminho(caminho)
    if not any(registro_telas.pode_acessar(usuario, c) for c in codigos):
        raise SemTela(caminho)


def repassar(usuario: dict, metodo: str, caminho: str, query: str,
             corpo: bytes, tipo: str | None):
    """Repete o pedido no FPSL e devolve a resposta crua (status, bytes, cabeçalhos)."""
    url = fpsl_ponte._base() + "/painel/api/" + caminho.strip("/")
    if query:
        url += "?" + query
    cab = {
        "X-Ponte-Key": settings.ponte_fpsl_segredo,
        "X-Ponte-Usuario": quote((usuario.get("nome") or usuario.get("login") or "?")[:80]),
    }
    if tipo:
        cab["Content-Type"] = tipo
    return httpx.request(metodo, url, headers=cab, content=corpo or None,
                         timeout=TEMPO_LIMITE)
