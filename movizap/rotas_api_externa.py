"""Rotas da API EXTERNA v1 (16/12). 🚨 NÃO INCLUÍDO no `main.py`: ligar é publicação (M16).

Sem sessão: quem chama é máquina (CRM, Prospect). A regra mora em `api_externa.py`.
- A chave vem SÓ no cabeçalho `X-Api-Key` (nunca no endereço: o caminho vai para o log).
- 401 é seco, igual para chave ausente, errada, revogada e assinatura que não confere.
- Toda chamada é registrada (consumidor, rota, resultado, IP), sem corpo e sem chave.
"""
import json
import logging

from fastapi import APIRouter, HTTPException, Request

from . import api_externa
from .operacao import DadoInvalido

log = logging.getLogger("movizap.api_externa")
router = APIRouter(prefix="/v1")

TETO_DO_CORPO = api_externa.TETO_PDF * (1 + api_externa.TETO_ANEXOS) + 1024 * 1024


def _ip(request: Request) -> str | None:
    return request.headers.get("x-real-ip") or (request.client.host if request.client else None)


def _entrar(request: Request, escopo: str) -> dict:
    """Autentica ou responde 401/403, já registrando a recusa."""
    try:
        return api_externa.autenticar(request.headers.get("x-api-key"), escopo)
    except api_externa.NaoAutenticado:
        api_externa.registrar_chamada(None, None, request.method, request.url.path, 401, _ip(request))
        raise HTTPException(status_code=401, detail="não autorizado") from None
    except api_externa.SemPermissao:
        api_externa.registrar_chamada(None, None, request.method, request.url.path, 403, _ip(request))
        raise HTTPException(status_code=403, detail="esta chave não tem esta permissão") from None


def _sair(request: Request, chave: dict, status: int = 200) -> None:
    api_externa.registrar_chamada(chave["consumidor"], chave["id"], request.method,
                                  request.url.path, status, _ip(request))


def _recusar(request: Request, chave: dict, status: int, frase: str):
    _sair(request, chave, status)
    raise HTTPException(status_code=status, detail=frase)


@router.get("/saude")
def saude(request: Request):
    """Teste de conexão e de chave. Diz só quem a chave é."""
    chave = _entrar(request, "catalogo:ler")
    _sair(request, chave)
    return {"ok": True, "consumidor": chave["consumidor"]}


@router.get("/catalogo")
def catalogo(request: Request, tipo: str | None = None, ativo: bool | None = None,
             atualizado_desde: str | None = None):
    chave = _entrar(request, "catalogo:ler")
    try:
        saida = api_externa.catalogo(tipo, ativo, atualizado_desde)
    except DadoInvalido as e:
        _recusar(request, chave, 422, str(e))
    except Exception:  # noqa: BLE001 -- data mal escrita em `atualizado_desde` estoura no banco
        log.exception("api externa: catálogo")
        _recusar(request, chave, 422, "atualizado_desde: use data e hora no formato ISO 8601.")
    _sair(request, chave)
    return saida


@router.get("/catalogo/{codigo}")
def item(codigo: str, request: Request):
    chave = _entrar(request, "catalogo:ler")
    achado = api_externa.item_do_catalogo(codigo)
    if not achado:
        _recusar(request, chave, 404, "código não encontrado no catálogo")
    _sair(request, chave)
    return achado


@router.post("/termos-assinados")
async def enviar_termo(request: Request):
    """`multipart/form-data`: `dados` (JSON), `termo` (PDF), `anexos` (PDF, até 5),
    `termo_sha256`. Cabeçalhos: `X-Api-Key`, `X-Timestamp`, `X-Signature`."""
    chave = _entrar(request, "termo:enviar")
    tamanho = request.headers.get("content-length")
    if not tamanho or not tamanho.isdigit() or int(tamanho) > TETO_DO_CORPO:
        _recusar(request, chave, 413, "envio grande demais ou sem tamanho declarado")
    corpo = await request.body()
    try:
        api_externa.conferir_assinatura(chave, "POST", request.url.path,
                                        request.headers.get("x-timestamp"),
                                        request.headers.get("x-signature"), corpo)
    except api_externa.NaoAutenticado:
        _sair(request, chave, 401)
        raise HTTPException(status_code=401, detail="não autorizado") from None
    try:
        form = await request.form()
        dados = json.loads(form.get("dados") or "")
        termo = form.get("termo")
        if termo is None or isinstance(termo, str):
            raise DadoInvalido("termo: envie o PDF assinado.")
        anexos = [(a.filename or "anexo.pdf", await a.read())
                  for a in form.getlist("anexos") if not isinstance(a, str)]
        saida = api_externa.receber_termo(chave, dados, await termo.read(),
                                          form.get("termo_sha256") or None, anexos, _ip(request))
    except json.JSONDecodeError:
        _recusar(request, chave, 422, "dados: JSON inválido.")
    except DadoInvalido as e:
        _recusar(request, chave, 422, str(e))
    _sair(request, chave, 200 if saida.get("repetido") else 201)
    return saida


@router.get("/termos-assinados/{id_externo}")
def consultar_termo(id_externo: str, request: Request):
    chave = _entrar(request, "termo:enviar")
    achado = api_externa.termo_recebido(chave["consumidor"], id_externo)
    if not achado:
        _recusar(request, chave, 404, "termo não recebido")
    _sair(request, chave)
    return achado
