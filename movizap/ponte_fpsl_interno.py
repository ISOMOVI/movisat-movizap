"""A passagem para o FPSL INTERNO (o novo), 14/12/2026.

🔵 Dele, 14/12: a OS, o termo, o inventário do veículo e o checklist do técnico
nascem no FPSL novo (`~/fpsl_interno`, serviço próprio em 127.0.0.1:8016) e
são trazidos para o MoviZap como aba; *"inicialmente somente owner"*.

🚨 O FPSL ATUAL NÃO É ESTE: `ponte_painel_fpsl.py` continua falando com o
atual, que não se mexe. Aqui o destino é outro serviço, com chave própria.

A tela Vue chama `/api/fpsl-interno/<caminho>`; esta passagem repete o pedido
em `<interno>/api/<caminho>`. Nenhuma regra é copiada: o FPSL interno é dono
do dado. Quem age vai junto (`X-Ponte-Usuario`).
"""
import os
from urllib.parse import quote

import httpx

from movizap import telas as registro_telas

# As telas que alcançam o FPSL interno: as três do Operacional. A ficha do
# cliente no Contratual (CTR_1.1) lê o inventário por aqui também, mas só para
# quem TEM uma das três -- por isso "inicialmente somente owner" vale lá também.
TELAS = ("OPE_1.1", "OPE_2.1", "OPE_3.1")
BASE = os.environ.get("FPSL_INTERNO_URL", "http://127.0.0.1:8016")
ARQ_CHAVE = os.environ.get("FPSL_INTERNO_CHAVE_ARQ", "/home/claude/fpsl_interno/.chave")
TEMPO_LIMITE = 120.0   # ler um termo de várias páginas passa de 30 s


class SemTela(Exception):
    """A pessoa não tem a tela: 403."""


class CaminhoInvalido(Exception):
    """Caminho com `..` ou vazio: 404."""


def conferir(usuario: dict, caminho: str) -> None:
    if not caminho.strip("/") or ".." in caminho:
        raise CaminhoInvalido(caminho)
    if not any(registro_telas.pode_acessar(usuario, t) for t in TELAS):
        raise SemTela(caminho)


def _chave() -> str:
    # 🚨 Lida do arquivo do próprio serviço (600), a cada pedido: não entra em
    # `.env`, em `Settings` nem em linha de comando.
    with open(ARQ_CHAVE, encoding="utf-8") as f:
        return f.read().strip()


def repassar(usuario: dict, metodo: str, caminho: str, query: str,
             corpo: bytes, tipo: str | None):
    url = BASE + "/api/" + caminho.strip("/")
    if query:
        url += "?" + query
    cab = {
        "X-Interno-Key": _chave(),
        "X-Ponte-Usuario": quote((usuario.get("nome") or usuario.get("login") or "?")[:80]),
    }
    if tipo:
        cab["Content-Type"] = tipo
    return httpx.request(metodo, url, headers=cab, content=corpo or None,
                         timeout=TEMPO_LIMITE)
