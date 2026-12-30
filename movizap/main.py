"""MoviZap — painel de comunicação da Movisat.

Fase 1: esqueleto. Login, registro de telas, barra de status.
Sem banco ainda -- ver `auth.buscar_usuario`.
"""
import asyncio
import logging
import pathlib
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from decimal import Decimal

import httpx
import psycopg
from starlette.concurrency import run_in_threadpool
import psycopg_pool

from fastapi import (Depends, FastAPI, File, Form, HTTPException, Query,
                     Request, UploadFile, status)
from fastapi.responses import (FileResponse, JSONResponse, RedirectResponse,
                               Response)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth
from . import banco
from . import bitrix
from . import cadastro
from . import canais as registro_canais
from . import chamado_os
from . import checklist
from . import pagamento_anexo
from . import passagem
from . import chat
from . import conversas
from . import evolution
from . import foto
from . import telefone
from . import agenda as agenda_google
from . import enviar as enviar_email
from . import gmail
from . import google_auth
from . import automacao
from . import ia
from . import inicio as tela_inicial
from . import informativos
from . import ligacoes
from . import ligacoes_alistar
from . import ligacoes_consulta
from . import relatorio_csv
from . import mensagens_rapidas
from . import agendamento
from . import cep as cep_mod
from . import formularios as formularios_mod
from . import paineis as paineis_mod
from . import campo_etapa
from . import disparo_etapa
from . import fpsl_ponte
from . import email_contas
from . import gmail_extra
from . import email_agendado
from . import ponte_painel_fpsl
from . import ponte_fpsl_interno
from . import os_envio
from . import checklist_link
from . import ponte_interno
from . import ponte_cadastro
from . import orcamento as orcamento_mod
from . import orcamento_consulta
from . import rotas
from . import tecnico_ficha
from . import tecnico_vinculo
from . import midia
from . import operacao
from . import preferencia
from . import tema as temas_epoca
from . import distribuicao
from . import presenca
from . import jornada
from . import prompt as prompt_ia
from . import pipeline
from . import permissao_paineis
from . import ratelimit
from . import sync as sync_harmonit
from . import telas as registro_telas
from . import vigia
from . import webhook as registro_webhook
from .config import RAIZ, settings, silenciar_clientes_http

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
log = logging.getLogger("movizap")

# 🔵 Pedido dele em 15/09, pelo caso da Aline: um journal simples de erro de
# BOTÃO -- ação que a pessoa clicou e falhou -- pra eu conseguir ler depois,
# sem precisar dela tirar print na hora. Handler próprio porque o resto do
# app só loga pro journal (stdout); aqui interessa ficar num arquivo à parte,
# que já cai na rotação existente (`/home/claude/logs/movizap_*.log`).
_arquivo_erros_botao = logging.FileHandler("/home/claude/logs/movizap_erros_botao.log")
_arquivo_erros_botao.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
log_erros_botao = logging.getLogger("movizap.erros_botao")
log_erros_botao.addHandler(_arquivo_erros_botao)
log_erros_botao.setLevel(logging.INFO)

# 🔵 Pedido dele em 15/09, ao ver três fichas duplicadas do mesmo telefone:
# *"acho legal termos o log de vínculos, para saber quem vincula o que"*.
# Vínculo é a decisão mais consequente que quem atende toma no cadastro -- é
# ela que diz de quem é um número --, e até hoje não deixava rastro de AUTOR:
# o `log.info` do módulo dizia a conversa e o contato, nunca a pessoa.
_arquivo_vinculos = logging.FileHandler("/home/claude/logs/movizap_vinculos.log")
_arquivo_vinculos.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
log_vinculos = logging.getLogger("movizap.vinculos")
log_vinculos.addHandler(_arquivo_vinculos)
log_vinculos.setLevel(logging.INFO)


class MascararSegredoDoCaminho(logging.Filter):
    """Tira o segredo do webhook da linha de acesso ANTES de ela ser escrita.

    🚨 O SEGREDO ESTAVA INDO PARA O DISCO 2.527 VEZES POR DIA. Ele vive no
    CAMINHO da URL -- é assim que o Evolution autentica --, e o uvicorn
    registra a linha de requisição de toda chamada. Medido em 12/08: 2.527
    ocorrências em 24 h no journal do usuário, em texto puro, rotacionado e
    guardado. Não era um vazamento pontual; era um vazamento contínuo.

    ⚠️ ISTO NÃO SUBSTITUI A ROTAÇÃO, e não alcança o `access.log` do nginx,
    que registra a mesma linha e exige root para calar.

    ⚠️ O filtro reescreve `record.args`, não a mensagem já formatada: o
    `uvicorn.access` guarda os campos separados e só os junta na hora de
    escrever. Mexer na mensagem final não pegaria nada.
    """

    PREFIXO = "/api/webhook/evolution/"
    # 🆕 15/12: o link do checklist do técnico também é segredo no caminho ("o token é o segredo").
    PREFIXOS = (PREFIXO, "/api/publico/checklist/")

    def _limpar(self, a):
        if isinstance(a, str):
            for prefixo in self.PREFIXOS:
                if a.startswith(prefixo) and len(a) > len(prefixo):
                    return prefixo + "<segredo>"
        return a

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if not isinstance(args, tuple):
            return True
        limpos = tuple(self._limpar(a) for a in args)
        if limpos != args:
            record.args = limpos
        return True


# Vale para o logger do uvicorn e para o do gunicorn, conforme quem sobe o
# processo -- registrar nos dois é barato e não depende de lembrar qual é.
for _nome in ("uvicorn.access", "gunicorn.access"):
    logging.getLogger(_nome).addFilter(MascararSegredoDoCaminho())
# 🚨 15/12: O LOG DO PRÓPRIO APP TAMBÉM ESCREVE O CAMINHO. `identificar_requisicao` registra
# `request.url.path` de todo pedido que passa de 1 s ou dá erro -- e o filtro acima só estava no log
# de acesso. Medido: 18 linhas com o segredo do webhook no journal entre 09/12 e 15/12
# (`scripts/auditar_segredo_em_log.py` acusou). O filtro passa a valer também para o `log` do app.
# ⚠️ Como em 12/08: isto não substitui a rotação do segredo que já foi escrito.
log.addFilter(MascararSegredoDoCaminho())

FRONTEND = RAIZ / "frontend" / "dist"


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    silenciar_clientes_http()
    faltando = settings.faltando()
    if faltando:
        # falhar no arranque é melhor que subir sem autenticação
        raise RuntimeError(f"Configuração ausente no .env: {', '.join(faltando)}")
    banco.abrir()
    for aviso in settings.avisos():
        # não derruba: a CFG_1.1 sem Evolution é uma tela quebrada, não um
        # painel quebrado
        log.warning("%s", aviso)
    log.info(
        "MoviZap subindo | ambiente=%s | telas ativas=%d | banco=%s",
        settings.ambiente,
        len(registro_telas.ativas()),
        settings.dsn_seguro(),   # sem a senha
    )
    # 🚨 O vigia existe porque `canal_evento` só era escrito quando alguém
    # abria a CFG_1.1 -- e essa tabela responde "desde quando parou de chegar
    # mensagem?". Histórico que só avança quando observado não é histórico.
    parar_vigia = asyncio.Event()
    tarefa_vigia = asyncio.create_task(vigia.rodar(parar_vigia))

    # 🚨 O webhook grava cru e responde 200 rápido; quem interpreta é este
    # laço, lendo a tabela depois. Sem ele a mensagem chega, fica guardada, e
    # não aparece em tela nenhuma -- foi exatamente o estado de 07/08.
    parar_conversas = asyncio.Event()
    tarefa_conversas = asyncio.create_task(conversas.rodar(parar_conversas))

    # 🔵 24/09: a regra de status por tempo (15 min ausente, 1 h offline) tem
    # de rodar com ninguém olhando -- é quando ninguém olha que ela importa.
    parar_presenca = asyncio.Event()
    tarefa_presenca = asyncio.create_task(presenca.rodar(parar_presenca))

    # 🔵 21/10: a varredura que liga o contato tipo técnico ao cadastro do
    # Harmonit pelo telefone. Nasce LIGADA por decisão dele -- e faz uma
    # passada já na subida, porque esperar 24 h faria o recurso nascer sem
    # efeito nenhum.
    parar_vinculo = asyncio.Event()
    tarefa_vinculo = asyncio.create_task(tecnico_vinculo.rodar(parar_vinculo))

    yield

    parar_vigia.set()
    parar_conversas.set()
    parar_presenca.set()
    parar_vinculo.set()
    for tarefa in (tarefa_vigia, tarefa_conversas, tarefa_presenca,
                   tarefa_vinculo):
        try:
            await asyncio.wait_for(tarefa, timeout=5)
        except asyncio.TimeoutError:
            tarefa.cancel()
    banco.fechar()
    log.info("MoviZap encerrando")


app = FastAPI(
    title="MoviZap",
    description="Painel de comunicação da Movisat",
    lifespan=ciclo_de_vida,
    docs_url=None,   # sem doc pública: o painel não é API de terceiros
    redoc_url=None,
)


@app.middleware("http")
async def identificar_requisicao(request: Request, call_next):
    """Dá um id curto a cada requisição e devevolve no header.

    É esse id que aparece na barra de status. No erro, o que se procura no log
    não é a tela -- é *aquela* requisição.
    """
    req_id = secrets.token_hex(2)
    request.state.req_id = req_id
    inicio = time.perf_counter()
    try:
        resposta = await call_next(request)
    except Exception:
        log.exception("req=%s %s %s", req_id, request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Erro interno.", "req_id": req_id},
            headers={"X-Request-Id": req_id},
        )
    ms = (time.perf_counter() - inicio) * 1000
    resposta.headers["X-Request-Id"] = req_id
    if ms > 1000 or resposta.status_code >= 400:
        log.info(
            "req=%s %s %s -> %s em %.0fms",
            req_id, request.method, request.url.path, resposta.status_code, ms,
        )
    return resposta


# ---------------------------------------------------------------- sessão

class Credenciais(BaseModel):
    # Teto de tamanho: sem ele, um POST de 10 MB no campo senha vira trabalho
    # de bcrypt em cima de lixo. O bcrypt já ignora além de 72 bytes.
    login: str = Field(min_length=1, max_length=64)
    senha: str = Field(min_length=1, max_length=256)


@app.post("/api/sessao/login")
def login(dados: Credenciais, request: Request):
    """🚨 Rota mais atacada de qualquer painel. Três defesas, nesta ordem:

    1. limite de tentativas ANTES do bcrypt -- senão a própria verificação
       (250ms) vira o custo do ataque, e ele fica de graça para o atacante;
    2. mensagem única, que não entrega se errou o login ou a senha;
    3. teto de tamanho no corpo, acima.
    """
    chave = ratelimit.chave_de(ratelimit.ip_do_cliente(request), dados.login)

    resta = ratelimit.bloqueado_por(chave)
    if resta:
        log.warning("req=%s login bloqueado: %s (%ss restantes)",
                    request.state.req_id, chave, resta)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas. Tente de novo em {resta // 60 + 1} min.",
        )

    usuario = auth.validar_login(dados.login, dados.senha)
    if not usuario:
        ratelimit.registrar_falha(chave)
        # mensagem única de propósito: não entrega se o erro foi o login ou a senha
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login ou senha inválidos.",
        )

    ratelimit.registrar_sucesso(chave)
    # 🔵 13/11: O LOGIN PASSA A SER FATO GRAVADO. Até aqui o sistema não sabia
    # quem tinha entrado -- o token é JWT e não há tabela de sessão --, e por
    # isso a fila entregava conversa a quem nem tinha aparecido no dia.
    # ⚠️ Dentro da jornada isto põe a pessoa disponível; fora dela, só carimba a
    # hora. É a decisão dele: *"logar fora do turno não disponibiliza status e
    # nem conversas"*.
    presenca.registrar_login(_atendente_do_usuario(usuario),
                             ip=ratelimit.ip_do_cliente(request))
    # 🆕 09/12: a agenda do Google, sincronizada ao logar (dele). Em segundo
    # plano: o login não espera o Google, e quem não tem agenda nada sofre.
    if _atendente_do_usuario(usuario):
        agenda_google.ao_logar(_atendente_do_usuario(usuario))
    # 🔵 15/10: a sessão é do DIA. A resposta devolve a hora exata do fim, não
    # "quantas horas" -- "10 horas" não dizia nada a quem entrou às 17h.
    token, expira = auth.criar_token_e_expiracao(usuario["login"])
    return {
        "token": token,
        "expira_em": expira.isoformat(),
        "usuario": {"login": usuario["login"], "nome": usuario["nome"], "owner": usuario["owner"]},
    }


@app.get("/api/sessao/eu")
def eu(usuario: dict = Depends(auth.get_usuario)):
    """Quem está logado, e se ele tem VÍNCULO DE ATENDIMENTO.

    🚨 ENTRAR NO PAINEL E PODER ATENDER SÃO COISAS DIFERENTES. Sem vínculo, o
    que a pessoa escrever é gravado com autor NULL -- ela responde o cliente e
    a conversa não sabe dizer quem respondeu. Até 12/08 isso acontecia calado;
    agora a tela inicial diz o que houve, em vez de deixar a pessoa trabalhar
    e o histórico ficar anônimo.
    """
    eu_id = _atendente_do_usuario(usuario)
    # 🚨 CAMPO NOVO NÃO CHEGA SOZINHO: esta resposta é montada à mão. O
    # `estado` existe no banco desde a 001 e nunca apareceu aqui -- foi por
    # isso que ele lembrava do status e não o via em lugar nenhum.
    meu = banco.um("SELECT estado, foto FROM atendente WHERE id = %s",
                   (eu_id,)) if eu_id else None
    return {
        "login": usuario["login"],
        "nome": usuario["nome"],
        "owner": usuario["owner"],
        "email": usuario.get("email"),
        "vinculo_atendimento": eu_id is not None,
        "atendente_id": eu_id,
        "estado": (meu or {}).get("estado"),
        "tem_foto": bool((meu or {}).get("foto")),
        # 🆕 09/12: a escala da fonte (0 a 3) vem na sessão para valer no login
        # e em qualquer máquina; a foto é lida por `/api/atendentes/{id}/foto`
        # (com o token, via `pedirBlob` -- `<img src>` não manda o cabeçalho).
        "escala_fonte": preferencia.escala_fonte(eu_id),
        # 🆕 09/12 (noite): fundo e letra do menu e a fonte, da pessoa.
        "aparencia": preferencia.aparencia(eu_id),
        # 🆕 17/12: o tema de época que vale para a pessoa hoje (ou None).
        "tema": temas_epoca.ativo(eu_id),
        "telas": registro_telas.do_usuario(usuario),
        # 🔵 15/10: a hora em que esta sessão do dia termina. Vem daqui, e não
        # só da resposta do login, porque um F5 não refaz o login -- e o login
        # pelo Google nem passa pela rota de senha.
        "sessao_expira_em": (
            datetime.fromtimestamp(usuario["token_exp"], timezone.utc).isoformat()
            if usuario.get("token_exp") else None),
    }


class ErroDeBotao(BaseModel):
    # Tetos generosos, mas tetos: isto vem do navegador, não é confiável.
    acao: str = Field(min_length=1, max_length=64)
    mensagem: str = Field(min_length=1, max_length=500)
    url: str = Field(default="", max_length=200)
    conversa_id: int | None = None
    # 🚨 O ID DO ALVO (16/10). Em 16/10 às 11:55 um "apagar" falhou com
    # "Mensagem não encontrada nesta conversa" e o journal registrou ação,
    # atendente, conversa, url e navegador -- tudo menos o ÚNICO campo que
    # responderia qual mensagem era. Sem ele, três hipóteses ficaram
    # indistinguíveis. Opcional: a maioria das ações não tem alvo.
    alvo_id: int | None = None


@app.post("/api/erros/frontend")
def erro_de_botao(dados: ErroDeBotao, request: Request,
                  usuario: dict = Depends(auth.get_usuario)):
    """Journal simples de erro de BOTÃO -- pedido dele em 15/09, pelo caso da
    Aline: sem isto, a única prova de uma ação que falhou era a pessoa tirar
    print na hora. Não muda a tela nem o que `erro.value` já mostra -- só
    manda uma cópia pro journal, pra eu conseguir olhar depois.

    🚨 NUNCA DERRUBA A AÇÃO QUE FALHOU. Esta rota é chamada de dentro do
    `catch` de quem já falhou; se ELA também falhar (rede caiu, por exemplo),
    o "dispara e esquece" do frontend é o que evita um erro em cima do erro.
    """
    log_erros_botao.info(
        "acao=%s atendente=%s(%s) conversa=%s alvo=%s url=%s ua=%s :: %s",
        dados.acao, usuario["nome"], usuario["id"], dados.conversa_id,
        dados.alvo_id, dados.url, request.headers.get("user-agent", "?"),
        dados.mensagem,
    )
    return {"ok": True}


# ---------------------------------------------------------------- telas

@app.get("/api/telas")
def telas_do_usuario(usuario: dict = Depends(auth.get_usuario)):
    """O menu. O frontend não decide o que aparece -- ele desenha o que vem."""
    return registro_telas.do_usuario(usuario)


@app.get("/api/automacao")
def ver_automacao(usuario: dict = Depends(auth.requer_tela("CFG_5.1"))):
    """CFG_5.1 — o que roda sozinho, por tipo de contato.

    ⚠️ Vem junto `contatos`: quantas pessoas cada tipo alcança hoje. Sem esse
    número, ligar "cliente" parece inofensivo e atinge 1.750 pessoas.

    🚨 `ia_disponivel` É MEDIDO, NÃO ESCRITO. Foi literal `False` até 25/08
    porque o motor não existia; desde 26/08 ele existe (`movizap/ia.py` +
    `movizap/llm/`) e quem responde é o próprio motor -- `False` com o motivo
    quando falta chave ou versão de prompt publicada. `docs/09`, item 4:
    configuração não afirma o que o código não faz, **e também não nega o que
    ele faz**.
    """
    motor = ia.estado()
    return {"tipos": automacao.listar(),
            "ia_disponivel": motor["disponivel"],
            "ia_motivo": motor.get("motivo"),
            "ia_modelo": motor.get("modelo")}


class AutomacaoEntrada(BaseModel):
    boas_vindas_ligado: bool | None = None
    boas_vindas_texto: str | None = None
    ia_ligada: bool | None = None


@app.put("/api/automacao/{relacao}")
def definir_automacao(relacao: str, dados: AutomacaoEntrada,
                      usuario: dict = Depends(auth.requer_tela("CFG_5.1"))):
    r = automacao.definir(relacao, dados.boas_vindas_ligado,
                          dados.boas_vindas_texto, dados.ia_ligada)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r["motivo"])
    return r


@app.get("/api/telas/registro")
def registro_completo(usuario: dict = Depends(auth.requer_tela("CFG_9.1"))):
    """CFG_9.1 -- o registro inteiro, inclusive o que ainda não subiu."""
    return {
        "fase_atual": registro_telas.FASE_ATUAL,
        "telas": registro_telas.TELAS,
        "permissoes": sorted(registro_telas.PERMISSOES_VALIDAS),
        "perfis": {p: sorted(registro_telas.permissoes_do_perfil(p)) for p in registro_telas.PERFIS},
    }


# ---------------------------------------------------------------- canais

@app.get("/api/canais")
def listar_canais(usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """CFG_1.1 — os canais do banco com o estado ao vivo do Evolution.

    O banco diz o que EXISTE; o Evolution diz o que está ACONTECENDO. Guardar
    estado no banco e confiar nele é como se descobre três dias depois que
    parou de chegar mensagem.
    """
    return registro_canais.listar()


@app.get("/api/canais/{canal_id}/eventos")
def eventos_do_canal(canal_id: int,
                     usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """O histórico que responde 'desde quando parou de chegar mensagem?'."""
    if not registro_canais.por_id(canal_id):
        raise HTTPException(status_code=404, detail="Canal não encontrado.")
    return registro_canais.eventos(canal_id)


@app.post("/api/canais/{canal_id}/conectar")
def conectar_canal(canal_id: int, request: Request,
                   usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """Pede um QR novo. O do Baileys expira em ~60s — a tela chama de novo."""
    try:
        return registro_canais.conectar(canal_id, usuario["login"])
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except evolution.ErroEvolution as e:
        log.warning("req=%s conectar canal %s: %s",
                    request.state.req_id, canal_id, e)
        raise HTTPException(status_code=502, detail=f"Evolution: {e}")


@app.post("/api/canais/{canal_id}/confirmar")
def confirmar_canal(canal_id: int, request: Request,
                    usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """A tela viu que conectou. É AQUI que as settings da Fase 1 entram."""
    try:
        return {"settings": registro_canais.confirmar_pareamento(
            canal_id, usuario["login"])}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except evolution.ErroEvolution as e:
        log.warning("req=%s confirmar canal %s: %s",
                    request.state.req_id, canal_id, e)
        raise HTTPException(status_code=502, detail=f"Evolution: {e}")


@app.post("/api/canais/{canal_id}/desconectar")
def desconectar_canal(canal_id: int, request: Request,
                      usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    try:
        registro_canais.desconectar(canal_id, usuario["login"])
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except evolution.ErroEvolution as e:
        log.warning("req=%s desconectar canal %s: %s",
                    request.state.req_id, canal_id, e)
        raise HTTPException(status_code=502, detail=f"Evolution: {e}")


# ---------------------------------------------------- ponte de leitura (FPSL)

@app.get("/api/ponte-fpsl/atendentes")
def ponte_fpsl_atendentes(request: Request):
    """Quem atende aqui, para a tela `CAD_2.4 Interno` do FPSL (08/12/2026).

    🚨 SEM SESSÃO -- quem chama é o FPSL, máquina. O que protege é a chave
    `X-Ponte-Key` (a mesma `PONTE_FPSL_SEGREDO` da outra ponte), comparada em
    tempo constante; segredo vazio nunca vale. Só leitura, e só os campos do
    contrato: ver `ponte_interno`.
    """
    if not ponte_interno.chave_vale(request.headers.get("x-ponte-key")):
        raise HTTPException(status_code=401, detail="chave da ponte ausente ou errada")
    return ponte_interno.atendentes()


@app.get("/api/ponte-fpsl/atendentes/{atendente_id}/acessos")
def ponte_fpsl_acessos(atendente_id: int, request: Request, dias: int = 30):
    """Entrada e última atividade por dia + o agente do MicroSIP de UMA pessoa,
    para os diálogos da ficha interna do FPSL (08/12/2026). Mesma chave e mesma
    regra da rota acima: só leitura, campos escolhidos um a um."""
    if not ponte_interno.chave_vale(request.headers.get("x-ponte-key")):
        raise HTTPException(status_code=401, detail="chave da ponte ausente ou errada")
    return ponte_interno.acessos(atendente_id, dias)


@app.get("/api/ponte-fpsl/contatos")
def ponte_fpsl_contatos(documento: str, request: Request):
    """Os contatos de uma entidade, para a ficha do FPSL (09/12/2026, mescla 2.3).
    Mesma chave e mesma regra das rotas acima: só leitura, campos um a um."""
    if not ponte_interno.chave_vale(request.headers.get("x-ponte-key")):
        raise HTTPException(status_code=401, detail="chave da ponte ausente ou errada")
    return ponte_cadastro.contatos(documento)


# ---------------------------------------------------------------- webhook

def _segredo_de_webhook_vale(recebido: str) -> bool:
    """Confere contra o segredo em vigor e, durante rotação, contra o anterior.

    🚨 `compare_digest` NOS DOIS, e sem atalho. Comparar com `==` vazaria o
    tamanho do prefixo certo pelo tempo de resposta -- num endpoint público,
    que aceita quantas tentativas quiserem fazer.

    ⚠️ AS DUAS COMPARAÇÕES SEMPRE ACONTECEM. Escrever
    `vale(atual) or vale(anterior)` faria o `or` curto-circuitar e o tempo de
    resposta passaria a contar quantos segredos estão ativos. É pouca coisa,
    mas é grátis não vazar.

    ⚠️ Segredo vazio nunca vale: `.env` sem a chave não pode abrir o endpoint.
    """
    atual = bool(settings.webhook_segredo) and secrets.compare_digest(
        recebido, settings.webhook_segredo)
    anterior = bool(settings.webhook_segredo_anterior) and secrets.compare_digest(
        recebido, settings.webhook_segredo_anterior)
    return atual or anterior


@app.post("/api/webhook/evolution/{segredo}")
async def receber_webhook(segredo: str, request: Request):
    """O Evolution empurra os eventos aqui. SEM sessão -- quem chama é máquina.

    🚨 Este endpoint é PÚBLICO. O Evolution roda em container e não alcança o
    `127.0.0.1` do host, então a chamada entra pelo nginx. O que o protege é o
    `segredo` no caminho, de 43 caracteres, que sai do `.env`.

    🚨 Responder 200 rápido é a regra número um do projeto. Se demorar, o
    Evolution considera falha e reenvia -- e o problema piora sozinho. Aqui só
    se grava o corpo cru; interpretar é outro passo, lendo da tabela.

    🚨 E responde 200 mesmo quando algo dá errado do nosso lado. Devolver 500
    faria o Evolution reenviar a mesma mensagem indefinidamente contra um
    sistema que já falhou nela. O erro fica no log, com o req_id.
    """
    if not _segredo_de_webhook_vale(segredo):
        # 404 e não 403: quem errou o segredo não precisa saber que acertou a rota.
        raise HTTPException(status_code=404, detail="Não encontrado.")

    try:
        corpo = await request.json()
    except Exception:
        corpo = {"corpo_ilegivel": (await request.body()).decode(
            "utf-8", "replace")[:4000]}

    try:
        # `def` normal numa thread: o banco é bloqueante, e a regra do
        # `asyncio.to_thread` com `async def` já custou caro neste projeto.
        resultado = await asyncio.to_thread(registro_webhook.registrar, corpo)
        # 🟡 S16, 15/09: acorda o processador em vez de deixá-lo dormir o
        # resto dos 5 s. Aqui estamos DENTRO do event loop (`async def`), que
        # é o que torna o `set()` seguro -- ver o comentário em `conversas`.
        conversas.cutucar()
        return resultado
    except Exception as e:
        log.exception("req=%s webhook falhou ao gravar", request.state.req_id)
        return {"ok": False, "erro": type(e).__name__}


@app.get("/api/webhook/eventos")
def eventos_do_webhook(limite: int = 20,
                       usuario: dict = Depends(auth.requer_tela("CFG_8.1"))):
    """Os últimos eventos, para conferir o formato real depois do pareamento.

    ⚠️ A permissão passou de CFG_1.1 para CFG_8.1 em 15/09, quando a tela que
    consome isto passou a existir (S13). Antes ela pedia a permissão da tela
    de Canais porque não havia tela própria -- e permissão emprestada é o que
    faz uma rota parar de responder no dia em que os perfis mudam. Conferido
    antes de trocar: nenhum outro ponto do frontend chama estas duas rotas.
    """
    return {"resumo": registro_webhook.resumo(),
            "eventos": registro_webhook.ultimos(limite)}


@app.get("/api/webhook/eventos/{evento_id}")
def payload_do_webhook(evento_id: int,
                       usuario: dict = Depends(auth.requer_tela("CFG_8.1"))):
    """O corpo cru de um evento. É o que se lê depois da primeira mensagem
    real, para saber se o formato bate com o que os parsers supõem."""
    achado = registro_webhook.payload(evento_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Evento não encontrado.")
    return achado


# ------------------------------------------------------ cadastro (CAD_1.1/1.2)

@app.get("/api/clientes")
def listar_clientes(busca: str = "", pagina: int = 1, por_pagina: int = 50,
                    apenas_ativos: bool = False,
                    usuario: dict = Depends(auth.requer_tela("CAD_1.1"))):
    """CAD_1.1 — os clientes, com busca que entende telefone.

    🚨 A busca não é por igualdade do que foi digitado. `18 99811-6168`,
    `(18) 9811-6168` e `5518998116168` acham a mesma pessoa, porque o termo
    passa pelo normalizador antes de virar consulta. A interpretação volta
    junto na resposta: quem procurou um telefone precisa saber se foi isso que
    o sistema entendeu.
    """
    return cadastro.listar_clientes(busca, pagina, por_pagina, apenas_ativos)


@app.get("/api/clientes/{cliente_id}")
def ver_cliente(cliente_id: int,
                usuario: dict = Depends(auth.requer_tela("CAD_1.1"))):
    """A ficha: cadastro, contatos, telefones, últimas conversas e e-mails.

    ⚠️ A ficha passou a levar a algum lugar (25/08). Antes ela mostrava dados
    e acabava ali -- quem abria um cliente para saber "já falamos com essa
    empresa?" tinha de ir para a caixa de entrada e buscar pelo nome.
    """
    achado = cadastro.ficha_do_cliente(cliente_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Cliente não encontrado.")
    return achado


@app.get("/api/contatos")
def listar_contatos(busca: str = "", pagina: int = 1, por_pagina: int = 50,
                    apenas_ativos: bool = False, relacoes: str = "",
                    usuario: dict = Depends(auth.requer_tela("CAD_1.2"))):
    """`relacoes` é a lista de chips separada por vírgula, e combina com a
    busca: procurar "silva" entre os fornecedores é uma pergunta só."""
    escolhidas = [r.strip() for r in relacoes.split(",") if r.strip()]
    return cadastro.listar_contatos(busca, pagina, por_pagina, apenas_ativos,
                                    relacoes=escolhidas or None)


@app.get("/api/contatos/{contato_id}")
def ver_contato(contato_id: int,
                usuario: dict = Depends(auth.requer_tela("CAD_1.2"))):
    achado = cadastro.contato(contato_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Contato não encontrado.")
    return achado


class RelacaoEntrada(BaseModel):
    relacao: str


@app.put("/api/contatos/{contato_id}/relacao")
def definir_relacao_contato(contato_id: int, dados: RelacaoEntrada,
                            usuario: dict = Depends(auth.requer_tela("CAD_1.2"))):
    """O que a pessoa é para a Movisat: cliente, fornecedor, técnico, lead…

    🚨 NÃO EXISTE CHAVE DURA QUE DIGA QUEM É FORNECEDOR -- conferido em 12/08.
    Quem classifica é gente. O sync deixou de escrever este campo na migração
    031: ele casa por número e não opina sobre o que a pessoa é.
    """
    resultado = cadastro.definir_relacao(contato_id, dados.relacao)
    if not resultado["ok"]:
        codigo = 404 if "não encontrado" in resultado["motivo"] else 400
        raise HTTPException(status_code=codigo, detail=resultado["motivo"])
    return resultado


class RelacaoEmLote(BaseModel):
    ids: list[int]
    relacao: str


@app.put("/api/contatos/relacao-em-lote")
def definir_relacao_em_lote(dados: RelacaoEmLote,
                            usuario: dict = Depends(auth.requer_tela("CAD_1.2"))):
    """Marca o tipo de vários contatos de uma vez.

    🚨 SEM LOTE A BASE NUNCA FICA HONESTA. 1.750 dos 1.754 contatos dizem
    "cliente" porque até a migração 031 o sync gravava essa palavra literal --
    e ninguém corrige 1.750 linhas uma a uma. É esta rota que destrava o
    interruptor de automação por tipo: ligar boas-vindas para "cliente" com a
    base como está hoje alcançaria quase todo mundo.
    """
    resultado = cadastro.definir_relacao_em_lote(dados.ids, dados.relacao)
    if not resultado["ok"]:
        raise HTTPException(status_code=400, detail=resultado["motivo"])
    return resultado


@app.get("/api/contatos/por-telefone/{numero}")
def contatos_por_telefone(numero: str,
                          usuario: dict = Depends(auth.requer_tela("CAD_1.2"))):
    """Quem responde por um número. É o que o webhook vai usar no passo 4.

    ⚠️ Devolve LISTA. Dez números da base estão em mais de um contato -- um
    deles em oito -- porque são centrais de empresa repetidas no cadastro de
    cada filial. Escolher um arbitrariamente aqui esconderia a ambiguidade de
    quem vai atender.
    """
    return cadastro.por_telefone(numero)


# ---------------------------------------------------------------- sync (CFG_3.1)

@app.get("/api/sync")
def estado_do_sync(usuario: dict = Depends(auth.requer_tela("CFG_3.1"))):
    """CFG_3.1 — o que o banco tem, quando foi a última leitura, e se a API está de pé.

    🚨 As três coisas são perguntas diferentes. "1.050 clientes" não diz nada
    sobre o Harmonit estar respondendo, e é assim que se descobre tarde demais
    que a base parou de atualizar há uma semana.
    """
    return sync_harmonit.resumo()


@app.post("/api/sync/agora")
async def sincronizar_agora(request: Request,
                            usuario: dict = Depends(auth.requer_tela("CFG_3.1"))):
    """O botão "sincronizar agora" do escopo, item 3.

    🚨 `asyncio.to_thread` recebe uma função NORMAL. Com `async def` ele roda a
    corrotina dentro da thread, ninguém a aguarda, e o único sinal é um
    `RuntimeWarning` invisível em produção. `sync_harmonit.executar` é `def`
    de propósito, e é o que torna isso seguro.

    ⚠️ `atendente_id` vai None: o cadastro de atendentes é a CAD_2.1, que ainda
    não existe. A coluna tem FK, então gravar um id inventado quebraria.
    """
    try:
        resultado = await asyncio.to_thread(
            sync_harmonit.executar, "manual", None, None, None)
    except sync_harmonit.SyncJaEmAndamento as e:
        raise HTTPException(status_code=409, detail=str(e))

    if resultado.get("erro"):
        log.warning("req=%s sync manual terminou com erro: %s",
                    request.state.req_id, resultado["erro"])
    return resultado


# ------------------------------------------------ atendimento (ATD_1.1/1.2/1.3)

# 🚨 AS ROTAS LITERAIS DE /api/conversas VÊM ANTES DE {conversa_id}.
# Declarada depois, `/api/conversas/buscar-empresa` casa com o parâmetro e
# o FastAPI tenta ler "buscar-empresa" como inteiro: 422, e a gaveta recebe
# um corpo sem `itens` -- "nenhuma empresa" para toda busca, sem erro à
# vista. É a mesma regra que o roteador do Vue já carrega para
# /atendimento/fila, cometida de novo aqui.
@app.get("/api/conversas/{conversa_id}/empresas")
def empresas_da_conversa(conversa_id: int,
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """As empresas que o telefone desta conversa alcança.

    🚨 Vem por rota própria, e não dentro do detalhe da conversa, porque é
    consulta sob demanda: a maioria das conversas tem uma empresa só, e
    carregar o grupo inteiro em toda abertura seria trabalho por nada.
    """
    return conversas.empresas_do_telefone(conversa_id)


class NotasVistas(BaseModel):
    # Teto de 200: isto vem do navegador, e a tela manda o que está visível.
    ids: list[int] = Field(default_factory=list, max_length=200)


@app.post("/api/conversas/{conversa_id}/notas/vistas")
def marcar_notas_vistas(conversa_id: int, corpo: NotasVistas,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 15/10, Bloco 12: carimba "visto por" nas notas que apareceram na tela.

    🚨 QUEM SABE O QUE ESTÁ VISÍVEL É A TELA, e por isso ela é que manda os
    ids. O backend não confia neles para nada além disto: só carimba nota
    DESTA conversa, e só a partir do dia em que o registro passou a existir.

    ⚠️ Sem vínculo de atendimento não há quem carimbar, e isso não é erro: a
    rota responde 0 e segue. Levantar 400 faria a tela mostrar erro para quem
    só estava lendo.
    """
    quantas = conversas.marcar_notas_vistas(
        conversa_id, corpo.ids, _atendente_do_usuario(usuario))
    return {"ok": True, "novas": quantas}


@app.get("/api/conversas/{conversa_id}/contatos-da-empresa")
def contatos_da_empresa_da_conversa(
        conversa_id: int,
        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Os outros contatos da empresa vinculada a esta conversa (Bloco 6, 15/10).

    🚨 `ATD_1.2` de propósito, como a rota de empresas e a de ligações: é
    consulta da conversa. A rota de cadastro (`/api/clientes/{id}`) é
    `CAD_1.1` e daria 403 justamente para quem atende.

    ⚠️ Lista vazia vem com `motivo` -- "sem_cadastro" não é a mesma coisa que
    "empresa sem outro contato", e a tela precisa dizer qual é o caso.
    """
    r = conversas.contatos_da_empresa(conversa_id)
    if r["motivo"] == "conversa_inexistente":
        # 404, e não corpo vazio: é o mesmo trato da rota irmã de ligações --
        # conversa que não existe é erro de quem chamou, não lista vazia.
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    return r


@app.get("/api/conversas/{conversa_id}/ligacoes")
def ligacoes_da_conversa(conversa_id: int, dias: int = ligacoes_consulta.DIAS_PADRAO_FICHA,
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """As ligações do telefone desta conversa, para o modal do botão Ligações.

    🔵 *"aqui na conversa, o modal só trará ultimos 7 dias, para mais dias um
    botão vai levar para a aba Ligações"*.

    🚨 É `ATD_1.2`, a permissão da própria conversa — não a da aba Ligações.
    Quem atende vê as ligações do número que está atendendo; a aba (com o
    histórico de todos) é outra permissão, e nasce só do owner.

    ⚠️ Devolve `cobertura` junto: a tela precisa poder dizer que só aparecem
    ligações de ramais com agente instalado. Sem isso ela afirmaria "nenhuma
    ligação" onde a verdade é "aquele PC não manda".
    """
    conversa = banco.um("SELECT telefone_e164 FROM conversa WHERE id = %s", (conversa_id,))
    if not conversa:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    if not conversa["telefone_e164"]:
        # Grupo não tem ficha, e sem número não há o que consultar.
        return {"dias": dias, "telefone_e164": None, "total": 0,
                "por_sentido": {s: [] for s in ligacoes.SENTIDOS},
                "cobertura": {"com_agente": 0, "atendentes": 0}}
    return ligacoes_consulta.do_telefone(conversa["telefone_e164"], dias)


@app.get("/api/agendamento/clientes")
def clientes_para_agendar(meses: int = 6,
                          usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Os clientes que podem receber agendamento — a etapa 2 da aba Agendar.

    🔵 Decisão 5 dele (19/10): lista **só clientes com OS em aberto** nos
    últimos 6 meses.

    🚨 O NOME SAI DAQUI, A CONTAGEM SAI DE LÁ. O FPSL devolve `cliente_id` do
    Harmonit e quantas OS; o nome vem do cadastro deste lado, cruzado pelo
    `harmonit_id`. Mandar o nome pelo FPSL criaria uma segunda versão do
    cadastro, e as duas divergiriam no primeiro cliente renomeado.

    ⚠️ Cliente com OS e **sem cadastro aqui** não é descartado: ele volta com
    `nome: null` e `sem_cadastro: true`. Sumir com ele faria a lista mentir
    por omissão -- a OS existe, o agendamento é possível, falta o cadastro.
    """
    try:
        contagem = fpsl_ponte.clientes_com_os(meses=meses)
    except fpsl_ponte.FpslIndisponivel as e:
        # 🚨 503 E NÃO LISTA VAZIA. Vazio aqui faria a tela dizer "nenhum
        # cliente", e o operador agendaria por cima de serviço existente.
        raise HTTPException(status_code=503, detail=str(e))

    if not contagem:
        return {"meses": meses, "clientes": []}

    cadastrados = banco.varios(
        "SELECT id, nome, harmonit_id FROM cliente WHERE harmonit_id = ANY(%s)",
        (list(contagem),),
    )
    por_harmonit = {c["harmonit_id"]: c for c in cadastrados}
    clientes = [
        {
            "harmonit_id": hid,
            "cliente_id": (por_harmonit.get(hid) or {}).get("id"),
            "nome": (por_harmonit.get(hid) or {}).get("nome"),
            "sem_cadastro": hid not in por_harmonit,
            "quantas_os": quantas,
        }
        for hid, quantas in contagem.items()
    ]
    # Com nome primeiro, em ordem alfabética: a busca da etapa 2 é por nome, e
    # quem não tem nome não seria achado por ela de todo jeito.
    clientes.sort(key=lambda c: (c["sem_cadastro"], (c["nome"] or "").upper()))
    return {"meses": meses, "clientes": clientes}


@app.get("/api/agendamento/clientes/{harmonit_id}/os")
def os_do_cliente_para_agendar(harmonit_id: str, meses: int = 6, abertas: int = 1,
                               usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """As OS daquele cliente, para marcar uma ou várias.

    ⚠️ `veiculos` vem vazio com frequência: só 236 das 572 OS têm oficina, e é
    da oficina que sai a placa. A tela tem de dizer "sem placa registrada" em
    vez de desenhar uma coluna em branco.
    """
    try:
        lista = fpsl_ponte.os_do_cliente(harmonit_id, meses=meses, abertas=bool(abertas))
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))
    return {
        "harmonit_id": harmonit_id,
        "meses": meses,
        "os": lista,
        # Quantas já estão presas a um compromisso ativo -- a tela marca e não
        # deixa escolher de novo (uma OS não entra em dois agendamentos ativos).
        "ja_agendadas": agendamento.os_ja_agendadas([o["numero_os"] for o in lista]),
    }


class ItemDeOrcamento(BaseModel):
    servico: str = Field(min_length=1, max_length=120)
    preco_unit: str = Field(min_length=1, max_length=20)
    quantidade: str = Field(min_length=1, max_length=20)
    unidade: str = Field(default="un", max_length=4)
    # 🆕 11/12 (migração 149): de qual OS do orçamento é esta linha. Vazio = a
    # regra decide (`orcamento.valores_por_os`).
    os: list[int] = Field(default_factory=list, max_length=30)


class OrcamentoEntrada(BaseModel):
    ordens: list[int] = Field(default_factory=list, max_length=30)
    itens: list[ItemDeOrcamento] = Field(min_length=1, max_length=30)


@app.get("/api/orcamento/catalogo")
def catalogo_do_orcamento(conversa_id: int | None = None,
                          usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Os serviços que o modal oferece, e o próximo número.

    🔵 04/11: deixou de ser lista fechada. São as duas de sempre (decisão 12,
    21/10) **mais os serviços com preço na ficha daquele técnico** -- ele pediu
    *"os da ficha + as duas de sempre"*.

    🚨 DE QUEM É O PREÇO NÃO VEM DO NAVEGADOR. A rota recebe `conversa_id` e o
    SERVIDOR descobre o técnico (`_tecnico_da_conversa`), que é a mesma régua da
    calculadora de KM. Aceitar `tecnico_contato_id` no parâmetro deixaria
    qualquer um com a tela ler a tabela de preço de outro técnico.

    ⚠️ `conversa_id` é OPCIONAL: sem ele, a resposta é a de antes de 04/11. E
    conversa que não é de técnico cai no mesmo lugar -- `_tecnico_da_conversa`
    devolve `None`, e o catálogo volta a ser só as duas fixas.
    """
    tecnico_id = _tecnico_da_conversa(conversa_id) if conversa_id else None
    return {"catalogo": orcamento_mod.catalogo(tecnico_id),
            "tecnico_contato_id": tecnico_id,
            "proximo_numero": orcamento_mod.proximo_numero()}


@app.get("/api/conversas/{conversa_id}/orcamentos")
def orcamentos_da_conversa(conversa_id: int,
                           usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    return {"orcamentos": orcamento_mod.da_conversa(conversa_id)}


class ConviteDeFormulario(BaseModel):
    slug: str


@app.post("/api/conversas/{conversa_id}/link-de-formulario", status_code=201)
def criar_convite_de_formulario(
        conversa_id: int, corpo: ConviteDeFormulario,
        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Monta o link do formulario ja preenchido com o que a casa sabe do
    cliente desta conversa. 🔵 Pedido dele, 11/11.

    🚨 **A ROTA NAO MANDA MENSAGEM NENHUMA.** Ela devolve o link, e quem manda
    e a pessoa, escrevendo. Mensagem ao cliente e irreversivel, e a regua da
    casa e confirmacao antes de enviar -- entao o gesto fica com quem fala.

    ⚠️ **As sugestoes saem do CADASTRO, nao da conversa lida.** Nada e
    adivinhado do texto das mensagens; fato que nao esta no cadastro nasce
    vazio, como hoje.
    """
    conversa = banco.um("SELECT id FROM conversa WHERE id = %s",
                        (int(conversa_id),))
    if not conversa:
        raise HTTPException(status_code=404, detail="Esta conversa não existe.")
    try:
        fatos = formularios_mod.fatos_da_conversa(conversa_id)
        sugeridos = formularios_mod.valores_sugeridos(corpo.slug, fatos)
        return formularios_mod.criar_convite(
            corpo.slug, sugeridos, conversa_id=conversa_id,
            criado_por=usuario.get("id"))
    except formularios_mod.FormularioNaoExiste:
        # ⚠️ A frase diz o que resolve: formulario desligado volta com o
        # interruptor da `FRM_1.1`, e isso e gesto de owner, nao erro de quem
        # clicou.
        raise HTTPException(
            status_code=404,
            detail="Este formulário não está publicado agora.")


@app.get("/api/conversas/{conversa_id}/links-de-formulario")
def convites_desta_conversa(
        conversa_id: int,
        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Os convites que sairam desta conversa, do mais novo para o mais velho.

    ⚠️ **Sem os valores**: a tela nao precisa deles, e mostra-los poria a
    ficha do cliente numa lista. O que volta e qual formulario, quando, quem,
    e se ja foi aberto ou enviado.

    🚨 **DEVOLVE TAMBEM OS FORMULARIOS ATIVOS**, e e de proposito: a lista
    tambem existe em `/api/formularios`, mas aquela rota pede `FRM_1.1`, que e
    tela **owner**. O botao mora na conversa, cuja permissao e `ATD_1.2`
    (atendimento). Mandar a tela buscar la deixaria NOVE DE DEZ atendentes com
    a lista vazia ou com 403 -- a porta trancada de sempre: tela certa,
    permissao de outro. Uma chamada so, pela permissao de quem atende.
    """
    return {
        "convites": formularios_mod.convites_da_conversa(conversa_id),
        "formularios": formularios_mod.ativos_para_convite(),
    }


def _orcamento_os():
    """Import tardio: o módulo só existe para a emissão e a edição."""
    from . import orcamento_os
    return orcamento_os


@app.post("/api/conversas/{conversa_id}/orcamento")
def emitir_orcamento(conversa_id: int, entrada: OrcamentoEntrada,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Emite o orçamento e **manda o PDF na conversa**.

    🚨 O número só se gasta aqui, com o PDF já montado. O modal aberto e
    fechado não consome numeração.
    """
    conversa = banco.um(
        """SELECT c.id, c.contato_id, ct.nome AS contato_nome, ct.relacao,
                  ct.harmonit_tecnico_id, ct.harmonit_tecnico_nome,
                  ct.harmonit_vinculo_origem,
                  (SELECT e164 FROM contato_telefone
                    WHERE contato_id = ct.id
                    ORDER BY principal DESC, id LIMIT 1) AS e164
             FROM conversa c LEFT JOIN contato ct ON ct.id = c.contato_id
            WHERE c.id = %s""", (conversa_id,))
    if not conversa:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    if not conversa["contato_id"]:
        # O orçamento sai NO NOME DO TÉCNICO: sem contato não há de quem.
        raise HTTPException(
            status_code=400,
            detail="Esta conversa não tem contato cadastrado — o orçamento "
                   "sai no nome do técnico.")

    # 🔵 21/10, decisão dele: o documento leva **o nome do cadastro do
    # Harmonit**, achado pelo TELEFONE do contato (o e-mail do técnico lá é o
    # telefone dele). *"mesmo que nomeiem errado, ele vai trazer no orcamento
    # o nome do cadastro harmonit"*.
    #
    # ⚠️ Não achar NÃO impede emitir: cai no nome do contato e a resposta diz
    # isso, para a tela avisar. Orçamento preso por causa de um cadastro
    # desencontrado seria pior que um nome fora do padrão.
    nome_no_documento = conversa["contato_nome"] or ""
    cadastro = {"achado": False}
    if conversa["harmonit_tecnico_nome"]:
        # 🔵 21/10: o VÍNCULO GRAVADO manda. É ele que a varredura diária
        # mantém, e é por ele que a exceção dele (6168 → Iago) funciona --
        # pelo telefone, aquele número nunca acharia o Iago.
        nome_no_documento = conversa["harmonit_tecnico_nome"]
        cadastro = {"achado": True, "nome": nome_no_documento,
                    "tecnico_id": conversa["harmonit_tecnico_id"],
                    "origem": conversa["harmonit_vinculo_origem"]}
    elif conversa["e164"]:
        cadastro = fpsl_ponte.tecnico_do_harmonit(conversa["e164"])
        if cadastro.get("achado"):
            nome_no_documento = cadastro["nome"]

    def enviar(dados, mime, nome, legenda):
        # 🚨 `legenda` É POSICIONAL em `responder_com_arquivo`, e omiti-la
        # estourava DEPOIS do commit: em 21/10 isso gastou o número 1 e
        # devolveu 500 para uma emissão que tinha dado certo.
        return conversas.responder_com_arquivo(
            conversa_id, dados, mime, nome, legenda, usuario.get("id"))

    try:
        emitido = orcamento_mod.emitir(
            conversa_id=conversa_id,
            tecnico_contato_id=conversa["contato_id"],
            tecnico_nome=nome_no_documento,
            ordens=entrada.ordens,
            itens=[i.model_dump() for i in entrada.itens],
            criado_por=usuario.get("id"),
            enviar_na_conversa=enviar,
            # 🆕 11/12, dele: salvar o orçamento já grava o valor na OS (com o
            # interruptor `orcamento_escreve_os` ligado). Nunca derruba a emissão.
            gravar_na_os=lambda oid: _orcamento_os().gravar(oid, por=usuario.get("nome")),
        )
        emitido["tecnico_nome"] = nome_no_documento
        emitido["tecnico_do_harmonit"] = cadastro
        return emitido
    except orcamento_mod.SemNumeracao as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/conversas/{conversa_id}/orcamento/{orcamento_id}/reenviar")
def reenviar_orcamento(conversa_id: int, orcamento_id: int,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Remonta e manda de novo um orçamento já emitido.

    🚨 NÃO GASTA NÚMERO NOVO. Existe para o caso em que o documento foi
    gerado e o envio falhou: emitir outro deixaria dois números para o mesmo
    serviço.
    """
    def enviar(dados, mime, nome, legenda):
        return conversas.responder_com_arquivo(
            conversa_id, dados, mime, nome, legenda, usuario.get("id"))

    try:
        # 🆕 10/12: quem reenviou vai para o log interno do orçamento.
        return orcamento_mod.reenviar(orcamento_id, enviar, usuario.get("id"))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── ORC_1.1: a aba Orçamentos (26/10) ──────────────────────────────────────
#
# 🔵 *"Painel de orçamento salvo para consulta apenas; Consultar em grid os
# orçamentos aba nova 'Orçamentos' (como das ligações)"*.
#
# 🆕 10/12, dele: a aba EDITA o orçamento (`EditarOrcamento.vue`, rotas em
# `rotas_orcamento_1012.py`): mesmo número, versão +1, PDF "Versão N - substitui
# a anterior" reenviado ao técnico, motivo obrigatório e log interno sempre
# (criado/editado/reenviado/cancelado). TRAVA DO SERVIDOR: OS fora da etapa 1
# (`movimentacao`) da aba 2 do Financeiro, em lote, orçamento cancelado ou FPSL
# sem resposta -> não edita (daria conflito com o fechamento dos técnicos).
#
# 🚨 O PDF NÃO GANHA ROTA NOVA. Ele é uma `midia` de `sala_id` nulo, e
# `/api/midia/{id}/ver` já serve esse caso a quem tem `ATD_1.2` -- a mesma
# permissão desta aba. Medido em 26/10 nos três orçamentos emitidos. Rota
# própria seria um segundo caminho para o mesmo arquivo.
#
# ⚠️ Não existe exportar: ele pediu *"para consulta apenas"*. Na LIG_1.1 o
# exportar obrigou a gravar quem exportou (`ligacao_exportacao`), porque é dado
# de cliente saindo do sistema -- aqui seria o mesmo, e é frente própria.


class CancelamentoDeOrcamento(BaseModel):
    motivo: str = Field(default="", max_length=500)


@app.post("/api/orcamentos/{orcamento_id}/cancelar")
def cancelar_orcamento(orcamento_id: int, entrada: CancelamentoDeOrcamento,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🆕 09/12 (M9), dele: "3 sim" -- MARCA como cancelado, com motivo.

    🚨 Mesma tela de quem EMITE (`ATD_1.2`). Não apaga nada e não desfaz nada
    externo (o PDF que foi na conversa continua lá): só registra. Motivo vazio
    é 422; já cancelado é 409; inexistente é 404.
    """
    if not orcamento_mod.tem_cancelamento():
        raise HTTPException(status_code=503,
                            detail="Cancelamento indisponível: falta a migração 140.")
    try:
        return orcamento_mod.cancelar(orcamento_id, motivo=entrada.motivo,
                                      atendente_id=usuario.get("id"))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except orcamento_mod.JaCancelado as e:
        raise HTTPException(status_code=409, detail=str(e))
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/orcamentos")
def listar_orcamentos(de: str | None = None, ate: str | None = None,
                      numero: str | None = None,
                      tecnico_contato_id: int | None = None,
                      atendente_id: int | None = None,
                      os_numero: str | None = None,
                      com_pdf: bool | None = None,
                      pagina: int = 1,
                      por_pagina: int = orcamento_consulta.POR_PAGINA,
                      usuario: dict = Depends(auth.requer_tela("ORC_1.1"))):
    """O grid da aba. A soma vem do filtro inteiro, não da página."""
    try:
        return orcamento_consulta.consultar(
            pagina=pagina, por_pagina=por_pagina, de=de, ate=ate, numero=numero,
            tecnico_contato_id=tecnico_contato_id, atendente_id=atendente_id,
            os_numero=os_numero, com_pdf=com_pdf)
    except operacao.DadoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/orcamentos/filtros")
def filtros_de_orcamento(usuario: dict = Depends(auth.requer_tela("ORC_1.1"))):
    """Quem aparece nos dois seletores da aba.

    ⚠️ Sai dos ORÇAMENTOS, não do cadastro: seletor que oferece técnico sem
    orçamento nenhum devolve grid vazio e parece defeito da tela.
    """
    return {"tecnicos": orcamento_consulta.tecnicos(),
            "atendentes": orcamento_consulta.atendentes()}


class NumeracaoEntrada(BaseModel):
    proximo_numero: int = Field(ge=1, le=99_999_999)


@app.get("/api/config/orcamento-numero")
def ler_numeracao(usuario: dict = Depends(auth.requer_tela("CFG_13.1"))):
    """A aba `CFG_13.1`, exclusiva do owner (🔵 decisão 9 dele)."""
    return {"proximo_numero": orcamento_mod.proximo_numero()}


@app.put("/api/config/orcamento-numero")
def gravar_numeracao(entrada: NumeracaoEntrada,
                     usuario: dict = Depends(auth.requer_tela("CFG_13.1"))):
    orcamento_mod.definir_proximo_numero(entrada.proximo_numero)
    return {"proximo_numero": orcamento_mod.proximo_numero()}


# ===========================================================================
# CFG_15.1 — A PERMISSÃO DOS PAINÉIS, por pessoa e por aba (06/11)
# ===========================================================================
# 🔵 Pedido dele: *"em configuração, crie uma aba de permissão para os paineis,
# ali vou definir quem pode ver o que e por aba tbm, como notará que o pós venda
# ja possui abas"*.
#
# 🚨 AS DUAS ROTAS SÃO `CFG_15.1`, QUE É `owner` — e `CFG_15.1` NÃO é do grupo
# "Painéis", então ela não pode ser concedida por ela mesma. Escrito de
# propósito: ninguém se concede a própria chave.
class PermissaoDePainel(BaseModel):
    """A linha inteira de UMA pessoa, e não um clique.

    🚨 `codigos` É O ESTADO COMPLETO dela, porque é isso que faz desmarcar
    revogar. ⚠️ Lista vazia é válida e significa *"nenhum painel"* — não é
    campo faltando.
    """
    atendente_id: int = Field(ge=1)
    codigos: list[str] = Field(default_factory=list, max_length=50)


@app.get("/api/config/permissao-paineis")
def ler_permissao_paineis(
        usuario: dict = Depends(auth.requer_tela("CFG_15.1"))):
    """A grade pronta: as telas de painel, as pessoas ativas e as marcas."""
    return permissao_paineis.grade()


@app.put("/api/config/permissao-paineis")
def gravar_permissao_paineis(
        entrada: PermissaoDePainel,
        usuario: dict = Depends(auth.requer_tela("CFG_15.1"))):
    """Grava a linha de uma pessoa e DEVOLVE A GRADE RELIDA.

    ⚠️ Devolve a grade inteira, e não um `ok`: a tela redesenha do que o banco
    respondeu, e não do que ela achava que tinha mandado. Tela que confia no
    próprio palpite é como `M12` começa.

    🚨 CÓDIGO FORA DOS PAINÉIS É 422, e não 500 nem 200 calado: a recusa é de
    REGRA (só o grupo "Painéis" é concedível), e quem a lê precisa saber o que
    foi recusado.
    """
    try:
        permissao_paineis.definir(entrada.atendente_id, entrada.codigos,
                                  concedida_por=usuario.get("id"))
    except permissao_paineis.TelaNaoConcedivel as e:
        raise HTTPException(status_code=422, detail=str(e))
    return permissao_paineis.grade()


class PaginaDePermissao(BaseModel):
    """🆕 09/12: a PÁGINA inteira de um grupo (Painéis, Financeiro, ...)."""
    grupo: str = Field(min_length=1, max_length=40)
    linhas: list[PermissaoDePainel] = Field(default_factory=list, max_length=200)


@app.put("/api/config/permissao-paineis/pagina")
def gravar_pagina_de_permissao(
        entrada: PaginaDePermissao,
        usuario: dict = Depends(auth.requer_tela("CFG_15.1"))):
    """🆕 09/12: grava a PÁGINA de um grupo de uma vez e DEVOLVE A GRADE RELIDA.

    🔵 Dele: *"botão de salvar por página e não por linha"*. Tudo ou nada: uma
    linha recusada não deixa a página pela metade (422 com o motivo).
    """
    try:
        permissao_paineis.definir_pagina(
            entrada.grupo, [l.model_dump() for l in entrada.linhas],
            concedida_por=usuario.get("id"))
    except permissao_paineis.TelaNaoConcedivel as e:
        raise HTTPException(status_code=422, detail=str(e))
    return permissao_paineis.grade()



# 🆕 09/12: a passagem para o painel do FPSL (telas migradas do Financeiro,
# Contratual e Cadastro). Regras em `movizap/ponte_painel_fpsl.py`.
@app.api_route("/api/fpsl/{caminho:path}",
               methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def passagem_painel_fpsl(caminho: str, request: Request,
                               usuario: dict = Depends(auth.get_usuario)):
    try:
        ponte_painel_fpsl.conferir(usuario, caminho)
    except ponte_painel_fpsl.CaminhoFechado:
        raise HTTPException(status_code=404, detail="Caminho fora da ponte.")
    except ponte_painel_fpsl.SemTela:
        raise HTTPException(status_code=403, detail="Sem permissão para esta tela.")
    corpo = await request.body()
    try:
        r = await run_in_threadpool(
            ponte_painel_fpsl.repassar, usuario, request.method, caminho,
            request.url.query, corpo, request.headers.get("content-type"))
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="O FPSL não respondeu no tempo.")
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Não foi possível falar com o FPSL.")
    cab = {}
    if r.headers.get("content-disposition"):
        cab["Content-Disposition"] = r.headers["content-disposition"]
    return Response(content=r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type"), headers=cab)

# 🆕 14/12: a passagem para o FPSL INTERNO (o novo; serviço próprio, 127.0.0.1).
# O FPSL atual segue pela rota acima e não se mexe. Regras em
# `movizap/ponte_fpsl_interno.py`.
@app.api_route("/api/fpsl-interno/{caminho:path}",
               methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def passagem_fpsl_interno(caminho: str, request: Request,
                                usuario: dict = Depends(auth.get_usuario)):
    try:
        ponte_fpsl_interno.conferir(usuario, caminho, request.method)
    except ponte_fpsl_interno.CaminhoInvalido:
        raise HTTPException(status_code=404, detail="Caminho inválido.")
    except ponte_fpsl_interno.SemTela:
        raise HTTPException(status_code=403, detail="Sem permissão para esta tela.")
    corpo = await request.body()
    try:
        r = await run_in_threadpool(
            ponte_fpsl_interno.repassar, usuario, request.method, caminho,
            request.url.query, corpo, request.headers.get("content-type"))
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="O FPSL interno não respondeu no tempo.")
    except (httpx.HTTPError, OSError):
        raise HTTPException(status_code=502, detail="Não foi possível falar com o FPSL interno.")
    cab = {}
    if r.headers.get("content-disposition"):
        cab["Content-Disposition"] = r.headers["content-disposition"]
    return Response(content=r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type"), headers=cab)


# 🆕 14/12: enviar a OS ao cliente, por WhatsApp ou e-mail (tela OPE_1.1).
# 🔵 Dele: "como botões apenas, que enviam para o contato do cliente que vem na
# OS -igual do harmonit-", e a flag "Enviar OS ao Cliente" do Finalizar. O
# destino é o contato GRAVADO NA OS; o PDF é a OS enxuta (sem itens). Regras em
# `movizap/os_envio.py`.
class EnvioDaOS(BaseModel):
    por: str = Field(max_length=20)


@app.post("/api/operacional/os/{numero}/enviar")
def operacional_enviar_os(numero: int, corpo: EnvioDaOS,
                          usuario: dict = Depends(auth.requer_tela("OPE_1.1"))):
    try:
        return os_envio.enviar(usuario, numero, corpo.por,
                               _atendente_do_usuario(usuario))
    except os_envio.Recusa as e:
        raise HTTPException(status_code=422, detail=str(e))
    except (httpx.HTTPError, OSError):
        raise HTTPException(status_code=502,
                            detail="Não foi possível falar com o FPSL interno.")


# 🆕 14/12: o checklist do técnico pelo LINK da OS (`movizap/checklist_link.py`).
# 🔵 Dele: "cada técnico vai receber o link para preencher a OS no navegador", "específico para
# aquela OS e depois expirará"; "o operador clica em gerar link ... e em enviar ao técnico, ao
# fazer isso abre a conversa dele do movizap já com o link no corpo de texto".
# 🚨 As duas rotas `/api/publico/checklist/...` NÃO pedem login: o token é o segredo, e link
# inválido, vencido, usado ou cancelado devolve a MESMA frase. Quem guarda tudo é o FPSL interno.
def _checklist_do_link(f, *args):
    try:
        return f(*args)
    except checklist_link.NaoVale:
        raise HTTPException(status_code=404, detail=checklist_link.NAO_VALE)
    except checklist_link.Recusa as e:
        raise HTTPException(status_code=422, detail=str(e))
    except (httpx.HTTPError, OSError):
        raise HTTPException(status_code=502, detail="Não foi possível concluir agora. Tente de novo em instantes.")


@app.get("/api/publico/checklist/{token}")
def checklist_publico_abrir(token: str):
    return _checklist_do_link(checklist_link.abrir, token)


@app.post("/api/publico/checklist/{token}")
async def checklist_publico_responder(token: str, request: Request):
    corpo = await request.body()
    return await run_in_threadpool(_checklist_do_link, checklist_link.responder, token, corpo,
                                   request.headers.get("content-type"))


@app.post("/api/operacional/os/{numero}/checklist/para-o-tecnico")
def operacional_checklist_para_o_tecnico(numero: int, modelo: str = "",
                                         usuario: dict = Depends(auth.requer_tela("OPE_1.1"))):
    # 🆕 14/12: `modelo` = o TIPO de checklist escolhido na OS (as perguntas são por tipo de OS);
    # vazio = o tipo que vale para a OS. Quem valida é o FPSL interno.
    return _checklist_do_link(checklist_link.para_o_tecnico, usuario, numero, modelo[:60])


class OrdemDoAgendamento(BaseModel):
    numero_os: int
    placa: str | None = Field(default=None, max_length=20)
    # 🆕 Ponta 1 do plano (migração 072): o nome do tipo da OS, RETRATO do
    # momento do agendamento, para o cabeçalho da mensagem que sai para o
    # cliente. ⚠️ Nulo é o caso comum (173 das 547 OS têm tipo fora da lista do
    # Harmonit) e a tela omite o segmento -- não é campo obrigatório.
    tipo_nome: str | None = Field(default=None, max_length=120)


class EnderecoDoAgendamento(BaseModel):
    """Os sete campos, com os tamanhos da migração 073.

    ⚠️ NENHUM OBRIGATÓRIO: 7 de 30 OS amostradas no Harmonit não têm
    endereço nenhum, e exigir campo cheio impediria de agendar exatamente onde
    o cadastro está pior.
    """
    cep: str | None = Field(default=None, max_length=8)
    logradouro: str | None = Field(default=None, max_length=80)
    numero: str | None = Field(default=None, max_length=10)
    bairro: str | None = Field(default=None, max_length=60)
    cidade: str | None = Field(default=None, max_length=50)
    uf: str | None = Field(default=None, max_length=2)
    complemento: str | None = Field(default=None, max_length=40)


class AgendamentoEntrada(BaseModel):
    conversa_id: int
    cliente_harmonit_id: str = Field(min_length=1, max_length=32)
    cliente_nome: str = Field(min_length=1, max_length=200)
    inicio: datetime
    fim: datetime | None = None
    # ⚠️ O texto livre FICA, e não é redundância: os compromissos criados
    # antes da 073 só têm ele, e a mensagem continua lendo esta linha. Quando
    # os campos vêm preenchidos, a linha é montada deles e este texto perde.
    endereco: str | None = Field(default=None, max_length=400)
    endereco_campos: EnderecoDoAgendamento | None = None
    ordens: list[OrdemDoAgendamento] = Field(min_length=1, max_length=30)
    orcamento_id: int | None = None
    # 🆕 26/10 (migração 077): o retrato do deslocamento. ⚠️ Opcionais, e vão
    # continuar: compromisso sem calculadora é o caso de todo dia, e exigi-los
    # quebraria o fluxo que está no ar desde 21/10.
    origem_endereco: str | None = Field(default=None, max_length=400)
    km: Decimal | None = Field(default=None, ge=0, le=99_999)


class KmEntrada(BaseModel):
    """O que a calculadora manda: de onde e para onde.

    🚨 **DE QUEM É A ORIGEM NÃO VEM DO NAVEGADOR.** O técnico sai da conversa,
    aqui no servidor -- o mesmo caminho que a rota de emitir orçamento já
    percorre para saber em nome de quem o documento sai. Com o id do contato no
    corpo, qualquer um com a tela sobrescreveria a origem de outro técnico
    trocando um número.
    """
    conversa_id: int | None = None
    origem: EnderecoDoAgendamento
    destino: EnderecoDoAgendamento
    ida_e_volta: bool = True


def _tecnico_da_conversa(conversa_id: int | None) -> int | None:
    """O contato da conversa, se ela for de técnico. `None` em qualquer outro
    caso -- inclusive conversa sem contato, que é o normal em grupo."""
    if not conversa_id:
        return None
    linha = banco.um(
        "SELECT ct.id FROM conversa c JOIN contato ct ON ct.id = c.contato_id "
        " WHERE c.id = %s AND ct.relacao = 'tecnico'", (int(conversa_id),))
    return linha["id"] if linha else None


@app.get("/api/rotas/origem")
def origem_do_tecnico(conversa_id: int | None = None,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O ENDEREÇO FIXO da ficha daquele técnico (`TEC_1.1`).

    🔵 04/11, decisão dele: *"o cadastro alimenta a memória, pode tirá-la. Caso
    mudem na hora só servirá para aquele orçamento. Os demais ja vem com o do
    cad."* Até então isto devolvia a MEMÓRIA da migração 077, escrita pelo uso
    da própria calculadora; agora a fonte é o cadastro, e editar no modal não
    grava mais nada.

    🚨 `disponivel` VEM JUNTO, e é o que permite a tela não mentir: sem chave
    da API de rotas o cálculo não existe, e a calculadora tem de dizer isso
    **antes** de oferecer o botão. Botão que abre e falha é pior que botão que
    não existe -- e a alternativa honesta aqui é o campo manual, que é como o
    km é preenchido desde 21/10.

    🚨 `tem_ficha` TAMBÉM VEM JUNTO, e pelo mesmo motivo. "Este técnico não tem
    endereço cadastrado" e "a ficha dele está em branco" são frases
    diferentes, e sem este campo a tela só saberia dizer a segunda -- deixando
    quem calcula sem saber que o conserto é abrir a ficha.
    """
    contato_id = _tecnico_da_conversa(conversa_id)
    origem = tecnico_ficha.origem_do_tecnico(contato_id) if contato_id else None
    ficha = banco.um(
        "SELECT estado FROM tecnico_ficha WHERE contato_id = %s",
        (contato_id,)) if contato_id else None
    return {"origem": origem, "disponivel": rotas.disponivel(),
            "tecnico_contato_id": contato_id,
            "tem_ficha": ficha is not None,
            "estado": ficha["estado"] if ficha else None}


@app.post("/api/rotas/km")
def calcular_km(entrada: KmEntrada,
                usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """A distância entre os dois endereços. A origem NÃO é gravada (04/11).

    🚨 **ESTA ROTA NÃO GRAVA MAIS A ORIGEM**, e a mudança é de 04/11. Até
    então ela escrevia a memória da migração 077 a cada chamada, inclusive
    quando o cálculo falhava -- era o que fazia *"fica salvo para proximas"*
    funcionar sem chave nenhuma.
    🔵 Agora a origem é o cadastro (`TEC_1.1`), e ele decidiu o que acontece
    com quem edita no modal: *"Caso mudem na hora só servirá para aquele
    orçamento. Os demais ja vem com o do cad."* Então o endereço digitado aqui
    vale para este cálculo e para o retrato do compromisso
    (`agendamento.origem_endereco`), e **não volta para a ficha** -- mudar o
    cadastro de um técnico é ação da tela dele, com quem pode.

    Quatro respostas, e a tela precisa das quatro:
      · `{"km": ...}`                -> calculou;
      · `{"km": null, "motivo": ...}` -> o serviço respondeu e **não localizou**;
      · **503** com motivo            -> não deu para perguntar (ou sem chave);
      · **400**                       -> falta rua/cidade; nem saiu da VPS.
    """
    origem = entrada.origem.model_dump()
    destino = entrada.destino.model_dump()

    try:
        achado = rotas.distancia(origem, destino)
    except rotas.EnderecoInsuficiente as e:
        raise HTTPException(status_code=400, detail=str(e))
    except rotas.RotaIndisponivel as e:
        # 🚨 503, NÃO 400: "não deu para perguntar" ≠ "endereço errado". Juntar
        # os dois faria a tela acusar de errado um endereço certo que ela não
        # conseguiu conferir -- a mesma régua dos três estados do CEP.
        raise HTTPException(status_code=503, detail=str(e))

    if achado is None:
        return {"km": None, "ida_e_volta": entrada.ida_e_volta,
                "motivo": "não achei uma rota entre estes dois endereços"}

    return {
        "km_ida": achado["km"],
        "km": float(rotas.arredondar(achado["km"],
                                     ida_e_volta=entrada.ida_e_volta)),
        "ida_e_volta": entrada.ida_e_volta,
        "segundos": achado["segundos"],
        # ⚠️ A tela mostra de quando é o número: rota muda, e cache sem data é
        # afirmação sem prazo (a régua da migração 076).
        "do_cache": achado["do_cache"],
        "consultado_em": achado["consultado_em"],
    }


@app.get("/api/agendamentos")
def agendamentos_do_periodo(de: date, ate: date,
                            usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """O carrossel e o grid da tela `ATD_7.1`.

    🔵 26/11: cada compromisso volta com o `visto_em` DE QUEM PEDIU (migração
    121). ⚠️ Campo novo é aditivo -- quem não o lê não muda de comportamento.
    """
    if (ate - de).days > 93:
        raise HTTPException(status_code=400, detail="Período longo demais.")
    return {"de": de, "ate": ate,
            "agendamentos": agendamento.do_periodo(
                de, ate, visto_por=usuario.get("id"))}


@app.get("/api/agendamentos/{agendamento_id}")
def um_agendamento(agendamento_id: int,
                   usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    achado = agendamento.por_id(agendamento_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
    return achado


@app.get("/api/agendamento/endereco-sugerido/{harmonit_id}")
def endereco_sugerido(harmonit_id: str,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 Decisão 11 dele: sugerido com o último usado — o operador digita."""
    return {"endereco": agendamento.ultimo_endereco(harmonit_id)}


@app.post("/api/agendamentos")
def criar_agendamento(entrada: AgendamentoEntrada,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    conversa = banco.um("SELECT contato_id FROM conversa WHERE id = %s",
                        (entrada.conversa_id,))
    if not conversa:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    if not conversa["contato_id"]:
        raise HTTPException(
            status_code=400,
            detail="Esta conversa não tem contato — o agendamento é do técnico "
                   "desta conversa.")
    try:
        novo = agendamento.criar(
            conversa_id=entrada.conversa_id,
            tecnico_contato_id=conversa["contato_id"],
            cliente_harmonit_id=entrada.cliente_harmonit_id,
            cliente_nome=entrada.cliente_nome,
            inicio=entrada.inicio, fim=entrada.fim, endereco=entrada.endereco,
            ordens=[o.model_dump() for o in entrada.ordens],
            criado_por=usuario.get("id"), orcamento_id=entrada.orcamento_id,
            origem_endereco=entrada.origem_endereco, km=entrada.km,
            campos_endereco=(entrada.endereco_campos.model_dump()
                             if entrada.endereco_campos else None),
        )
    except agendamento.OsJaAgendada as e:
        # 409 e não 400: não é pedido malformado, é conflito com o que existe.
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 🔵 Decisao 7 dele, ligada em 21/10: o compromisso tambem vai para a OS
    # do Harmonit. 🚨 NUNCA DERRUBA O AGENDAMENTO -- o dono e este lado, e a
    # recusa fica gravada e volta na resposta para a tela poder dizer.
    resposta = agendamento.por_id(novo)
    try:
        resposta["harmonit"] = agendamento.levar_ao_harmonit(novo)
    except Exception as e:  # noqa: BLE001
        log.exception("agendamento %s criado e a escrita no Harmonit falhou", novo)
        resposta["harmonit"] = {"ligado": True, "quantas_foram": 0,
                                "erro": f"{type(e).__name__}: {e}"}

    # 🔵 21/10: o endereço também vai para a OS -- *"dai vai enviar para o
    # endereço da OS e salvar ela lá no harmonit corretamente"*. 🚨 Depois do
    # compromisso, e nunca derrubando o agendamento: do outro lado isto é uma
    # escrita de OS inteira, que relê e compara os 39 campos antes de dizer ok.
    try:
        resposta["endereco_harmonit"] = agendamento.levar_endereco_ao_harmonit(novo)
    except Exception as e:  # noqa: BLE001
        log.exception("agendamento %s criado e o endereco nao foi para a OS", novo)
        resposta["endereco_harmonit"] = {"ligado": True, "quantas_foram": 0,
                                         "erro": f"{type(e).__name__}: {e}"}
    return resposta


@app.get("/api/agendamento/os/{numero_os}/endereco")
def endereco_da_os(numero_os: int,
                   usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O endereço estruturado da OS, para pré-preencher o modal.

    🔵 21/10: endereço vindo da fonte é melhor que endereço digitado.
    ⚠️ `tem_endereco: false` é resposta, não falha: 7 de 30 OS amostradas não
    têm nenhum, e é aí que a tela oferece o caminho do CEP.
    """
    try:
        return fpsl_ponte.endereco_da_os(numero_os)
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/cep/{cep}")
def consultar_cep(cep: str, usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O endereço de um CEP, para preencher os campos do agendamento.

    🔵 Pedido dele, 21/10: *"não poderíamos ter a consulta do CEP dentro do
    modal nesse momento? daí preenche os campos e ela ainda edita se precisar?"*

    🚨 TRÊS RESPOSTAS DIFERENTES, e a tela precisa das três:
      · `{"achado": true, ...}` -- preenche;
      · `{"achado": false}` -- o serviço disse que este CEP **não existe**;
      · **503** -- não deu para perguntar. ⚠️ Isto NÃO é CEP errado, e
        confundir os dois faria o operador apagar um CEP certo.
    """
    try:
        achado = cep_mod.consultar(cep)
    except cep_mod.CepInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    except cep_mod.CepIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not achado:
        return {"achado": False, "cep": cep_mod.so_digitos(cep)}
    return {"achado": True, **achado}


class ConfirmacaoEntrada(BaseModel):
    responsavel_cliente: str = Field(min_length=1, max_length=200)


@app.get("/api/agendamento/aguardando/{harmonit_id}")
def aguardando_confirmacao(harmonit_id: str,
                           usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """A aba Confirmar: o que espera confirmação daquele cliente."""
    return {"agendamentos": agendamento.aguardando_do_cliente(harmonit_id)}


@app.post("/api/agendamentos/{agendamento_id}/confirmar")
def confirmar_agendamento(agendamento_id: int, entrada: ConfirmacaoEntrada,
                          usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    try:
        mudou = agendamento.confirmar(agendamento_id, entrada.responsavel_cliente)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not mudou:
        raise HTTPException(status_code=409,
                            detail="Este agendamento não está esperando confirmação.")

    resposta = agendamento.por_id(agendamento_id)

    # 🚨 A ESCRITA NO HARMONIT ACONTECIA UMA VEZ SÓ, NA CRIAÇÃO, e era isso
    # que deixava o compromisso confirmado aqui e inexistente lá — a demanda
    # dele de 17/11 (*"o agendamento confirmado no movizap, não está agendando
    # dentro da OS"*). `levar_ao_harmonit` tinha um único chamador, a rota que
    # cria; `confirmar()` era UPDATE local e mais nada.
    #
    # ⚠️ SÓ QUANDO AINDA NÃO FOI. Com `harmonit_agendamento_id` preenchido
    # isto não roda: uma segunda chamada abriria o SEGUNDO compromisso na
    # mesma OS — é a mesma trava de reenvio por passagem dos disparos de
    # 17/11, e aqui ela vale ainda mais porque a escrita é num ERP.
    #
    # 🚨 AQUI E NÃO DENTRO DE `agendamento.confirmar()`: a função é chamada
    # pelos testes e pelo resto do módulo, e pôr a escrita lá faria todo teste
    # de confirmação bater no Harmonit. A rota é onde a escrita da criação já
    # mora (`criar_agendamento`), e é onde esta fica.
    #
    # ⚠️ NUNCA DERRUBA A CONFIRMAÇÃO: o dono do compromisso é este lado
    # (decisão 7 dele), e a recusa vira texto em `harmonit_erro`, legível na
    # própria linha — mesmo desenho da criação.
    if not resposta.get("harmonit_agendamento_id"):
        try:
            foi = agendamento.levar_ao_harmonit(agendamento_id)
            # Relê: o `levar_ao_harmonit` grava o rastro no banco, e devolver
            # a linha de antes faria a tela mostrar "não foi" logo depois de
            # ter ido.
            resposta = {**agendamento.por_id(agendamento_id), "harmonit": foi}
        except Exception as e:  # noqa: BLE001
            log.exception("agendamento %s confirmado e a retentativa no "
                          "Harmonit falhou", agendamento_id)
            resposta["harmonit"] = {"ligado": True, "quantas_foram": 0,
                                    "erro": f"{type(e).__name__}: {e}"}
    return resposta


class CancelamentoEntrada(BaseModel):
    motivo: str = Field(min_length=1, max_length=400)


@app.post("/api/agendamentos/{agendamento_id}/harmonit/tentar-de-novo")
def agendamento_tentar_de_novo(agendamento_id: int,
                               usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """🆕 09/12 (noite): o "Tentar de novo" da faixa "Precisa de você". Repete
    a ida ao Harmonit SÓ das OS sem compromisso (`agendamento.
    tentar_de_novo_no_harmonit`): a que já foi nunca ganha um segundo."""
    try:
        r = agendamento.tentar_de_novo_no_harmonit(agendamento_id)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if not r.get("ligado"):
        raise HTTPException(status_code=409,
                            detail="O envio de agendamentos ao Harmonit está desligado.")
    return r


@app.post("/api/agendamentos/{agendamento_id}/cancelar")
def cancelar_agendamento(agendamento_id: int, entrada: CancelamentoEntrada,
                         usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    if not agendamento.cancelar(agendamento_id, entrada.motivo):
        raise HTTPException(status_code=409, detail="Já estava cancelado.")
    return agendamento.por_id(agendamento_id)


class ReagendamentoEntrada(BaseModel):
    inicio: datetime
    fim: datetime | None = None


@app.post("/api/agendamentos/{agendamento_id}/reagendar")
def reagendar_agendamento(agendamento_id: int, entrada: ReagendamentoEntrada,
                          usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """⚠️ Reagendar ESQUECE a confirmação: ela era daquela data."""
    if not agendamento.reagendar(agendamento_id, entrada.inicio, entrada.fim):
        raise HTTPException(status_code=409,
                            detail="Agendamento cancelado não se reagenda.")
    return agendamento.por_id(agendamento_id)


class VistoEntrada(BaseModel):
    """⚠️ `automatico` é o ÚNICO campo, e diz COMO a marca nasceu: `false` é o
    botão *"Marcar como visto"*, `true` é o cartão que a pessoa abriu. A tela
    só pode dizer *"marquei porque você abriu"* se o pedido disser isso."""
    automatico: bool = False


@app.post("/api/agendamentos/{agendamento_id}/visto")
def marcar_agendamento_visto(
        agendamento_id: int, entrada: VistoEntrada,
        usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """🔵 O selo *"Visto"* da `ATD_7.1`, por pessoa (migração 121).

    🚨 QUEM VÊ É QUEM PEDE. O id do atendente sai da sessão, nunca do corpo --
    com ele no corpo, qualquer um com a tela marcaria como visto em nome de
    outro, e o selo deixaria de valer como informação.

    ⚠️ IDEMPOTENTE: marcar de novo devolve a marca que já existia, com a hora
    original. Ver `agendamento.marcar_visto`.
    """
    marca = agendamento.marcar_visto(agendamento_id, usuario.get("id"),
                                     automatico=entrada.automatico)
    if marca is None:
        raise HTTPException(status_code=404,
                            detail="Agendamento não encontrado.")
    return {"visto_em": marca["visto_em"],
            "visto_automatico": bool(marca["automatico"])}


@app.delete("/api/agendamentos/{agendamento_id}/visto")
def desmarcar_agendamento_visto(
        agendamento_id: int,
        usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """O *"Desfazer"* do selo. ⚠️ Responde 200 mesmo quando não havia marca:
    desfazer o que já está desfeito entrega o estado que a pessoa queria, e um
    409 aqui faria a tela mostrar erro vermelho numa ação que deu certo."""
    agendamento.desmarcar_visto(agendamento_id, usuario.get("id"))
    return {"visto_em": None, "visto_automatico": False}


@app.post("/api/agendamentos/{agendamento_id}/concluido")
def concluir_agendamento(
        agendamento_id: int,
        usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """🆕 10/12, dele: o *"Concluir"* de cada item do "Precisa de você" -- *"é
    só uma anotação mesmo"* (migração 143). Não muda o estado, não vai ao
    Harmonit, não fala com o cliente. Quem conclui sai da sessão."""
    marca = agendamento.concluir(agendamento_id, usuario.get("id"))
    if marca is None:
        raise HTTPException(status_code=404,
                            detail="Agendamento não encontrado.")
    return {"concluido_em": marca["concluido_em"],
            "concluido_por_nome": marca["concluido_por_nome"]}


@app.delete("/api/agendamentos/{agendamento_id}/concluido")
def desfazer_agendamento_concluido(
        agendamento_id: int,
        usuario: dict = Depends(auth.requer_tela("ATD_7.1"))):
    """O *"Desfazer"*. ⚠️ 200 mesmo sem marca, como o do visto."""
    agendamento.desfazer_concluido(agendamento_id)
    return {"concluido_em": None, "concluido_por_nome": None}


@app.get("/api/conversas/buscar-empresa")
def buscar_empresa_para_vincular(
        termo: str = "",
        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Procura empresa para vincular ao número, de dentro da conversa.

    🚨 EXISTE PORQUE A PERMISSÃO MUDOU. `/api/clientes` é CAD_1.1, que o perfil
    `atendimento` não tem desde 10/08 -- a gaveta tomaria 403 ao buscar. Esta
    rota devolve só o que a ficha mostra, com teto de 10, e não substitui a
    tela de cadastro.

    ⚠️ Termo com menos de 2 caracteres devolve vazio em vez de a base inteira:
    uma letra casaria com quase tudo e a lista não ajudaria ninguém.
    """
    termo = (termo or "").strip()
    if len(termo) < 2:
        return {"itens": []}
    achados = cadastro.listar_clientes(termo, pagina=1, por_pagina=10)
    return {
        "itens": [
            {"id": c["id"], "nome": c["nome"], "documento": c.get("documento"),
             "ativo": c.get("ativo")}
            for c in achados.get("itens", [])
        ],
        "interpretacao": achados.get("interpretacao"),
    }


@app.get("/api/auth/google/disponivel")
def google_disponivel():
    """A tela pergunta antes de desenhar o botão. Rota pública de propósito:
    é o que a tela de login precisa saber ANTES de haver sessão."""
    return {"disponivel": google_auth.configurado()}


@app.get("/api/auth/google/inicio")
def google_inicio():
    if not google_auth.configurado():
        raise HTTPException(status_code=503,
                            detail="Entrada pelo Google não está configurada.")
    return RedirectResponse(google_auth.url_de_entrada(), status_code=302)


# ---------------------------------------------------------------------------
# 🚨 O FILTRO DAS ABAS DE E-MAIL MORA AQUI, UMA VEZ SÓ.
#
# Até 22/10 ele estava copiado à mão: uma vez em `/api/email/mensagens` e,
# depois do selo do menu, outra em `_email_nao_lidos`. As duas cópias
# discordaram no mesmo dia em que a segunda nasceu -- o selo mostrava 61 onde
# a verdade eram 5, porque a cópia não conhecia `sumida_do_gmail_em`.
#
# A varredura do Gmail (`gmail.sincronizar_exclusoes`, cron de 15 min) grava
# TRÊS estados, e qualquer filtro de aba tem de conhecer os três:
#
#   ativa no Gmail .............. as duas flags em NULL
#   na lixeira ou no spam ....... `na_lixeira_desde`
#   não existe mais no Gmail .... `sumida_do_gmail_em`
#
# ⚠️ "Sumida" NÃO é "na lixeira", e foi essa confusão que custou o defeito:
# ela pode ir de ativa a inexistente ENTRE DUAS VARREDURAS (apagada de vez, ou
# purgada pelos 30 dias do Gmail) e nunca ser vista na lixeira. Por isso a
# Lixeira olha as DUAS flags: senão a mensagem não cai em aba nenhuma.
#
# 🔵 Decisão dele (22/10): a sumida aparece na Lixeira, marcada como "só a
# nossa cópia" -- é a única cópia que existe, e esconder seria perdê-la de
# vista.
def _tem_rotulo(id_externo: str) -> str:
    """Trecho que diz "esta mensagem carrega este rótulo do Gmail".

    🚨 O rótulo é a VERDADE DO GMAIL; as colunas `arquivada`,
    `na_lixeira_desde` e `sumida_do_gmail_em` são a nossa. Onde as duas
    discordam, quem manda sobre "em que lugar isto está" é o Gmail -- foi
    discordância assim que fez o selo contar uma mensagem que o Gmail já tinha
    arquivado (22/10).

    ⚠️ LIMITE MEDIDO, e ele importa: os rótulos são gravados **uma vez, na
    importação, e nunca mais atualizados** -- há um único `INSERT` (no caminho
    de importação de `gmail.ler`) e um único `DELETE` (do `UNREAD`, em
    `marcar_lida`). A varredura de 15 min compara só **ids**, não rótulos.
    Então `INBOX` aqui é a foto do dia em que a mensagem entrou: arquivar no
    Gmail DEPOIS disso não chega até nós. Ressincronizar rótulos é frente
    própria -- está anotada, e é mais caro (listar é barato, baixar é caro).
    """
    return ("EXISTS (SELECT 1 FROM email_mensagem_marcador mm "
            "          JOIN email_marcador mk ON mk.id = mm.marcador_id "
            "         WHERE mm.mensagem_id = e.id "
            f"          AND mk.id_externo = '{id_externo}')")


# Nem na lixeira, nem apagada de vez: a mensagem ainda é de alguma caixa.
_VIVA = "e.na_lixeira_desde IS NULL AND e.sumida_do_gmail_em IS NULL"

# 🚨 A ORDEM DESTAS QUATRO É O QUE GARANTE "EXATAMENTE UMA CAIXA".
#
#   arquivada pelo painel ....... Arquivadas  (a nossa coluna tem precedência)
#   tem INBOX ................... Entrada
#   tem SENT e não tem INBOX .... Enviados
#   não tem nenhum dos dois ..... Arquivadas  (= arquivada no Gmail)
#   na lixeira ou sumida ........ Lixeira     (ganha de todas)
#
# Medido na caixa real em 22/10: 1 mensagem tem INBOX **e** SENT (a Entrada
# ganha dela, e por isso Enviados exige `NOT tem(INBOX)`), e 1 não tem nenhum
# dos dois -- é o "Alerta de segurança" do Google, arquivado no Gmail. Sem a
# última linha da tabela ela cairia em caixa NENHUMA, que é exatamente o
# defeito das 73 sumidas da volta anterior.
FILTRO_ENTRADA = (f"NOT e.arquivada AND {_VIVA} AND {_tem_rotulo('INBOX')}")
FILTRO_ENVIADOS = (f"NOT e.arquivada AND {_VIVA} "
                   f"AND {_tem_rotulo('SENT')} AND NOT {_tem_rotulo('INBOX')}")
FILTRO_ARQUIVADAS = (
    f"{_VIVA} AND (e.arquivada OR "
    f"(NOT {_tem_rotulo('INBOX')} AND NOT {_tem_rotulo('SENT')}))")
FILTRO_LIXEIRA = ("(e.na_lixeira_desde IS NOT NULL "
                  "OR e.sumida_do_gmail_em IS NOT NULL)")

# As quatro, na ordem em que a tela as desenha.
CAIXAS = ("entrada", "enviados", "arquivadas", "lixeira")


def filtro_da_caixa(caixa: str) -> str:
    """O `WHERE` da caixa pedida. Caixa desconhecida cai na entrada."""
    if caixa == "lixeira":
        return FILTRO_LIXEIRA
    if caixa == "arquivadas":
        return FILTRO_ARQUIVADAS
    if caixa == "enviados":
        return FILTRO_ENVIADOS
    return FILTRO_ENTRADA


def _caixas_do_usuario(usuario: dict) -> list[dict]:
    """As caixas de e-mail de quem está logado — as que ELE conectou.

    🚨 É A BARREIRA DA EML_1.1, E ELA NÃO EXISTIA. Até 25/08 nenhuma rota de
    e-mail filtrava por conta: qualquer pessoa com a tela abria a caixa do
    owner inteira. Não dava erro nem travava o acesso -- funcionava, que é o
    pior jeito de vazar.

    ⚠️ Devolve LISTA porque a tela tem abas: a pessoa pode ter a caixa dela e
    uma compartilhada (o `sac@`) ao mesmo tempo. Lista vazia é resposta
    legítima -- quem nunca conectou caixa nenhuma vê a tela vazia com o
    convite, não um erro.
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return []
    # 🆕 29/12 (migração 171): a régua é `email_contas.caixas_visiveis` -- a
    # própria + as compartilhadas a que a pessoa tem acesso. Sem acesso = 404.
    return email_contas.caixas_visiveis(eu)


def _caixa_permitida(usuario: dict, conta_id: int | None) -> list[int]:
    """Os ids que a consulta pode tocar, já validando o `conta_id` pedido.

    🚨 Pedir uma caixa que não é sua devolve 404, não 403: dizer "existe, mas
    não é sua" já entrega que aquele endereço está conectado por alguém.
    """
    minhas = [c["id"] for c in _caixas_do_usuario(usuario)]
    if conta_id is None:
        return minhas
    if conta_id not in minhas:
        raise HTTPException(status_code=404, detail="Caixa não encontrada.")
    return [conta_id]


def _exige_mensagem_minha(usuario: dict, mensagem_id: int) -> None:
    """Barra ação sobre mensagem de caixa que não é de quem pede.

    ⚠️ SEPARADO DA LEITURA de propósito: ler já filtra no WHERE, mas as rotas
    de AÇÃO (vincular, marcar lida, baixar anexo) recebem só o id e chamavam o
    módulo direto. Sem este guarda, bastava adivinhar um número.
    """
    achou = banco.um(
        "SELECT 1 AS ok FROM email_mensagem WHERE id = %s AND conta_id = ANY(%s)",
        (mensagem_id, _caixa_permitida(usuario, None)))
    if not achou:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")


@app.get("/api/email/caixas")
def email_caixas(usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """As abas da tela: uma por caixa pendurada na pessoa.

    🆕 09/12 (E1): cada aba traz `via` (oauth/delegação), `estado` e os
    escopos que faltam; a caixa que o Google recusou NÃO some -- vem em
    `precisam_reconectar`, para a tela oferecer "Reconectar".
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return {"caixas": [], "precisam_reconectar": []}
    # 🆕 29/12: a caixa própria entra sozinha pela delegação (só na 1ª vez).
    email_contas.garantir_propria(eu)
    return email_contas.abas_do_atendente(eu)


# ============================================================================
# 🆕 09/12/2026 — E-MAIL: caixas penduradas e recursos do Gmail (E1 a E4)
# ----------------------------------------------------------------------------
# 🔵 Dele: "deve ser 100% aderente ao Gmail e permitir por abas logar mais
# contas de google também, que ficarão fixas e não precisarão de recall".
# D1 owner/admin penduram; D2 só o domínio; D3 escopos novos uma vez.
# Regras em `movizap/email_contas.py` e `movizap/gmail_extra.py`.
# ============================================================================
class PenduraCaixa(BaseModel):
    atendente_id: int = Field(ge=1)
    endereco: str = Field(min_length=3, max_length=200)
    nome_exibicao: str | None = Field(default=None, max_length=120)


@app.post("/api/email/contas/pendurar")
def email_pendurar(corpo: PenduraCaixa, usuario: dict = Depends(auth.get_usuario)):
    """D1: só owner e admin. A delegação é provada ANTES de gravar."""
    try:
        return email_contas.pendurar(usuario, _atendente_do_usuario(usuario),
                                     corpo.atendente_id, corpo.endereco, corpo.nome_exibicao)
    except email_contas.Recusa as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.post("/api/email/contas/{conta_id}/despendurar")
def email_despendurar(conta_id: int, usuario: dict = Depends(auth.get_usuario)):
    try:
        return email_contas.despendurar(usuario, _atendente_do_usuario(usuario), conta_id)
    except email_contas.Recusa as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.get("/api/atendentes/{atendente_id}/contas-google")
def contas_google_da_ficha(atendente_id: int,
                           usuario: dict = Depends(auth.requer_tela("CAD_3.4"))):
    """A seção "Contas Google" da ficha Interno. Nunca devolve token."""
    d = email_contas.contas_google_da_ficha(atendente_id)
    d["pode_pendurar"] = email_contas.pode_pendurar(usuario)
    return d


# ---- 🆕 29/12/2026: caixas COMPARTILHADAS (aba CFG_18.1) ---------------------
# Dele: "o Rodrigo logará em um painel e definirá neste quem verá qual e-mail".
# Regras em `email_contas.py`; plano em docs/22_Email_Caixas_Compartilhadas.md.
class CaixaCompartilhada(BaseModel):
    endereco: str = Field(min_length=3, max_length=200)
    nome_exibicao: str | None = Field(default=None, max_length=60)


class AcessosDasCaixas(BaseModel):
    acessos: dict[int, list[int]]


def _compartilhadas(funcao, *args):
    try:
        return funcao(*args)
    except email_contas.Recusa as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.get("/api/email/compartilhadas")
def email_compartilhadas(usuario: dict = Depends(auth.requer_tela("CFG_18.1"))):
    return email_contas.grade()


@app.post("/api/email/compartilhadas")
def email_conectar_compartilhada(corpo: CaixaCompartilhada,
                                 usuario: dict = Depends(auth.requer_tela("CFG_18.1"))):
    _compartilhadas(email_contas.conectar_compartilhada, _atendente_do_usuario(usuario),
                    corpo.endereco, corpo.nome_exibicao)
    return email_contas.grade()


@app.put("/api/email/compartilhadas/acessos")
def email_acessos_das_compartilhadas(corpo: AcessosDasCaixas,
                                     usuario: dict = Depends(auth.requer_tela("CFG_18.1"))):
    return _compartilhadas(email_contas.definir_acessos, _atendente_do_usuario(usuario),
                           corpo.acessos)


@app.post("/api/email/compartilhadas/{conta_id}/reconectar")
def email_reconectar_compartilhada(conta_id: int,
                                   usuario: dict = Depends(auth.requer_tela("CFG_18.1"))):
    _compartilhadas(email_contas.reconectar_compartilhada, conta_id)
    return email_contas.grade()


@app.delete("/api/email/compartilhadas/{conta_id}")
def email_remover_compartilhada(conta_id: int,
                                usuario: dict = Depends(auth.requer_tela("CFG_18.1"))):
    _compartilhadas(email_contas.remover_compartilhada, _atendente_do_usuario(usuario), conta_id)
    return email_contas.grade()


def _conta_do_pedido(usuario: dict, conta_id: int | None) -> dict:
    """A caixa pedida, conferida contra as da pessoa (404 se não for dela)."""
    if conta_id is None:
        raise HTTPException(status_code=422, detail="Informe a caixa (conta_id).")
    _caixa_permitida(usuario, conta_id)
    try:
        return gmail_extra.conta_por_id(conta_id)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=404, detail=str(e))


def _no_gmail(funcao, *args, **kw):
    """Traduz as recusas do Google para a tela: 409 reconectar, 422 entrada, 502 rede."""
    try:
        return funcao(*args, **kw)
    except gmail_extra.PrecisaReconectar as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except (gmail.GmailIndisponivel, enviar_email.EnvioRecusado) as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/api/email/busca-gmail")
def email_busca_gmail(q: str, conta_id: int | None = None, pagina: str | None = None,
                      usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """A busca do Gmail com os operadores dele (`from:`, `has:attachment`...)."""
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.busca, conta, q.strip(), pagina)


class MarcadorNovo(BaseModel):
    conta_id: int
    nome: str = Field(min_length=1, max_length=225)


@app.post("/api/email/marcadores")
def email_criar_marcador(corpo: MarcadorNovo,
                         usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, corpo.conta_id)
    return _no_gmail(gmail_extra.criar_marcador, conta, corpo.nome)


class MarcadoresDaMensagem(BaseModel):
    poe: list[str] = Field(default_factory=list, max_length=20)
    tira: list[str] = Field(default_factory=list, max_length=20)


@app.post("/api/email/mensagens/{mensagem_id}/marcadores")
def email_marcadores_da_mensagem(mensagem_id: int, corpo: MarcadoresDaMensagem,
                                 usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    _exige_mensagem_minha(usuario, mensagem_id)
    return _no_gmail(gmail._mexer_rotulo, mensagem_id, corpo.poe, corpo.tira, "marcador")


class RascunhoGmail(BaseModel):
    conta_id: int
    id: str | None = None
    para: str = ""
    cc: str | None = None
    cco: str | None = None
    assunto: str = ""
    corpo: str = ""
    html: str | None = None
    anexos: list[str] | None = None
    inline: list[dict] | None = None
    responder_a: int | None = None


@app.get("/api/email/rascunhos")
def email_rascunhos(conta_id: int | None = None,
                    usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return {"rascunhos": _no_gmail(gmail_extra.listar_rascunhos, conta)}


@app.post("/api/email/rascunhos")
def email_salvar_rascunho(corpo: RascunhoGmail,
                          usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Rascunho sincronizado com o Gmail: some da tela, não some da caixa."""
    conta = _conta_do_pedido(usuario, corpo.conta_id)
    return _no_gmail(gmail_extra.salvar_rascunho, conta, corpo.model_dump(),
                     _atendente_do_usuario(usuario))


@app.get("/api/email/rascunhos/{rascunho_id}")
def email_ler_rascunho(rascunho_id: str, conta_id: int | None = None,
                       usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.ler_rascunho, conta, rascunho_id)


@app.delete("/api/email/rascunhos/{rascunho_id}")
def email_apagar_rascunho(rascunho_id: str, conta_id: int | None = None,
                          usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.apagar_rascunho, conta, rascunho_id)


@app.get("/api/email/contatos")
def email_contatos(q: str = "", conta_id: int | None = None,
                   usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Autocompletar de destinatário: o que o painel já sabe + Google (D3)."""
    conta = _conta_do_pedido(usuario, conta_id)
    return gmail_extra.contatos(conta, _caixa_permitida(usuario, None), q)


@app.get("/api/email/filtros")
def email_filtros(conta_id: int | None = None,
                  usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return {"filtros": _no_gmail(gmail_extra.listar_filtros, conta)}


class FiltroNovo(BaseModel):
    conta_id: int
    criterio: dict
    acao: dict


@app.post("/api/email/filtros")
def email_criar_filtro(corpo: FiltroNovo,
                       usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, corpo.conta_id)
    return _no_gmail(gmail_extra.criar_filtro, conta, corpo.criterio, corpo.acao)


@app.delete("/api/email/filtros/{filtro_id}")
def email_apagar_filtro(filtro_id: str, conta_id: int | None = None,
                        usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.apagar_filtro, conta, filtro_id)


@app.get("/api/email/ferias")
def email_ler_ferias(conta_id: int | None = None,
                     usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.ler_ferias, conta)


class FeriasGmail(BaseModel):
    ligada: bool = False
    assunto: str = Field(default="", max_length=200)
    mensagem: str = Field(default="", max_length=10000)
    inicio: int | None = None
    fim: int | None = None
    so_contatos: bool = False
    so_dominio: bool = False


@app.put("/api/email/ferias")
def email_gravar_ferias(corpo: FeriasGmail, conta_id: int | None = None,
                        usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    conta = _conta_do_pedido(usuario, conta_id)
    return _no_gmail(gmail_extra.gravar_ferias, conta, corpo.model_dump())


# ---- E5: desfazer envio e agendar envio (`movizap/email_agendado.py`) ----
@app.get("/api/email/agendados")
def email_agendados(conta_id: int | None = None,
                    usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """A lista "Agendados": pendentes (agendados e os 10 s do desfazer) e as falhas de 7 dias."""
    return {"agendados": email_agendado.listar(_caixa_permitida(usuario, conta_id)),
            "desfazer_s": email_agendado.janela_desfazer()}


@app.post("/api/email/agendados/{agendado_id}/cancelar")
def email_cancelar_agendado(agendado_id: int,
                            usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """É o "Desfazer" (e o cancelar do agendado). Depois que saiu, 409."""
    try:
        return email_agendado.cancelar(agendado_id, _caixa_permitida(usuario, None))
    except email_agendado.Recusa as e:
        raise HTTPException(status_code=e.status, detail=str(e))


class AgendadoEdicao(BaseModel):
    enviar_em: datetime | None = None
    para: str | None = None
    cc: str | None = None
    cco: str | None = None
    assunto: str | None = None
    corpo: str | None = None
    html: str | None = None
    anexos: list[str] | None = None
    inline: list[dict] | None = None
    responder_a: int | None = None


@app.put("/api/email/agendados/{agendado_id}")
def email_editar_agendado(agendado_id: int, corpo: AgendadoEdicao,
                          usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    dados = corpo.model_dump(exclude={"enviar_em"})
    tem_dados = any(v is not None for v in dados.values())
    try:
        return email_agendado.editar(agendado_id, _caixa_permitida(usuario, None),
                                     dados if tem_dados else None, corpo.enviar_em)
    except email_agendado.Recusa as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.get("/api/email/marcadores")
def email_marcadores(conta_id: int | None = None,
                     usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    contas = _caixa_permitida(usuario, conta_id)
    if not contas:
        return {"marcadores": []}
    return {"marcadores": banco.varios(
        """SELECT m.id, m.id_externo, m.nome, m.natureza,
                  (SELECT count(*) FROM email_mensagem_marcador mm
                    WHERE mm.marcador_id = m.id) AS quantidade
             FROM email_marcador m
            WHERE m.conta_id = ANY(%s)
            ORDER BY m.natureza, m.nome""", (contas,))}


@app.get("/api/email/mensagens")
def email_mensagens(marcador: str = "", busca: str = "", limite: int = 60,
                    deslocamento: int = 0,
                    conta_id: int | None = None, caixa: str = "entrada",
                    usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """A lista da caixa, com quatro abas -- `caixa=entrada|enviados|arquivadas|lixeira`.

    🚨 ATÉ 17/09 SÓ HAVIA "ENTRADA", e a nota aqui dizia "ninguém quer
    lixeira num painel de atendimento". Medido no mesmo dia: 46% da caixa
    já não batia com o Gmail (33% na lixeira dele, 13% apagada de vez), e
    "arquivada" já existia desde a 014 sem NENHUMA tela para ver de novo --
    a mesma pergunta dele achou as duas lacunas.

    🚨 SÓ AS CAIXAS DE QUEM PEDE. Sem `conta_id`, todas as dele -- nunca as
    dos outros. Ver `_caixas_do_usuario`.
    """
    contas = _caixa_permitida(usuario, conta_id)
    if not contas:
        return {"mensagens": []}

    # 🚨 22/10: as três condições saíam escritas aqui, e a cópia feita em
    # `_email_nao_lidos` divergiu no mesmo dia. Agora vêm do `filtro_da_caixa`,
    # que é o único lugar onde elas existem -- ver o bloco acima dele.
    condicoes = [filtro_da_caixa(caixa), "e.conta_id = ANY(%s)"]
    params: list = [contas]

    # 🚨 O PARÂMETRO EXISTIA E ERA IGNORADO. A tela mandava `?marcador=SENT` e
    # recebia a caixa de entrada -- defeito que parece funcionamento, porque a
    # lista muda de qualquer jeito quando chega mensagem nova.
    if marcador.strip():
        condicoes.append(
            "EXISTS (SELECT 1 FROM email_mensagem_marcador mm "
            "          JOIN email_marcador mk ON mk.id = mm.marcador_id "
            "         WHERE mm.mensagem_id = e.id AND mk.id_externo = %s)")
        params.append(marcador.strip())

    if busca.strip():
        condicoes.append("(e.assunto ILIKE %s OR e.remetente ILIKE %s)")
        params += [f"%{busca.strip()}%"] * 2
    # 🆕 09/12 (E3): a lista parava em 60; agora pagina ("Carregar mais").
    params.append(max(1, min(limite, 200)))
    return {"mensagens": banco.varios(
        f"""SELECT e.id, e.remetente, e.remetente_nome, e.assunto, e.enviado_em,
                   e.tem_anexo, e.lida, e.estrela, e.conta_id,
                   -- A tela da Lixeira distingue "ainda dá pra restaurar"
                   -- de "sumiu de vez, isto é só a nossa cópia".
                   e.na_lixeira_desde, e.sumida_do_gmail_em,
                   c.nome AS cliente_nome
              FROM email_mensagem e
              LEFT JOIN cliente c ON c.id = e.cliente_id
             WHERE {' AND '.join(condicoes)}
             ORDER BY e.enviado_em DESC NULLS LAST
             LIMIT %s OFFSET %s""", tuple(params) + (max(0, deslocamento),))}


@app.get("/api/email/fio")
def email_fio(thread: str,
              usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """As mensagens do mesmo fio de conversa.

    🚨 `thread_externa` É COLUNA DESDE A MIGRAÇÃO 014 E NUNCA FOI USADA. Uma
    troca de seis e-mails virava seis linhas idênticas na lista, sem ninguém
    saber que eram a mesma conversa -- e responder a mensagem errada de um fio
    é como se perde contexto com o cliente.

    ⚠️ Escopada pela caixa, como toda rota de e-mail: fio de caixa alheia não
    é fio nenhum.

    ⚠️ ROTA ANTES DE `/{mensagem_id}` DE PROPÓSITO. O FastAPI casa na ordem de
    declaração: depois dela, "fio" seria lido como id e daria 422.
    """
    contas = _caixa_permitida(usuario, None)
    if not contas or not thread.strip():
        return {"mensagens": []}
    return {"mensagens": banco.varios(
        """SELECT id, remetente, remetente_nome, assunto, enviado_em, lida
             FROM email_mensagem
            WHERE thread_externa = %s AND conta_id = ANY(%s)
            ORDER BY enviado_em NULLS LAST""", (thread.strip(), contas))}


@app.get("/api/email/mensagens/{mensagem_id}")
def email_mensagem(mensagem_id: int,
                   usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    # 🚨 A CAIXA ENTRA NO WHERE, não numa conferência depois: mensagem de
    # caixa alheia é "não encontrada", e não "existe mas não é sua".
    linha = banco.um(
        """SELECT e.*, c.nome AS cliente_nome
             FROM email_mensagem e
             LEFT JOIN cliente c ON c.id = e.cliente_id
            WHERE e.id = %s AND e.conta_id = ANY(%s)""",
        (mensagem_id, _caixa_permitida(usuario, None)))
    if not linha:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")
    # `bruto` nunca vai para a tela: ela desenha com texto/html.
    linha.pop("bruto", None)
    linha["bitrix"] = (None if linha.get("cliente_id")
                       else bitrix.observacao(email=linha.get("remetente")))
    return linha


class VinculoEmail(BaseModel):
    cliente_id: int


class EmailNovo(BaseModel):
    para: str
    assunto: str
    corpo: str
    # Qual caixa envia. Opcional só quando a pessoa tem uma caixa só.
    conta_id: int | None = None
    responder_a: int | None = None
    cc: str | None = None
    cco: str | None = None
    html: str | None = None
    anexos: list[str] | None = None
    # 🆕 09/12 (E4): imagens no corpo -- [{"id": <anexo>, "cid": "img1"}].
    inline: list[dict] | None = None
    # 🆕 09/12 (E5): `desfazer` = sai em 10 s (cancelável); `agendar_para` =
    # sai na hora escolhida. Os dois esperam em `email_envio_agendado`.
    desfazer: bool = False
    agendar_para: datetime | None = None


class Assinatura(BaseModel):
    html: str = ""


@app.post("/api/email/mensagens/{mensagem_id}/vincular")
def email_vincular(mensagem_id: int, corpo: VinculoEmail,
                   usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Diz de quem é o remetente — e o cadastro cresce pelo uso."""
    _exige_mensagem_minha(usuario, mensagem_id)
    r = gmail.vincular(mensagem_id, corpo.cliente_id)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("motivo"))
    return r


@app.post("/api/email/anexo")
async def email_anexo(arquivo: UploadFile = File(...),
                      usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Sobe um anexo de rascunho e devolve o ID que o envio vai usar.

    🚨 A tela recebe um ID, nunca um caminho. Se ela mandasse caminho no
    envio, `../../.env` viraria anexo e o e-mail sairia com o segredo dentro.
    """
    try:
        return enviar_email.guardar_anexo(arquivo.filename or "arquivo",
                                          await arquivo.read())
    except enviar_email.EnvioRecusado as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/email/enviar")
def email_enviar(corpo: EmailNovo,
                 usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Manda UMA mensagem, do endereço do atendente.

    🚨 E-MAIL ENVIADO NÃO VOLTA. Não existe rota que receba lista de
    destinatários -- disparo é outro produto, com outra decisão, como já vale
    para o WhatsApp.
    """
    # 🚨 O `LIMIT 1` QUE ESTAVA AQUI ERA UMA BOMBA-RELÓGIO. Com uma caixa só
    # ele acertava sempre; com a segunda, TODO e-mail sairia pela primeira --
    # calado, e o destinatário responderia para o endereço errado. Agora a
    # caixa é escolhida, e escolha inválida é 404, nunca "pega a primeira".
    # ⚠️ A CAIXA PEDIDA É CONFERIDA PRIMEIRO. Se a ordem fosse a inversa, quem
    # não tem caixa nenhuma e pedisse a de outro receberia "você não tem caixa
    # conectada" -- uma resposta sobre ELE, quando a pergunta era sobre a caixa
    # alheia. `_caixa_permitida` responde 404, que é o certo: para quem pede,
    # aquela caixa não existe.
    if corpo.conta_id is not None:
        conta_id = _caixa_permitida(usuario, corpo.conta_id)[0]
    else:
        minhas = _caixas_do_usuario(usuario)
        if not minhas:
            raise HTTPException(
                status_code=409,
                detail="Você não tem caixa conectada. Conecte uma em E-mail.")
        if len(minhas) > 1:
            raise HTTPException(
                status_code=400,
                detail="Você tem mais de uma caixa: diga por qual enviar.")
        conta_id = minhas[0]["id"]
    eu = _atendente_do_usuario(usuario)
    # 🆕 09/12 (E5): desfazer (10 s) e agendar. A mensagem é MONTADA agora
    # (destinatário, assunto, anexos) para o erro aparecer na hora, não no
    # minuto em que a fila tentar mandar.
    if corpo.desfazer or corpo.agendar_para:
        conta_linha = banco.um("SELECT id, endereco FROM email_conta WHERE id = %s AND ativa",
                               (conta_id,))
        if not conta_linha:
            raise HTTPException(status_code=409, detail="Caixa não conectada.")
        try:
            enviar_email.montar(conta_linha, corpo.para, corpo.assunto, corpo.corpo,
                                atendente_id=eu, responder_a=corpo.responder_a,
                                cc=corpo.cc, cco=corpo.cco, html=corpo.html,
                                anexos=corpo.anexos, inline=corpo.inline)
            fila = email_agendado.criar(
                conta_id, eu, corpo.model_dump(),
                "agendado" if corpo.agendar_para else "desfazer", corpo.agendar_para)
        except enviar_email.EnvioRecusado as e:
            raise HTTPException(status_code=400, detail=str(e))
        except email_agendado.Recusa as e:
            raise HTTPException(status_code=e.status, detail=str(e))
        if fila["tipo"] == "desfazer":
            email_agendado.armar_timer(fila["agendado_id"], email_agendado.janela_desfazer())
        return fila
    try:
        enviado = enviar_email.enviar(
            conta_id=conta_id, para=corpo.para, assunto=corpo.assunto,
            corpo=corpo.corpo, atendente_id=eu,
            responder_a=corpo.responder_a, cc=corpo.cc, cco=corpo.cco,
            html=corpo.html, anexos=corpo.anexos, inline=corpo.inline)
    except enviar_email.EnvioRecusado as e:
        raise HTTPException(status_code=400, detail=str(e))
    # 🔵 05/10: enviar e-mail pelo painel também é USO (pedido dele).
    presenca.registrar_acao(eu)
    return enviado


@app.get("/api/eu/assinatura")
def ver_assinatura(usuario: dict = Depends(auth.get_usuario)):
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return {"html": ""}
    linha = banco.um(
        "SELECT assinatura_html, assinatura_imagem FROM atendente WHERE id = %s",
        (eu,))
    caminho = (linha or {}).get("assinatura_imagem")
    # ⚠️ CONFERE O DISCO. Coluna apontando para arquivo que sumiu faria a tela
    # dizer "imagem ativa" e o e-mail sair sem ela -- `enviar._assinatura()` já
    # faz a mesma conferência, pela mesma razão.
    tem_imagem = bool(caminho and pathlib.Path(caminho).is_file())
    return {"html": (linha or {}).get("assinatura_html") or "",
            "tem_imagem": tem_imagem,
            "imagem_nome": pathlib.Path(caminho).name if tem_imagem else None}


# ⚠️ Assinatura é imagem pequena por natureza -- logo, não banner. 2 MB já é
# generoso, e o e-mail carrega o arquivo INTEIRO em toda mensagem enviada.
TETO_ASSINATURA = 2 * 1024 * 1024
PASTA_ASSINATURAS = pathlib.Path("/home/claude/movizap_assinaturas")


@app.post("/api/eu/assinatura/imagem")
async def subir_assinatura_imagem(
        arquivo: UploadFile = File(...),
        usuario: dict = Depends(auth.get_usuario)):
    """Sobe a imagem da assinatura de quem está logado.

    🚨 METADE DISTO JÁ EXISTIA E NINGUÉM PODIA USAR. `atendente.assinatura_imagem`
    existe desde a migração 017 e `enviar._assinatura()` já lê a coluna, confere
    o arquivo no disco e embute por CID -- faltava só o caminho para pôr o
    arquivo lá.

    🚨 O CAMINHO NUNCA VEM DA TELA. O nome do arquivo é do usuário e vira só o
    nome-base; o diretório é nosso, por atendente. Se a tela mandasse caminho,
    `../../.env` viraria assinatura -- é a mesma razão pela qual o anexo de
    rascunho devolve um id.

    ⚠️ GUARDA O CAMINHO, NUNCA OS BYTES (decisão da 017): bytes no banco
    engordam backup e dump para sempre.
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409,
                            detail="Sua conta não tem linha em `atendente`.")

    tipo = (arquivo.content_type or "").lower()
    if not tipo.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="A assinatura tem de ser uma imagem (PNG ou JPG).")

    dados = await arquivo.read()
    if not dados:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")
    if len(dados) > TETO_ASSINATURA:
        raise HTTPException(
            status_code=400,
            detail=f"A imagem passa de {TETO_ASSINATURA // (1024 * 1024)} MB. "
                   f"Assinatura é logo, não banner.")

    seguro = pathlib.Path((arquivo.filename or "assinatura").replace("\\", "/")).name
    pasta = PASTA_ASSINATURAS / str(eu)
    pasta.mkdir(parents=True, exist_ok=True)
    # Uma imagem por pessoa: a anterior sai junto, senão o disco acumula
    # assinatura velha que ninguém vai procurar.
    for antigo in pasta.iterdir():
        antigo.unlink(missing_ok=True)
    caminho = pasta / seguro
    caminho.write_bytes(dados)

    banco.executar(
        "UPDATE atendente SET assinatura_imagem = %s, atualizado_em = now() "
        " WHERE id = %s", (str(caminho), eu))
    return {"ok": True, "nome": seguro, "tamanho": len(dados)}


@app.delete("/api/eu/assinatura/imagem")
def tirar_assinatura_imagem(usuario: dict = Depends(auth.get_usuario)):
    """Volta para a assinatura em HTML."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409,
                            detail="Sua conta não tem linha em `atendente`.")
    linha = banco.um("SELECT assinatura_imagem FROM atendente WHERE id = %s",
                     (eu,))
    if linha and linha["assinatura_imagem"]:
        pathlib.Path(linha["assinatura_imagem"]).unlink(missing_ok=True)
    banco.executar(
        "UPDATE atendente SET assinatura_imagem = NULL, atualizado_em = now() "
        " WHERE id = %s", (eu,))
    return {"ok": True}


@app.put("/api/eu/assinatura")
def salvar_assinatura(dados: Assinatura,
                      usuario: dict = Depends(auth.get_usuario)):
    """A assinatura é de quem está logado — ninguém edita a de outro.

    ⚠️ A do Gmail não se aplica a envio por API: ele a insere no compositor da
    web. Sem esta, o e-mail sai pelado.
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409,
                            detail="Sua conta não tem linha em `atendente`.")
    banco.executar(
        "UPDATE atendente SET assinatura_html = %s, atualizado_em = now() "
        " WHERE id = %s", (dados.html or None, eu))
    return {"ok": True}


@app.get("/api/email/mensagens/{mensagem_id}/anexo/{indice}")
def email_baixar_anexo(mensagem_id: int, indice: int,
                       usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Baixa um anexo recebido, buscando no Gmail na hora.

    🚨 PASSA PELA API, NÃO POR LINK DIRETO. O anexo é documento de cliente:
    boleto, contrato, foto de avaria. Servir por URL pública deixaria o link
    vazar no histórico do navegador, no print e no grupo de WhatsApp. Aqui vale
    a mesma permissão da tela de e-mail.

    ⚠️ Nada é gravado em disco: os bytes vêm do Google e vão para o navegador.
    """
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        achado = gmail.anexo(mensagem_id, indice)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not achado["ok"]:
        raise HTTPException(status_code=404, detail=achado["motivo"])

    return Response(
        content=achado["dados"],
        media_type=achado["mime"],
        headers={
            # ⚠️ `attachment` com filename entre aspas: nome com espaço vira
            # dois cabeçalhos sem isso, e o arquivo baixa truncado no nome.
            "Content-Disposition":
                f'attachment; filename="{achado["nome"]}"',
        },
    )


@app.post("/api/email/mensagens/{mensagem_id}/lida")
def email_marcar_lida(mensagem_id: int,
                      usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        return gmail.marcar_lida(mensagem_id)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


class AcaoEmLote(BaseModel):
    ids: list[int]
    # 'lida' | 'nao_lida' | 'estrela' | 'sem_estrela' | 'arquivar' | 'desarquivar'
    acao: str


# ⚠️ Teto do lote: a tela oferece "selecionar tudo", e tudo pode ser a caixa
# inteira. Cada item é uma chamada ao Gmail -- 500 seria meio minuto preso
# numa requisição.
TETO_LOTE_EMAIL = 100

_ACOES_EMAIL = {
    "lida": lambda i: gmail.marcar_lida(i),
    "nao_lida": lambda i: gmail.marcar_nao_lida(i),
    "estrela": lambda i: gmail.estrela(i, True),
    "sem_estrela": lambda i: gmail.estrela(i, False),
    "arquivar": lambda i: gmail.arquivar(i, True),
    "desarquivar": lambda i: gmail.arquivar(i, False),
}


@app.post("/api/email/mensagens/{mensagem_id}/estrela")
def email_estrela(mensagem_id: int, ligada: bool = True,
                  usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Põe ou tira a estrela — sem consentimento novo, o escopo já cobre."""
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        return gmail.estrela(mensagem_id, ligada)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/email/mensagens/{mensagem_id}/excluir")
def email_excluir(mensagem_id: int,
                  usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Manda para a lixeira -- reversível, no Gmail também."""
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        return gmail.excluir(mensagem_id)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/email/mensagens/{mensagem_id}/restaurar")
def email_restaurar(mensagem_id: int,
                    usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Tira da lixeira e devolve para a Caixa -- decisão dele, 17/09."""
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        return gmail.restaurar(mensagem_id)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/email/mensagens/{mensagem_id}/nao-lida")
def email_nao_lida(mensagem_id: int,
                   usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """O "volto nisso depois". Sem ele, abrir por engano é irreversível."""
    _exige_mensagem_minha(usuario, mensagem_id)
    try:
        return gmail.marcar_nao_lida(mensagem_id)
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/email/lote")
def email_lote(dados: AcaoEmLote,
               usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Aplica a mesma ação a várias mensagens — o "selecionar" da tela.

    🚨 UM ERRO NÃO DERRUBA O LOTE. Cada item é uma chamada ao Gmail, e uma
    falhar (token expirado, mensagem apagada do outro lado) não pode fazer as
    outras 40 não acontecerem. A resposta diz quantas foram e quantas não --
    silêncio aqui vira "marquei e não pegou".

    🚨 A DONA DA CAIXA É CONFERIDA ITEM A ITEM. Sem isso, um id alheio no meio
    de uma lista de ids meus passaria despercebido.
    """
    if dados.acao not in _ACOES_EMAIL:
        raise HTTPException(status_code=400,
                            detail=f"Ação desconhecida: {dados.acao!r}.")
    ids = sorted({int(i) for i in (dados.ids or []) if i})
    if not ids:
        raise HTTPException(status_code=400,
                            detail="Nenhuma mensagem selecionada.")
    if len(ids) > TETO_LOTE_EMAIL:
        raise HTTPException(
            status_code=400,
            detail=f"São {len(ids)} mensagens. O lote vai até "
                   f"{TETO_LOTE_EMAIL} por vez.")

    minhas = _caixa_permitida(usuario, None)
    feitas, falhas = 0, 0
    for mensagem_id in ids:
        dona = banco.um(
            "SELECT 1 AS ok FROM email_mensagem "
            " WHERE id = %s AND conta_id = ANY(%s)", (mensagem_id, minhas))
        if not dona:
            falhas += 1
            continue
        try:
            _ACOES_EMAIL[dados.acao](mensagem_id)
            feitas += 1
        except Exception:                                     # noqa: BLE001
            log.exception("lote de e-mail: %s falhou em %s",
                          dados.acao, mensagem_id)
            falhas += 1
    return {"ok": True, "pedidas": len(ids), "feitas": feitas, "falhas": falhas}


@app.post("/api/email/ler")
def email_ler(usuario: dict = Depends(auth.requer_tela("EML_1.1"))):
    """Busca o que ainda não temos. Devolve FLUXO, não estoque."""
    try:
        return gmail.ler()
    except gmail.GmailIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/email/autorizar")
def email_autorizar(usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """Pede consentimento para LER a caixa. Só o owner, e só de propósito."""
    if not google_auth.configurado():
        raise HTTPException(status_code=503, detail="Google não configurado.")
    return {"url": google_auth.url_da_caixa(usuario["id"])}


@app.get("/api/auth/google/callback")
def google_callback(code: str = "", state: str = "", error: str = ""):
    """Volta do Google e entrega a sessão à tela.

    🚨 O token vai no FRAGMENTO da URL (`#t=`), não na query. Fragmento não é
    enviado ao servidor nem entra em log de acesso do nginx; a tela o lê e
    limpa a barra de endereços em seguida.
    """
    destino = f"https://{settings.dominio}/login"
    if error or not code:
        return RedirectResponse(f"{destino}#erro=Entrada+cancelada", status_code=302)
    from urllib.parse import quote

    # 🚨 O MESMO callback serve aos dois fluxos -- o Google só aceita uma URI
    # de redirecionamento por cliente. Quem diz qual é o `state`: o de caixa
    # tem tipo próprio, e autorizar caixa NÃO cria sessão.
    if google_auth._e_state_de_caixa(state):
        try:
            caixa = google_auth.conectar_caixa(code, state)
        except google_auth.GoogleRecusado as e:
            return RedirectResponse(f"https://{settings.dominio}/config/canais"
                                    f"#erro={quote(str(e))}", status_code=302)
        return RedirectResponse(f"https://{settings.dominio}/config/canais"
                                f"#ok={quote(caixa['endereco'])}", status_code=302)

    try:
        resultado = google_auth.entrar(code, state)
    except google_auth.GoogleRecusado as e:
        return RedirectResponse(f"{destino}#erro={quote(str(e))}", status_code=302)
    return RedirectResponse(f"{destino}#t={resultado['token']}", status_code=302)


@app.get("/api/agenda/hoje")
def agenda_de_hoje(usuario: dict = Depends(auth.requer_tela("INI_1.1"))):
    """Os compromissos de hoje.

    🚨 ROTA SEPARADA DE PROPÓSITO. Se estivesse dentro de `/api/inicio`, uma
    falha do Google -- ou o escopo ainda não concedido -- derrubaria a tela
    inicial inteira. Assim a agenda some e o resto continua.
    """
    # 🚨 09/12: ERA `agenda_google.hoje()`, que lia a PRIMEIRA caixa ativa da
    # casa -- todo atendente via a agenda de quem conectou a caixa. Agora só a
    # da própria pessoa.
    return agenda_google.hoje_da_pessoa(_atendente_do_usuario(usuario))


@app.get("/api/agenda")
def agenda_da_pessoa(usuario: dict = Depends(auth.requer_tela("INI_1.1"))):
    """🆕 09/12: a agenda de quem está logado, hoje + 7 dias, do cache que a
    sincronização do login preenche. Sem agenda conectada, devolve o estado e
    o endereço para conectar (a entrada pelo Google com consentimento)."""
    # 🆕 09/12 (B8): quem tem caixa própria conecta a agenda pelo pedido único.
    aid = _atendente_do_usuario(usuario)
    url = google_auth.url_para_conectar_agenda(aid) if google_auth.configurado() else None
    return agenda_google.da_pessoa(aid, conectar_url=url)


@app.get("/api/inicio")
def estado_inicial(usuario: dict = Depends(auth.requer_tela("INI_1.1"))):
    """INI_1.1 — o que precisa de gente agora, e o que já foi concluído.

    🚨 CANAIS SÓ PARA OWNER. Até 25/08 esta rota devolvia o estado dos canais,
    a fila técnica e o alcance do cadastro para QUALQUER perfil -- enquanto a
    CFG_1.1, que mostra o mesmo, é tela de owner desde sempre. A tela inicial
    era a porta dos fundos da permissão. Quem não é owner recebe, no lugar, a
    explicação do próprio acesso (`configuracao`).
    """
    return tela_inicial.resumo(_atendente_do_usuario(usuario),
                               owner=bool(usuario.get("owner")))


@app.get("/api/conversas/resumo")
def resumo_das_conversas(usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """🚨 `eventos_pendentes` e `eventos_com_erro` vêm junto de propósito. Sem
    eles, uma fila parada parece "nenhuma mensagem nova" — e é assim que se
    descobre tarde demais que o processamento morreu."""
    return conversas.resumo()


@app.get("/api/conversas")
def listar_conversas(estado: str | None = None, sem_dono: bool = False,
                     minhas: bool = False, busca: str = "",
                     relacoes: str = "", meus_times: bool = False,
                     time_id: int | None = None,
                     bloqueados: bool = False,
                     em_nome: bool = True,
                     em_mensagens: bool = False,
                     ultima_do_cliente: bool = False,
                     todas_encerradas: bool = False,
                     escopo: str = "tudo",
                     com_resumo: bool = False,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """A lista da caixa: conversa direta e grupo juntos, como no WhatsApp.

    🔵 15/12 (UX, item 4): `com_resumo=1` devolve `{"conversas": [...], "resumo": {...}}`
    num pedido só. 📏 A Caixa pedia esta lista e `/api/conversas/resumo` SEMPRE em
    par, a cada 8 s (55 mil pedidos de cada em 7 dias). Sem o parâmetro a resposta
    continua sendo a lista pura: quem está com a tela antiga aberta não quebra, e
    `/api/conversas/resumo` continua existindo.

    `relacoes` é a lista de chips separada por vírgula. `sem_cadastro` entra
    junto com os valores de `contato.relacao` e quer dizer outra coisa: a
    conversa sem contato nenhum. Ver `conversas.listar`.

    🚨 `visualizador_id` VAI SEMPRE, `minhas` ou não. Até 16/09 só o
    `atendente_id` (o filtro) ia para `conversas.listar`, e ele só nasce
    fora de `None` quando `minhas=True` -- então a Caixa de Entrada padrão
    (todo mundo entra assim, sem marcar "minhas") sempre calculava
    `nao_lidas` contra um viewer `None`, e a bolinha nunca aparecia. Ver o
    comentário em `conversas.listar`.
    """
    escolhidas = [r.strip() for r in relacoes.split(",") if r.strip()]
    # 🔵 19/10: ESTA É A PROVA DE QUE O PAINEL ESTÁ ABERTO. A Caixa pede esta
    # lista a cada 8 s enquanto a aba vive, e era o único sinal de "logado" que
    # o sistema já tinha sem código novo no navegador. NÃO conta como ação de
    # atendimento (não devolve ninguém a "disponível", não zera o relógio da
    # inatividade); serve para a régua não pôr em offline quem está logado
    # dentro da jornada. Regrava no máximo uma vez por minuto por pessoa.
    presenca.registrar_painel_aberto(_atendente_do_usuario(usuario))
    lista = conversas.listar(
        estado=estado, sem_dono=sem_dono, busca=busca,
        relacoes=escolhidas or None,
        atendente_id=_atendente_do_usuario(usuario) if minhas else None,
        visualizador_id=_atendente_do_usuario(usuario),
        # 🔵 23/09: a aba "Time" -- sem dono, dos times de que eu sou membro.
        do_meu_time=_atendente_do_usuario(usuario) if meus_times else None,
        # 🔵 25/09: *"filtro por times que a pessoa estiver inserida"*. Só vale
        # junto de `meus_times`: um time de que não sou membro devolve vazio.
        do_meu_time_id=time_id if meus_times else None,
        # 🔵 23/09: o filtro "Bloqueados" -- os números que o painel bloqueou.
        bloqueados=bloqueados,
        # 🔵 30/09: onde procurar e em que escopo. `em_mensagens` nasce
        # DESLIGADO aqui (decisão dele): o conteúdo das mensagens entrava
        # sempre e era o que trazia volume sem relação com o que se procurava.
        em_nome=em_nome, em_mensagens=em_mensagens,
        # 🔵 13/11: o flag "Última do cliente" da aba Todos. Nasce DESLIGADO --
        # é filtro que a pessoa liga, não comportamento novo da lista.
        ultima_do_cliente=ultima_do_cliente,
        # 🔵 13/11: o chip "Encerradas antigas" -- a janela de 30 dias vale na
        # lista parada, e este parâmetro é como ela sai do caminho quando ele
        # quer ver o que está atrás dela.
        todas_encerradas=todas_encerradas,
        escopo=escopo if escopo in ("tudo", "contatos", "grupos") else "tudo")
    # 🆕 09/12: a marca de silenciada (por pessoa) -- a lista desenha o ícone.
    sil = conversas.silenciadas_de(_atendente_do_usuario(usuario))
    for c in lista:
        c["silenciada"] = c["id"] in sil
    if com_resumo:
        return {"conversas": lista, "resumo": conversas.resumo()}
    return lista


class ConversaNova(BaseModel):
    numero: str
    texto: str
    canal_id: int | None = None


@app.post("/api/conversas/nova")
def iniciar_conversa(dados: ConversaNova,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O botão `+`: falar primeiro com quem ainda não escreveu.

    🚨 O CANAL PADRÃO É O DE ATENDIMENTO, por definição (decisão do usuário em
    25/08). O outro canal é o de informativos, e mensagem de atendimento não
    sai por lá.

    ⚠️ Recusa com 409 e um corpo que a tela sabe ler: quando o número não tem
    WhatsApp, vem `sem_whatsapp: true` para a tela mostrar o aviso certo em
    vez de um erro genérico.
    """
    canal_id = dados.canal_id
    if canal_id is None:
        canal = banco.um(
            "SELECT id FROM canal WHERE tipo = 'atendimento' AND ativo "
            " ORDER BY id LIMIT 1")
        if not canal:
            raise HTTPException(status_code=503,
                                detail="Nenhum canal de atendimento ativo.")
        canal_id = canal["id"]

    r = conversas.iniciar_conversa(
        canal_id, dados.numero, dados.texto, _atendente_do_usuario(usuario))
    if not r.get("ok"):
        raise HTTPException(status_code=409, detail=r)
    return r


class GrupoNovo(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    # 🚨 Teto de 50: o WhatsApp aceita mais, mas um erro de colagem que vire
    # um grupo de 900 pessoas não se desfaz -- e o painel não tem como
    # "descriar" grupo.
    numeros: list[str] = Field(min_length=1, max_length=50)
    descricao: str | None = Field(default=None, max_length=500)


@app.post("/api/grupos")
def criar_grupo(dados: GrupoNovo,
                usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🟡 S15, 15/09: criar grupo do WhatsApp pelo painel.

    🚨 O GRUPO NASCE COM O NOSSO NÚMERO COMO DONO -- quem cria é a instância.
    Isso é do WhatsApp, não escolha nossa, e a tela diz isso antes do clique.

    ⚠️ Confere o WhatsApp de cada número ANTES: o Evolution recusa o lote
    inteiro por causa de um número ruim, e a pessoa ficaria sem saber qual
    era. Melhor dizer "estes três não têm WhatsApp" do que "falhou".
    """
    canal = banco.um("SELECT id, instancia FROM canal "
                     "WHERE tipo = 'atendimento' AND ativo ORDER BY id LIMIT 1")
    if not canal:
        raise HTTPException(status_code=503,
                            detail="Nenhum canal de atendimento ativo.")

    limpos = []
    for bruto in dados.numeros:
        analise = telefone.analisar(bruto)
        if not analise:
            raise HTTPException(status_code=400,
                                detail=f"Número inválido: {bruto}")
        limpos.append(analise.e164)

    try:
        tem = evolution.numeros_com_whatsapp(canal["instancia"], limpos)
    except evolution.ErroEvolution as e:
        raise HTTPException(status_code=503, detail=str(e))
    sem = [n for n in limpos if tem.get(n) is False]
    if sem:
        raise HTTPException(
            status_code=409,
            detail=f"Sem WhatsApp: {', '.join(sem)}. O WhatsApp recusa o "
                   f"grupo inteiro por causa deles.")

    try:
        r = evolution.criar_grupo(canal["instancia"], dados.nome, limpos,
                                  dados.descricao)
    except evolution.ErroEvolution as e:
        raise HTTPException(status_code=502, detail=str(e))

    log.info("grupo '%s' criado por %s(%s) com %d participante(s): %s",
             dados.nome, usuario["nome"], usuario["id"], len(limpos),
             r.get("jid"))
    return r


@app.get("/api/conversas/{conversa_id}/foto")
def foto_do_contato(conversa_id: int,
                    usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🟢 Erika (15/09): a foto de perfil de quem está na conversa.

    🚨 404 QUANDO NÃO HÁ FOTO, e a tela desenha a inicial como sempre fez. Não
    é erro: metade das pessoas não tem foto ou a esconde na privacidade.

    ⚠️ POR CONVERSA E NÃO POR TELEFONE NA URL: número na URL entra no log de
    acesso e no histórico do navegador. O id da conversa não diz nada a quem
    olhar de fora.
    """
    linha = banco.um(
        """SELECT c.telefone_e164, c.tipo, ca.instancia
             FROM conversa c JOIN canal ca ON ca.id = c.canal_id
            WHERE c.id = %s""", (conversa_id,))
    if not linha:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    # Grupo não tem "foto de perfil de contato": são várias pessoas.
    if linha["tipo"] == "grupo" or not linha["telefone_e164"]:
        raise HTTPException(status_code=404, detail="Sem foto.")

    caminho = foto.garantir(linha["telefone_e164"], linha["instancia"])
    if not caminho:
        raise HTTPException(status_code=404, detail="Sem foto.")
    return FileResponse(caminho, media_type="image/jpeg")


def _midia_que_posso_ver(midia_id: int, usuario: dict) -> dict:
    """A linha da mídia, ou 404 -- e o 404 vale também para "existe, mas não é sua".

    🚨 A PERMISSÃO PASSOU A OLHAR O DONO (22/09, migração 047). Antes estas
    rotas exigiam só a tela `ATD_1.2` e NÃO conferiam participação. Numa caixa
    compartilhada isso passa: conversa de cliente é responsabilidade coletiva
    e qualquer atendente lê. Com o anexo no chat interno deixou de passar --
    o `midia_id` é sequencial, e trocar o número no link entregaria o print
    que alguém mandou numa conversa de duas pessoas.

    ⚠️ 404 E NÃO 403, de propósito e seguindo o `_minha_sala`: 403 confirma
    que aquele id existe, e "existe mas não é seu" já é informação sobre a
    conversa dos outros.

    ⚠️ A REGRA DA CONVERSA NÃO MUDOU. Continua sendo a tela `ATD_1.2`, como
    sempre foi -- apertar isso seria mudar uma regra que ninguém pediu.
    """
    dono = chat.dono_da_midia(midia_id)
    if not dono:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    if dono["sala_id"]:
        eu = _minha_sala(dono["sala_id"], usuario)     # 404 se não for membro
        # 07/10: anexo de mensagem apagada no chat, mesma regra da lista.
        if chat.midia_escondida(midia_id, eu):
            raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    elif not registro_telas.pode_acessar(usuario, "ATD_1.2"):
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")

    linha = midia.arquivo(midia_id)
    if not linha:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    return linha


@app.get("/api/midia/{midia_id}")
def baixar_midia(midia_id: int,
                 usuario: dict = Depends(auth.get_usuario)):
    """O arquivo que o cliente mandou, ou o anexo do chat interno.

    🚨 PASSA PELA API, não pelo nginx. Servir a pasta direto deixaria qualquer
    um com o link ver anexo de cliente sem token nenhum -- e o link vaza no
    histórico do navegador, no print, no grupo de WhatsApp.

    🚨 A GUARDA SAIU DO `Depends` E FOI PARA DENTRO (22/09). Exigir `ATD_1.2`
    na porta barraria quem tem o chat interno e não tem a Caixa de entrada --
    e a régua do chat é outra, mais apertada. Quem decide agora é o dono da
    mídia; ver `_midia_que_posso_ver`.

    ⚠️ `Content-Disposition: attachment` é o que faz o botão "baixar" baixar
    em vez de abrir. A tela mostra a imagem por outro caminho (`/ver`).
    """
    linha = _midia_que_posso_ver(midia_id, usuario)
    return FileResponse(
        linha["caminho"],
        media_type=linha["mime"] or "application/octet-stream",
        filename=midia.nome_para_baixar(linha),
    )


@app.get("/api/midia/{midia_id}/ver")
def ver_midia(midia_id: int,
              usuario: dict = Depends(auth.get_usuario)):
    """A mesma mídia, para aparecer DENTRO da conversa em vez de baixar."""
    linha = _midia_que_posso_ver(midia_id, usuario)
    # 🆕 09/12: a mídia de um id não muda, e sem `Cache-Control` o navegador
    # a baixava de novo a cada repintura (📏 244 respostas 429 nesta rota em
    # 03/12 e 07/12, antes do teto novo). `private`: é dado de cliente, nenhum
    # cache compartilhado guarda. A permissão continua conferida a cada pedido
    # que chega -- o cache só evita o pedido repetido do MESMO navegador.
    return FileResponse(linha["caminho"],
                        media_type=linha["mime"] or "application/octet-stream",
                        headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/conversas/{conversa_id}")
def ver_conversa(conversa_id: int, ler: bool = True,
                 usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    achada = conversas.conversa(conversa_id)
    if not achada:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    # 🟢 Erika (15/09): abrir a conversa é o que a marca como lida -- é o
    # mesmo gesto do WhatsApp. Fica AQUI e não numa rota própria porque a
    # tela já chama esta a cada abertura, e uma rota a mais seria um segundo
    # caminho para o mesmo fato.
    #
    # 🔵 25/09 (*"Só marca lida vista"*): a Caixa relê a conversa aberta a
    # cada 8 s, MESMO COM A ABA ESCONDIDA, e cada releitura marcava como lida
    # -- a mensagem chegava com a pessoa fora da tela e virava "lida" sem
    # ninguém ver, sem tocar. A releitura manda `ler=false` quando a aba está
    # escondida; abrir continua marcando.
    # 🆕 09/12: desde o Bloco 1 a Caixa NÃO relê mais com a aba escondida
    # (`util/visivel.js`); o `ler=false` fica como guarda para quem chamar a
    # rota com a aba oculta por outro caminho.
    if ler:
        conversas.marcar_lida(conversa_id, _atendente_do_usuario(usuario))
    return achada


@app.get("/api/conversas/{conversa_id}/mensagens")
def mensagens_anteriores(conversa_id: int, antes_de: int,
                         limite: int = conversas.JANELA_ANTERIORES,
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """A página anterior de mensagens — o "carregar anteriores" do topo.

    ⚠️ `antes_de` é OBRIGATÓRIO. Sem ele esta rota devolveria a mesma coisa
    que abrir a conversa, e viraria um segundo caminho para o mesmo dado --
    dois caminhos para o mesmo dado é como eles divergem.

    🚨 O teto do `limite` é da ROTA, não da tela. Sem ele, `?limite=999999`
    devolveria a conversa inteira num pedido, que é exatamente o que a
    paginação existe para evitar.
    """
    limite = max(1, min(limite, conversas.JANELA_ANTERIORES))
    anteriores = conversas.mensagens(conversa_id, limite=limite,
                                     antes_de=antes_de)
    topo = anteriores[0]["id"] if anteriores else antes_de
    return {"mensagens": anteriores,
            "tem_anteriores": conversas.tem_anteriores(conversa_id, topo)}


@app.get("/api/conversas/{conversa_id}/buscar")
def buscar_na_conversa(conversa_id: int, termo: str = "",
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Onde, DENTRO desta conversa, alguém disse isso.

    🚨 É OUTRA PERGUNTA QUE A BUSCA DA LISTA. Lá é "com quem eu falei"; aqui é
    "onde ele disse isso". Por isso são duas rotas e dois campos na tela.

    ⚠️ Subiu do navegador para cá em 25/08, junto com a paginação: a busca
    antiga só via o que estava carregado, e com a tela abrindo em 60 ela
    passaria a não achar o que existe.
    """
    achados = conversas.buscar_na_conversa(conversa_id, termo)
    # 🚨 O LIMITE PRECISA APARECER. Devolver 200 acertos calados quando há 400
    # é a mesma mentira por omissão que o teto de 1.000 fazia com as
    # mensagens: quem procura conclui que achou tudo. A tela diz que está
    # vendo os primeiros.
    return {"achados": achados,
            "limitado": len(achados) >= conversas.TETO_ACHADOS_NA_CONVERSA,
            "teto": conversas.TETO_ACHADOS_NA_CONVERSA}


class Vinculo(BaseModel):
    cliente_id: int | None = None
    contato_id: int | None = None
    # 🔵 15/09, pedido da Claudia: o nome do contato vinha cru do apelido do
    # WhatsApp e às vezes era só um emoji. Quem atende pode digitar o nome
    # certo na hora de vincular; vazio mantém o comportamento de derivar.
    nome: str | None = Field(default=None, max_length=120)


@app.post("/api/conversas/{conversa_id}/vincular")
def vincular_conversa(conversa_id: int, corpo: Vinculo,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Diz de quem é este número, do painel lateral.

    Fica em ATD_1.2 e não em CAD_1.2 de propósito: quem descobre de quem é o
    número é quem está atendendo, na hora da conversa.
    """
    resultado = conversas.vincular(conversa_id, corpo.cliente_id, corpo.contato_id,
                                   nome=corpo.nome)
    if not resultado.get("ok"):
        raise HTTPException(status_code=400, detail=resultado.get("motivo"))
    log_vinculos.info(
        "VINCULOU %s(%s) conversa=%s telefone=%s -> contato=%s(%s) empresa=%s%s",
        usuario["nome"], usuario["id"], conversa_id, resultado.get("telefone"),
        resultado.get("contato_nome"), resultado.get("contato_id"),
        resultado.get("cliente_nome") or "—",
        " [FICHA NOVA]" if resultado.get("criou_contato") else "",
    )
    # 🔵 15/10, Bloco 11: além do journal em arquivo, o log DENTRO da conversa
    # -- é lá que quem atende vai perguntar "quem ligou este número a esta
    # empresa?", e não num log do servidor que ele não abre.
    conversas.registrar_evento(
        conversa_id, "vinculou",
        "vinculou o número a " + (resultado.get("cliente_nome")
                                  or resultado.get("contato_nome") or "um cadastro"),
        _atendente_do_usuario(usuario))
    return resultado


class TipoDaConversa(BaseModel):
    relacao: str


@app.put("/api/conversas/{conversa_id}/tipo")
def definir_tipo_da_conversa(conversa_id: int, dados: TipoDaConversa,
                             usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O tipo da pessoa, marcado de dentro da conversa e SEM exigir empresa.

    🚨 A PERMISSÃO É A DA CONVERSA (ATD_1.2), não a do cadastro (CAD_1.2). O
    perfil `atendimento` não tem CAD_1.2 desde 10/08 -- exigir a do cadastro
    faria a rota devolver 403 justamente para quem está falando com a pessoa,
    que é quem sabe o que ela é. Mesma razão da `buscar-empresa`.
    """
    r = conversas.definir_tipo(conversa_id, dados.relacao)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("motivo"))
    # 🔵 15/10, Bloco 11. O tipo decide se a automação e a IA atendem esta
    # pessoa (CFG_5.1): mudá-lo sem rastro deixava a conversa sem explicação
    # para "por que a automação parou de responder aqui?".
    conversas.registrar_evento(
        conversa_id, "mudou_tipo", f"mudou o tipo para {dados.relacao}",
        _atendente_do_usuario(usuario))
    # ⚠️ Escolha minha, declarada: marcar o tipo CRIA ficha quando não há
    # contato, e ficha nascendo pelo atendimento é a mesma pergunta do
    # journal de vínculos ("quem criou isto?"). Sem esta linha, as fichas que
    # nascem por aqui continuariam sem autor -- que foi exatamente o caso das
    # três duplicadas de 11 e 14/09.
    if r.get("criou_contato"):
        log_vinculos.info(
            "CRIOU FICHA %s(%s) conversa=%s tipo=%s -> contato=%s(%s)",
            usuario["nome"], usuario["id"], conversa_id, dados.relacao,
            r.get("nome"), r.get("id"))
    return r


class NomeDoContato(BaseModel):
    nome: str


@app.put("/api/conversas/{conversa_id}/contato/nome")
def definir_nome_do_contato(conversa_id: int, dados: NomeDoContato,
                            usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 07/10: edita o nome do contato de dentro da conversa (ficha de Lead).

    Mesma permissão do tipo (ATD_1.2): é gesto de quem atende, não do cadastro.
    """
    r = conversas.definir_nome_contato(conversa_id, dados.nome)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("motivo"))
    return r


@app.post("/api/conversas/{conversa_id}/desvincular")
def desvincular_conversa(conversa_id: int,
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    resultado = conversas.desvincular(conversa_id)
    if not resultado.get("ok"):
        raise HTTPException(status_code=404, detail=resultado.get("motivo"))
    # ⚠️ DESVINCULAR ENTRA NO MESMO JOURNAL. Quem desfez um vínculo é a outra
    # metade de "quem vincula o quê" -- sem ela, a ficha some do número e o
    # log não tem como explicar.
    log_vinculos.info(
        "DESVINCULOU %s(%s) conversa=%s telefone=%s -> era contato=%s(%s) empresa=%s",
        usuario["nome"], usuario["id"], conversa_id, resultado.get("telefone"),
        resultado.get("contato_nome") or "—", resultado.get("contato_id"),
        resultado.get("cliente_nome") or "—",
    )
    conversas.registrar_evento(
        conversa_id, "desvinculou",
        "desfez o vínculo com " + (resultado.get("cliente_nome")
                                   or resultado.get("contato_nome") or "o cadastro"),
        _atendente_do_usuario(usuario))
    return resultado


@app.post("/api/conversas/{conversa_id}/assumir")
def assumir_conversa(conversa_id: int,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """🚨 Atômico: dois cliques simultâneos, um ganha e o outro é avisado."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(
            status_code=409,
            detail="Sua conta não tem linha em `atendente` -- é a conta do "
                   ".env. Cadastre-se na CAD_2.1 para poder assumir conversa.")
    resultado = conversas.assumir(conversa_id, eu)
    if not resultado["ok"]:
        # 🔵 15/12 (UX, item 3): quando o número/grupo JÁ TEM conversa aberta, a tela recebe o id
        # dela para oferecer "Ir para a conversa" em vez de só recusar. O texto continua o mesmo.
        if resultado.get("conversa_aberta_id"):
            raise HTTPException(status_code=409, detail={
                "motivo": resultado["motivo"],
                "conversa_aberta_id": resultado["conversa_aberta_id"]})
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    presenca.registrar_acao(eu)
    return resultado


class TransferenciaEntrada(BaseModel):
    time_id: int | None = None
    para_atendente_id: int | None = None
    # ⚠️ `motivo` no banco é vocabulário fechado (CHECK). O que a pessoa
    # escreve é `observacao`, e vai para `transferencia.resumo` -- que é onde o
    # doc manda o resumo da transferência ficar.
    observacao: str | None = Field(default=None, max_length=2000)


class EncerramentoEntrada(BaseModel):
    # Opcional desde 11/08: encerrar não depende mais de classificar.
    classificacao_id: int | None = None
    comentario: str | None = Field(default=None, max_length=2000)
    # 🆕 09/12: "Encerrar para todos" -- só a aba Time manda `true`.
    para_todos: bool = False


# ------------------------------------------------------ informativos (ATD_3.1)
#
# 🚨 O canal é irreversível: o que sai daqui alcança cliente de verdade. Nada
# dispara sozinho — o disparo nasce rascunho e só sai por ação explícita.

class DisparoEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    corpo: str = Field(min_length=1, max_length=4000)
    intervalo_seg: int = Field(default=5, ge=1, le=300)
    teto_por_hora: int = Field(default=200, ge=1, le=2000)


class TesteEntrada(BaseModel):
    telefone: str | None = Field(default=None, max_length=32)


@app.get("/api/informativos/cobertura")
def cobertura_do_informativo(usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    """🚨 Medido em 07/08: 369 dos 944 clientes ativos são alcançáveis, e
    **483 estão fora por cadastro incompleto**, não por não usarem WhatsApp.
    Disparar para 369 achando que falou com 944 é o erro que esta tela existe
    para não deixar acontecer."""
    return informativos.cobertura()


@app.get("/api/informativos")
def listar_disparos(usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    return informativos.listar()


@app.get("/api/informativos/respostas")
def respostas_do_informativo(usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    """Cliente responde boleto. Não vira conversa — mas para de ser invisível."""
    return informativos.respostas_recebidas()


@app.get("/api/informativos/{disparo_id}")
def ver_disparo(disparo_id: int,
                usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    achado = informativos.ver(disparo_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")
    return achado


@app.post("/api/informativos", status_code=201)
def criar_disparo(dados: DisparoEntrada,
                  usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    """Cria em RASCUNHO, com a lista de destinos congelada. Não envia nada."""
    return informativos.criar(
        dados.titulo, dados.corpo, criado_por=_atendente_do_usuario(usuario),
        intervalo_seg=dados.intervalo_seg, teto_por_hora=dados.teto_por_hora)


@app.post("/api/informativos/{disparo_id}/teste")
def testar_disparo(disparo_id: int, dados: TesteEntrada,
                   usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    """🚨 O "começa com 1" da metodologia. Manda para UM e para."""
    return informativos.enviar_teste(disparo_id, dados.telefone)


@app.post("/api/informativos/{disparo_id}/enviar")
def enviar_disparo(disparo_id: int, quantos: int = 20,
                   usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    """Envia o próximo pedaço, respeitando intervalo e teto por hora."""
    return informativos.enviar_lote(disparo_id, quantos)


@app.post("/api/informativos/{disparo_id}/pausar")
def pausar_disparo(disparo_id: int,
                   usuario: dict = Depends(auth.requer_tela("ATD_3.1"))):
    return informativos.pausar(disparo_id)


def _recusa_se_bloqueada(conversa_id: int) -> None:
    """🔵 23/09: número bloqueado pelo painel não recebe nada do painel.

    ⚠️ A trava é na ROTA, não no botão -- a tela também trava o compositor,
    mas quem chamar a API direto esbarra aqui. Nota interna continua valendo:
    ela nunca vai ao WhatsApp.
    """
    if conversas.bloqueio_ativo(conversa_id):
        raise HTTPException(
            status_code=409,
            detail="Este número está bloqueado pelo painel. Desbloqueie para responder.")
    # 🆕 09/12: saímos do grupo pelo painel -> nada mais sai para ele.
    if conversas.saimos_do_grupo(conversa_id):
        raise HTTPException(
            status_code=409,
            detail="Saímos deste grupo: não dá mais para enviar.")


def _exige_estar_na_conversa(conversa_id: int, usuario: dict) -> int:
    """Devolve o id do atendente, ou recusa quem está de fora da conversa.

    🚨 A TRAVA É AQUI, NÃO NO BOTÃO. Esconder a ação na tela não é permissão --
    a rota continua respondendo a quem a chamar direto. A metodologia é
    explícita: "permissão vive no backend, em toda rota".

    ⚠️ 409 e não 403: não é falta de permissão de TELA (quem chegou aqui tem
    `ATD_1.2`), é estado errado -- a pessoa não está nesta conversa. E o texto
    diz o que fazer, porque "proibido" sem saída vira chamado.
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(
            status_code=409,
            detail="Sua conta não tem vínculo de atendimento. Procure o "
                   "administrador do sistema.")
    if not conversas.esta_na_conversa(conversa_id, eu):
        raise HTTPException(
            status_code=409,
            detail="Você não está nesta conversa. Use Entrar (ou Assumir, se "
                   "ela estiver sem dono) para poder agir.")
    # 🔵 24/09: quem passa por aqui ESCREVE na conversa -- é a "ação de
    # atendimento" da regra de status (resposta dele: *"só ação de
    # atendimento"*). Abrir/ler NÃO passa por aqui, e é de propósito: a tela
    # relê a conversa aberta a cada 8 s, e contar leitura manteria online
    # quem só está com a aba aberta.
    presenca.registrar_acao(eu)
    return eu


@app.post("/api/conversas/{conversa_id}/entrar")
def entrar_na_conversa(conversa_id: int,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Entra como participante numa conversa que já tem dono.

    Não existia caminho para isto: `convidar` chama outra pessoa e `assumir` só
    vale para conversa sem dono. Quem saía não conseguia voltar.
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(
            status_code=409,
            detail="Sua conta não tem vínculo de atendimento. Procure o "
                   "administrador do sistema.")
    resultado = conversas.entrar(conversa_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    presenca.registrar_acao(eu)
    return resultado


class RespostaEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)
    # Citar uma mensagem DESTA conversa. O backend recusa citar de fora: a
    # chave carrega o `remoteJid` da conversa dela.
    citando_id: int | None = None
    # 🚨 OS JIDS DE QUEM FOI CHAMADO, resolvidos pela tela na lista do `@`.
    # Só vale em GRUPO -- fora dele o WhatsApp ignora, e `conversas.responder`
    # não repassa. Ver `quem_da_para_chamar`.
    mencionados: list[str] = Field(default_factory=list)


class NotaEntrada(BaseModel):
    """🚨 MODELO PRÓPRIO, e não o `RespostaEntrada` com mais um campo.

    A nota chama GENTE NOSSA por id de atendente; a resposta ao cliente chama
    participante de grupo por JID de WhatsApp. São universos diferentes, e um
    modelo só faria a rota aceitar campo que ignora -- o "parâmetro aceito e
    ignorado" que este projeto cataloga como o pior defeito.
    """

    texto: str = Field(min_length=1, max_length=4000)
    # Os IDS DE ATENDENTE escolhidos na lista do `@` da nota. O aviso sai pelo
    # CHAT INTERNO (`conversas._avisar_chamados`), onde a máquina de menção
    # já existe: contador separado e selo. Ver `quem_esta_na_conversa`.
    chamar: list[int] = Field(default_factory=list)


@app.get("/api/conversas/{conversa_id}/quem-chamar")
def participantes_para_chamar(conversa_id: int,
                              usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Quem da para chamar com `@` nesta conversa.

    ⚠️ VAZIO FORA DE GRUPO, e isso nao e erro: mencionar numa conversa de duas
    pessoas nao notifica nada alem do que a mensagem ja notifica. A tela nao
    oferece o `@` quando esta lista vem vazia.

    🚨 CONSULTA AO VIVO ao Evolution -- e a unica fonte que liga o `@lid` do
    participante a um telefone. Por isso ela e chamada quando alguem ABRE a
    lista, nunca por mensagem.
    """
    # ⚠️ O CAMINHO E `/quem-chamar`, NAO `/participantes`: aquele ja existe e
    # significa outra coisa -- os ATENDENTES convidados para a conversa. Duas
    # rotas com o mesmo caminho: a primeira registrada vence e a segunda vira
    # codigo morto. A suite pegou em 27/08.
    _exige_estar_na_conversa(conversa_id, usuario)
    try:
        return {"participantes": conversas.quem_da_para_chamar(conversa_id)}
    except Exception as e:
        # A lista do `@` nao pode derrubar a conversa: sem ela, o atendente
        # continua escrevendo normalmente.
        log.warning("participantes da conversa %s: %s", conversa_id, e)
        return {"participantes": [], "erro": "Nao consegui ler o grupo agora."}


# 🆕 09/12: hub de anexos e participantes do grupo (lado WhatsApp).
@app.get("/api/conversas/{conversa_id}/anexos")
def anexos_da_conversa(conversa_id: int,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """As mídias da conversa, por ordem, para o hub de anexos. Mesma régua de
    acesso da própria conversa e de `/api/midia/{id}/ver` (`ATD_1.2`)."""
    return {"anexos": conversas.anexos_da_conversa(conversa_id)}


@app.get("/api/conversas/{conversa_id}/participantes-grupo")
def participantes_do_grupo_com_contato(conversa_id: int,
                                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Participantes do grupo com contato cadastrado e conversa direta.
    Consulta ao vivo ao Evolution: só quando alguém abre o painel do grupo."""
    estado = {"pode_sair": _pode_sair_de_grupo(usuario), "saimos_em": None}
    try:
        linha = banco.um("SELECT saimos_do_grupo_em FROM conversa WHERE id = %s", (conversa_id,))
        estado["saimos_em"] = linha and linha["saimos_do_grupo_em"]
    except Exception:  # noqa: BLE001 -- migração 141 ainda não aplicada
        pass
    try:
        return {"participantes": conversas.participantes_com_contato(conversa_id), **estado}
    except Exception as e:
        log.warning("participantes (painel) da conversa %s: %s", conversa_id, e)
        return {"participantes": [], "erro": "Não consegui ler o grupo agora.", **estado}


def _pode_sair_de_grupo(usuario: dict) -> bool:
    """🆕 09/12, dele: "Sair do grupo" -- só owner e admin."""
    if usuario.get("owner"):
        return True
    linha = banco.um("SELECT perfil FROM atendente WHERE login = %s", (usuario.get("login"),))
    return bool(linha and linha["perfil"] == "admin")


class SaidaDoGrupo(BaseModel):
    confirmacao: str = Field(default="", max_length=200)


@app.post("/api/conversas/{conversa_id}/sair-do-grupo")
def sair_do_grupo(conversa_id: int, dados: SaidaDoGrupo,
                  usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🆕 09/12: o número da empresa sai do grupo. Só owner e admin; a segunda
    confirmação (nome do grupo ou SAIR) é conferida AQUI, não só na tela."""
    if not _pode_sair_de_grupo(usuario):
        raise HTTPException(status_code=403, detail="Só owner e admin podem sair do grupo.")
    r = conversas.sair_do_grupo(conversa_id, _atendente_do_usuario(usuario), dados.confirmacao)
    if not r["ok"]:
        raise HTTPException(status_code=r["status"], detail=r["motivo"])
    return r


class FigurinhaSalvar(BaseModel):
    mensagem_id: int = Field(ge=1)


class FigurinhaEnviar(BaseModel):
    figurinha_id: int = Field(ge=1)


@app.get("/api/figurinhas")
def listar_figurinhas(usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🆕 09/12: a minha coleção e o pacote da casa."""
    return {"figurinhas": conversas.figurinhas_de(_atendente_do_usuario(usuario))}


@app.post("/api/figurinhas")
def salvar_figurinha(dados: FigurinhaSalvar,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409, detail="Sua conta não tem atendente vinculado.")
    r = conversas.salvar_figurinha(dados.mensagem_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=r["status"], detail=r["motivo"])
    return r


@app.delete("/api/figurinhas/{figurinha_id}")
def remover_figurinha(figurinha_id: int,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    if not conversas.remover_figurinha(figurinha_id, _atendente_do_usuario(usuario)):
        raise HTTPException(status_code=404, detail="Figurinha não encontrada na sua coleção.")
    return {"ok": True}


@app.post("/api/conversas/{conversa_id}/figurinha")
def enviar_figurinha(conversa_id: int, dados: FigurinhaEnviar,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🆕 09/12: manda uma figurinha da coleção. Mesmas travas do texto e do
    arquivo: estar na conversa, número não bloqueado, ainda no grupo, ritmo."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    _recusa_se_bloqueada(conversa_id)
    r = conversas.responder_com_figurinha(conversa_id, dados.figurinha_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/responder")
def responder_conversa(conversa_id: int, dados: RespostaEntrada,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Responde o cliente nesta conversa, opcionalmente citando uma mensagem.

    ⚠️ O destinatário não é parâmetro: sai da conversa. Isso não é mais uma
    trava de política -- a regra de "não é caixa de disparo" caiu em 25/08 --,
    é o desenho desta rota. Para falar com quem ainda não escreveu existe
    `/api/conversas/nova`; para repassar, `/api/conversas/encaminhar`.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    _recusa_se_bloqueada(conversa_id)
    resultado = conversas.responder(conversa_id, dados.texto, eu,
                                    citando_id=dados.citando_id,
                                    mencionados=dados.mencionados)
    if not resultado["ok"]:
        # 🔵 15/12 (UX, item 2): recusa do WhatsApp vai com a causa e com `tentar_de_novo`,
        # para a tela oferecer o botão. As outras recusas seguem em texto, como sempre.
        if resultado.get("causa"):
            raise HTTPException(status_code=409, detail={
                "motivo": resultado["motivo"], "causa": resultado["causa"],
                "tentar_de_novo": bool(resultado.get("tentar_de_novo"))})
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/arquivo")
async def enviar_arquivo(conversa_id: int,
                         arquivo: UploadFile = File(...),
                         legenda: str = Form(""),
                         interna: bool = Form(False),
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Manda um arquivo para o cliente, ou anexa numa nota interna.

    ⚠️ `interna=true` NÃO envia nada: o arquivo é guardado e vira nota. Os dois
    caminhos existem por decisão do usuário em 12/08 -- eu tinha bloqueado
    anexo em nota por conta própria, e o argumento estava errado.

    🚨 O DESTINATÁRIO NÃO É PARÂMETRO: sai da conversa, como no texto. Não
    existe caminho para escolher para quem enviar, e é isso que impede o painel
    de virar ferramenta de disparo.

    ⚠️ O TETO É CONFERIDO LENDO, não pelo `content-length` que o navegador
    manda -- cabeçalho é o que o cliente diz, não o que ele envia. Lê-se em
    pedaços e para no primeiro byte acima do teto, em vez de carregar 500 MB
    na memória para depois recusar.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    if not interna:
        _recusa_se_bloqueada(conversa_id)

    teto = conversas.TETO_ARQUIVO
    pedacos, total = [], 0
    while True:
        pedaco = await arquivo.read(256 * 1024)
        if not pedaco:
            break
        total += len(pedaco)
        if total > teto:
            raise HTTPException(
                status_code=413,
                detail=f"Arquivo acima de {conversas.TETO_ARQUIVO_MB} MB.")
        pedacos.append(pedaco)
    dados = b"".join(pedacos)

    mime = arquivo.content_type or "application/octet-stream"
    nome = arquivo.filename or "arquivo"
    resultado = (
        conversas.anotar_com_arquivo(conversa_id, dados, mime, nome, legenda, eu)
        if interna
        else conversas.responder_com_arquivo(conversa_id, dados, mime, nome,
                                             legenda, eu))
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.get("/api/conversas/{conversa_id}/quem-chamar-interno")
def quem_chamar_interno(conversa_id: int,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Quem, do nosso lado, está nesta conversa — a lista do `@` da NOTA.

    🚨 IRMÃ DA `/quem-chamar`, E DE PROPÓSITO SEPARADA: aquela devolve
    participante de GRUPO do WhatsApp (JID, vindo do Evolution ao vivo); esta
    devolve ATENDENTE (id), que é quem uma nota interna pode chamar. Misturar
    as duas ofereceria cliente para chamar em nota e colega para chamar em
    grupo, e nenhum dos dois funciona.

    ⚠️ SEM MIM NA LISTA: chamar a si mesmo não avisa nada.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    return {"pessoas": [p for p in conversas.quem_esta_na_conversa(conversa_id)
                        if p["id"] != eu]}


@app.post("/api/conversas/{conversa_id}/nota")
def anotar_conversa(conversa_id: int, dados: NotaEntrada,
                    usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Nota interna — fica na conversa e nunca sai para o cliente.

    🔵 21/10: a nota pode chamar gente nossa por `@`. A resposta leva
    `chamados` e `avisos_falhos` — a tela diz quem foi avisado e quem não, em
    vez de supor que o aviso saiu.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    resultado = conversas.anotar(conversa_id, dados.texto, eu,
                                 chamar=dados.chamar)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.get("/api/fila")
def ver_fila(usuario: dict = Depends(auth.requer_tela("ATD_1.3"))):
    """ATD_1.3 — quem está esperando, por time.

    🚨 O balde "sem triagem" vem primeiro porque a triagem é a IA, que está
    desligada: todas as conversas de hoje têm `time_id` NULL. Agrupar só por
    time faria a tela parecer vazia com gente real esperando.
    """
    return conversas.fila()


class ConviteEntrada(BaseModel):
    atendente_id: int


@app.get("/api/conversas/{conversa_id}/participantes")
def ver_participantes(conversa_id: int,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Quem acompanha, quem pode ser chamado, e qual é o meu papel aqui.

    ⚠️ `convidaveis` sai daqui e não de `/api/atendentes` porque aquela rota
    exige CAD_2.1 — tela de cadastro, que atendente comum não tem. Aqui vai só
    id e nome, que é o necessário para o seletor.
    """
    eu = _atendente_do_usuario(usuario)
    lista = conversas.participantes(conversa_id)
    conversa_atual = banco.um(
        "SELECT atendente_id FROM conversa WHERE id = %s", (conversa_id,))
    if not conversa_atual:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")

    dentro = {p["atendente_id"] for p in lista}
    if conversa_atual["atendente_id"]:
        dentro.add(conversa_atual["atendente_id"])
    return {
        "participantes": lista,
        "eu": eu,
        "sou_dono": eu is not None and conversa_atual["atendente_id"] == eu,
        "sou_participante": eu in {p["atendente_id"] for p in lista},
        # 🔵 23/09: com o ESTADO -- chamar quem está fora do expediente é
        # chamar ninguém, e a tela passa a dizer isso antes do clique.
        "convidaveis": [
            {"id": a["id"], "nome": a["nome"], "estado": a["estado"]}
            for a in banco.varios(
                "SELECT id, nome, estado FROM atendente WHERE ativo ORDER BY nome")
            if a["id"] not in dentro],
        # 🚨 QUEM PODE RECEBER A CONVERSA, e por que é uma lista SEPARADA de
        # `convidaveis`: convidar exclui quem já está dentro, mas transferir
        # PARA um participante é legítimo -- ele já acompanha, virar dono é o
        # passo natural. O critério é o MESMO que a rota vai exigir
        # (`atendente.transferivel`), pra tela não oferecer o que a API nega.
        #
        # ⚠️ ISTO FALTAVA DESDE SEMPRE. `conversas.transferir()` aceita
        # `para_atendente_id` desde a primeira versão e a tela nunca teve o
        # seletor -- o comentário de lá ("a tela já não o oferece") descrevia
        # uma tela que nunca existiu. Achado em 15/09.
        "transferiveis": [
            {"id": a["id"], "nome": a["nome"], "estado": a["estado"]}
            for a in banco.varios(
                "SELECT id, nome, estado FROM atendente "
                "WHERE ativo AND transferivel ORDER BY nome")
            if a["id"] != conversa_atual["atendente_id"]],
    }


@app.post("/api/conversas/{conversa_id}/convidar")
def convidar_para_conversa(conversa_id: int, dados: ConviteEntrada,
                           usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Chama outro atendente para a conversa.

    🚨 Isto NÃO concede acesso — não existe isolamento por conversa: qualquer
    atendente com ATD_1.2 já abre qualquer conversa. O convite faz a conversa
    APARECER NA LISTA de quem foi chamado, e registra quem está junto.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    resultado = conversas.convidar(conversa_id, dados.atendente_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/sair")
def sair_da_conversa(conversa_id: int,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Sai da conversa. Se quem sai é o dono, a posse passa para quem ficou —
    e se não ficou ninguém, a conversa volta para a fila."""
    eu = _atendente_do_usuario(usuario)
    if eu is None:
        raise HTTPException(status_code=409,
                            detail="Seu login não está ligado a um atendente.")
    resultado = conversas.sair(conversa_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/remover/{atendente_id}")
def remover_da_conversa(conversa_id: int, atendente_id: int,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Tira alguém da conversa. Só quem responde por ela pode."""
    resultado = conversas.remover(conversa_id, atendente_id,
                                  _atendente_do_usuario(usuario))
    if not resultado["ok"]:
        raise HTTPException(status_code=403, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/transferir")
def transferir_conversa(conversa_id: int, dados: TransferenciaEntrada,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Enquanto a IA não existe, ISTO é a triagem — feita por gente."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    resultado = conversas.transferir(
        conversa_id, dados.time_id, dados.para_atendente_id, "manual",
        de_atendente_id=eu, texto_resumo=dados.observacao)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/devolver")
def devolver_conversa(conversa_id: int,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    resultado = conversas.devolver_para_fila(conversa_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/conversas/{conversa_id}/encerrar")
def encerrar_conversa(conversa_id: int, dados: EncerramentoEntrada,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Conclui o atendimento. Classificar é OPCIONAL desde 11/08 — a
    obrigatoriedade do escopo item 11 servia a um analytics que não
    existe, com rótulos que ninguém pediu.

    🚨 Exige estar na conversa desde 12/08: concluir atendimento alheio era
    livre para qualquer um com a tela.

    ⚠️ A rota continua `/encerrar` e a tela diz "Concluir atendimento" desde
    25/08. Rótulo é da tela; trocar o caminho derrubaria quem estivesse com o
    painel aberto no meio do deploy, sem ganhar nada."""
    # 🆕 09/12, dele: *"nas conversas de 'Time' botão de 'Encerrar para
    # todos' somente ali, e ficará registrado quem encerrou"*. 🚨 A trava
    # aqui é ser do TIME da conversa (ela está sem dono na aba Time), e não
    # estar dentro dela.
    if dados.para_todos:
        eu = _atendente_do_usuario(usuario)
        if not eu:
            raise HTTPException(status_code=409,
                                detail="Sua conta não tem vínculo de atendimento.")
        resultado = conversas.encerrar_para_todos(
            conversa_id, eu, dados.classificacao_id, dados.comentario)
        if not resultado["ok"]:
            raise HTTPException(status_code=409, detail=resultado["motivo"])
        return resultado
    _exige_estar_na_conversa(conversa_id, usuario)
    # 🚨 QUEM CONCLUIU VAI JUNTO. A conversa volta para "sem dono" no
    # fechamento (decisão de 25/08), então `atendente_id` deixa de responder
    # "quem atendeu" -- sem este argumento o desfecho nasceria anônimo.
    resultado = conversas.encerrar(conversa_id, dados.classificacao_id,
                                   dados.comentario,
                                   atendente_id=_atendente_do_usuario(usuario))
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


# 🆕 09/12: o recorte "Encerradas" da aba Time (encerradas para todos nos
# últimos 7 dias, dos MEUS times). ⚠️ Fora de `/api/conversas/...`: ali um
# caminho de texto cairia no `{conversa_id}` inteiro e viraria 422.
@app.get("/api/time/encerradas")
def time_encerradas(dias: int = 7,
                    usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return []
    return conversas.encerradas_para_todos(eu, max(1, min(dias, 60)))


class SilencioEntrada(BaseModel):
    prazo: str = Field(pattern="^(8h|1sem|sempre)$")


# 🆕 09/12, dele: silenciar GRUPO, por pessoa, como no WhatsApp.
@app.post("/api/conversas/{conversa_id}/silenciar")
def silenciar_conversa(conversa_id: int, dados: SilencioEntrada,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409, detail="Sua conta não tem vínculo de atendimento.")
    r = conversas.silenciar(conversa_id, eu, dados.prazo)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.delete("/api/conversas/{conversa_id}/silenciar")
def reativar_conversa(conversa_id: int,
                      usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409, detail="Sua conta não tem vínculo de atendimento.")
    return conversas.reativar(conversa_id, eu)


@app.get("/api/conversas/{conversa_id}/silencio")
def silencio_da_conversa(conversa_id: int,
                         usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    sil = conversas.silenciadas_de(_atendente_do_usuario(usuario))
    return {"silenciada": conversa_id in sil, "ate": sil.get(conversa_id)}


class ReacaoEntrada(BaseModel):
    mensagem_id: int
    # Vazio TIRA a reação: é assim que o WhatsApp desfaz.
    emoji: str = ""


class EdicaoEntrada(BaseModel):
    mensagem_id: int
    texto: str = Field(max_length=4096)


class MensagemAlvo(BaseModel):
    mensagem_id: int


@app.post("/api/conversas/{conversa_id}/editar")
def editar_mensagem_enviada(conversa_id: int, dados: EdicaoEntrada,
                            usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 23/09: edita no WhatsApp uma mensagem de texto que EU mandei (15 min)."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.editar_enviada(conversa_id, dados.mensagem_id, dados.texto, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/apagar")
def apagar_mensagem_enviada(conversa_id: int, dados: MensagemAlvo,
                            usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 23/09: apaga para todos uma mensagem que EU mandei (até 48 h)."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.apagar_enviada(conversa_id, dados.mensagem_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/nota/editar")
def editar_nota_interna(conversa_id: int, dados: EdicaoEntrada,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 28/09: edita uma nota interna que EU escrevi. Sem janela de tempo."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.editar_nota(conversa_id, dados.mensagem_id, dados.texto, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/nota/apagar")
def apagar_nota_interna(conversa_id: int, dados: MensagemAlvo,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 28/09: apaga uma nota interna que EU escrevi. Sem janela de tempo."""
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.apagar_nota(conversa_id, dados.mensagem_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/bloquear")
def bloquear_numero(conversa_id: int,
                    usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 23/09: bloqueia o número no WhatsApp da empresa.

    ⚠️ Só quem está na conversa bloqueia -- é ação sobre o aparelho, e a tela
    confirma antes.
    """
    eu = _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.bloquear(conversa_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/desbloquear")
def desbloquear_numero(conversa_id: int,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🔵 23/09: desfaz o bloqueio.

    ⚠️ QUALQUER atendente desbloqueia, sem precisar estar na conversa: o
    filtro "Bloqueados" é justamente onde se chega a ela, e desfazer um
    bloqueio é o lado seguro da ação.
    """
    r = conversas.desbloquear(conversa_id, _atendente_do_usuario(usuario))
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/reagir")
def reagir_na_conversa(conversa_id: int, dados: ReacaoEntrada,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Reage a uma mensagem com um emoji."""
    _exige_estar_na_conversa(conversa_id, usuario)
    r = conversas.reagir(conversa_id, dados.mensagem_id, dados.emoji)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/conversas/{conversa_id}/audio")
async def responder_com_audio(conversa_id: int,
                              arquivo: UploadFile = File(...),
                              usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O áudio gravado no navegador — mensagem de VOZ, não anexo."""
    _exige_estar_na_conversa(conversa_id, usuario)
    _recusa_se_bloqueada(conversa_id)
    dados = await arquivo.read()
    r = conversas.responder_com_audio(
        conversa_id, dados, _atendente_do_usuario(usuario))
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


# ⚠️ 5 é o limite do próprio WhatsApp por ação de encaminhar. Copiamos o
# número de propósito: é o que a pessoa já conhece do aplicativo.
#
# ⚠️ DECLARADO ANTES DE QUEM USA. Estava depois da rota -- funciona, porque a
# resolução é em tempo de chamada, mas quebraria em silêncio no dia em que
# alguém o usasse como valor padrão de argumento.
TETO_ENCAMINHAR = 5


class EncaminharEntrada(BaseModel):
    mensagem_id: int
    conversas: list[int]


def _conversa_da_mensagem(mensagem_id: int) -> int:
    linha = banco.um("SELECT conversa_id FROM mensagem WHERE id = %s",
                     (mensagem_id,))
    if not linha:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")
    return linha["conversa_id"]


@app.post("/api/conversas/encaminhar")
def encaminhar_mensagem(dados: EncaminharEntrada,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Repassa uma mensagem para outras conversas.

    🚨 A REGRA DE "NÃO É CAIXA DE DISPARO" CAIU em 25/08, por decisão do
    usuário. O que fica no lugar é o teto: encaminhar leva uma mensagem
    EXISTENTE para destinos escolhidos um a um, e a resposta diz quantos
    receberam.
    """
    if len(dados.conversas or []) > TETO_ENCAMINHAR:
        raise HTTPException(
            status_code=400,
            detail=f"São {len(dados.conversas)} destinos. O WhatsApp limita o "
                   f"encaminhar a {TETO_ENCAMINHAR} por vez, e nós também.")
    # 🚨 A ORIGEM TEM DE SER SUA (achado na auditoria de 25/08). Todo caminho
    # que ESCREVE numa conversa passa por `_exige_estar_na_conversa`;
    # encaminhar não passava, e era o único. Sem isto, quem tem a tela repassa
    # qualquer mensagem de qualquer conversa -- inclusive de atendimento
    # alheio -- para até cinco clientes.
    _exige_estar_na_conversa(_conversa_da_mensagem(dados.mensagem_id), usuario)
    r = conversas.encaminhar(dados.mensagem_id, dados.conversas,
                             _atendente_do_usuario(usuario))
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.get("/api/historico")
def ver_historico(busca: str = "", classificacao_id: int | None = None,
                  usuario: dict = Depends(auth.requer_tela("ATD_5.1"))):
    """ATD_5.1 — conversas encerradas, pesquisáveis por nome ou telefone."""
    return conversas.historico(busca, classificacao_id)


@app.post("/api/conversas/processar")
def processar_agora(usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """O laço já roda a cada 5s; este botão existe para depois de corrigir um
    parser, quando se quer reprocessar sem esperar."""
    return conversas.processar_pendentes()


# ----------------------------------------------- operação (CAD_2.1/2.2, CFG_4.1)
#
# 🚨 Nenhuma rota daqui APAGA. Time, atendente e classificação são apontados
# por `conversa` e `transferencia`: sumir com a linha faz o histórico mentir
# sobre o que aconteceu. O que a tela chama de excluir é `ativo = false`.

@app.exception_handler(operacao.DadoInvalido)
async def _dado_invalido(request: Request, exc: operacao.DadoInvalido):
    """400 com a frase que o usuário lê. A validação mora no módulo, não na
    rota: assim o teste cobre a regra sem subir HTTP.

    🚨 E A FRASE VAI PARA O LOG, porque sem ela não há como saber o que uma
    pessoa leu. Medido em 11/11: ele relatou *"estava dando erro sem placa"*, o
    log tinha `POST /api/publico/formulario/suporte -> 400 em 36ms` e **nada
    sobre o motivo** -- a varredura conseguiu provar que enviar sem placa
    funciona (o 201 oito segundos depois, sem placa nenhuma), mas não qual foi
    aquela recusa. Relato de formulário sem o motivo no log é indecidível.

    ⚠️ VAI A FRASE, NUNCA OS VALORES ENVIADOS. As frases são nossas; o corpo do
    envio tem CNPJ, telefone e e-mail, e log não é lugar de dado de cliente.
    """
    log.warning("recusado 400 em %s %s: %s", request.method,
                request.url.path, exc)
    return JSONResponse(status_code=400, content={"detail": str(exc)},
                        headers={"X-Request-Id": getattr(request.state, "req_id", "")})


@app.exception_handler(operacao.EmUso)
async def _em_uso(request: Request, exc: operacao.EmUso):
    return JSONResponse(status_code=409, content={"detail": str(exc)},
                        headers={"X-Request-Id": getattr(request.state, "req_id", "")})


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg_pool.PoolTimeout)
async def _banco_piscou(request: Request, exc: Exception):
    """🟡 S3, feito em 15/09: o `apt upgrade` dele reinicia o Postgres e o
    painel fica ~12 s sem banco. O pool reconecta sozinho -- o problema nunca
    foi a recuperação, foi a JANELA: toda tela aberta cuspia erro cru de
    driver, e quem estava atendendo achava que o sistema tinha caído.

    🚨 503 E NÃO 500, de propósito: 500 é "quebrou", 503 é "volte já". O
    cliente só repete GET em cima deste código -- repetir um POST reenviaria
    mensagem para cliente, que é pior do que o erro.
    """
    log.warning("banco indisponível em %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "O banco está reiniciando. Isso costuma levar "
                           "alguns segundos — a tela volta sozinha.",
                 "banco_piscou": True},
        headers={"X-Request-Id": getattr(request.state, "req_id", "")})


class TimeEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    descricao: str | None = Field(default=None, max_length=1000)
    time_transbordo_id: int | None = None
    ativo: bool = True


class AtendenteEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    login: str = Field(min_length=1, max_length=60)
    email: str | None = Field(default=None, max_length=200)
    perfil: str = "atendimento"
    estado: str = "disponivel"
    fuso: str = "America/Sao_Paulo"
    # 🔵 25/09: `max_conversas` saiu (*"não deve haver máximo de conversas"*)
    # e `ativo` também -- inativar tem rota própria, com o que ela precisa
    # fazer (`PUT /api/atendentes/{id}/ativo`). Campo a mais é ignorado.


class AtivoEntrada(BaseModel):
    ativo: bool
    transferir_para: int | None = None


class SenhaEntrada(BaseModel):
    # 10 é o mínimo que `operacao.definir_senha` exige; o teto existe pela
    # mesma razão do login: bcrypt em cima de megabyte é trabalho de graça
    # para quem ataca.
    senha: str = Field(min_length=10, max_length=256)


class MembrosDoTime(BaseModel):
    atendentes: list[int] = []


def _so_owner_mexe_no_owner(usuario: dict, atendente_id: int) -> None:
    """🚨 A CONTA DO OWNER SÓ O OWNER EDITA (24/09).

    Com o `admin` entrando na CAD_2.1, a permissão da tela deixou de bastar.
    O login é Google, e a conta do owner passa de mão trocando o e-mail DELA
    (decisão de 12/08): um admin que editasse a linha do owner trocaria o
    e-mail para o próprio e viraria owner. Vale para dados, senha, jornada e
    ativar/inativar -- toda rota que escreve num atendente pelo id.
    """
    if usuario.get("owner"):
        return
    alvo = banco.um("SELECT owner FROM atendente WHERE id = %s", (atendente_id,))
    if alvo and alvo["owner"]:
        raise HTTPException(
            status_code=403,
            detail="Você não tem permissão para esta alteração.")


def _so_owner_da_admin(usuario: dict, perfil_novo: str,
                       atendente_id: int | None = None) -> None:
    """🚨 SÓ O OWNER CRIA OU TIRA ADMIN (24/09). Sem isto, um admin criaria
    outros admins, ou rebaixaria o colega -- administrar a equipe não inclui
    decidir quem administra."""
    if usuario.get("owner"):
        return
    perfil_atual = None
    if atendente_id is not None:
        linha = banco.um("SELECT perfil FROM atendente WHERE id = %s",
                         (atendente_id,))
        perfil_atual = linha["perfil"] if linha else None
    if (perfil_atual == "admin") != (perfil_novo == "admin"):
        raise HTTPException(
            status_code=403,
            detail="Você não tem permissão para esta alteração.")


class FaixaJornada(BaseModel):
    dia_semana: int = Field(ge=0, le=6)
    inicio: str
    fim: str


class JornadaEntrada(BaseModel):
    faixas: list[FaixaJornada] = []


class ClassificacaoEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    exige_comentario: bool = False
    ativo: bool = True
    ordem: int = 0


class PromptEntrada(BaseModel):
    conteudo: str = Field(min_length=50)
    publicar: bool = False


@app.get("/api/operacao/alertas")
def alertas_da_operacao(usuario: dict = Depends(auth.requer_tela("CAD_2.2"))):
    """O que está montado de um jeito que só cobra depois.

    🚨 Três dos sete times vieram do Chatwoot SEM NENHUM MEMBRO. Conversa
    transferida para eles não chega em ninguém, e nada falha para avisar.
    """
    return operacao.alertas()


@app.get("/api/times")
def listar_times(incluir_inativos: bool = False,
                 usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """Leitura aberta a quem atende, não só a quem cadastra.

    🚨 ATÉ 15/09 EXIGIA CAD_2.2 (Times, permissao=owner) -- a MESMA rota que a
    tela de atendimento usa para preencher o painel "Transferir". Um atendente
    comum nunca teve como ver a lista: a chamada vinha 403, o catch da tela
    engolia em silêncio ("sem estes a tela ainda mostra conversa; só as ações
    ficam sem opção"), e o painel abria vazio para sempre -- achado pelo
    relato da Claudia ("cadê os atendentes?"). CRIAR e EDITAR time continuam
    em CAD_2.2: só listar é ação de quem atende, não de quem administra.

    🔵 25/09: *"owner não deve aparecer para admin"* -- nem entre os membros.
    E `sou_membro`: a aba Time da Caixa filtra *"por times que a pessoa
    estiver inserida"*, e a Caixa não sabe o próprio id antes de abrir uma
    conversa.
    """
    lista = operacao.listar_times(incluir_inativos,
                                  ocultar_owner=not usuario.get("owner"))
    eu = _atendente_do_usuario(usuario)
    for t in lista:
        t["sou_membro"] = any(m.get("id") == eu for m in (t.get("membros") or []))
    return lista


@app.post("/api/times", status_code=201)
def criar_time(dados: TimeEntrada,
               usuario: dict = Depends(auth.requer_tela("CAD_2.2"))):
    return operacao.criar_time(dados.nome, dados.descricao, dados.time_transbordo_id)


@app.put("/api/times/{time_id}")
def atualizar_time(time_id: int, dados: TimeEntrada,
                   usuario: dict = Depends(auth.requer_tela("CAD_2.2"))):
    return operacao.atualizar_time(time_id, dados.nome, dados.descricao,
                                   dados.time_transbordo_id, dados.ativo)


@app.put("/api/times/{time_id}/membros")
def definir_membros(time_id: int, dados: MembrosDoTime,
                    usuario: dict = Depends(auth.requer_tela("CAD_2.2"))):
    """🔵 24/09: quem está no time se decide AQUI, na tela de Times. A
    CAD_2.1 passou a só mostrar os times de cada um, e a rota
    `PUT /api/atendentes/{id}/times` saiu -- duas portas gravando o mesmo
    vínculo, uma delas escondida, é como uma some sem ninguém ver.

    🚨 25/09: quem não vê o owner não o manda na lista -- e sem preservar, o
    salvar o tiraria do time em silêncio."""
    return operacao.definir_membros(time_id, dados.atendentes,
                                    preservar_owner=not usuario.get("owner"))


@app.get("/api/atendentes")
def listar_atendentes(incluir_inativos: bool = False,
                      usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """🔵 25/09: *"owner não deve aparecer para admin"*."""
    return operacao.listar_atendentes(incluir_inativos,
                                      ver_owner=bool(usuario.get("owner")))


@app.get("/api/atendentes/{atendente_id}")
def ver_atendente(atendente_id: int,
                  usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    achado = operacao.atendente(atendente_id)
    # O owner é invisível para quem não é owner: 404, como se não existisse.
    if not achado or (achado["owner"] and not usuario.get("owner")):
        raise HTTPException(status_code=404, detail="Atendente não encontrado.")
    return achado


@app.post("/api/atendentes", status_code=201)
def criar_atendente(dados: AtendenteEntrada,
                    usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """A conta nasce SEM SENHA e, por isso, sem conseguir entrar.

    ⚠️ `auth.validar_login` recusa `senha_hash IS NULL` antes do bcrypt, então
    conta criada e esquecida não é porta aberta.
    """
    _so_owner_da_admin(usuario, dados.perfil)
    return operacao.criar_atendente(
        dados.nome, dados.login, dados.email, dados.perfil, dados.estado,
        dados.fuso)


@app.put("/api/atendentes/{atendente_id}/ativo")
def definir_ativo(atendente_id: int, dados: AtivoEntrada,
                  usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """🔵 25/09: o interruptor Ativo/Inativo, no lugar do "desligar" -- *"inativo
    não loga a conta permanece lá ... apenas admin e owner podem mexer"*.
    A CAD_2.1 é de owner e admin; `_so_owner_mexe_no_owner` barra o admin na
    conta do owner. As conversas abertas vão para quem a tela escolheu.
    """
    _so_owner_mexe_no_owner(usuario, atendente_id)
    r = operacao.definir_ativo(atendente_id, dados.ativo,
                               quem_edita=usuario.get("login"),
                               transferir_para=dados.transferir_para)
    if not r["ok"]:
        raise HTTPException(
            status_code=409,
            detail=f"{r['transferidas']} conversa(s) transferida(s), mas "
                   f"{len(r['falhas'])} não: {r['falhas'][0]['motivo']} "
                   "A pessoa continua ativa.")
    return r


class JornadaAtiva(BaseModel):
    ligada: bool


class AtalhosLigados(BaseModel):
    ligados: bool


class EnterEnvia(BaseModel):
    ligado: bool


class AtalhosTeclas(BaseModel):
    teclas: dict


@app.get("/api/eu/atalhos")
def meus_atalhos(usuario: dict = Depends(auth.get_usuario)):
    """Os atalhos DESTA pessoa: se estão ligados, a tecla de cada ação, e o
    catálogo.

    🚨 O CATÁLOGO SAI DAQUI, NUNCA ESCRITO NA TELA. Duplicá-lo no navegador
    criaria duas verdades, e a que o operador vê seria a errada.

    🚨 LEITURA ABERTA A QUEM ESTÁ LOGADO DESDE 24/09, quando a CFG_6.1 passou a
    `owner`. A Caixa de entrada, o Chat interno e o E-mail leem daqui o
    `enviar_com_enter` de todo atendente; presa à CFG_6.1, a leitura daria 403
    e as três telas cairiam no Enter desligado em silêncio. Ler a própria
    preferência é a pessoa olhando para si, como `/api/eu/perfil`. GRAVAR
    atalhos continua preso à tela, nas duas rotas abaixo.
    Quem não tem atendente vinculado recebe o catálogo desligado, em vez de
    estourar numa preferência pessoal.
    """
    return preferencia.dos_atalhos(_atendente_do_usuario(usuario))


@app.put("/api/eu/atalhos/ligados")
def ligar_meus_atalhos(dados: AtalhosLigados,
                       usuario: dict = Depends(auth.requer_tela("CFG_6.1"))):
    atendente_id = _atendente_do_usuario(usuario)
    if not atendente_id:
        raise HTTPException(
            status_code=400,
            detail="A sua conta não está ligada a um atendente, então não há "
                   "onde guardar a preferência.")
    return preferencia.ligar_atalhos(atendente_id, dados.ligados)


@app.put("/api/eu/atalhos/teclas")
def definir_minhas_teclas(dados: AtalhosTeclas,
                          usuario: dict = Depends(auth.requer_tela("CFG_6.1"))):
    atendente_id = _atendente_do_usuario(usuario)
    if not atendente_id:
        raise HTTPException(
            status_code=400,
            detail="A sua conta não está ligada a um atendente, então não há "
                   "onde guardar a preferência.")
    r = preferencia.definir_teclas(atendente_id, dados.teclas)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("motivo"))
    return r


@app.put("/api/eu/enviar-com-enter")
def definir_enviar_com_enter(dados: EnterEnvia,
                             usuario: dict = Depends(auth.get_usuario)):
    """🟢 Pedido da Erika (15/09). Nasceu na CFG_6.1 porque é a mesma pergunta
    das outras teclas; desde 17/09 também está na CFG_10.1 (Minha conta).

    🚨 SEM `requer_tela` DESDE 24/09. A CFG_6.1 passou a `owner`, e o atendente
    só tem o interruptor na Minha conta -- presa à CFG_6.1, a rota devolveria
    403 a ele. É a pessoa mexendo nela mesma, como foto e estado.
    """
    atendente_id = _atendente_do_usuario(usuario)
    if not atendente_id:
        raise HTTPException(
            status_code=400,
            detail="A sua conta não está ligada a um atendente, então não há "
                   "onde guardar a preferência.")
    return preferencia.definir_enviar_com_enter(atendente_id, dados.ligado)


# ---------------------------------------------------------------- minha conta
# 🔵 Pedido dele em 17/09: *"central de perfil 'minha conta' para foto de
# usuario, dados de perfil, tipo de envio"*. 🟢 E o status é pedido do Rodrigo.
#
# 🚨 SEM `requer_tela` NAS ROTAS DE "EU". Trocar a própria foto e dizer que se
# está em pausa não é permissão de tela: é a pessoa mexendo nela mesma. Prender
# isso a um código de tela faria quem não vê a `CFG_10.1` ficar sem conseguir
# sair de "disponível" -- e o status existe justamente para quem atende.

# 🔵 19/10: o "não perturbe" SAIU (migração 068, decisão dele). Ele não
# barrava receber conversa -- `presenca.pode_receber` só barra offline e
# afastamento --, então a tela prometia o que o sistema não cumpria.
ESTADOS_ATENDENTE = ("disponivel", "ausente", "offline")
TETO_FOTO = 2 * 1024 * 1024
PASTA_FOTOS_ATENDENTE = pathlib.Path("/home/claude/movizap_midia/atendente")


class MeuEstado(BaseModel):
    estado: str = Field(min_length=1, max_length=20)


def _meu_atendente(usuario: dict) -> int:
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(
            status_code=409,
            detail="A sua conta não tem linha em `atendente`, então não há "
                   "perfil de atendimento para editar.")
    return eu


@app.get("/api/eu/perfil")
def meu_perfil(usuario: dict = Depends(auth.get_usuario)):
    """O que a tela "Minha conta" mostra sobre quem está logado."""
    eu = _meu_atendente(usuario)
    linha = banco.um(
        """SELECT a.id, a.nome, a.login, a.email, a.perfil, a.estado,
                  a.foto IS NOT NULL AS tem_foto, a.fuso,
                  a.ativo, a.estado_automatico, a.sempre_online,
                  a.afastamento_motivo, a.afastado_de, a.afastado_ate,
                  a.afasta_em, a.afasta_ate, a.afasta_motivo,
                  EXISTS (SELECT 1 FROM atendente_jornada j
                           WHERE j.atendente_id = a.id) AS tem_jornada
             FROM atendente a WHERE a.id = %s""", (eu,))
    linha["regra_de_tempo"] = presenca.config()["regra_ligada"]
    linha["enviar_com_enter"] = preferencia.enviar_com_enter(eu)
    # 🆕 09/12: a Minha conta mostra a escala e o tom escolhidos.
    linha["escala_fonte"] = preferencia.escala_fonte(eu)
    linha.update(preferencia.notificacao(eu))
    linha["estados_possiveis"] = list(ESTADOS_ATENDENTE)
    # 🔵 19/10: a tela precisa saber se a pessoa está DENTRO do turno agora,
    # porque dentro dele "fora do expediente" deixou de ser escolhível. ⚠️ Não
    # basta `tem_jornada`: ter jornada cadastrada e estar nela são coisas
    # diferentes, e confundi-las travaria o botão às 22h.
    linha["em_jornada"] = eu in operacao.em_jornada_agora([eu])
    return linha


class MeuNome(BaseModel):
    nome: str = Field(min_length=1, max_length=200)


@app.put("/api/eu/nome")
def definir_meu_nome(dados: MeuNome, usuario: dict = Depends(auth.get_usuario)):
    """🔵 24/09, decisão dele: *"Nome de exibição pode ser alterado por todos
    os tipos, se quiser"* -- na Minha conta, cada um o próprio.

    ⚠️ SÓ O NOME. Login, e-mail e perfil continuam fora do alcance da pessoa:
    e-mail é a chave do login Google, perfil é permissão.
    """
    eu = _meu_atendente(usuario)
    nome = " ".join((dados.nome or "").split())
    if not nome:
        raise HTTPException(status_code=400, detail="O nome não pode ficar vazio.")
    banco.executar(
        "UPDATE atendente SET nome = %s, atualizado_em = now() WHERE id = %s",
        (nome, eu))
    # A prova é reler, não o código de retorno.
    return banco.um("SELECT id, nome FROM atendente WHERE id = %s", (eu,))


class MeuRecado(BaseModel):
    """🆕 09/12: o recado "Como você está hoje?" (regra do WhatsApp)."""
    texto: str = Field(default="", max_length=400)
    # 🔵 09/12, dele: *"até ela trocar, igual whatsapp"* -- o padrão não expira.
    validade: str = "sempre"


@app.put("/api/eu/recado")
def definir_meu_recado(dados: MeuRecado, usuario: dict = Depends(auth.get_usuario)):
    """🆕 09/12, dele: *"uma mensagem de 'como se sente hoje?' igual tem no
    whatsapp e tinha no MSN - mesma regra do whatsapp"*: até 139 caracteres,
    validade 24 h / 7 dias / até mudar; vazio apaga. Os colegas veem no chat
    interno. Recusa de regra é 422 com a frase (`recado.RecadoInvalido`)."""
    from . import recado
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=409, detail="Conta sem vínculo de atendimento.")
    try:
        return {"recado": recado.definir(eu, dados.texto, dados.validade)}
    except recado.RecadoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.put("/api/eu/estado")
def definir_meu_estado(dados: MeuEstado,
                       usuario: dict = Depends(auth.get_usuario)):
    """A pessoa diz como está: disponível, em pausa ou fora do expediente.

    🔵 DESDE 24/09 O SISTEMA TAMBÉM MUDA O ESTADO (regra de tempo, pedido
    dele) -- a regra de 17/09 *"escolhido, não deduzido"* caiu. O que a pessoa
    escolhe aqui continua valendo: é estado MANUAL, que a regra não desfaz, e
    escolher conta como ação (senão "disponível" voltaria a offline no minuto
    seguinte). Ver `presenca.py`.

    🔵 19/10: duas mudanças dele. O **"não perturbe" saiu** (migração 068:
    não barrava receber conversa, só a tela dizia que barrava). E **"fora do
    expediente" é recusado dentro da jornada cadastrada** -- a recusa com a
    frase mora em `presenca.definir_estado_manual`, porque quem barra é o
    backend; a Minha conta desabilita o botão e escreve o motivo, mas tela some
    e regra fica.

    ⚠️ A LISTA É CONFERIDA AQUI E NO BANCO. O `CHECK` da 068 é a segunda
    ponta: sem a conferência aqui, o erro chegaria como 500 do Postgres em vez
    de uma frase que a tela sabe mostrar.
    """
    eu = _meu_atendente(usuario)
    if dados.estado not in ESTADOS_ATENDENTE:
        raise HTTPException(
            status_code=400,
            detail=f"Estado desconhecido. Os que existem: "
                   f"{', '.join(ESTADOS_ATENDENTE)}.")
    presenca.definir_estado_manual(eu, dados.estado)
    # A prova é reler, não o código de retorno.
    return banco.um("SELECT id, estado FROM atendente WHERE id = %s", (eu,))


def _pausa_para_o_notificador(eu: int) -> dict:
    """O pedaço da jornada que o Notificador lê. Nunca derruba a rota."""
    try:
        s = jornada.situacao(eu)
    except Exception:  # noqa: BLE001 -- notificação não cai por causa da jornada
        return {"em_pausa": False}
    # 09/12: a pausa não tem limite (dura até o play) -- só o estado vai junto.
    return {"em_pausa": s["em_pausa"], "minutos_em_pausa": s["minutos_em_pausa"]}


# 🆕 09/12, dele: "Iniciar turno" (ninguém recebe da FILA antes) e "Pausa"
# (*"impede novas conversas também e muda o status para Ausente"*). A regra
# mora em `movizap/jornada.py`; a trava da fila em `distribuicao`.
@app.get("/api/eu/jornada")
def minha_jornada(usuario: dict = Depends(auth.get_usuario)):
    return jornada.situacao(_meu_atendente(usuario))


@app.post("/api/eu/turno")
def iniciar_meu_turno(usuario: dict = Depends(auth.get_usuario)):
    return jornada.iniciar_turno(_meu_atendente(usuario))


@app.post("/api/eu/pausa")
def entrar_em_pausa(usuario: dict = Depends(auth.get_usuario)):
    return jornada.pausar(_meu_atendente(usuario))


@app.delete("/api/eu/pausa")
def voltar_da_pausa(usuario: dict = Depends(auth.get_usuario)):
    return jornada.voltar(_meu_atendente(usuario))


class MinhaFonte(BaseModel):
    """🆕 09/12: a escala da fonte da própria pessoa (0 = normal, até +3)."""
    escala: int = Field(ge=0, le=3)


@app.put("/api/eu/fonte")
def definir_minha_fonte(dados: MinhaFonte,
                        usuario: dict = Depends(auth.get_usuario)):
    """🔵 Dele: *"aumentar o tamanho das fontes em +1, +2 e +3 e salvar e
    ficar"*. Sem `requer_tela`: é a pessoa mexendo nela mesma, como foto e
    estado."""
    eu = _meu_atendente(usuario)
    r = preferencia.definir_escala_fonte(eu, dados.escala)
    if not r["ok"]:
        raise HTTPException(status_code=422, detail=r["motivo"])
    return r


class MeuTema(BaseModel):
    """🆕 17/12: "auto" (como todos nascem), "nenhum" ou o id de um tema."""
    modo: str = Field(max_length=20)


@app.get("/api/eu/tema")
def meu_tema(usuario: dict = Depends(auth.get_usuario)):
    """🆕 17/12 (mockups aprovados por ele): o modo, o tema no ar e a programação."""
    return temas_epoca.resumo(_meu_atendente(usuario))


@app.put("/api/eu/tema")
def definir_meu_tema(dados: MeuTema, usuario: dict = Depends(auth.get_usuario)):
    """Sem `requer_tela`: é a pessoa mexendo nela mesma, como a aparência."""
    r = temas_epoca.definir(_meu_atendente(usuario), dados.modo)
    if not r["ok"]:
        raise HTTPException(status_code=422, detail=r["motivo"])
    return r


class MinhaAparencia(BaseModel):
    """🆕 09/12 (noite): fundo e letra do menu e a fonte do painel."""
    fundo: str = Field(max_length=20)
    letra: str = Field(max_length=20)
    fonte: str = Field(max_length=20)


@app.put("/api/eu/aparencia")
def definir_minha_aparencia(dados: MinhaAparencia,
                            usuario: dict = Depends(auth.get_usuario)):
    """🔵 Dele (mockup aprovado 09/12): cada pessoa escolhe o fundo do menu
    (cores da logo), a letra (preta ou branca, a que tiver contraste) e a
    fonte (Inter, Arial, Roboto). Sem `requer_tela`: é a pessoa mexendo nela
    mesma, como a escala da fonte."""
    eu = _meu_atendente(usuario)
    # 🆕 17/12, dele: *"Se o tema estiver aplicado, cores não podem ser alteradas,
    # somente a fonte com aviso"*. A recusa mora aqui, não só na tela.
    if temas_epoca.ativo(eu):
        atual = preferencia.aparencia(eu)
        if (dados.fundo, dados.letra) != (atual["fundo"], atual["letra"]):
            raise HTTPException(status_code=422, detail=(
                "Com um tema aplicado as cores não mudam; só a fonte. "
                'Para trocar as cores, escolha "Sem tema".'))
    r = preferencia.definir_aparencia(eu, dados.fundo, dados.letra, dados.fonte)
    if not r["ok"]:
        raise HTTPException(status_code=422, detail=r["motivo"])
    return r


class MinhaNotificacao(BaseModel):
    tom: str
    volume: int


def _email_nao_lidos(eu: int) -> int:
    """Quantos nao lidos na ENTRADA das caixas que esta pessoa conectou.

    🔵 22/10, pedido dele: o selo de nao lidas do E-mail no menu, junto do do
    WhatsApp e do Chat interno, e os tres somados no cabecalho fechado.

    🚨 MESMO FILTRO DA ABA "ENTRADA", E AGORA LITERALMENTE O MESMO: os dois
    leem `FILTRO_ENTRADA`, que existe num lugar só. Até 22/10 esta função
    tinha uma CÓPIA do `WHERE` da aba, e a cópia não conhecia
    `sumida_do_gmail_em` -- o selo mostrava 61 não lidas onde a verdade eram
    5, porque 56 delas já não existiam no Gmail. A docstring prometia "mesmo
    filtro" enquanto o código fazia outro: `M12` dentro do próprio comentário
    que eu escrevi.

    ⚠️ Selo que conta arquivada, lixeira ou sumida manda a pessoa abrir a tela
    para procurar uma mensagem que a tela não mostra. O `abas.minhas` existe
    desde 24/09 com essa regra: a bolinha conta pela MESMA régua da lista.

    ⚠️ Quem nunca conectou caixa recebe 0, nao erro: a rota serve todo mundo,
    inclusive quem nao tem a EML_1.1. `_caixas_do_usuario` ja trata isso do
    lado da tela; aqui a subconsulta vazia faz o mesmo sozinha.
    """
    linha = banco.um(
        f"""SELECT count(*) AS quantas
             FROM email_mensagem e
            WHERE e.conta_id = ANY(%s)
              AND NOT e.lida
              AND {FILTRO_ENTRADA}""", (email_contas.ids_visiveis(eu),))
    return int(linha["quantas"] if linha else 0)


@app.get("/api/eu/notificacoes")
def minhas_notificacoes(usuario: dict = Depends(auth.get_usuario)):
    """🔵 24/09 -- o que o verificador de notificações (em toda tela) precisa.

    - `abas`: quantas conversas com não lida em **Minhas** e **Time** (*"somente
      minhas e time, por enquanto"*). Contadas pela MESMA `conversas.listar`
      da Caixa, com os mesmos filtros -- a bolinha não pode discordar da aba.
    - `assumidas`: as conversas em que sou o DONO e que têm não lida. Só elas
      tocam (*"Notificações somente de conversas assumidas"*).
    - `ativa`, `tom`, `volume`: se desligada pelo owner, a tela não toca nem
      pisca (*"some tudo"*); o contador continua.

    ⚠️ Sem `requer_tela`: é a pessoa olhando para si, como `/api/eu/perfil`.

    🟡 25/09 (Plano 2): as duas listas vêm SÓ COM AS NÃO LIDAS
    (`so_nao_lidas`), pela mesma régua da bolinha, e SEM o teto de 500 que
    cortava a contagem calado. `donas` passou a ser uma consulta própria:
    antes saía da lista inteira. E cada item leva o `trecho`, para o balão
    do Windows (*"nome + trecho"*, decisão dele).
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return {"ativa": False, "tom": "classico", "volume": 3,
                "abas": {"minhas": 0, "time": 0}, "email_nao_lidos": 0,
                "assumidas": [], "donas": []}
    # 🚨 19/10: O SEGUNDO CARIMBO DO PAINEL, e ele é o que importa. O
    # primeiro (na lista da Caixa) só prova painel aberto para quem está NA
    # Caixa -- quem passa 20 min no Chat interno, na Fila ou em Contatos
    # desapareceria, e com a trava de fila pararia de receber conversa
    # TRABALHANDO. Esta rota é chamada pelo `Notificador.vue`, que está montado
    # no `App.vue`: roda em toda tela, sem código novo no navegador. O teto de
    # 55 s de `registrar_painel_aberto` evita a escrita repetida.
    presenca.registrar_painel_aberto(eu)
    minhas = conversas.listar(atendente_id=eu, visualizador_id=eu,
                              limite=100000, so_nao_lidas=True)
    do_time = conversas.listar(do_meu_time=eu, visualizador_id=eu,
                               limite=100000, so_nao_lidas=True)
    # 🆕 09/12: GRUPO SILENCIADO não conta no selo nem toca (por pessoa).
    silenciadas = conversas.silenciadas_de(eu)
    minhas = [c for c in minhas if c["id"] not in silenciadas]
    do_time = [c for c in do_time if c["id"] not in silenciadas]
    linha = banco.um("SELECT notificacao_ativa FROM atendente WHERE id = %s", (eu,))
    donas = [r["id"] for r in banco.varios(
        "SELECT id FROM conversa WHERE atendente_id = %s", (eu,))]
    return {
        "ativa": bool(linha and linha["notificacao_ativa"]),
        **preferencia.notificacao(eu),
        "abas": {"minhas": len(minhas), "time": len(do_time)},
        # 🔵 28/12, dele: *"ao chegar mensagem interna, notificação com som, como do
        # whatsapp externo também"*. A conta é a mesma do selo do menu (`chat.nao_lidas`);
        # vem por AQUI porque esta rota roda de 8 em 8 s também com a aba oculta, que é
        # quando o som e o balão importam. Quem não tem a tela do chat recebe 0.
        "chat_nao_lidas": _chat_nao_lidas_para_o_toque(usuario, eu),
        # 🔵 22/10: o terceiro selo do menu. Sai daqui, e nao de rota
        # propria, porque esta rota ja bate em toda tela -- um ritmo so.
        "email_nao_lidos": _email_nao_lidos(eu),
        # 🔵 13/11, DELE: *"a aba Solicitações continua gerando ícone de
        # notificação de novos formulários, o que não precisa, pois já abrem
        # card. Como ela é só owner, não preciso saber disso."*
        #
        # 🚨 O SELO SAIU, E O NÚMERO CONTINUA ZERADO AQUI DE PROPÓSITO: a tela
        # lê `solicitacoes_novas` desde 22/10, e devolver a chave com 0 mantém
        # o contrato enquanto o front não é publicado. Tirar a chave no mesmo
        # minuto quebraria a Caixa de quem estivesse com a aba aberta.
        # ⚠️ `formularios_mod.contar_novas()` FICA: a tela de Solicitações conta
        # pela mesma função, e é essa fonte única que impediu, em 22/10, o selo
        # discordar da lista.
        "solicitacoes_novas": 0,
        # 🆕 09/12 (jornada): a pausa da própria pessoa -- o Notificador toca
        # leve quando ela passa do limite (só aviso, nada muda sozinho).
        "pausa": _pausa_para_o_notificador(eu),
        # Todas as que são MINHAS (lidas ou não): é o que separa "uma conversa
        # minha voltou a ter mensagem" de "chegou uma conversa NOVA para mim"
        # -- a nova toca mesmo acima do teto de 4 (decisão dele).
        "donas": donas,
        # 🔵 28/10: as NOTAS INTERNAS que eu ainda não vi, uma linha por
        # conversa. Sai desta mesma rota, e não de uma própria, pelo motivo de
        # sempre: ela já bate em toda tela de 8 em 8 s, e selo que pisca em dois
        # relógios mostra soma que não bate com as partes.
        #
        # 🚨 FORA de `assumidas`: aquela lista alimenta o toque de MENSAGEM DO
        # CLIENTE, e misturar nota ali faria o balão dizer "nova mensagem"
        # quando foi um colega anotando.
        "notas": ([
            {"conversa_id": r["conversa_id"], "quantas": r["quantas"],
             "nome": r["nome"], "autor": r["autor"],
             "trecho": _trecho_curto(r["trecho"]),
             "mensagem_ids": r["mensagem_ids"]}
            for r in conversas.notas_novas_para(eu)
        ] if preferencia.aviso_nota(eu) else []),
        "assumidas": [
            {"id": c["id"], "nao_lidas": c["nao_lidas"],
             "nome": c.get("contato_nome") or c.get("grupo_nome") or c.get("telefone_e164"),
             "trecho": _trecho_do_balao(c)}
            for c in minhas if c.get("atendente_id") == eu],
    }


# O que o balão mostra quando a última mensagem não é texto.
_ROTULO_MIDIA = {"imagem": "Foto", "video": "Vídeo", "audio": "Áudio",
                 "documento": "Documento", "figurinha": "Figurinha",
                 "localizacao": "Localização", "contato": "Contato"}


def _trecho_curto(texto: str | None, teto: int = 100) -> str:
    """O trecho da NOTA para o balão. Mesma régua de tamanho do `_trecho_do_balao`,
    sem o rótulo de mídia -- nota com arquivo já vem com o texto dela."""
    t = " ".join((texto or "").split())
    return t if len(t) <= teto else t[:teto - 1].rstrip() + "\u2026"


def _trecho_do_balao(c: dict, teto: int = 100) -> str:
    """🔵 25/09: o balão mostra *"nome + trecho"*. Até ~100 caracteres da
    última mensagem, e mídia vira a palavra (Foto, Áudio...)."""
    texto = (c.get("ultima_mensagem") or "").strip()
    rotulo = _ROTULO_MIDIA.get(c.get("ultimo_tipo") or "")
    if rotulo and not texto:
        return rotulo
    if rotulo:
        texto = f"{rotulo}: {texto}"
    texto = " ".join(texto.split())
    return texto if len(texto) <= teto else texto[:teto - 1].rstrip() + "…"


@app.put("/api/eu/notificacao")
def definir_minha_notificacao(dados: MinhaNotificacao,
                              usuario: dict = Depends(auth.get_usuario)):
    eu = _meu_atendente(usuario)
    r = preferencia.definir_notificacao(eu, dados.tom, dados.volume)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r["motivo"])
    return r


def _so_owner(usuario: dict) -> None:
    if not usuario.get("owner"):
        raise HTTPException(status_code=403,
                            detail="Você não tem permissão para esta alteração.")


class MeuAvisoSolicitacao(BaseModel):
    ligado: bool


class MeuAvisoNota(BaseModel):
    ligado: bool


@app.get("/api/eu/avisos")
def meus_avisos(usuario: dict = Depends(auth.get_usuario)):
    """Os interruptores de aviso desta pessoa, para a `CFG_11.1` desenhar.

    ⚠️ Existe porque a tela precisa saber o estado ANTES de alguém clicar. Sem
    ela, o checkbox nasceria do padrão do código e mostraria "Avisar" para quem
    desligou -- tela que mente sobre a própria configuração."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return {"aviso_solicitacao": False, "aviso_nota": False}
    return {"aviso_solicitacao": preferencia.aviso_solicitacao(eu),
            "aviso_nota": preferencia.aviso_nota(eu)}


@app.put("/api/eu/aviso-solicitacao")
def definir_meu_aviso_de_solicitacao(dados: MeuAvisoSolicitacao,
                                     usuario: dict = Depends(auth.get_usuario)):
    """🔵 22/10: *"controle de notificações no 'minha conta' de cada usuário,
    igual as demais"*. Sem `requer_tela`, como as outras de `/api/eu/...`: é a
    pessoa ajustando a si mesma."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=400,
                            detail="Sua conta não está vinculada a um atendente.")
    return preferencia.definir_aviso_solicitacao(eu, dados.ligado)


@app.put("/api/eu/aviso-nota")
def definir_meu_aviso_de_nota(dados: MeuAvisoNota,
                              usuario: dict = Depends(auth.get_usuario)):
    """🔵 28/10: liga/desliga, para mim, o aviso de nota interna do colega.

    Sem `requer_tela`, como as outras de `/api/eu/...`: é a pessoa ajustando a si
    mesma. Desligado, a rota de notificações devolve `notas: []` -- o selo
    desaparece e o som não sai, e a nota continua na conversa, onde sempre
    esteve."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=400,
                            detail="Sua conta não está vinculada a um atendente.")
    return preferencia.definir_aviso_nota(eu, dados.ligado)


class MeuMenuUmGrupo(BaseModel):
    ligado: bool


def _chat_nao_lidas_para_o_toque(usuario: dict, eu: int) -> int:
    try:
        if not any(t["codigo"] == "ATD_6.1" for t in registro_telas.do_usuario(usuario)):
            return 0
        return int(chat.nao_lidas(eu) or 0)
    except Exception:  # o toque do chat nunca derruba as notificações do WhatsApp
        return 0


@app.get("/api/eu/menu")
def meu_menu(usuario: dict = Depends(auth.get_usuario)):
    """🔵 15/12: o menu lateral com um grupo aberto por vez, por pessoa.
    🔵 28/12: e os 3 atalhos do grupo Início. Atalho de tela que a pessoa deixou de
    alcançar volta vazio (`None`): o lugar continua lá, a tela não."""
    eu = _atendente_do_usuario(usuario)
    pode = _telas_de_atalho(usuario)
    return {"um_grupo": preferencia.menu_um_grupo(eu),
            "atalhos": [c if c in pode else None for c in preferencia.menu_atalhos(eu)]}


def _telas_de_atalho(usuario: dict) -> dict:
    """As telas que podem virar atalho: as que ESTA pessoa alcança (`do_usuario`, a mesma
    lista do menu -- sem régua paralela), fora o próprio Início, a Configuração (dele: "itens
    da configuração não aparecem na árvore") e rota com parâmetro."""
    return {t["codigo"]: t for t in registro_telas.do_usuario(usuario)
            if t.get("grupo") and t.get("grupo") != "Configuração"
            and t.get("aba_de") != "CFG_0.1" and t["codigo"] != "INI_1.1"
            and "{" not in (t.get("rota") or "")}


class MeusAtalhos(BaseModel):
    atalhos: list[str | None] = Field(default_factory=list, max_length=3)


@app.put("/api/eu/menu-atalhos")
def definir_meus_atalhos(dados: MeusAtalhos,
                         usuario: dict = Depends(auth.get_usuario)):
    """Os 3 atalhos do Início. Sem `requer_tela`: é a pessoa ajustando a si mesma."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=400,
                            detail="Sua conta não está vinculada a um atendente.")
    pode = _telas_de_atalho(usuario)
    escolhidos = [c or None for c in dados.atalhos]
    for c in escolhidos:
        if c and c not in pode:
            raise HTTPException(status_code=400, detail="Essa tela não está no seu menu.")
    cheios = [c for c in escolhidos if c]
    if len(cheios) != len(set(cheios)):
        raise HTTPException(status_code=400, detail="A mesma tela já está em outro atalho.")
    return preferencia.definir_menu_atalhos(eu, escolhidos)


@app.put("/api/eu/menu-um-grupo")
def definir_meu_menu(dados: MeuMenuUmGrupo,
                     usuario: dict = Depends(auth.get_usuario)):
    """Sem `requer_tela`, como as outras de `/api/eu/...`: é a pessoa ajustando a si mesma."""
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(status_code=400,
                            detail="Sua conta não está vinculada a um atendente.")
    return preferencia.definir_menu_um_grupo(eu, dados.ligado)


@app.get("/api/notificacoes/equipe")
def notificacoes_da_equipe(usuario: dict = Depends(auth.requer_tela("CFG_11.1"))):
    """🔵 *"a opção da notificação estar ativada por usuario ou não, só aparece
    ao Owner"*. A tela esconde o bloco; a trava é aqui."""
    _so_owner(usuario)
    return banco.varios(
        """SELECT id, nome, perfil, notificacao_ativa FROM atendente
            WHERE ativo ORDER BY nome""")


class MensagemRapidaEntrada(BaseModel):
    tipo: str = "nota"
    apelido: str = Field(min_length=1, max_length=60)
    conteudo: str = Field(min_length=1, max_length=4000)
    ativo: bool = True


@app.get("/api/mensagens-rapidas")
def mensagens_rapidas_para_usar(onde: str = "cliente",
                                usuario: dict = Depends(auth.get_usuario)):
    """🔵 25/09 (Plano 3): o que o botão redondo da conversa oferece. Todo
    mundo que atende usa; no Chat interno (`onde=interno`), só Minhas notas e
    Formulários."""
    return mensagens_rapidas.para_usar(_atendente_do_usuario(usuario), onde)


@app.get("/api/mensagens-rapidas/gestao")
def mensagens_rapidas_para_gerir(usuario: dict = Depends(auth.requer_tela("CFG_12.1"))):
    r = mensagens_rapidas.para_gerir(_atendente_do_usuario(usuario))
    r["pode_equipe"] = mensagens_rapidas.pode_gerir_equipe(usuario)
    return r


@app.post("/api/mensagens-rapidas", status_code=201)
def criar_mensagem_rapida(dados: MensagemRapidaEntrada,
                          usuario: dict = Depends(auth.requer_tela("CFG_12.1"))):
    return mensagens_rapidas.criar(usuario, _atendente_do_usuario(usuario), dados.tipo,
                                   dados.apelido, dados.conteudo, dados.ativo)


@app.put("/api/mensagens-rapidas/{mensagem_id}")
def atualizar_mensagem_rapida(mensagem_id: int, dados: MensagemRapidaEntrada,
                              usuario: dict = Depends(auth.requer_tela("CFG_12.1"))):
    return mensagens_rapidas.atualizar(mensagem_id, usuario, _atendente_do_usuario(usuario),
                                       dados.apelido, dados.conteudo, dados.ativo)


@app.delete("/api/mensagens-rapidas/{mensagem_id}")
def apagar_mensagem_rapida(mensagem_id: int,
                           usuario: dict = Depends(auth.requer_tela("CFG_12.1"))):
    return mensagens_rapidas.apagar(mensagem_id, usuario, _atendente_do_usuario(usuario))


# ── Ligações do MicroSIP: o agente de cada PC (Plano 5, 25/09) ──────────────
#
# 🔵 *"inicialmente o backup das ligações na VPS"*. Sem login de tela: quem
# fala é o agente do PC, com a chave do ramal no cabeçalho `X-Agente-Chave`
# (256 bits; o banco guarda só o hash). Ver `movizap/ligacoes.py`.

class BatimentoEntrada(BaseModel):
    """🚨 ESTA É A SEGUNDA `BatimentoEntrada` DO PROJETO. A outra vive em
    `movizap/app_ligacoes.py`, na porta própria (8010), e é a que o agente usa.

    ⚠️ A DUPLICAÇÃO É DELIBERADA, e a razão é a mesma que criou a porta 8010:
    `app_ligacoes` tem de servir **com o painel fora do ar**, e importar o
    modelo de um no outro desfaria isso. O preço é este: dois modelos para o
    mesmo fato, que divergem.

    🚨 E JÁ DIVERGIRAM. Até 26/10 esta não tinha `aviso`, e a chamada abaixo
    descartava `aviso` e `ip`: um PC que caísse nesta rota perderia o campo que
    carrega *"gravacao automatica desligada"* e *"pasta de gravacoes ainda nao
    existe"* -- os dois avisos que o vigia das 08:10/18:10 lê. O alerta
    chegaria vazio e ninguém saberia por quê. Igualadas campo a campo.
    """
    pc: str | None = Field(default=None, max_length=100)
    versao: str | None = Field(default=None, max_length=20)
    pendentes: int | None = None
    erro: str | None = Field(default=None, max_length=500)
    aviso: str | None = Field(default=None, max_length=500)
    pasta: str | None = Field(default=None, max_length=400)
    pasta_origem: str | None = Field(default=None, max_length=20)
    auto_gravacao: bool | None = None


def _agente(request: Request) -> dict:
    try:
        return ligacoes.agente_da_chave(request.headers.get("X-Agente-Chave"))
    except ligacoes.ChaveInvalida as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


@app.post("/api/ligacoes/agente/batimento")
def batimento_do_agente(dados: BatimentoEntrada, request: Request):
    """Toda passada do agente bate aqui, mesmo sem nada a enviar: é o que
    prova que o PC está vivo (o alerta de mais de 1 dia sem contato)."""
    return ligacoes.batimento(_agente(request), dados.pc, dados.versao,
                              dados.pendentes, dados.erro, aviso=dados.aviso,
                              pasta=dados.pasta, pasta_origem=dados.pasta_origem,
                              auto_gravacao=dados.auto_gravacao)


@app.post("/api/ligacoes/agente/enviar")
async def ligacao_do_agente(request: Request, dados: str = Form(...),
                            arquivo: UploadFile | None = File(None)):
    """Uma ligação do histórico e, se houver, UMA gravação dela. Idempotente:
    reenviar devolve "já tinha" e o mesmo hash."""
    import json
    agente = _agente(request)
    try:
        meta = json.loads(dados)
    except ValueError as e:
        raise HTTPException(status_code=400, detail="`dados` não é JSON.") from e
    conteudo = None
    nome = None
    if arquivo is not None:
        pedacos, total = [], 0
        while True:
            pedaco = await arquivo.read(256 * 1024)
            if not pedaco:
                break
            total += len(pedaco)
            if total > ligacoes.TETO:
                raise HTTPException(status_code=413,
                                    detail=f"Gravação acima de {ligacoes.TETO_MB} MB.")
            pedacos.append(pedaco)
        conteudo, nome = b"".join(pedacos), arquivo.filename
    return ligacoes.registrar(agente, meta, conteudo, nome, meta.get("pc"))


# ── Aba Ligações (LIG_1.1, 15/10) ───────────────────────────────────────────
#
# 🔵 *"um grid simples ... exportar e importar e um botão para baixar a ligação
# se quiser ou reproduzir por lá"*.
#
# 🚨 A aba `LIG_1.1` NASCEU só do owner e, horas depois, ele disse *"pode
# exibir a aba para todos"*: hoje a permissão é `atendimento`. O modal da ficha
# é outra rota, sob `ATD_1.2` -- quem atende vê as ligações do número que está
# atendendo mesmo sem a aba.
#
# ⚠️ Este comentário dizia "permissão que nenhum perfil tem" até 26/10, meses
# depois de a permissão ter mudado -- `M12` num comentário, que é pior que na
# tela: ninguém o vê para desconfiar. O `Ligacoes.vue` já trazia a correção.


@app.get("/api/ligacoes")
def listar_ligacoes(de: str | None = None, ate: str | None = None,
                    atendente_id: int | None = None, ramal: str | None = None,
                    sentido: str | None = None, numero: str | None = None,
                    cliente_id: int | None = None, com_gravacao: bool | None = None,
                    pagina: int = 1,
                    por_pagina: int = ligacoes_consulta.POR_PAGINA,
                    usuario: dict = Depends(auth.requer_tela("LIG_1.1"))):
    """O grid da aba. Os totais vêm do filtro inteiro, não da página."""
    return ligacoes_consulta.consultar(
        pagina=pagina, por_pagina=por_pagina, de=de, ate=ate,
        atendente_id=atendente_id, ramal=ramal, sentido=sentido, numero=numero,
        cliente_id=cliente_id, com_gravacao=com_gravacao)


class PastasDoAgente(BaseModel):
    """Os caminhos que a VPS manda este agente tentar, em ordem."""
    pastas: list[str] = Field(default_factory=list, max_length=10)


@app.put("/api/ligacoes/agentes/{agente_id}/pastas")
def definir_pastas_do_agente(agente_id: int, dados: PastasDoAgente,
                             usuario: dict = Depends(auth.get_usuario)):
    """Onde o agente daquele PC deve procurar as gravações.

    🚨 **SÓ OWNER.** Este campo manda um programa no computador de outra pessoa
    ler uma pasta e **subir o conteúdo**. A `LIG_1.1` é `atendimento` (aberta a
    todo atendente, decisão dele de 15/10), e "todo atendente vê a aba" não
    pode virar "todo atendente aponta o agente do colega para onde quiser".
    Ver a faixa continua aberto; escrever o caminho, não.

    ⚠️ E a validação do que é um caminho SEGURO **não acontece aqui**: mora no
    PC (dentro do perfil do usuário ou de uma raiz de OneDrive, e só
    `.mp3`/`.wav` sobem). Um agente que confiasse na VPS para isso seria um
    agente que obedece a VPS invadida.

    ⚠️ Vale só a partir do agente **0.7**: os que rodam `0.4` descartam a
    resposta do batimento. A tela diz isso ao lado do campo -- gravar aqui e
    nada acontecer no PC seria a tela mentindo.
    """
    if not usuario.get("owner"):
        raise HTTPException(status_code=403,
                            detail="Só o owner define onde o agente procura.")
    linha = banco.um("SELECT id, ramal, ultima_versao FROM agente_ligacao "
                     " WHERE id = %s AND revogado_em IS NULL", (agente_id,))
    if not linha:
        raise HTTPException(status_code=404, detail="Agente não encontrado.")
    gravadas = ligacoes.definir_pastas_extra(agente_id, dados.pastas)
    return {"agente_id": agente_id, "ramal": linha["ramal"],
            "pastas": gravadas,
            # 🚨 A tela precisa disto para não prometer o que não vai acontecer:
            # o agente velho descarta a resposta do batimento.
            "versao_no_pc": linha["ultima_versao"],
            "obedece": (linha["ultima_versao"] or "") >= "0.7"}


@app.get("/api/ligacoes/agentes")
def agentes_de_ligacao(usuario: dict = Depends(auth.requer_tela("LIG_1.1"))):
    """Quem tem agente e desde quando.

    🚨 É o que impede a aba de mentir por omissão: ausência de ligação de
    alguém significa "aquele PC não tem agente", não "não ligou".
    """
    return {"agentes": ligacoes_consulta.agentes()}


@app.get("/api/ligacoes/exportar.csv")
def exportar_ligacoes(de: str | None = None, ate: str | None = None,
                      atendente_id: int | None = None, ramal: str | None = None,
                      sentido: str | None = None, numero: str | None = None,
                      cliente_id: int | None = None, com_gravacao: bool | None = None,
                      usuario: dict = Depends(auth.requer_tela("LIG_1.1"))):
    """O CSV do que está filtrado.

    🚨 Registra quem exportou, quando, com que filtros e quantas linhas:
    exportar ligação é número de telefone e áudio de conversa saindo do
    sistema, e sem rastro não há como responder depois quem levou o quê.
    """
    import json

    filtros = {"de": de, "ate": ate, "atendente_id": atendente_id, "ramal": ramal,
               "sentido": sentido, "numero": numero, "cliente_id": cliente_id,
               "com_gravacao": com_gravacao}
    linhas = ligacoes_consulta.para_csv(**filtros)
    for linha in linhas:
        # O banco devolve timestamptz no fuso da sessão (America/Sao_Paulo):
        # não há o que converter aqui.
        linha["quando"] = linha["inicio"].strftime("%d/%m/%Y %H:%M")
        linha["duracao"] = linha["duracao_s"]
        linha["cliente"] = " | ".join(c["nome"] for c in linha["clientes"]) or "sem cadastro"
        linha["contato"] = " | ".join(
            c["contato_nome"] for c in linha["clientes"] if c.get("contato_nome"))
        linha["gravacao"] = len(linha["gravacoes"])
    dados = relatorio_csv.gerar([
        ("quando", "Quando"), ("sentido", "Sentido"), ("situacao", "Situação"),
        ("telefone_e164", "Número"), ("cliente", "Cliente"), ("contato", "Contato"),
        ("atendente", "Atendente"), ("ramal", "Ramal"),
        ("duracao", "Duração (s)"), ("gravacao", "Gravações"), ("pc", "PC"),
    ], linhas)
    atendente_id_dono = _atendente_do_usuario(usuario)
    if atendente_id_dono:
        banco.executar(
            """INSERT INTO ligacao_exportacao (atendente_id, filtros, linhas)
               VALUES (%s, %s, %s)""",
            (atendente_id_dono, json.dumps(filtros, default=str), len(linhas)))
    nome = f"ligacoes-{date.today():%Y-%m-%d}.csv"
    return Response(content=dados, media_type="text/csv; charset=utf-8",
                    headers=relatorio_csv.cabecalhos(nome))


@app.get("/api/ligacoes/gravacao/{gravacao_id}")
def ouvir_gravacao(gravacao_id: int, usuario: dict = Depends(auth.get_usuario)):
    """O mp3, para tocar no navegador ou baixar.

    🚨 A autorização é DENTRO e devolve **404, não 403**, no molde de
    `/api/midia/{id}/ver`: "existe mas não é seu" não se anuncia.

    🚨 Quem pode ouvir: quem tem a aba (`LIG_1.1`) **ou** quem atende
    (`ATD_1.2`) -- senão o player do modal da ficha não funcionaria para
    ninguém além do owner.

    O `FileResponse` do Starlette já responde `Range`/206, então arrastar o
    áudio funciona sem código nosso.
    """
    pode = (registro_telas.pode_acessar(usuario, "LIG_1.1")
            or registro_telas.pode_acessar(usuario, "ATD_1.2"))
    if not pode:
        raise HTTPException(status_code=404, detail="Gravação não encontrada.")
    g = ligacoes_consulta.gravacao(gravacao_id)
    if not g:
        raise HTTPException(status_code=404, detail="Gravação não encontrada.")
    caminho = pathlib.Path(g["caminho"])
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="Arquivo não está no disco.")
    return FileResponse(caminho, media_type="audio/mpeg")


# ── Alistamento do agente por SENHA (15/10/2026) ────────────────────────────
#
# 🔵 *"o .exe deve rodar livre assim, porém validar o atendente do MicroSip
# com uma senha que será gerada sempre via algoritmo e é mutável para rodar"*
# e *"se trocarem de PC é só executar novamente e me pedir a senha de uso"*.
#
# 🚨 ESTA ROTA MORA AQUI, NO PAINEL, e não na porta própria (8010): lá o nginx
# exige certificado de cliente, e um PC que está se alistando ainda NÃO TEM
# certificado -- não conseguiria nem abrir a conexão. Alistar aqui também é o
# que mantém a promessa do kit: nenhum passo precisa de root nem toca o nginx.
#
# 🚨 Sem `requer_tela`: quem fala é o PC da pessoa, e a prova é a senha de uso
# único (`movizap/ligacoes_alistar.py`). Tentativa errada cai no `ratelimit`,
# o mesmo que trava o login.


class AlistarEntrada(BaseModel):
    ramal: str = Field(max_length=10)
    senha: str = Field(max_length=30)
    pedido: str = Field(max_length=8000)   # o CSR que o `certreq` gerou no PC
    pc: str | None = Field(default=None, max_length=100)


@app.post("/api/ligacoes/agente/alistar")
def alistar_agente(dados: AlistarEntrada, request: Request):
    """Uma chamada e o PC está pronto: confere a senha, queima a janela,
    revoga o PC anterior do ramal, cria a chave e assina o certificado deste
    PC. Devolve a chave e o certificado -- é a única vez que a chave aparece."""
    try:
        return ligacoes_alistar.alistar(
            dados.ramal, dados.senha, dados.pedido, dados.pc,
            ratelimit.ip_do_cliente(request))
    except ligacoes_alistar.SenhaInvalida as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


class NotificacaoAtiva(BaseModel):
    ativa: bool


@app.put("/api/atendentes/{atendente_id}/notificacao")
def definir_notificacao_de(atendente_id: int, dados: NotificacaoAtiva,
                           usuario: dict = Depends(auth.requer_tela("CFG_11.1"))):
    _so_owner(usuario)
    alterou = banco.executar(
        "UPDATE atendente SET notificacao_ativa = %s, atualizado_em = now() WHERE id = %s",
        (dados.ativa, atendente_id))
    # 🟡 25/09: id inexistente respondia 200 com corpo vazio.
    if not alterou:
        raise HTTPException(status_code=404, detail="Atendente não encontrado.")
    # A prova é reler, não o código de retorno.
    return banco.um("SELECT id, nome, notificacao_ativa FROM atendente WHERE id = %s",
                    (atendente_id,))


class SempreOnline(BaseModel):
    ligado: bool


@app.put("/api/eu/sempre-online")
def definir_meu_sempre_online(dados: SempreOnline,
                              usuario: dict = Depends(auth.get_usuario)):
    """🔵 24/09: *"Para o owner, pode ter o status para marcar 'sempre online'
    - dentro da jornada que o owner tbm terá, mas será exclusivo dele"*.

    ⚠️ A recusa aqui é a mensagem; o CHECK `ck_sempre_online_so_owner` (052) é
    a outra ponta, para ninguém gravar isso por outro caminho.
    """
    if not usuario.get("owner"):
        raise HTTPException(status_code=403,
                            detail="Você não tem permissão para esta alteração.")
    eu = _meu_atendente(usuario)
    presenca.definir_sempre_online(eu, dados.ligado)
    return banco.um("SELECT id, sempre_online FROM atendente WHERE id = %s", (eu,))


@app.post("/api/eu/foto")
async def subir_minha_foto(arquivo: UploadFile = File(...),
                           usuario: dict = Depends(auth.get_usuario)):
    """Foto de quem atende. Mesmo desenho da assinatura (017) e da foto de
    contato (041): o arquivo vai para o disco, o banco guarda o caminho.

    🚨 O CAMINHO NUNCA VEM DA TELA. O nome que o navegador manda vira só o
    nome-base; a pasta é nossa, por atendente. Se a tela mandasse caminho,
    `../../.env` viraria foto de perfil.
    """
    eu = _meu_atendente(usuario)
    tipo = (arquivo.content_type or "").lower()
    if not tipo.startswith("image/"):
        raise HTTPException(status_code=400,
                            detail="A foto tem de ser uma imagem (PNG ou JPG).")
    dados = await arquivo.read()
    if not dados:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")
    if len(dados) > TETO_FOTO:
        raise HTTPException(
            status_code=400,
            detail=f"A imagem passa de {TETO_FOTO // (1024 * 1024)} MB. "
                   f"Foto de perfil é retrato, não pôster.")

    seguro = pathlib.Path((arquivo.filename or "foto").replace("\\", "/")).name
    pasta = PASTA_FOTOS_ATENDENTE / str(eu)
    pasta.mkdir(parents=True, exist_ok=True)
    # Uma por pessoa: a anterior sai junto, senão o disco acumula foto velha.
    for antigo in pasta.iterdir():
        antigo.unlink(missing_ok=True)
    caminho = pasta / seguro
    caminho.write_bytes(dados)
    banco.executar(
        "UPDATE atendente SET foto = %s, atualizado_em = now() WHERE id = %s",
        (str(caminho), eu))
    return {"ok": True, "nome": seguro, "tamanho": len(dados)}


@app.delete("/api/eu/foto")
def tirar_minha_foto(usuario: dict = Depends(auth.get_usuario)):
    """Volta para as iniciais do nome."""
    eu = _meu_atendente(usuario)
    linha = banco.um("SELECT foto FROM atendente WHERE id = %s", (eu,))
    if linha and linha["foto"]:
        pathlib.Path(linha["foto"]).unlink(missing_ok=True)
    banco.executar(
        "UPDATE atendente SET foto = NULL, atualizado_em = now() WHERE id = %s",
        (eu,))
    return {"ok": True}


@app.get("/api/atendentes/{atendente_id}/foto")
def foto_do_atendente(atendente_id: int,
                      usuario: dict = Depends(auth.get_usuario)):
    """A foto de QUALQUER colega, porque ela existe para ser vista por eles.

    ⚠️ 404 quando não há foto, não 500 nem imagem em branco: quem chama é o
    `<img>` da tela, e ele já sabe cair no lugar certo quando a imagem falha.
    """
    linha = banco.um("SELECT foto FROM atendente WHERE id = %s", (atendente_id,))
    if not linha or not linha["foto"]:
        raise HTTPException(status_code=404, detail="Sem foto.")
    caminho = pathlib.Path(linha["foto"])
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="Arquivo não está no disco.")
    # 🆕 18/12: a URL é a mesma quando a pessoa TROCA a foto. Sem `no-cache` o navegador devolvia
    # a anterior do cache por horas (frescor heurístico do Last-Modified); com ele, confere o ETag.
    return FileResponse(caminho, headers={"Cache-Control": "no-cache"})


@app.get("/api/fotos/atendentes")
def versoes_das_fotos(usuario: dict = Depends(auth.get_usuario)):
    """🆕 18/12, dele: *"alterou, muda tudo"*. A VERSÃO da foto de cada atendente (o instante,
    em ms, em que o arquivo foi gravado); quem não tem foto não aparece. As telas releem isto a
    cada 60 s (`frontend/src/util/fotos.js`) e buscam de novo só a foto que mudou.

    ⚠️ Fora de `/api/atendentes/...` de propósito: `GET /api/atendentes/{atendente_id}` vem
    antes no registro e tomaria "fotos" por id (422). Sem `requer_tela`, como a própria foto:
    ela existe para ser vista pelos colegas.
    """
    versoes = {}
    for l in banco.varios("SELECT id, foto FROM atendente WHERE foto IS NOT NULL"):
        try:
            versoes[str(l["id"])] = pathlib.Path(l["foto"]).stat().st_mtime_ns // 1_000_000
        except OSError:
            pass
    return {"versoes": versoes}


@app.get("/api/config/jornada")
def ver_jornada_ativa(usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """⚠️ A jornada nasce DESLIGADA: monta-se a escala com calma, e só quando
    o owner ligar ela passa a significar alguma coisa na fila."""
    return {"jornada_ativa": operacao.jornada_ativa()}


@app.put("/api/config/jornada")
def definir_jornada_ativa(dados: JornadaAtiva,
                          usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    """🚨 LIGAR É DA CFG_7.1, LER CONTINUA SENDO DA CAD_2.1 (28/08).

    O interruptor mudou de casa: acionava em Atendentes, que é tela de
    cadastro, e é interruptor do SISTEMA -- muda como a fila distribui. A
    permissão diz isso agora: quem lê o estado é quem monta escala; quem liga é
    quem configura o painel.
    """
    return operacao.definir_jornada_ativa(dados.ligada)


class VinculoDoTecnico(BaseModel):
    harmonit_tecnico_id: int | None = None


@app.get("/api/contatos/{contato_id}/tecnico-harmonit")
def ver_vinculo_do_tecnico(contato_id: int,
                           usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O vínculo deste contato com o cadastro de técnicos do Harmonit.

    Devolve também a SUGESTÃO pelo telefone quando não há vínculo — é o
    *"já traz sugerido pelo número dele"* do pedido dele.
    """
    atual = tecnico_vinculo.do_contato(contato_id)
    if atual is None:
        raise HTTPException(status_code=404, detail="Contato não encontrado.")
    resposta = dict(atual)

    # 🔵 04/11: a ficha da `TEC_1.1` mostra o **e-mail de acesso** do técnico no
    # Harmonit -- o login dele de lá. Decisão dele, depois de eu não achar a
    # senha em lugar nenhum: *"se não encontrar algo objetivamente, deixe só o
    # e-mail de acesso mesmo"*.
    #
    # ⚠️ FALHA DA PONTE NÃO DERRUBA A FICHA. `email` volta `None` com motivo, e
    # a tela diz "não consegui confirmar agora" -- diferente de "não tem".
    # Juntar os dois faria a ficha afirmar que um técnico cadastrado lá não tem
    # acesso, que é o oposto do fato.
    if atual["harmonit_tecnico_id"]:
        try:
            lista = (fpsl_ponte.tecnicos_do_harmonit(ativos=False) or {}).get("tecnicos") or []
            achado = next((t for t in lista
                           if t["tecnico_id"] == atual["harmonit_tecnico_id"]), None)
            resposta["email"] = (achado or {}).get("email")
            if achado is None:
                resposta["email_motivo"] = (
                    "o cadastro vinculado não aparece mais na lista do Harmonit")
        except fpsl_ponte.FpslIndisponivel as e:
            resposta["email"] = None
            resposta["email_motivo"] = str(e)

    if not atual["harmonit_tecnico_id"]:
        telefone = banco.um(
            "SELECT e164 FROM contato_telefone WHERE contato_id = %s "
            " ORDER BY principal DESC, id LIMIT 1", (contato_id,))
        if telefone:
            achado = fpsl_ponte.tecnico_do_harmonit(telefone["e164"])
            resposta["sugestao"] = achado if achado.get("achado") else None
            resposta["motivo"] = achado.get("motivo")
    return resposta


@app.put("/api/contatos/{contato_id}/tecnico-harmonit")
def gravar_vinculo_do_tecnico(contato_id: int, dados: VinculoDoTecnico,
                              usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Vincula ou desvincula à mão.

    🚨 O QUE ENTRA AQUI VIRA `manual`, e a varredura diária **nunca mais
    encosta**. É isto que sustenta a exceção dele: o 6168 aponta para o Iago,
    que nenhuma regra automática alcançaria (o email do Iago não é
    numérico e está marcado como usuário do sistema).
    """
    if dados.harmonit_tecnico_id is None:
        tecnico_vinculo.desvincular(contato_id)
        return tecnico_vinculo.do_contato(contato_id)
    try:
        lista = (fpsl_ponte.tecnicos_do_harmonit(ativos=False) or {}).get("tecnicos") or []
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))
    achado = next((t for t in lista
                   if t["tecnico_id"] == dados.harmonit_tecnico_id), None)
    if not achado:
        raise HTTPException(
            status_code=404,
            detail="Este técnico não está no cadastro do Harmonit.")
    tecnico_vinculo.vincular(contato_id, achado, "manual")
    return tecnico_vinculo.do_contato(contato_id)


@app.get("/api/tecnicos-harmonit")
def listar_tecnicos_harmonit(busca: str = "",
                             usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O cadastro do Harmonit, para a busca do vínculo à mão.

    ⚠️ Inclui os marcados como usuário do sistema (`ativos=False`): é
    exatamente neles que mora a exceção dele.
    """
    try:
        lista = (fpsl_ponte.tecnicos_do_harmonit(ativos=False) or {}).get("tecnicos") or []
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))
    termo = busca.strip().upper()
    if termo:
        lista = [t for t in lista
                 if termo in (t["nome"] or "").upper()
                 or termo in (t["email"] or "").upper()]
    return {"tecnicos": lista[:50]}


@app.get("/api/tecnicos-harmonit/pendencias")
def pendencias_do_vinculo(usuario: dict = Depends(auth.requer_tela("CFG_14.1"))):
    """Os três buracos de cadastro, separados — juntá-los num número só
    esconderia o que fazer com cada um.

    ⚠️ A PERMISSÃO MUDOU DE `CFG_7.1` PARA `CFG_14.1` em 21/10, quando a
    ponta 4 deu tela a esta rota: a permissão de uma rota é a da tela que a
    consome, e `CFG_7.1` é a Geral, que pode estar concedida a quem não tem
    esta aba. O owner enxerga as duas, então ninguém perde acesso."""
    try:
        return tecnico_vinculo.pendencias()
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=503, detail=str(e))


class EscritaHarmonit(BaseModel):
    ligada: bool


@app.get("/api/config/agendamento-harmonit")
def ver_escrita_harmonit(usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Quem AGENDA precisa saber se a OS também vai para o Harmonit.

    Ler é de quem usa a tela; ligar é da `CFG_7.1`, abaixo — mesma régua da
    jornada, que mudou de casa em 28/08 pelo mesmo motivo.
    """
    return {"ligada": agendamento.escreve_no_harmonit()}


@app.put("/api/config/agendamento-harmonit")
def definir_escrita_harmonit(dados: EscritaHarmonit,
                             usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    """🚨 INTERRUPTOR DO SISTEMA: muda o que acontece fora deste painel.

    🔵 Ligado por decisão dele em 21/10, depois do relatório do teste na OS
    16991. Desligado, o compromisso vive só no MoviZap e a OS é citada pelo
    número — que era o comportamento até aqui.
    """
    banco.executar(
        "UPDATE config SET valor = %s, atualizado_em = now() WHERE chave = %s",
        ("true" if dados.ligada else "false",
         agendamento.CHAVE_ESCREVE_HARMONIT))
    # A confirmação é RELER o estado, nunca o que eu acabei de mandar.
    return {"ligada": agendamento.escreve_no_harmonit()}


class PresencaConfig(BaseModel):
    regra_ligada: bool
    minutos_ausente: int
    minutos_offline: int
    mensagem_ligada: bool
    mensagem_texto: str = Field(default="", max_length=presenca.TETO_TEXTO)
    # 🔵 05/10: a jornada controla o estado (online no início, offline no fim).
    # Opcional para não quebrar chamadas antigas; ausente = não mexe no valor.
    jornada_controla_estado: bool | None = None
    # 🔵 05/10: carimbo do nome na mensagem ao cliente. Opcional = não mexe.
    carimbo_nome_ligado: bool | None = None
    # 🔵 19/10: minutos de painel fechado que tiram da distribuição automática.
    # Opcional pelo mesmo motivo dos dois acima: chamada antiga não muda o valor.
    minutos_painel_fila: int | None = None
    # 09/12: a pausa deixou de ter limite (dura até o play). O campo segue
    # ACEITO E IGNORADO só para a Geral antiga, ainda aberta, não levar 422.
    limite_pausa_min: int | None = None


@app.get("/api/config/presenca")
def ver_presenca(usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    """🔵 24/09: a regra de status por tempo e a mensagem de fim de
    expediente. Interruptor do SISTEMA, por isso mora na Geral (CFG_7.1)."""
    return presenca.config()


@app.put("/api/config/presenca")
def definir_presenca(dados: PresencaConfig,
                     usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    cfg = presenca.definir_config(
        dados.regra_ligada, dados.minutos_ausente, dados.minutos_offline,
        dados.mensagem_ligada, dados.mensagem_texto)
    if dados.jornada_controla_estado is not None:
        cfg = presenca.definir_jornada_controla_estado(dados.jornada_controla_estado)
    if dados.carimbo_nome_ligado is not None:
        cfg = presenca.definir_carimbo_nome(dados.carimbo_nome_ligado)
    if dados.minutos_painel_fila is not None:
        cfg = presenca.definir_minutos_painel_fila(dados.minutos_painel_fila)
    return cfg


class DistribuicaoConfig(BaseModel):
    ligada: bool
    primeiro_id: int | None = None
    reserva_id: int | None = None
    minutos: int = 10


@app.get("/api/config/distribuicao")
def ver_distribuicao(usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    """🔵 24/09: quem recebe a conversa parada (caixa de seleção, pedido
    dele), a reserva e o tempo. Interruptor do sistema: mora na Geral."""
    return distribuicao.config()


@app.put("/api/config/distribuicao")
def definir_distribuicao(dados: DistribuicaoConfig,
                         usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    return distribuicao.definir_config(dados.ligada, dados.primeiro_id,
                                       dados.reserva_id, dados.minutos)


@app.get("/api/fila/distribuicao")
def situacao_da_distribuicao(usuario: dict = Depends(auth.requer_tela("ATD_1.1"))):
    """O aviso da Fila e do Início: para quem está indo, ou que parou."""
    return distribuicao.situacao()


class Afastamento(BaseModel):
    motivo: str = Field(min_length=1, max_length=60)
    # 🔵 25/09: saída e volta no calendário. Sem `de`, a saída é hoje; a volta
    # é obrigatória (`presenca.afastar` recusa sem ela, com a frase).
    de: date | None = None
    ate: date | None = None
    transferir_para: int | None = None


class MinhaVolta(BaseModel):
    volta: date


@app.post("/api/atendentes/{atendente_id}/afastar")
def afastar_atendente(atendente_id: int, dados: Afastamento,
                      usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """🔵 24/09: férias, licença... *"em caso de conversas em aberto,
    perguntar para qual usuario transferir elas ... é obrigatório e dai
    executa"*. O obrigatório vale aqui também: sem destino, 400."""
    _so_owner_mexe_no_owner(usuario, atendente_id)
    r = presenca.afastar(atendente_id, dados.motivo, dados.ate, dados.transferir_para,
                         de=dados.de)
    if not r["ok"]:
        raise HTTPException(
            status_code=409,
            detail=f"{r['transferidas']} conversa(s) transferida(s), mas "
                   f"{len(r['falhas'])} não: {r['falhas'][0]['motivo']} "
                   "A pessoa NÃO foi afastada.")
    return r


@app.put("/api/eu/afastamento")
def definir_minha_volta(dados: MinhaVolta, usuario: dict = Depends(auth.get_usuario)):
    """🔵 25/09: *"ela loga e vai na configuração dela e coloca o dia de
    ontem"* -- a pessoa muda a própria data de volta; hoje ou antes encerra."""
    eu = _meu_atendente(usuario)
    return presenca.definir_minha_volta(eu, dados.volta)


@app.post("/api/atendentes/{atendente_id}/retornar")
def retornar_atendente(atendente_id: int,
                       usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    _so_owner_mexe_no_owner(usuario, atendente_id)
    return presenca.retornar(atendente_id)


@app.put("/api/atendentes/{atendente_id}")
def atualizar_atendente(atendente_id: int, dados: AtendenteEntrada,
                        usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    _so_owner_mexe_no_owner(usuario, atendente_id)
    _so_owner_da_admin(usuario, dados.perfil, atendente_id)
    return operacao.atualizar_atendente(
        atendente_id, dados.nome, dados.login, dados.email, dados.perfil,
        dados.estado, dados.fuso)


@app.post("/api/atendentes/{atendente_id}/senha")
def definir_senha(atendente_id: int, dados: SenhaEntrada,
                  usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    _so_owner_mexe_no_owner(usuario, atendente_id)
    return operacao.definir_senha(atendente_id, dados.senha)


@app.put("/api/atendentes/{atendente_id}/jornada")
def definir_jornada(atendente_id: int, dados: JornadaEntrada,
                    usuario: dict = Depends(auth.requer_tela("CAD_2.1"))):
    """🚨 A pausa do almoço é o intervalo ENTRE duas faixas do mesmo dia."""
    _so_owner_mexe_no_owner(usuario, atendente_id)
    return operacao.definir_jornada(
        atendente_id, [f.model_dump() for f in dados.faixas])


@app.get("/api/classificacoes")
def listar_classificacoes(incluir_inativas: bool = False,
                          usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """A LISTA é de quem atende; o CADASTRO é da configuração.

    🔴 ATÉ 23/09 A LEITURA EXIGIA `CFG_4.1`, e isso derrubava a Caixa de quem
    atende. Ela pede esta rota e `/api/times` juntas; o 403 daqui (20 em 12 h,
    medido) rejeitava as duas, e o atendente abria "Transferir" com a lista de
    times VAZIA -- por isso nenhuma conversa tinha time -- e "Concluir" sem
    classificação. Existia desde 07/08. Achado na verificação de 23/09.

    ⚠️ Só a LEITURA abriu: criar, editar e desativar continuam em `CFG_4.1`.
    E as INATIVAS continuam da configuração -- quem atende escolhe entre as
    que valem, não entre as aposentadas.
    """
    if incluir_inativas and not registro_telas.pode_acessar(usuario, "CFG_4.1"):
        incluir_inativas = False
    return operacao.listar_classificacoes(incluir_inativas)


@app.post("/api/classificacoes", status_code=201)
def criar_classificacao(dados: ClassificacaoEntrada,
                        usuario: dict = Depends(auth.requer_tela("CFG_4.1"))):
    return operacao.criar_classificacao(dados.nome, dados.exige_comentario,
                                        dados.ordem or None)


@app.put("/api/classificacoes/{classificacao_id}")
def atualizar_classificacao(classificacao_id: int, dados: ClassificacaoEntrada,
                            usuario: dict = Depends(auth.requer_tela("CFG_4.1"))):
    return operacao.atualizar_classificacao(
        classificacao_id, dados.nome, dados.exige_comentario, dados.ativo,
        dados.ordem)


# ══════════════════════════════════════════════════════════════════════════
# TEC_1.1 — Técnicos: a ficha, os preços e o credenciamento (04/11)
#
# 🔵 Pedido dele: *"abaixo de 'orçamentos' vamos propor uma tela CRUD dos
# tecnicos (...) nessa aba ter uma ficha de cada 1. como no formulario de
# credenciamento (...) Dai o cadastro do tecnico e validação dele passará por
# essa tela."*
#
# 🚨 LER É DE QUEM USA; ESCREVER É DE QUEM DECIDE — decisão dele no mesmo dia:
# *"Ler todo atendente, escrever owner e admin."* Por isso há duas telas no
# registro: a `TEC_1.1` (permissão `atendimento`, o item de menu) e a `TEC_1.2`
# (permissão `equipe`, que é exatamente owner + admin em `telas.PERFIS`). A
# segunda não desenha tela nenhuma: é a chave da escrita.
#
# É a mesma régua da `CFG_4.1`, onde a LISTA de classificações é `ATD_1.2` e o
# cadastro é `CFG_4.1` -- e que existe porque, até 23/09, exigir a permissão de
# configuração para ler derrubava a tela de quem atende.
#
# 🚨 A ORDEM DESTAS ROTAS IMPORTA. `/api/tecnicos/servicos` e
# `/api/tecnicos/candidatos` vêm ANTES de `/api/tecnicos/{contato_id}`: o
# FastAPI casa na ordem de declaração, e depois da paramétrica a palavra
# "servicos" seria lida como id de contato e devolveria 422.
#
# ⚠️ Nenhuma rota daqui escreve no Harmonit. O vínculo com o cadastro de lá
# continua sendo o de 21/10 (`/api/contatos/{id}/tecnico-harmonit`), que a tela
# chama -- *"esses dados só vamos trazer mesmo"*.
# ══════════════════════════════════════════════════════════════════════════


class FichaDoTecnico(BaseModel):
    """Todos os campos opcionais, de propósito.

    🚨 FICHA DE CADASTRO SE PREENCHE AOS POUCOS. Exigir campo no corpo faria o
    credenciamento parar na primeira informação que o candidato não mandou, e a
    régua do que é obrigatório para CREDENCIAR vive em `definir_estado` -- onde
    ela pode exigir endereço e preço, que é o que as outras telas precisam.
    """
    nome_fantasia: str | None = None
    razao_social: str | None = None
    cnpj: str | None = None
    telefone_fixo: str | None = None
    email_geral: str | None = None
    responsavel_nome: str | None = None
    responsavel_sobrenome: str | None = None
    cpf: str | None = None
    responsavel_celular: str | None = None
    responsavel_email: str | None = None
    cep: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    bairro: str | None = None
    cidade: str | None = None
    uf: str | None = None
    complemento: str | None = None
    banco: str | None = None
    agencia: str | None = None
    conta: str | None = None
    titular_tipo: str | None = None
    ponto_fixo: bool | None = None
    vai_ao_cliente: bool | None = None
    area_cobertura: str | None = None
    cobra_deslocamento: bool | None = None
    km_valor_centavos: int | None = None
    observacao: str | None = None
    solicitacao_id: int | None = None


class PrecosDoTecnico(BaseModel):
    """`{"3": 18000}` = R$ 180,00 no serviço 3. `{"3": null}` = não oferece.

    ⚠️ Serviço que NÃO vem na chamada fica como está. Ver `definir_precos`.
    """
    precos: dict[str, int | None]


class EstadoDoTecnico(BaseModel):
    estado: str
    nota: str | None = Field(default=None, max_length=1000)


class TecnicoNovo(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    # 🔵 13/11, DELE: *"então telefone deve passar a ser obrigatório"*.
    # 🚨 É A CHAVE DO CRUZAMENTO COM O HARMONIT, onde o e-mail do técnico É o
    # telefone dele (`997394026@movisat.com.br`). Sem telefone o cadastro nasce
    # órfão: a varredura diária nunca o encontra, e ninguém percebe.
    telefone: str = Field(min_length=8, max_length=30)


class ServicoDoTecnico(BaseModel):
    nome: str = Field(min_length=2, max_length=60)
    ordem: int = 0
    ativo: bool = True


@app.get("/api/tecnicos/servicos")
def listar_servicos_do_tecnico(
        incluir_inativos: bool = False,
        usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    """O catálogo. ⚠️ As INATIVAS são de quem configura — a mesma régua da
    `CFG_4.1`: quem monta orçamento escolhe entre os serviços que valem, não
    entre os aposentados."""
    if incluir_inativos and not registro_telas.pode_acessar(usuario, "TEC_1.2"):
        incluir_inativos = False
    return {"servicos": tecnico_ficha.servicos(incluir_inativos)}


@app.post("/api/tecnicos/servicos", status_code=201)
def criar_servico_do_tecnico(
        dados: ServicoDoTecnico,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    return tecnico_ficha.criar_servico(dados.nome, dados.ordem or None)


@app.put("/api/tecnicos/servicos/{servico_id}")
def atualizar_servico_do_tecnico(
        servico_id: int, dados: ServicoDoTecnico,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    return tecnico_ficha.atualizar_servico(servico_id, dados.nome, dados.ordem,
                                           dados.ativo)


@app.get("/api/tecnicos/candidatos")
def candidatos_a_credenciamento(
        usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    """As solicitações do formulário de credenciamento que ainda não têm ficha.

    🔵 D3 dele: o formulário alimenta a tela *"mas não de forma exclusiva.
    Ainda é permitido fazer a mão."*
    """
    return tecnico_ficha.candidatos()


@app.get("/api/tecnicos/da-solicitacao/{solicitacao_id}")
def sugestao_do_credenciamento(
        solicitacao_id: int,
        usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    """O que aquela solicitação preencheria na ficha. 🚨 NÃO GRAVA NADA — é
    GET justamente por isso. Quem credencia confere campo a campo e salva."""
    return tecnico_ficha.sugestao_da_solicitacao(solicitacao_id)


@app.post("/api/tecnicos/da-solicitacao/{solicitacao_id}/contato",
          status_code=201)
def contato_do_credenciamento(
        solicitacao_id: int,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    """Garante o `contato_id` da solicitação de credenciamento.

    🔵 02/12, dele: *"1 ok arrume"*, depois do retorno da Erika — *"o
    formulário de credenciamento está só vinculando os valores dos serviços, o
    restante não tá salvando na ficha do técnico"* — e do apontamento dele
    sobre os dados de pagamento.

    📏 **O bloqueio era este.** `CREDENCIAMENTO` tem `busca_cliente = false`, e
    quem preenche é técnico NOVO: as duas solicitações que chegaram tinham
    `contato_id` **nulo**, a lista mostrava *"sem contato ligado"*, o botão não
    existia, e a sugestão — que sempre funcionou, com 21 campos, incluindo
    `pagamento_dados` e `pagamento_forma` — era **inalcançável**.

    🚨 **É `TEC_1.2`, a chave de ESCRITA da ficha, e não a `TEC_1.1` do menu.**
    Esta rota pode **criar linha em `contato`** a partir de formulário público:
    é a única porta nova para dentro do cadastro, e ela não fica atrás da
    permissão de leitura. ⚠️ `POST` e não `GET` exatamente por isso — a de
    sugestão ao lado é `GET` porque não grava nada.
    """
    return tecnico_ficha.resolver_contato(solicitacao_id,
                                          atendente_id=usuario.get("id"))


@app.get("/api/tecnicos")
def listar_tecnicos(busca: str = "", estado: str | None = None,
                    com_ficha: bool | None = None,
                    pagina: int = 1,
                    por_pagina: int = tecnico_ficha.POR_PAGINA,
                    usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    """⚠️ Devolve TAMBÉM quem não tem ficha. Eram 303 contatos de técnico e 0
    fichas em 04/11: listar só os fichados abriria a tela vazia."""
    return tecnico_ficha.listar(busca, estado, com_ficha, pagina, por_pagina)


@app.get("/api/tecnicos/{contato_id}")
def ver_tecnico(contato_id: int,
                usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    achado = tecnico_ficha.ficha(contato_id)
    if achado is None:
        raise HTTPException(status_code=404, detail="Contato não encontrado.")
    return achado


@app.post("/api/tecnicos", status_code=201)
def criar_tecnico(dados: TecnicoNovo,
                  usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    """Cadastro à mão. O telefone é opcional, mas é o que casa com o Harmonit —
    lá o e-mail do técnico É o telefone dele."""
    return tecnico_ficha.criar_tecnico(dados.nome, dados.telefone)


@app.put("/api/tecnicos/{contato_id}")
def salvar_ficha_do_tecnico(
        contato_id: int, dados: FichaDoTecnico,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    return tecnico_ficha.salvar(contato_id, dados.model_dump(exclude_unset=True))


@app.put("/api/tecnicos/{contato_id}/precos")
def salvar_precos_do_tecnico(
        contato_id: int, dados: PrecosDoTecnico,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    return tecnico_ficha.definir_precos(contato_id, dados.precos)


@app.put("/api/tecnicos/{contato_id}/estado")
def validar_tecnico(contato_id: int, dados: EstadoDoTecnico,
                    usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    """Credenciar, recusar ou devolver para candidato.

    ⚠️ Quem validou fica gravado (`estado_por`), como o `lida_por` da
    solicitação: validação sem autor é afirmação sem responsável.
    """
    return tecnico_ficha.definir_estado(contato_id, dados.estado, dados.nota,
                                        usuario.get("id"))


# ------------------------------------------------------------- IA (CFG_2.1)
#
# 🚨 NENHUMA destas rotas fala com modelo nenhum. São texto versionado. O
# motor é o passo 8, e `canal.ia_ligada` continua false nos dois canais.

# ══════════════════════════════════════════════════════════════════════════
# ATD_6.1 — chat entre atendentes
#
# 🚨 NADA DAQUI SAI PARA O CLIENTE, e não existe caminho para isso: o módulo
# `chat` não conhece o `evolution`. É conversa interna, em tabelas próprias.
# ══════════════════════════════════════════════════════════════════════════

class ChatTexto(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)
    # 🚨 OS IDS VÊM RESOLVIDOS PELO COMPOSITOR, não adivinhados do texto. Quem
    # sabe quem a pessoa escolheu na lista do `@` é a tela; o backend CONFERE
    # que cada um é membro da sala e recusa com o nome de quem não está.
    mencionados: list[int] = Field(default_factory=list)
    # 🔵 29/09: "responder citando", como na Caixa -- mas sem `evolution`, é
    # só o id de outra mensagem desta sala. O `chat.escrever` confere que é
    # da mesma sala e recusa senão.
    citando_id: int | None = None


class ChatEdicao(BaseModel):
    texto: str = Field(max_length=4000)


class ChatReacao(BaseModel):
    # Vazio TIRA a reação, como na Caixa. A lista aceita é conferida no `chat`.
    emoji: str = Field(default="", max_length=16)


class ChatAbrir(BaseModel):
    atendente_id: int


def _eu_no_chat(usuario: dict) -> int:
    eu = _atendente_do_usuario(usuario)
    if not eu:
        raise HTTPException(
            status_code=409,
            detail="Sua conta não tem vínculo de atendimento. Procure o "
                   "administrador do sistema.")
    return eu


def _minha_sala(sala_id: int, usuario: dict) -> int:
    """🚨 AQUI O ISOLAMENTO É REAL, diferente da conversa de cliente.

    Conversa com cliente é responsabilidade coletiva e qualquer atendente lê.
    Conversa entre duas pessoas não é: ler a alheia não é "colaborar". A rota
    recusa mesmo que a tela não ofereça.
    """
    eu = _eu_no_chat(usuario)
    if not chat.e_membro(sala_id, eu):
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    return eu


@app.get("/api/chat/salas")
def chat_salas(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _eu_no_chat(usuario)
    return {"salas": chat.salas(eu), "contatos": chat.com_quem_falar(eu)}


@app.get("/api/chat/nao-lidas")
def chat_nao_lidas(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """O selo do menu. Separado das salas porque é chamado em intervalo curto."""
    eu = _atendente_do_usuario(usuario)
    return {"nao_lidas": chat.nao_lidas(eu) if eu else 0}


@app.get("/api/chat/pendentes")
def chat_pendentes(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🔵 15/12 (UX, item 4): as não lidas E as menções do chat interno num pedido só.

    📏 O menu pedia `/api/chat/nao-lidas` e `/api/chat/mencoes` SEMPRE em par (51,8 mil
    pedidos de cada em 7 dias). As duas rotas antigas continuam existindo, com a mesma
    resposta: a tela antiga aberta não quebra. A conta é a mesma das duas (`chat.nao_lidas`
    e `chat.mencoes_nao_lidas`) -- não há terceira régua para discordar.
    ⚠️ Conta sem vínculo de atendimento recebe zero e lista vazia (o selo não é lugar de erro).
    """
    eu = _atendente_do_usuario(usuario)
    if not eu:
        return {"nao_lidas": 0, "mencoes": []}
    return {"nao_lidas": chat.nao_lidas(eu), "mencoes": chat.mencoes_nao_lidas(eu)}


@app.post("/api/chat/abrir")
def chat_abrir(dados: ChatAbrir,
               usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """Acha ou cria a sala direta com alguém. Idempotente pela chave do par."""
    eu = _eu_no_chat(usuario)
    resultado = chat.abrir_direta(eu, dados.atendente_id)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


class ChatGrupoNovo(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    membros: list[int] = Field(default_factory=list)


class ChatMembroNovo(BaseModel):
    atendente_id: int


@app.post("/api/chat/grupo")
def chat_criar_grupo(dados: ChatGrupoNovo,
                     usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _eu_no_chat(usuario)
    resultado = chat.criar_grupo(dados.nome, eu, dados.membros)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.get("/api/chat/salas/{sala_id}/membros")
def chat_membros(sala_id: int,
                 usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _minha_sala(sala_id, usuario)
    return {"membros": chat.membros(sala_id, eu)}


@app.post("/api/chat/salas/{sala_id}/membros")
def chat_adicionar(sala_id: int, dados: ChatMembroNovo,
                   usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _minha_sala(sala_id, usuario)
    resultado = chat.adicionar_ao_grupo(sala_id, eu, dados.atendente_id)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/chat/salas/{sala_id}/esconder")
def chat_esconder(sala_id: int,
                  usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """Tira a conversa da lista de QUEM PEDIU. Nao apaga nada.

    🚨 NAO E "APAGAR PARA TODOS". A outra pessoa continua com a conversa
    inteira -- conversa interna e prova de combinado, e apagar o historico de
    terceiro nao teria como ser desfeito.

    ⚠️ Ela volta sozinha quando chegar mensagem nova.
    """
    eu = _minha_sala(sala_id, usuario)
    resultado = chat.esconder(sala_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.post("/api/chat/salas/{sala_id}/sair")
def chat_sair(sala_id: int,
              usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _minha_sala(sala_id, usuario)
    resultado = chat.sair_do_grupo(sala_id, eu)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    return resultado


@app.get("/api/chat/salas/{sala_id}")
def chat_mensagens(sala_id: int,
                   usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _minha_sala(sala_id, usuario)
    # ⚠️ ABRIR DESFAZ O ESCONDER (27/08). Quem escondeu e voltou pela busca ou
    # pelo endereço está dizendo que quer a conversa de volta -- deixá-la
    # oculta faria ela sumir de novo no próximo carregamento, sem explicação.
    chat.mostrar(sala_id, eu)
    mensagens = chat.mensagens(sala_id, eu)
    # Abrir a sala é ler: marca até a última que veio nesta resposta, e não
    # "até agora" -- o que chegar durante a leitura continua não lido.
    if mensagens:
        chat.marcar_lido(sala_id, eu, mensagens[-1]["id"])
    return {"sala_id": sala_id, "mensagens": mensagens}


@app.get("/api/chat/mencoes")
def chat_mencoes(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """As salas em que me chamaram e eu ainda nao li.

    🚨 CONTA SEPARADA DAS NAO LIDAS, de proposito: 40 mensagens nao lidas num
    grupo e rotina; UMA em que alguem te chamou pelo nome nao pode esperar.
    """
    return chat.mencoes_nao_lidas(_eu_no_chat(usuario))


@app.post("/api/chat/salas/{sala_id}/escrever")
def chat_escrever(sala_id: int, dados: ChatTexto,
                  usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    eu = _minha_sala(sala_id, usuario)
    # 🆕 17/12: wink só sai pelo botão (é lá que mora o "um por minuto").
    if dados.texto.lstrip().startswith(temas_epoca.PREFIXO_WINK):
        raise HTTPException(status_code=422, detail="Wink se envia pelo botão de winks.")
    resultado = chat.escrever(sala_id, eu, dados.texto, dados.mencionados,
                              dados.citando_id)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    # 🔵 05/10: agir no chat interno é USO -- zera o relógio da inatividade e
    # traz de volta quem a régua tinha posto em ausente/offline. Quem conversa
    # com a equipe está presente, e não pode aparecer "fora do expediente".
    presenca.registrar_acao(eu)
    return resultado


@app.post("/api/chat/salas/{sala_id}/arquivo")
async def chat_arquivo(sala_id: int,
                       arquivo: UploadFile = File(...),
                       legenda: str = Form(""),
                       mencionados: str = Form(""),
                       usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """Anexo na sala do chat interno. 🔵 Pedido dele em 22/09.

    🚨 NADA SAI PARA O CLIENTE. Esta rota chama o `chat`, que não conhece o
    `evolution` nem o `conversas` -- a garantia é de import, não de intenção.

    🚨 O DESTINATÁRIO NÃO É PARÂMETRO: sai da sala, como no texto. É a mesma
    trava que impede o painel de virar ferramenta de disparo.

    ⚠️ O TETO É CONFERIDO LENDO, não pelo `content-length` -- cabeçalho é o
    que o cliente DIZ, não o que ele envia. Lê em pedaços e para no primeiro
    byte acima do teto, em vez de carregar 500 MB na memória para depois
    recusar. Mesmo cuidado da rota da conversa.

    ⚠️ `mencionados` VEM COMO TEXTO porque `multipart` não tem lista de
    inteiros -- é "5,7" e não um JSON. Id que não for número é descartado
    aqui: o `chat` confere depois se cada um é membro, e recusa com o nome.
    """
    eu = _minha_sala(sala_id, usuario)

    teto = chat.TETO_ARQUIVO
    pedacos, total = [], 0
    while True:
        pedaco = await arquivo.read(256 * 1024)
        if not pedaco:
            break
        total += len(pedaco)
        if total > teto:
            raise HTTPException(
                status_code=413,
                detail=f"Arquivo acima de {chat.TETO_ARQUIVO_MB} MB.")
        pedacos.append(pedaco)
    dados = b"".join(pedacos)

    chamados = [int(p) for p in (mencionados or "").split(",") if p.strip().isdigit()]

    resultado = chat.escrever_com_arquivo(
        sala_id, eu, dados,
        arquivo.content_type or "application/octet-stream",
        arquivo.filename or "arquivo", legenda, chamados)
    if not resultado["ok"]:
        raise HTTPException(status_code=409, detail=resultado["motivo"])
    presenca.registrar_acao(eu)  # 🔵 05/10: anexo no chat interno é uso
    return resultado


@app.post("/api/chat/salas/{sala_id}/mensagens/{mensagem_id}/editar")
def chat_editar_mensagem(sala_id: int, mensagem_id: int, dados: ChatEdicao,
                         usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🔵 25/09: edito, por até 15 min, uma mensagem que EU escrevi no chat."""
    eu = _minha_sala(sala_id, usuario)
    r = chat.editar_propria(sala_id, mensagem_id, eu, dados.texto)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    presenca.registrar_acao(eu)  # 🔵 05/10: editar no chat interno é uso
    return r


@app.post("/api/chat/salas/{sala_id}/mensagens/{mensagem_id}/apagar")
def chat_apagar_mensagem(sala_id: int, mensagem_id: int,
                         usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🔵 25/09: apago, por até 48 h, uma mensagem que EU escrevi no chat."""
    eu = _minha_sala(sala_id, usuario)
    r = chat.apagar_propria(sala_id, mensagem_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    presenca.registrar_acao(eu)  # 🔵 05/10: apagar no chat interno é uso
    return r


@app.post("/api/chat/salas/{sala_id}/mensagens/{mensagem_id}/reagir")
def chat_reagir(sala_id: int, mensagem_id: int, dados: ChatReacao,
                usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🔵 16/10: reajo a uma mensagem da sala, "como do externo".

    Emoji vazio tira. A lista aceita, a trava de uma por pessoa e a recusa em
    mensagem apagada moram no `chat.reagir`.
    """
    eu = _minha_sala(sala_id, usuario)
    r = chat.reagir(sala_id, mensagem_id, eu, dados.emoji)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    presenca.registrar_acao(eu)  # reagir é uso, como escrever/editar/apagar
    return r


@app.post("/api/chat/anotacoes")
def chat_anotacoes(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🆕 09/12: a sala fixa "Anotações" de quem pede (devolve ou cria)."""
    r = chat.anotacoes(_eu_no_chat(usuario))
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.post("/api/chat/salas/{sala_id}/mensagens/{mensagem_id}/salvar-figurinha")
def chat_salvar_figurinha(sala_id: int, mensagem_id: int,
                          usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🆕 17/12 (dele): guardo na MINHA coleção a figurinha que chegou nesta
    sala. A sala tem de ser minha (`_minha_sala`); a regra do que é figurinha
    mora em `conversas.salvar_figurinha_do_chat`."""
    eu = _minha_sala(sala_id, usuario)
    r = conversas.salvar_figurinha_do_chat(sala_id, mensagem_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=r["status"], detail=r["motivo"])
    return r


class ChatWink(BaseModel):
    indice: int = Field(ge=0, le=3)


@app.post("/api/chat/salas/{sala_id}/wink")
def chat_wink(sala_id: int, dados: ChatWink,
              usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🆕 17/12 (dele: *"pack com 4 winks ... moderadamente - igual era no MSN"*): um wink
    do tema que EU tenho aplicado, no máximo um por minuto em cada conversa."""
    eu = _minha_sala(sala_id, usuario)
    r = temas_epoca.enviar_wink(sala_id, eu, dados.indice)
    if not r["ok"]:
        raise HTTPException(status_code=r["status"], detail=r["motivo"])
    presenca.registrar_acao(eu)
    return r


@app.get("/api/chat/salas/{sala_id}/anexos")
def chat_anexos(sala_id: int,
                usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🆕 09/12: o hub de anexos da sala, por tipo (abre em modal na tela)."""
    eu = _minha_sala(sala_id, usuario)
    r = chat.anexos(sala_id, eu)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r["motivo"])
    return r


@app.get("/api/chat/salas/{sala_id}/buscar")
def chat_buscar(sala_id: int, termo: str = "",
                usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """🔵 16/10: onde, DENTRO desta sala, alguém disse isso.

    Mesmo contrato da `/api/conversas/{id}/buscar`: posições, `limitado` e
    `teto`. 🚨 O limite aparece -- encostar no teto calado faz quem procura
    concluir que achou tudo.
    """
    eu = _minha_sala(sala_id, usuario)
    r = chat.buscar(sala_id, eu, termo)
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return {"achados": r["achados"], "limitado": r["limitado"],
            "teto": chat.TETO_ACHADOS}


def _atendente_do_usuario(usuario: dict) -> int | None:
    """O id na tabela `atendente` de quem está logado — o VÍNCULO DE ATENDIMENTO.

    ⚠️ A conta do .env sem linha na tabela (banco fora do ar, instalação nova)
    não tem vínculo. Autor NULL é honesto: melhor "autor desconhecido" do que
    atribuir a mensagem a outra pessoa.

    🚨 SEM E-MAIL, SEM VÍNCULO — regra do usuário em 12/08. O e-mail é o que
    liga a pessoa à conta Google e é por ele que a conta passa de mão; uma
    linha de atendente sem e-mail não identifica ninguém de forma durável.
    Apagar o e-mail de alguém, de propósito ou por engano, tirava o vínculo
    sem tirar o acesso: a pessoa continuava respondendo cliente e tudo saía
    com autor NULL. Agora ela entra, a `INI_1.1` explica o que houve, e nada
    é gravado sem dono.

    ⚠️ Lê a linha pelo `id` que `buscar_usuario` já resolveu, quando há; só
    cai no login quando a identidade veio da porta de emergência.
    """
    if usuario.get("id"):
        linha = banco.um("SELECT id, email FROM atendente WHERE id = %s",
                         (usuario["id"],))
    else:
        linha = banco.um(
            "SELECT id, email FROM atendente WHERE lower(login) = lower(%s)",
            (usuario["login"],))
    if not linha:
        return None
    if not (linha["email"] or "").strip():
        return None
    return linha["id"]


@app.get("/api/ia/prompt")
def estado_do_prompt(usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    """🚨 Prompt publicado NÃO significa IA no ar. Quem decide é
    `canal.ia_ligada`, por canal — e vem junto na resposta por isso."""
    return prompt_ia.estado()


@app.get("/api/ia/prompt/sugestao")
def sugestao_de_prompt(usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    return {"conteudo": prompt_ia.SUGESTAO_INICIAL}


@app.get("/api/ia/prompt/versoes")
def listar_versoes(usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    return prompt_ia.listar()


@app.get("/api/ia/prompt/versoes/{versao_id}")
def ver_versao(versao_id: int,
               usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    achado = prompt_ia.ver(versao_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Versão não encontrada.")
    return achado


@app.post("/api/ia/prompt/versoes", status_code=201)
def criar_versao(dados: PromptEntrada,
                 usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    try:
        return prompt_ia.criar(dados.conteudo, _atendente_do_usuario(usuario),
                               dados.publicar)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/ia/prompt/versoes/{versao_id}/publicar")
def publicar_versao(versao_id: int,
                    usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    """Também é o "voltar para a versão anterior" — publicar a antiga."""
    try:
        return prompt_ia.publicar(versao_id)
    except prompt_ia.SemVersao as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/ia/prompt/montado")
def prompt_montado(versao_id: int | None = None,
                   usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    """O texto como a IA receberia, com a camada 5 preenchida do CAD_2.2."""
    try:
        return prompt_ia.montado(versao_id)
    except prompt_ia.SemVersao as e:
        raise HTTPException(status_code=404, detail=str(e))


# ------------------------------------------------------- IA: a sala de ensaio
#
# 🚨 É O PASSO 3 DA SEQUÊNCIA DE ATIVAÇÃO (`docs/04_Contrato_IA.md`): parear o
# chip, conferir que a mensagem chega, **validar o bot respondendo**, e só
# então ligar o interruptor. Sem este passo, o primeiro erro da IA é em
# público -- que é exatamente o que a decisão de 06/08 existe para evitar.
#
# ⚠️ ENSAIO NÃO ENVIA, NÃO GRAVA E NÃO TRANSFERE. Roda o motor inteiro contra
# uma conversa de verdade e devolve o que ELA TERIA feito. Se ensaiar operasse,
# não seria ensaio.

class EnsaioEntrada(BaseModel):
    conversa_id: int
    # Opcional: a pergunta a fazer POR CIMA do histórico da conversa. Sem ela,
    # ensaia contra a última coisa que o cliente escreveu de verdade.
    texto: str | None = Field(default=None, max_length=4000)


@app.post("/api/ia/ensaio")
def ensaiar_ia(dados: EnsaioEntrada,
               usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    r = ia.responder(dados.conversa_id, ensaio=True,
                     texto_de_ensaio=dados.texto)
    if not r.get("texto") and r.get("motivo") not in (None, "ensaio: nada foi enviado"):
        # Motivo com nome, não "nada aconteceu": é o que a tela mostra quando
        # a IA não falaria nesta conversa (grupo, humano assumiu, sem chave).
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


@app.get("/api/ia/motor")
def estado_do_motor(usuario: dict = Depends(auth.requer_tela("CFG_2.1"))):
    """🚨 A chave sai MASCARADA (`sk-...a3f9`), nunca o valor."""
    return ia.estado()


class CanalIaEntrada(BaseModel):
    ligada: bool


@app.put("/api/canais/{canal_id}/ia")
def ligar_ia_do_canal(canal_id: int, dados: CanalIaEntrada,
                      usuario: dict = Depends(auth.requer_tela("CFG_1.1"))):
    """O ato deliberado. Registra QUEM e QUANDO em `ia_ligada_por`/`_em`."""
    r = registro_canais.ligar_ia(canal_id, dados.ligada, usuario["login"])
    if not r["ok"]:
        raise HTTPException(status_code=409, detail=r["motivo"])
    return r


# ---------------------------------------------------------------- saúde

@app.get("/api/saude")
def saude(request: Request):
    return {
        "ok": True,
        "app": settings.app_nome,
        "ambiente": settings.ambiente,
        "req_id": request.state.req_id,
        "telas_ativas": len(registro_telas.ativas()),
        "banco": banco.saude(),
    }


# --------------------------------------------------------------- painéis
#
# 🔵 Etapa 3, primeira volta (22/10): só o da Operação, opção A (kanban pelas
# situações da OS), por decisão dele depois dos mockups.
#
# ⚠️ UMA ROTA, NÃO QUATRO: o painel vem no caminho, e o módulo recusa os três
# que ainda não existem com a frase que DIZ isso -- não com 404, que faria
# parecer erro de digitação.

# ============================================================================
# 🚨 ESTA ROTA VEM ANTES DO CURINGA `/api/paineis/{painel}`, E A ORDEM E O
# CONSERTO. Ate 19/11 ela era declarada 1.300 linhas ABAIXO dele, e o FastAPI
# casa na ORDEM DE REGISTRO: `GET /api/paineis/servico-dos-tecnicos` entrava
# no curinga como se "servico-dos-tecnicos" fosse o nome de um painel, e o
# `paineis_mod.quadro` devolvia 400 "Painel desconhecido". 📏 Medido no log de
# producao: 19/11 08:02:24 e 08:12:14, os dois acessos dele. A tela abria e
# ficava sem conteudo -- ela trata o 400 como erro, porque quadro vazio nunca.
#
# ⚠️ So o GET do quadro estava preso: as outras 13 rotas sao POST ou tem dois
# segmentos (`/varrer`, `/preparar`, `/arquivo/{lote_id}`), e o curinga, que e
# GET de um segmento so, nao as alcanca.
#
# 🚨 QUEM GUARDA ISTO E O `tests/teste_rota_servico_dos_tecnicos.py`: a ordem
# e invisivel na leitura do arquivo, entao so um pedido HTTP de verdade a
# prova. Mover esta funcao para baixo do curinga deixa aquele teste vermelho.
# ============================================================================
@app.get("/api/paineis/servico-dos-tecnicos")
def quadro_do_servico(usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """As cinco colunas, com o orçamento preenchido deste lado.

    🔵 A ordem no card é **Orçamento — OS — TERMO**, e o orçamento é o do
    MoviZap (decisão dele): o FPSL não tem como sabê-lo.
    """
    try:
        quadro = fpsl_ponte.quadro_do_pagamento()
    except fpsl_ponte.FpslIndisponivel as e:
        # 🚨 QUADRO VAZIO NUNCA. Vazio silencioso faria o operador concluir que
        # não há pagamento a preparar — justo quando há.
        raise HTTPException(status_code=502, detail=str(e))
    # 🔵 19/11: A TIRA DE ABAS TAMBÉM AQUI. A `PNL_1.6` não aparece no menu por
    # desenho (`aba_de: PNL_1.4`), então sem esta lista quem entra na aba 2 não
    # tem caminho de volta para a aba 1 — e a aba 1 já desenha a tira desde
    # 18/11, porque o `quadro_da_aba` devolve `abas`.
    # ⚠️ Sai do BANCO (`painel_aba` do painel `financeiro`), como lá: no dia em
    # que o Financeiro ganhar a terceira aba, ela aparece sozinha.
    # ⚠️ A ROTA não vem aqui: o frontend a resolve pelo `sessao.telas`, e assim
    # aba que a pessoa não alcança cai fora sem segunda régua de permissão.
    quadro["abas"] = [{"codigo_tela": a["codigo_tela"], "titulo": a["titulo"]}
                      for a in pipeline.abas("financeiro")]
    quadro["titulo"] = "Serviço dos técnicos"
    # 🚨 O NOME E O TAMANHO DO ANEXO SAEM DAQUI, NÃO DE UMA CHAMADA POR CARD.
    # O FPSL guarda só a referência (`anexo:<id>`) no `comprovante_arquivo`;
    # quem sabe o nome do arquivo é este lado. Uma consulta para o quadro
    # inteiro, no molde do `anexos_de` da Operação -- por card seria N+1 num
    # quadro de 9 cards que vai crescer.
    # ⚠️ O `caminho` NÃO vai para a tela: quem baixa usa o id.
    _anexar_comprovantes_no_quadro(quadro)
    # 🔵 25/11: os DOIS cards fixos do sem-tecnico. Depois do anexo de
    # proposito -- as duas percorrem os mesmos dicionarios de artefato, e
    # dividir primeiro nao perderia nada, mas ler o anexo antes mantem a ordem
    # "enriquecer, depois reorganizar", que e mais facil de seguir.
    _dividir_sem_tecnico(quadro)
    # 🆕 16/12 (dele, migração 157): a coluna "Pagamento técnicos" é a PRIMEIRA desta aba, e a
    # Movimentação só traz o serviço de pedido APROVADO pelo operador. O que ficou de fora é
    # contado (`sem_aprovacao`) para a tela dizer, em vez de sumir calado.
    from . import pagamento_tecnicos
    quadro["sem_aprovacao"] = pagamento_tecnicos.so_aprovados_na_movimentacao(
        quadro, pagamento_tecnicos.os_aprovadas())
    # ⚠️ O contador do cabeçalho ("N artefatos") acompanha o que a tela mostra: sem isto ele dizia 71
    # ao lado de um valor somado só do visível (medido na foto de 16/12).
    if isinstance(quadro.get("artefatos"), int):
        quadro["artefatos"] = max(0, quadro["artefatos"] - quadro["sem_aprovacao"])
    quadro["colunas"] = [{"chave": "pagamento_tecnicos", "nome": "Pagamento técnicos",
                          "total": pagamento_tecnicos.pedidos_na_coluna(), "cards": []},
                         # ⚠️ Sem repetir: se o quadro chegar com a coluna (objeto reaproveitado por
                         # quem o entrega), ela não entra duas vezes.
                         *(c for c in (quadro.get("colunas") or [])
                           if c.get("chave") != "pagamento_tecnicos")]
    return quadro


def _dividir_sem_tecnico(quadro: dict) -> None:
    """Parte o card do sem-tecnico em DOIS, fixos (🔵 decisao dele, 25/11).

    🔵 *"vamos montar cards fixos para esses casos? 'SEM IDENTIFICACAO' como ja
    tem e 'NAO CADASTRADOS NO HARMONIT' para os sem cadastro - o que nao impede
    em juntar as demais informacoes corretamente, pois em caso de correcao e
    atualizacao, o card ja direciona"*.

    | card | quem cai nele |
    |---|---|
    | `sem técnico identificado` | nem o Harmonit nem o NOSSO agendamento sabem |
    | `não cadastrados no Harmonit` | o nosso agendamento sabe quem foi |

    🔵 E os dois **nao pagam**: *"nao conhecidos nao paga isso, e nem sem
    identificacao"*. `pode_preparar` segue falso nos dois, e o `tecnico_id`
    segue **nulo** -- que e a verdade: o Harmonit nao sabe.

    🚨 O FPSL NAO MUDA. A divisao e de APRESENTACAO e vive deste lado, porque e
    aqui que o agendamento mora. E quando a OS do Harmonit ganhar o tecnico, a
    **varredura adota** e o artefato troca de card sozinho -- a mesma adocao que
    consertou a OS 17131.

    🔵 O caso do meio -- contato COM `harmonit_tecnico_id`, mas a OS do Harmonit
    sem tecnico -- tambem vem para o card novo: *"e como se fosse um provisorio
    que satisfaz mas que nao frequenta OS harmonit"*. O que falta nao e o
    cadastro do tecnico: e o tecnico NA OS.

    ⚠️ O nome provisorio fica no ARTEFATO, nao no titulo do card: o card e fixo
    e pode juntar provisorios diferentes, e um nome no titulo mentiria a partir
    do segundo.
    ⚠️ UMA consulta para todas as OS, nao uma por artefato -- o mesmo motivo do
    `_anexar_comprovantes_no_quadro` e do `_orcamento_por_os`.
    🚨 E se a consulta falhar, o card antigo fica INTEIRO: quadro vazio nunca
    (e a razao de a coluna 1 existir).
    """
    for coluna in quadro.get("colunas") or []:
        cards = coluna.get("cards") or []
        anonimos = [c for c in cards if not c.get("tecnico_id")]
        if not anonimos:
            continue
        numeros = [a.get("numero_os") for c in anonimos
                   for a in (c.get("artefatos") or [])
                   if a.get("numero_os")]
        if not numeros:
            continue
        try:
            linhas = banco.varios(
                """SELECT ao.numero_os, ct.nome, ct.harmonit_tecnico_id
                     FROM agendamento_os ao
                     JOIN agendamento a ON a.id = ao.agendamento_id
                     LEFT JOIN contato ct ON ct.id = a.tecnico_contato_id
                    WHERE ao.numero_os = ANY(%s)""", (numeros,))
        except Exception:
            log.exception("quadro da PNL_1.6: nao li os agendamentos; "
                          "o card do sem-tecnico fica inteiro")
            continue
        nomes = {int(l["numero_os"]): (l["nome"] or "").strip()
                 for l in linhas if l.get("numero_os") and (l.get("nome") or "").strip()}
        if not nomes:
            continue
        for card in anonimos:
            fica, vai = [], []
            for a in card.get("artefatos") or []:
                nome = nomes.get(a.get("numero_os"))
                if nome:
                    a["tecnico_provisorio"] = nome
                    vai.append(a)
                else:
                    fica.append(a)
            if not vai:
                continue
            card["artefatos"] = fica
            _somar_no_card(card)
            novo = {"tecnico_id": None,
                    "tecnico_nome": "não cadastrados no Harmonit",
                    "artefatos": vai, "pode_preparar": False,
                    "total_pagamento": 0.0, "total_km": 0.0}
            _somar_no_card(novo)
            cards.append(novo)
        # ⚠️ Card que ficou sem artefato nenhum SAI: card vazio e tela mentindo
        # que ha algo ali.
        coluna["cards"] = [c for c in cards if c.get("artefatos")]


def _somar_no_card(card: dict) -> None:
    """Refaz os dois totais a partir dos artefatos que sobraram no card.

    ⚠️ Recalcular em vez de subtrair: subtrair arrasta erro de ponto flutuante
    e, pior, depende de o total de entrada estar certo.
    """
    card["total_pagamento"] = sum((a.get("valor_pagamento") or 0)
                                  for a in card.get("artefatos") or [])
    card["total_km"] = sum((a.get("valor_km") or 0)
                           for a in card.get("artefatos") or [])


def _anexar_comprovantes_no_quadro(quadro: dict) -> None:
    """Põe `comprovante_anexo` (nome, bytes) em cada artefato que tem arquivo.

    ⚠️ Referência torta no FPSL **não derruba o quadro**: o artefato fica sem
    o bloco do anexo e a tela segue mostrando o resto. Quadro que estoura por
    causa de um campo de texto seria pior que o campo errado.
    """
    por_id: dict = {}
    for coluna in quadro.get("colunas") or []:
        for card in coluna.get("cards") or []:
            for a in card.get("artefatos") or []:
                bruto = str(a.get("comprovante_arquivo") or "")
                if not bruto.startswith("anexo:"):
                    continue
                try:
                    por_id.setdefault(int(bruto.split(":", 1)[1]), []).append(a)
                except (TypeError, ValueError):
                    continue
    if not por_id:
        return
    for linha in banco.varios(
            """SELECT id, nome_original, bytes, mime
                 FROM pagamento_comprovante_arquivo WHERE id = ANY(%s)""",
            (list(por_id),)):
        for a in por_id.get(linha["id"], []):
            a["comprovante_anexo"] = {"id": linha["id"],
                                      "nome_original": linha["nome_original"],
                                      "bytes": linha["bytes"],
                                      "mime": linha["mime"]}


@app.get("/api/paineis/{painel}")
def ver_painel(painel: str,
               so_abertas: int = Query(1, ge=0, le=1),
               busca: str = Query("", max_length=60),
               ordem: str = Query("prazo", max_length=20),
               usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """🚨 `so_abertas` É INTERRUPTOR DE TELA, não de sistema, e por isso vem na
    consulta e não da `CFG_7.1`: é a pergunta "quero ver as finalizadas?", que
    cada pessoa faz a cada abertura. A razão de existir é medida — com ele
    ligado, o Financeiro cai de 6 para 2 cards, porque OS financeira nasce
    `Finalizado`."""
    return paineis_mod.quadro(painel, so_abertas=bool(so_abertas),
                              busca=(busca or "").strip() or None,
                              ordem=ordem)


class DataMatrizDoPainel(BaseModel):
    desde: str


class MoverCard(BaseModel):
    numero_os: int
    para_situacao: int
    # 🚨 A situação que a TELA tinha quando carregou o card -- a trava de
    # concorrência que ele pediu. ⚠️ Nulo é legítimo (a OS não tinha situação).
    situacao_esperada: int | None = None


@app.post("/api/paineis/operacao/mover")
def mover_card_do_painel(
        dados: MoverCard,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Move o card de etapa: escreve a situação no Harmonit e REGISTRA quem fez.

    🔵 Quatro decisões dele, de 29/10:
    *"O card pode ser por arrastar"* · *"deve ter o log de quem faz o que
    SEMPRE"* · *"que tal de caminho proibido é esse??"* (ordem **livre**) ·
    *"pode mover que tiver acesso a tela, por enquanto somente owner"*.

    🚨 **A PERMISSÃO É A DA TELA, de propósito, e não uma nova.** Ele foi
    explícito: quem alcança a tela move. Hoje a `PNL_1.1` é de permissão
    `owner`, então o alcance é ele — e no dia em que a aba for concedida a
    alguém, essa pessoa **já move**. Criar uma permissão separada agora daria o
    mesmo alcance de hoje (1 pessoa) com duas concessões para errar depois.

    🚨 **O LOG SAI ANTES DA RESPOSTA**, e inclusive quando o ERP recusa: é o
    *"SEMPRE"* dele. Escrita negada sem rastro é o que ninguém descobre depois.
    """
    # 🔵 11/11: SE A OS ESTAVA NUMA ETAPA NOSSA, ela sai dela ao voltar para uma
    # coluna do ERP -- é a saída da `Serviço Realizado` para `Atendimento
    # finalizado`, que é o fluxo que ele descreveu.
    #
    # 🚨 A ORDEM IMPORTA: solta DEPOIS de a escrita no ERP dar certo. Soltar
    # antes deixaria o card fora da etapa nossa e ainda na situação velha do
    # ERP se o Harmonit recusasse -- ou seja, o card sumiria das duas colunas.
    aba_nossa = pipeline.aba_por_codigo(pipeline.ABA_DA_OPERACAO)
    estava_em_etapa_nossa = bool(
        aba_nossa and pipeline.por_os(aba_nossa["id"], dados.numero_os))

    r = passagem.mover(
        dados.numero_os, dados.para_situacao,
        atendente_id=usuario.get("id"),
        situacao_esperada=dados.situacao_esperada)

    # ⚠️ So quando a escrita no ERP deu certo. Card recusado continua na etapa
    # nossa, que e onde ele de fato esta.
    if estava_em_etapa_nossa and r.get("ok"):
        pipeline.soltar_os(aba_nossa["id"], dados.numero_os,
                           usuario.get("id"))
        r["saiu_da_etapa_nossa"] = True
    return r


class DecisaoDoDisparo(BaseModel):
    """A resposta da caixa de diálogo do aviso ao cliente (17/11).

    ⚠️ O TEXTO VEM DA TELA porque ele pediu *"permite edição rápida dela"*. O
    NÚMERO não vem, e nunca vai vir: o destinatário é rederivado da OS no
    servidor (`disparo_etapa.enviar_preparado`). Aceitar número da tela abriria
    caminho para a mensagem de operação ir para qualquer um -- inclusive o
    técnico, que o *"por enquanto somente cliente"* proíbe.
    """
    # 🚨 A DECISÃO É DE UM MOVIMENTO, não de uma OS: é o `passagem_id` que
    # impede o mesmo aviso de sair duas vezes (migração 111).
    passagem_id: int = Field(..., ge=1)
    enviar: bool
    texto: str = Field(default="", max_length=disparo_etapa.TETO_TEXTO)


@app.post("/api/paineis/operacao/disparo")
def decidir_o_disparo(dados: DecisaoDoDisparo,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """O "Sim" e o "Não" da caixa *"Deseja enviar aviso ao cliente?"* (17/11).

    🔵 Dele: *"Se Sim = abre a mensagem que será enviada e permite edição
    rápida dela e o botão enviar envia (...) Se clicar não, não envia nada"*. E,
    perguntado, o "Não" **registra no card**.

    🚨 **A PERMISSÃO É A DA TELA, a mesma do mover** (`PNL_1.1`), e de
    propósito: quem move é quem decide avisar. Permissão separada daria o mesmo
    alcance de hoje com duas concessões para errar depois.

    🚨 **RESERVA ANTES DE ENVIAR.** O `decidir_disparo` é atômico; marcar depois
    do envio deixaria dois cliques no mesmo instante enviarem antes de qualquer
    um marcar -- e mensagem ao cliente é irreversível. Se o envio falhar, a
    reserva é solta e o operador pode tentar de novo.
    """
    linha = passagem.disparo_da_passagem(dados.passagem_id)
    if not linha:
        raise HTTPException(status_code=404,
                            detail="Não achei este movimento do card.")
    if linha["disparo_em"] or linha["disparo_recusado_em"]:
        # 409 e não 400: não é pedido malformado, é conflito com o que existe.
        raise HTTPException(
            status_code=409,
            detail="O aviso deste movimento já foi decidido.")
    numero_os = linha["numero_os"]
    situacao_id = linha["para_situacao"]
    quem = usuario.get("id")

    if not dados.enviar:
        if not passagem.decidir_disparo(dados.passagem_id, enviado=False,
                                        texto=None, atendente_id=quem):
            raise HTTPException(status_code=409,
                                detail="O aviso deste movimento já foi decidido.")
        # 🔵 17/11: o "Não" fica no card. *"o cliente foi avisado?"* é a
        # primeira coisa que alguém pergunta depois, e silêncio total deixaria
        # a pergunta sem resposta.
        passagem.observar(
            numero_os,
            "[sistema] o operador escolheu NÃO avisar o cliente nesta etapa.",
            quem)
        return {"enviou": False, "recusado": True, "motivo": None}

    if not passagem.decidir_disparo(dados.passagem_id, enviado=True,
                                    texto=None, atendente_id=quem):
        raise HTTPException(status_code=409,
                            detail="O aviso deste movimento já foi decidido.")

    envio = disparo_etapa.enviar_preparado(numero_os, situacao_id,
                                           dados.texto, quem)
    if not envio.get("enviou"):
        passagem.soltar_disparo(dados.passagem_id)
        passagem.observar(
            numero_os,
            f"[sistema] a mensagem desta etapa NÃO foi enviada: "
            f"{envio.get('motivo')}", quem)
        # 🆕 10/12: quem resolve, e o Iago avisado na hora quando é com ele.
        avisado = False
        if envio.get("quem_resolve") == "iago":
            avisado = disparo_etapa.avisar_iago(
                envio.get("causa") or "?", envio.get("motivo") or "",
                numero_os, situacao_id)
        return {"enviou": False, "recusado": False,
                "motivo": envio.get("motivo"), "causa": envio.get("causa"),
                "quem_resolve": envio.get("quem_resolve"),
                "como": envio.get("como"), "porque": envio.get("porque"),
                "iago_avisado": avisado}

    passagem.gravar_texto_do_disparo(dados.passagem_id, envio["texto"])
    passagem.observar(
        numero_os,
        f"[sistema] mensagem da etapa enviada ao cliente "
        f"({envio.get('telefone')}): {envio.get('texto')}", quem)
    return {"enviou": True, "recusado": False, "motivo": None,
            "telefone": envio.get("telefone"),
            "conversa_id": envio.get("conversa_id")}


class TentarDeNovoDisparo(BaseModel):
    passagem_id: int


@app.post("/api/paineis/operacao/disparo/tentar-de-novo")
def tentar_preparar_o_disparo_de_novo(
        dados: TentarDeNovoDisparo,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """🆕 10/12 (preventivo 2, dele): o "Tentar de novo" da caixa "Não enviei"
    quando o FPSL não respondeu -- *"respeitando tempos e com limites seguros de
    tentativas, e então avisar-me"*. NÃO MOVE o card de novo (nada vai ao
    Harmonit): só prepara o aviso outra vez. Até `TENTATIVAS_MAX`, com
    `INTERVALO_TENTATIVA_S` entre elas; no limite, o Iago é avisado."""
    linha = passagem.disparo_da_passagem(dados.passagem_id)
    if not linha:
        raise HTTPException(status_code=404,
                            detail="Não achei este movimento do card.")
    if linha["disparo_em"] or linha["disparo_recusado_em"]:
        raise HTTPException(status_code=409,
                            detail="O aviso deste movimento já foi decidido.")
    vez = disparo_etapa.pode_tentar_preparar(dados.passagem_id)
    porque = disparo_etapa._PORQUE.get("ficha", "")
    if not vez["pode"]:
        if vez["restam"] == 0:
            return {"pergunta": False, "causa": "ficha", "quem_resolve": "iago",
                    "restam": 0, "espera_s": 0, "passagem_id": dados.passagem_id,
                    "motivo": "o FPSL não respondeu nas tentativas.",
                    "como": (f"Tentei {disparo_etapa.TENTATIVAS_MAX} vezes e o FPSL "
                             "não respondeu. Parei de tentar. Chame o Iago."),
                    "porque": porque, "iago_avisado": False}
        return {"pergunta": False, "causa": "ficha", "quem_resolve": "iago",
                "restam": vez["restam"], "espera_s": vez["espera_s"],
                "passagem_id": dados.passagem_id, "porque": porque,
                "motivo": "aguarde para tentar de novo.",
                "como": f"Aguarde {vez['espera_s']} s para tentar de novo."}
    restam = disparo_etapa.registrar_tentativa(dados.passagem_id)
    r = disparo_etapa.preparar_da_etapa(linha["numero_os"], linha["para_situacao"])
    r.update({"passagem_id": dados.passagem_id, "restam": restam,
              "espera_s": disparo_etapa.INTERVALO_TENTATIVA_S if restam else 0})
    if not r.get("pergunta") and r.get("quem_resolve") == "iago" and restam == 0:
        r["como"] = (f"Tentei {disparo_etapa.TENTATIVAS_MAX} vezes e não deu: "
                     f"{r.get('motivo')}. Parei de tentar. Chame o Iago.")
        r["iago_avisado"] = disparo_etapa.avisar_iago(
            f"{r.get('causa') or '?'}_tentativas", r.get("motivo") or "",
            linha["numero_os"], linha["para_situacao"])
    return r


class ObservacaoDoCard(BaseModel):
    numero_os: int
    texto: str


class PousarNaEtapaNossa(BaseModel):
    numero_os: int = Field(..., ge=1)
    etapa_id: int = Field(..., ge=1)


@app.post("/api/paineis/operacao/etapa-nossa")
def pousar_os_na_etapa_nossa(
        dados: PousarNaEtapaNossa,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Põe uma OS numa etapa NOSSA — hoje, a `Serviço Realizado`.

    🔵 Dele (11/11): *"a coluna nova é para evitar reverificação de item
    esquecido, então moverão para la e depois auditarão o card e por fim,
    atendimento finalizado"*.

    🚨 **NÃO ESCREVE NO HARMONIT**, e é o ponto inteiro: a OS fica na situação
    em que está (1316) e o card passa a morar aqui. Quem escreve no ERP é a
    SAÍDA desta etapa, pela rota de mover de sempre.
    ⚠️ Por isso esta rota é separada da `/mover`: a `/mover` grava `situacaoId`
    no ERP, e duas rotas é o que impede o caminho errado.
    """
    aba = pipeline.aba_por_codigo(pipeline.ABA_DA_OPERACAO)
    if not aba:
        raise HTTPException(status_code=500,
                            detail="a aba da Operação não está no banco.")
    card = pipeline.pousar_os(aba["id"], dados.etapa_id, dados.numero_os,
                              usuario.get("id"))
    return {"ok": True, "card": card}


@app.post("/api/paineis/operacao/observacao")
def observar_o_card(dados: ObservacaoDoCard,
                    usuario: dict = Depends(auth.get_usuario)):
    """A observação do painel sobre a OS — Bloco F, fase 1.

    🔵 *"observação do painel, com autor e hora, **no MoviZap**. Não vai para a
    `solucaoTecnica`"*. 🚨 Não se apaga e não se edita: reescrever recado é
    reescrever a história que a operação leu.

    🔵 **27/11 — A QUARTA ROTA DA MESMA FAMÍLIA, e a Karla achou.** Ela exigia
    `requer_tela("PNL_1.1")`, e quem relatou tem o **Financeiro**. 📏 Medido:
    o `PNL_1.4` tem **13 cards que são só OS** (sem `solicitacao_id`) de 19, e
    o Contratual tem **zero** -- é por isso que o defeito apareceu lá e ficou
    invisível aqui. Agora a permissão é **a da aba do próprio card**, como no
    `finalizar`, no `reabrir` e no `termo`.

    ⚠️ E o 403 estava ESCONDIDO atrás de um silêncio da tela: o
    `DialogoDeChamado` nem chegava a chamar esta rota em card de OS. Consertar
    só a porta trocaria o silêncio por um 403; as duas camadas foram juntas.
    """
    _exigir_qualquer_aba(_abas_da_os(dados.numero_os), usuario)
    passagem.observar(dados.numero_os, dados.texto,
                      atendente_id=usuario.get("id"))
    return {"numero_os": dados.numero_os,
            "observacoes": passagem.observacoes(dados.numero_os)}


# ══════════════════════════════════════════════════════════════════════════
# O CHECKLIST DA ETAPA — o mapa do operador no card (04/11)
#
# 🔵 *"são itens que vão ficar em um botão dentro do card, como mapa para o
# operador saber o que fazer"*, com **"Modelo fixo + o operador pode
# acrescentar"**.
#
# 🚨 NADA AQUI ESCREVE NO HARMONIT. Decisão dele quando mostrei que gravar
# `solucaoTecnica` exigiria reescrever a OS inteira: *"Só no MoviZap, como
# observação"*. Ao sair da etapa, o checklist vira recado do card — e quem faz
# isso é a rota de mover, não estas.
# ══════════════════════════════════════════════════════════════════════════


class ItemDoChecklist(BaseModel):
    numero_os: int
    situacao_id: int
    texto: str = Field(min_length=1, max_length=200)


class MarcaDoChecklist(BaseModel):
    feito: bool


@app.get("/api/paineis/operacao/checklist")
def checklist_do_card(numero_os: int = Query(..., ge=1),
                      situacao_id: int = Query(..., ge=1),
                      problema_id: int | None = Query(None, ge=1),
                      usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """A lista daquele card naquela etapa, criada do modelo na primeira vez.

    🔵 03/12: `problema_id` é o ESCOPO (migração 128), e a tela o manda do
    próprio card (`card.problema`). ⚠️ OPCIONAL de propósito: sem ele vêm só
    os itens sem escopo, que é o comportamento de antes da 128 -- e não a
    lista de outro problema.

    ⚠️ É um GET que ESCREVE na primeira abertura, e isso é consciente: a cópia
    é idempotente (`UNIQUE` + `ON CONFLICT DO NOTHING`), então abrir dez vezes
    — ou dois atendentes ao mesmo tempo — dá o mesmo resultado. A alternativa
    seria um POST "preparar", que ninguém lembraria de chamar e deixaria o card
    sem lista.
    """
    return {"numero_os": numero_os, "situacao_id": situacao_id,
            "problema_id": problema_id,
            "itens": checklist.do_card(numero_os, situacao_id,
                                       usuario.get("id"), problema_id)}


@app.post("/api/paineis/operacao/checklist/item", status_code=201)
def acrescentar_item_do_checklist(
        dados: ItemDoChecklist,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """O item avulso do operador naquele card."""
    return checklist.acrescentar(dados.numero_os, dados.situacao_id,
                                 dados.texto, usuario.get("id"))


@app.put("/api/paineis/operacao/checklist/item/{item_id}")
def marcar_item_do_checklist(
        item_id: int, dados: MarcaDoChecklist,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """🚨 Desmarcar NÃO apaga — vira `feito = false` com hora nova."""
    return checklist.marcar(item_id, dados.feito, usuario.get("id"))


@app.delete("/api/paineis/operacao/checklist/item/{item_id}")
def remover_item_do_checklist(
        item_id: int, usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Só item AVULSO sai. Item da lista da etapa se tira no MODELO."""
    return checklist.remover(item_id)


@app.get("/api/paineis/operacao/checklist/modelos")
def modelos_do_checklist(
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """As listas de todas as etapas — a tela usa para saber **onde** há
    checklist (o botão no card e o aviso ao entrar).

    ⚠️ Ler é de quem usa o painel; MEXER é da configuração, e isso vive em
    rotas próprias abaixo.
    """
    return {"modelos": checklist.modelos(),
            "etapas": sorted(checklist.etapas_com_modelo())}


@app.get("/api/config/disparos-operacao")
def ver_disparos_da_operacao(
        usuario: dict = Depends(auth.requer_tela("CFG_16.1"))):
    """A `CFG_16.1`: a mensagem de cada etapa, e o interruptor.

    🚨 DEVOLVE AS 17, e todas nascem **sem texto e desligadas** -- é o tempo 1
    que ele pediu: *"inicialmente todo o painel pronto com interuptor
    desligado, depois será validado em tela as mensagens"*.

    ⚠️ Devolve também as **variáveis** com a grafia dele, para a tela oferecer o
    nome exato: variável escrita diferente não resolve e sai crua ao cliente.
    """
    return {
        "etapas": disparo_etapa.todos(),
        "variaveis": [{"chave": k, "o_que_e": v}
                      for k, v in disparo_etapa.VARIAVEIS.items()],
        "teto": disparo_etapa.TETO_TEXTO,
        # 🔵 *"por hora só whatsapp"* e *"por enquanto somente cliente deixe no
        # painel de disparos uma nota que nenhuma vai ao tecnico"*. Os dois
        # fatos vêm do servidor para a tela não afirmá-los por conta própria.
        "canal": "whatsapp",
        "vai_para": "cliente",
    }


class DisparoDaEtapa(BaseModel):
    texto: str | None = Field(default=None, max_length=disparo_etapa.TETO_TEXTO)
    ativo: bool = False


@app.put("/api/config/disparos-operacao/{situacao_id}")
def definir_disparo_da_etapa(
        situacao_id: int, dados: DisparoDaEtapa,
        usuario: dict = Depends(auth.requer_tela("CFG_16.1"))):
    """Guarda o texto e o interruptor de uma etapa.

    🚨 LIGAR SEM TEXTO É RECUSADO com frase (400), e o banco recusa de novo --
    a garantia que não depende de ninguém ter lembrado.
    """
    return disparo_etapa.definir(situacao_id, dados.texto, dados.ativo,
                                 usuario.get("id"))


@app.get("/api/config/checklist-de-cards")
def ver_checklist_de_cards(
        usuario: dict = Depends(auth.requer_tela("CFG_17.1"))):
    """A `CFG_17.1`: as 17 etapas do painel com a lista fixa de cada uma.

    🔵 11/11: *"pode fazer uma outra aba só para isso de 'Checklist de Cards'
    vamos centralizar os fixos ali"*.

    🚨 DEVOLVE AS 17, INCLUSIVE AS VAZIAS. Uma tela que só mostra etapa com
    lista não deixa ACRESCENTAR na que está vazia -- e são justamente as vazias
    que ele precisa preencher. A coluna `Chamados` não entra: não é situação do
    ERP, e `checklist._etapa_conhecida` recusaria o item.

    ⚠️ Traz o item DESATIVADO também, marcado: ele continua no card de quem já o
    tinha (regra da 090), então esconder aqui faria a tela mentir sobre o que
    existe.

    🔵 03/12, dele: *"pode adicionar na tela de cheklist tbm"* -- cada item leva
    o `problema_id` (migração 128), e a tela mostra o escopo. 🚨 O ESCOPO TEM DE
    APARECER: sem ele a 16487 mostraria 4 itens que, na operação, só surgem no
    ressarcimento -- e quem editasse concluiria que toda OS daquela coluna os
    recebe.
    """
    por_etapa: dict = {}
    for m in checklist.modelos(incluir_inativos=True):
        por_etapa.setdefault(m["situacao_id"], []).append(m)
    return {
        "etapas": [
            {"situacao_id": sid, "nome": nome,
             "itens": por_etapa.get(sid, [])}
            for sid, nome in paineis_mod.SITUACOES
        ],
        # 🔵 Os escopos que existem, com o nome que o operador reconhece --
        # a tela não inventa rótulo para um id de problema do Harmonit.
        "escopos": ESCOPOS_DO_CHECKLIST,
    }


# 🔵 03/12: o nome de cada escopo de checklist, para a `CFG_17.1` escrever uma
# palavra em vez de um id cru. ⚠️ Lista curta e explícita, não tabela: hoje é
# UM escopo, e inventar cadastro para um item seria mais código do que regra.
# 🚨 Escopo sem nome aqui aparece como *"problema N"* na tela, nunca escondido.
ESCOPOS_DO_CHECKLIST = [{"problema_id": 7524, "nome": "Ressarcimento"}]


class ModeloDoChecklist(BaseModel):
    situacao_id: int
    texto: str = Field(min_length=1, max_length=200)
    ordem: int = 0
    ativo: bool = True
    # 🔵 03/12 (migração 128): o escopo. ⚠️ NULO é "toda OS desta etapa", que é
    # o comportamento de sempre -- a tela só manda valor quando a linha que
    # está sendo editada já é escopada.
    problema_id: int | None = None


@app.post("/api/paineis/operacao/checklist/modelo", status_code=201)
def criar_modelo_do_checklist(
        dados: ModeloDoChecklist,
        usuario: dict = Depends(auth.requer_tela("CFG_17.1"))):
    """🚨 MEXER NA LISTA DA ETAPA É CONFIGURAÇÃO, e muda o card de todo mundo —
    por isso a permissão é a da aba de configuração, não a do painel. Ler
    continua sendo de quem opera.

    ⚠️ ERA a da Geral até 11/11, quando a `CFG_17.1` (Checklist de Cards)
    passou a existir -- antes dela não havia tela nenhuma para esta rota, e a
    Geral era o lugar menos errado."""
    return checklist.criar_modelo(dados.situacao_id, dados.texto,
                                  dados.ordem or None, dados.problema_id)


@app.put("/api/paineis/operacao/checklist/modelo/{modelo_id}")
def atualizar_modelo_do_checklist(
        modelo_id: int, dados: ModeloDoChecklist,
        usuario: dict = Depends(auth.requer_tela("CFG_17.1"))):
    """⚠️ Mexer aqui NÃO reescreve card nenhum: o item já copiado segue com o
    texto que tinha. O card é registro, não espelho."""
    return checklist.atualizar_modelo(modelo_id, dados.texto, dados.ordem,
                                      dados.ativo)


class PrioridadeDoCard(BaseModel):
    numero_os: int
    prioridade_id: int
    prioridade_esperada: int | None = None


@app.post("/api/paineis/operacao/prioridade")
def mudar_prioridade_do_card(
        dados: PrioridadeDoCard,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """A prioridade da OS — Bloco F, fase 1.

    🚨 ESCREVE A OS INTEIRA no Harmonit, e o plano dele já avisava. A troca é
    registrada como observação do sistema, com autor — *"o log de quem faz o
    que SEMPRE"*.
    """
    return passagem.mudar_prioridade(
        dados.numero_os, dados.prioridade_id,
        atendente_id=usuario.get("id"),
        prioridade_esperada=dados.prioridade_esperada)


@app.post("/api/paineis/operacao/observacao/{observacao_id}/anexo",
          status_code=201)
async def anexar_na_observacao(
        observacao_id: int, arquivo: UploadFile = File(...),
        usuario: dict = Depends(auth.get_usuario)):
    """Sobe um anexo para um recado do card.

    🔵 27/11: a permissão passou a ser **a da aba do card**, e não `PNL_1.1`
    fixo — *"quem vê usa tudo"*. Ver `_aba_da_observacao`.

    🚨 A TELA RECEBE UM ID, NUNCA UM CAMINHO -- a mesma régua do anexo de
    e-mail: caminho vindo da tela faria `../../.env` virar anexo.

    ⚠️ O arquivo é lido inteiro na memória antes de ir ao disco, como o resto
    do projeto: o teto é 10 MB, e streaming aqui só acrescentaria caminho de
    erro sem resolver problema que exista.
    """
    _exigir_aba_da_observacao(observacao_id, usuario)
    dados = await arquivo.read()
    return passagem.guardar_anexo(observacao_id, arquivo.filename, dados,
                                  arquivo.content_type)


@app.post("/api/paineis/operacao/observacao/{observacao_id}/apagar")
def apagar_observacao_do_card(
        observacao_id: int,
        usuario: dict = Depends(auth.get_usuario)):
    """Apaga a observação, mantendo o log.

    🔵 27/11: a permissão é **a da aba do card**, e não `PNL_1.1` fixo.
    ⚠️ A decisão dele de 11/11 segue de pé e é a que esta rota aplica: quem
    apaga são *"todos que tem acesso a visualização do painel"* — só que
    *"o painel"* passou a querer dizer **o painel daquele card**.

    🔵 Decisão dele (11/11): quem pode apagar são *"todos que tem acesso a
    visualização do painel"* — por isso a permissão é **a da tela**, e não a do
    autor nem a do owner. ⚠️ É mais aberto que o chat interno de propósito: lá
    só o autor apaga.

    🚨 **SEM JANELA DE TEMPO** (*"pode ser apagada conforme disponivel mesmo"*),
    ao contrário das 48 h do chat.

    ⚠️ Devolve as duas listas possíveis já ESCONDIDAS para quem pediu, para a
    tela não precisar de uma segunda leitura e nunca receber conteúdo que não
    pode mostrar.
    """
    # 🚨 O PORTÃO VEM ANTES DA ESCRITA. `apagar_observacao` já devolve de
    # qual card era -- mas conferir depois seria apagar primeiro e recusar
    # depois, que é recusa que não recusa nada.
    _exigir_aba_da_observacao(observacao_id, usuario)
    r = passagem.apagar_observacao(observacao_id, usuario.get("id"))
    eu = usuario.get("id")
    resposta = {"ok": True, "id": r["id"]}
    if r.get("numero_os"):
        resposta["observacoes"] = _recados_com_anexos(r["numero_os"], eu=eu)
    elif r.get("solicitacao_id"):
        resposta["observacoes"] = _recados_do_chamado(r["solicitacao_id"],
                                                      eu=eu)
    return resposta


@app.get("/api/paineis/operacao/anexo/{anexo_id}")
def baixar_anexo_da_observacao(
        anexo_id: int, usuario: dict = Depends(auth.get_usuario)):
    """O arquivo de um recado.

    🔵 27/11: a permissão é **a da aba do card**, e não `PNL_1.1` fixo.
    ⚠️ O caminho é mais longo que nas outras duas: do anexo para a observação,
    e só então para a aba.

    🚨 **410, NÃO 500, quando o arquivo sumiu do disco** -- e isso acontece:
    esta pasta **não tem backup**, como as outras duas de anexo. A linha no
    banco sobrevive ao que o disco perdeu, e a tela precisa dizer "o arquivo
    não está mais aqui" em vez de estourar. É a régua do
    `/api/solicitacoes/{id}/arquivo/{id}`.
    """
    achado = passagem.anexo(anexo_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    # 🚨 O PORTAO DEPOIS DE SABER DE QUEM E O ANEXO, e nao antes: sem a
    # observacao nao da para saber a aba. ⚠️ Anexo que nao existe continua
    # 404 acima -- id de anexo nao conta de quem e o card.
    _exigir_aba_da_observacao(achado["observacao_id"], usuario)
    # 🚨 ANEXO DE RECADO APAGADO NÃO SAI, a não ser para o owner -- a mesma
    # régua da lista, e sem isto o apagar seria de mentira (o id do anexo
    # esteve na tela de quem viu o recado antes).
    # ⚠️ **404, e não 403**: 403 confirmaria que o arquivo existe, que é
    # metade do que o apagar esconde.
    if (passagem.anexo_e_de_apagada(anexo_id)
            and not passagem.eh_owner(usuario.get("id"))):
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    caminho = pathlib.Path(achado["caminho"])
    if not caminho.is_file():
        raise HTTPException(
            status_code=410,
            detail="O arquivo não está mais no disco. Esta pasta não tem "
                   "backup -- o registro ficou, o arquivo não.")
    return FileResponse(caminho, filename=achado["nome_original"],
                        media_type=achado["mime"] or "application/octet-stream")


def _recados_com_anexos(numero_os: int, eu: int | None = None) -> list:
    """As observacoes de uma OS, cada uma com os seus anexos.

    ⚠️ UMA consulta para os anexos da lista toda, e o `caminho` de disco NAO
    sai daqui -- a tela baixa pelo id.

    🚨 `eu` DECIDE SE O APAGADO MOSTRA O CONTEUDO (so o owner ve). Os anexos
    sao pendurados ANTES de esconder, de proposito: o `_esconder_apagados`
    precisa zerar a lista ja montada -- deixar o nome do arquivo ao lado de
    "Observacao excluida" devolveria pela legenda o que o apagar tirou.
    """
    recados = passagem.observacoes(numero_os, eu=eu)
    anexos = passagem.anexos_de([o["id"] for o in recados])
    for o in recados:
        o["anexos"] = anexos.get(o["id"], [])
    return passagem._esconder_apagados(recados, eu)


@app.get("/api/paineis/operacao/observacoes")
def observacoes_do_card(numero_os: int = Query(..., ge=1),
                        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """As observacoes do card, SEM passar pelo Harmonit.

    🚨 ESTA ROTA EXISTE PORQUE AS OBSERVACOES DEPENDIAM DO ERP, e nao deviam.
    Elas pegavam carona no `GET .../ficha`, que devolve **502** quando a ponte
    cai -- e a tela entao dizia *"Nenhuma observacao ainda."* sobre dado que e
    NOSSO e esta no nosso banco. Era a tela mentindo por falha de terceiro.

    ⚠️ A ficha CONTINUA devolvendo `observacoes`, por dois motivos: o card
    aberto ja faz uma ida ao ERP e ler junto nao custa nada quando da certo, e
    nenhum chamador existente quebra. O que muda e haver um caminho que nao
    depende do ERP -- a tela usa este quando a ficha falha.
    """
    return {"numero_os": numero_os,
            "observacoes": _recados_com_anexos(numero_os,
                                               eu=usuario.get("id"))}


# ----------------------------------------------------------------------------
# O CARD DE CHAMADO -- a coluna `Chamados`, que nao e OS
# ----------------------------------------------------------------------------
# 🔵 Pedido dele em 05/11: *"nessa coluna nao sao OS ainda, somente o CARD
# mesmo, com OBS, etc"*, e *"ter o botao de 'Finalizar Chamado' e dai vai
# perguntar 'Resolvido' ou 'Nao resolvido'"*.
#
# 🚨 NENHUMA DESTAS ROTAS FALA COM O HARMONIT, e e a linha que as separa das
# de OS: chamado nao tem OS, entao nao ha `situacaoId` para gravar. O
# `movizap/pipeline.py` nem importa a ponte, e ha trava provando isso.
class MoverChamado(BaseModel):
    para_etapa: int


class FinalizarChamado(BaseModel):
    desfecho: str


class ObservacaoDoChamado(BaseModel):
    solicitacao_id: int
    texto: str


def _abas_da_os(numero_os: int) -> list[str]:
    """TODAS as abas onde aquela OS tem card -- e são mais de uma às vezes.

    🔵 27/11, ele: *"quem vê usa tudo"*.

    🚨 **PLURAL, E A MEDIÇÃO ME OBRIGOU.** Eu escrevi isto no singular, com
    `ORDER BY c.id LIMIT 1`, e a minha própria trava caiu: 📏 as OS **17120** e
    **17141** têm card na **Operação E no Financeiro ao mesmo tempo** (as
    reendereçadas da migração 106). O `LIMIT 1` escolhia a mais antiga, e quem
    tinha a outra aba tomava 403 num card que está no painel dele.
    ⚠️ A observação pertence à **OS**, não a um dos cards dela. Então qualquer
    aba onde a OS aparece autoriza.
    📏 E solicitação **não** atravessa aba: 0 casos medidos. Só OS atravessa.

    🚨 **O RECUO PARA `PNL_1.1` É MEDIÇÃO, NÃO PREGUIÇA**: há OS com recado e
    **sem linha em `pipeline_card`** -- a OS existe no Harmonit e o card nunca
    foi semeado. Devolver lista vazia faria o portão responder 403 **para o
    owner também**, e a Operação perderia o recado que ela sempre pôde
    escrever. OS sem card vive na Operação.
    """
    linhas = banco.varios(
        """SELECT DISTINCT a.codigo_tela
             FROM pipeline_card c
             JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.numero_os = %s
            ORDER BY a.codigo_tela""", (int(numero_os),))
    return [l["codigo_tela"] for l in linhas] or ["PNL_1.1"]


def _exigir_qualquer_aba(codigos: list[str], usuario: dict) -> None:
    """403 a não ser que a pessoa tenha PELO MENOS UMA das abas.

    ⚠️ Lista vazia é 403, e é o lado seguro: *"não achei aba"* nunca vira
    *"deixa passar"*.
    """
    for codigo in codigos or []:
        if codigo and registro_telas.pode_acessar(usuario, codigo):
            return
    raise HTTPException(status_code=403,
                        detail="Sem permissão para este card.")


def _abas_da_observacao(observacao_id: int) -> list[str]:
    """O `codigo_tela` da aba do card a que a observação pertence.

    🔵 27/11, ele: *"permissões dessa tela devem ficar com as mesmas das demais
    -- quem vê usa tudo"*.

    🚨 **POR QUE ISTO EXISTE.** Em 05/11 as rotas de card passaram a conferir a
    aba do PRÓPRIO card em vez de `PNL_1.1` fixo, e o conserto pegou as de
    escrever — deixando três para trás: anexar, apagar e baixar o anexo. Quem
    tinha Contratual, Financeiro ou Pós-venda **escrevia** observação e tomava
    **403** nos outros três gestos. 📏 As observações 1718 e 1912 são de cards
    do Contratual e provam que o caso não era hipotético; ficava invisível
    porque owner passa por tudo.

    🚨 **O RECUO PARA `PNL_1.1` NÃO É PREGUIÇA, É MEDIÇÃO.** Em 27/11 as
    observações recentes de OS (90990, 90996, 17151) **não têm linha em
    `pipeline_card`** — a OS existe no Harmonit e o card nunca foi semeado.
    Devolver `None` nesses casos faria `_exigir_aba` responder 403 **para o
    owner também**, e anexar na Operação pararia de funcionar. OS sem card
    vive na Operação, e é para lá que ela recua.

    ⚠️ Observação que não existe devolve `None`, e o portão vira isso em 403 —
    nunca 404: dizer *"não existe"* a quem não pode ver já conta que existe.
    """
    linha = banco.um(
        "SELECT numero_os, solicitacao_id FROM os_observacao WHERE id = %s",
        (int(observacao_id),))
    if not linha:
        return []
    if linha["solicitacao_id"]:
        # 📏 Solicitação não atravessa aba -- 0 casos medidos em 27/11 --,
        # então aqui a lista tem no máximo um item.
        uma = (pipeline.aba_da_solicitacao(linha["solicitacao_id"])
               or {}).get("codigo_tela")
        return [uma] if uma else []
    if linha["numero_os"]:
        # ⚠️ Mesma resolução da rota de observar, e por isso é UMA função: duas
        # cópias da regra do recuo divergiriam na primeira mudança.
        return _abas_da_os(linha["numero_os"])
    return []


def _exigir_aba_da_observacao(observacao_id: int, usuario: dict) -> None:
    """403 se quem pede não tem NENHUMA das abas daquela observação.

    ⚠️ Plural porque a OS pode estar em duas abas ao mesmo tempo -- ver
    `_abas_da_os`.
    """
    _exigir_qualquer_aba(_abas_da_observacao(observacao_id), usuario)


def _exigir_aba(codigo_tela: str | None, usuario: dict) -> None:
    """403 se o usuario nao tem a tela daquela aba.

    🚨 A PERMISSAO SAI DO CARD, e nao da rota: ate 05/11 estas rotas
    exigiam `PNL_1.1` fixo, e com as abas de Pos-venda um card da `PNL_1.2`
    cairia em 403 pedido por quem tem a tela certa. ⚠️ Para os chamados
    nada muda -- a aba deles E a `PNL_1.1`.

    ⚠️ ABA DESCONHECIDA E 403, E NAO 404: dizer *"este card nao existe"*
    para quem nao pode ve-lo ja vazaria que ele existe.
    """
    if not codigo_tela or not registro_telas.pode_acessar(usuario,
                                                          codigo_tela):
        raise HTTPException(status_code=403,
                            detail="Sem permissão para este card.")


@app.get("/api/paineis/aba/{codigo_tela}")
def ver_aba(codigo_tela: str,
            so_abertas: int = Query(1, ge=0, le=1),
            usuario: dict = Depends(auth.get_usuario)):
    """O quadro de uma aba de pipeline (Pos-venda, e os proximos).

    🔵 05/11: *"a aba 'Operacao' do Movizap e a mesma logica para os
    demais"* -- `PNL_1.2` Treinamentos e `PNL_1.3` Pos-venda, com as colunas
    que ele escreveu.

    🚨 A PERMISSAO E POR ABA, e por isso o codigo vem no caminho e e
    conferido aqui: `requer_tela` valida o codigo no IMPORT, e um codigo
    dinamico nao cabe nela. ⚠️ Confere ANTES de ler o banco.
    """
    _exigir_aba(codigo_tela, usuario)
    # 🔵 12/11: o mesmo interruptor "so as abertas" da Operacao, que ate aqui
    # nao existia nas abas novas. ⚠️ Padrao LIGADO, como no outro quadro: quem
    # abre a tela quer a fila de trabalho, nao o historico.
    quadro = paineis_mod.quadro_da_aba(codigo_tela,
                                       so_abertas=bool(so_abertas))
    if quadro is None:
        raise HTTPException(status_code=404,
                            detail="Esta aba não existe.")
    return quadro


@app.post("/api/paineis/operacao/chamado/{card_id}/mover")
def mover_chamado(card_id: int, dados: MoverChamado,
                  usuario: dict = Depends(auth.get_usuario)):
    """Move o card de chamado entre as etapas NOSSAS.

    ⚠️ Rota separada da de OS de proposito: a `/mover` escreve a situacao no
    ERP, e esta nao tem o que escrever la. Duas rotas e o que impede um card de
    chamado de cair no caminho que fala com o Harmonit.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return pipeline.mover(card_id, dados.para_etapa,
                          atendente_id=usuario.get("id"))


@app.post("/api/paineis/operacao/chamado/{card_id}/finalizar")
def finalizar_chamado(card_id: int, dados: FinalizarChamado,
                      usuario: dict = Depends(auth.get_usuario)):
    """Arquiva o chamado com um desfecho.

    🚨 *"Virou OS"* SO MARCA -- decisao dele: *"so marca; a OS e pelo
    Operacao"*. Nada aqui escreve no ERP, e e isso que torna o botao
    reversivel.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return pipeline.finalizar(card_id, dados.desfecho,
                              atendente_id=usuario.get("id"))


class TermoEnviadoPeloPainel(BaseModel):
    # ⚠️ Sem padrao: a pergunta tem duas respostas e nenhuma e a provavel.
    # Com `= False`, um corpo vazio por engano geraria um card na Operacao.
    enviado: bool


@app.post("/api/paineis/financeiro/chamado/{card_id}/termo-enviado")
def termo_enviado_pelo_painel(card_id: int, dados: TermoEnviadoPeloPainel,
                              usuario: dict = Depends(auth.get_usuario)):
    """🔵 02/12: *"No financeiro, depois de abrir a outra aba do FPSL para
    subir o termo, abrir na tela do Movizap uma caixa de dialogo que pergunta:
    'O termo foi enviado pelo painel?' SIM = move para coluna de finalizado /
    NAO = gera um card de nova solicitacao para o Operacional chamado 'Termo
    assinado'"*.

    🚨 **A ORDEM E INVERTIDA EM RELACAO AO CONTRATUAL, e e o pedido dele.**
    La (*"Ha termo para gerar OS?"*) a pergunta vem ANTES de abrir o FPSL, e o
    "Sim" abre a aba e grava no mesmo clique. Aqui a pergunta vem DEPOIS,
    porque ela e sobre o que a pessoa acabou de fazer la -- e por isso o gesto
    de abrir o FPSL nao escreve nada: abrir e navegar.

    ⚠️ **A PERMISSAO E A DA ABA DO CARD**, como as rotas vizinhas; que a aba
    seja do Financeiro quem confere e o `pipeline.termo_enviado`, porque e
    regra de negocio e nao de porta.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return pipeline.termo_enviado(card_id, dados.enviado,
                                  atendente_id=usuario.get("id"))


class TermoDoCard(BaseModel):
    # ⚠️ Nulo e legitimo: e como o operador LIMPA o campo.
    termo: str | None = None


@app.post("/api/paineis/operacao/chamado/{card_id}/termo")
def gravar_termo_do_card(card_id: int, dados: TermoDoCard,
                         usuario: dict = Depends(auth.get_usuario)):
    """O numero do termo que o operador poe a mao no card (🔵 dele, 25/11).

    🚨 A permissao e a da aba do PROPRIO card, como no `finalizar` e no
    `reabrir`: quem tem o Pos-venda nao mexe no card do Contratual.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return pipeline.gravar_termo(card_id, dados.termo,
                                 atendente_id=usuario.get("id"))


@app.post("/api/paineis/operacao/chamado/{card_id}/reabrir")
def reabrir_chamado(card_id: int,
                    usuario: dict = Depends(auth.get_usuario)):
    """Desfaz o arquivamento. ⚠️ A passagem NAO e apagada."""
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return pipeline.reabrir(card_id, atendente_id=usuario.get("id"))


@app.get("/api/paineis/operacao/chamado/{card_id}")
def ficha_do_chamado(card_id: int,
                     usuario: dict = Depends(auth.get_usuario)):
    """O card aberto de um chamado: as respostas do formulario, os recados e o
    historico de etapas.

    ⚠️ NAO HA ida ao ERP aqui -- e por isso que esta rota nao pode devolver
    502 por falha de terceiro, ao contrario da `/ficha` da OS.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    card = banco.um(
        """SELECT c.id, c.aba_id, c.etapa_id, c.solicitacao_id, c.cliente_id,
                  c.criado_em, c.desfecho, c.desfecho_em, c.titulo,
                  c.origem_card_id,
                  qa.nome AS desfecho_por_nome
             FROM pipeline_card c
             LEFT JOIN atendente qa ON qa.id = c.desfecho_por
            WHERE c.id = %s""", (card_id,))
    if not card:
        raise HTTPException(status_code=404, detail="Este chamado nao existe.")

    # 🔵 02/12, dele: *"negativo, abre dentro do card ou com o link, como
    # pedi"*. 🚨 O card *"Termo assinado"* nasce SEM solicitação
    # (`ux_pipeline_card_solicitacao` é UNIQUE), então ele não tinha respostas
    # nem anexos — a Operação só via o número do card de origem e tinha de
    # **abrir o outro card** para chegar ao PDF. Agora a ficha segue o ponteiro
    # e devolve as respostas e os anexos **neste** card.
    # ⚠️ E DIZ QUE SÃO DE OUTRO CARD (`de_outro_card`): mostrar as respostas do
    # Financeiro como se tivessem sido respondidas aqui seria a tela mentindo
    # sobre a procedência (`M12`).
    sid = card["solicitacao_id"]
    do_outro = None
    if not sid and card.get("origem_card_id"):
        do_outro = banco.um(
            """SELECT c.id, c.solicitacao_id, a.titulo AS aba_titulo
                 FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
                WHERE c.id = %s""", (card["origem_card_id"],))
        sid = (do_outro or {}).get("solicitacao_id")

    chamado = None
    if sid:
        d = formularios_mod.uma(sid)
        if d:
            chamado = {
                "solicitacao_id": sid,
                "formulario": d.get("formulario"),
                # 🚨 Os campos com ROTULO, nunca as chaves do Bitrix.
                "respostas": d.get("respostas") or [],
                "anexos": d.get("anexos") or [],
                "de_outro_card": ({"id": do_outro["id"],
                                   "aba_titulo": do_outro["aba_titulo"]}
                                  if do_outro else None),
            }
    return {
        "card": card,
        "chamado": chamado,
        "etapas": pipeline.etapas(card["aba_id"]),
        "observacoes": _recados_do_chamado(card["solicitacao_id"],
                                           eu=usuario.get("id")),
        "historico": pipeline.historico(card_id),
        # 🔵 02/12: o PAR DE PONTEIROS (migracao 124). Quem abre o card do
        # Financeiro ve que ele gerou o *"Termo assinado"*, e quem abre o
        # *"Termo assinado"* ve de onde ele veio.
        # 🚨 Sem isto o card gerado e um bilhete anonimo: *"Termo assinado"*
        # de qual contrato? As respostas e o PDF moram na solicitacao do card de
        # ORIGEM, porque `solicitacao_id` e UNIQUE e o card novo nao tem nenhuma.
        "par": pipeline.par_do_card(card_id),
        "desfechos": pipeline.DESFECHOS,
    }


def _recados_do_chamado(solicitacao_id: int | None,
                        eu: int | None = None) -> list:
    """Os recados de um chamado, com os anexos.

    ⚠️ Mesma forma do `_recados_com_anexos` da OS, e de proposito: a tela
    desenha as bolhas com o mesmo componente, entao o contrato tem de ser o
    mesmo. O que muda e a coluna que amarra -- `solicitacao_id` em vez de
    `numero_os`, pelo CHECK de dono duplo da migracao 092.
    """
    if not solicitacao_id:
        return []
    recados = passagem.observacoes_da_solicitacao(solicitacao_id, eu=eu)
    anexos = passagem.anexos_de([o["id"] for o in recados])
    for o in recados:
        o["anexos"] = anexos.get(o["id"], [])
    return passagem._esconder_apagados(recados, eu)


@app.post("/api/paineis/operacao/chamado/observacao")
def observar_chamado(dados: ObservacaoDoChamado,
                     usuario: dict = Depends(auth.get_usuario)):
    """Grava um recado no chamado.

    🚨 O CHECK `os_observacao_tem_um_dono` (migracao 092) e o que garante
    que o recado tem dono: OS **ou** chamado, nunca nenhum.
    """
    _exigir_aba(
        (pipeline.aba_da_solicitacao(dados.solicitacao_id) or {}).get(
            "codigo_tela"), usuario)
    texto = (dados.texto or "").strip()
    if not texto:
        raise HTTPException(status_code=422,
                            detail="Escreva a observacao antes de salvar.")
    if len(texto) > 4000:
        raise HTTPException(status_code=422,
                            detail="A observacao passa de 4000 caracteres.")
    linha = banco.um(
        """INSERT INTO os_observacao (solicitacao_id, texto, atendente_id)
           VALUES (%s, %s, %s) RETURNING id""",
        (dados.solicitacao_id, texto, usuario.get("id")))
    return {"id": linha["id"],
            "observacoes": _recados_do_chamado(dados.solicitacao_id,
                                               eu=usuario.get("id"))}


class CampoDaEtapa(BaseModel):
    numero_os: int = Field(..., ge=1)
    chave: str = Field(..., min_length=1, max_length=40)
    valor: str = Field(..., min_length=1, max_length=campo_etapa.TETO)


@app.post("/api/paineis/operacao/campo-da-etapa")
def gravar_campo_da_etapa(
        dados: CampoDaEtapa,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """O campo de texto da etapa: Rastreamento (677) e Devolução (15696).

    🔵 *"criar um campo de texto chamado 'Rastreamento' que é onde a operadora
    irá colocar o código de rastreamento"*.

    🚨 GRAVA SÓ AQUI, nunca no Harmonit: escrever na OS exigiria
    `SalvarOrdemServico` -- a OS inteira --, que é a armadilha do endereço.
    🚨 E GERA OBSERVAÇÃO (pedido dele no mesmo bloco), com o código e o autor.
    """
    novo = campo_etapa.gravar(dados.numero_os, dados.chave, dados.valor,
                              usuario.get("id"))
    # A tela redesenha as duas coisas de uma vez: o campo e a linha do tempo.
    return {"campo": novo,
            "campos_da_etapa": campo_etapa.atuais(dados.numero_os),
            "observacoes": _recados_com_anexos(dados.numero_os,
                                               eu=usuario.get("id"))}


@app.get("/api/paineis/operacao/campo-da-etapa/historico")
def historico_do_campo_da_etapa(
        numero_os: int = Query(..., ge=1),
        chave: str = Query(..., min_length=1, max_length=40),
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """Tudo o que já foi escrito naquela chave.

    ⚠️ Existe porque o código trocado PODE JÁ TER IDO para o cliente: saber o
    anterior é o que permite dizer "mandei o errado".
    """
    if chave not in campo_etapa.CAMPOS:
        raise HTTPException(status_code=404,
                            detail=f"O campo '{chave}' não existe.")
    return {"historico": campo_etapa.historico(numero_os, chave)}


@app.get("/api/paineis/operacao/ficha")
def ficha_do_card(numero_os: int = Query(..., ge=1),
                  usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """A OS ao vivo, para o card aberto — os quatro temas do mockup.

    🔵 Ele: *"onde estão os temas do card, após clicar?"*.

    ⚠️ UMA CHAMADA POR CARD ABERTO, e é o desenho: `descricao` e
    `solucaoTecnica` não estão no cache, então vêm do ERP. Pôr isso na montagem
    do quadro seriam 11 chamadas por abertura de tela.

    🚨 Falha da ponte vira **502 com a frase**, não ficha vazia: ficha vazia é
    indistinguível de OS sem dados.

    ⚠️ O CORPO SAIU DAQUI em 19/11 e virou `_ficha_da_os`: a mesma ficha passou
    a ser pedida pelo card de uma ABA (Financeiro, Pós-venda, Contratual), que
    tem OS mas não tem a `PNL_1.1`. Duas cópias da montagem divergiriam na
    primeira mudança.
    """
    return _ficha_da_os(numero_os, usuario)


def _ficha_da_os(numero_os: int, usuario: dict) -> dict:
    """A montagem da ficha, sem a porta.

    🚨 A PERMISSÃO NÃO MORA AQUI de propósito: quem chama é que sabe por qual
    porta a pessoa entrou -- `requer_tela("PNL_1.1")` na Operação, `_exigir_aba`
    no card de uma aba. Pôr uma regra fixa aqui recusaria uma das duas.
    """
    try:
        ficha = fpsl_ponte.ficha_da_os_da_tela(numero_os)
    except Exception as e:  # noqa: BLE001
        # 🚨 ESTA LINHA É A TAREFA 3.4, e ela existe porque a falta dela
        # custou uma investigação. Em 19/11 a ficha devolveu 502 quatro
        # vezes, todas na OS 17137, e **nenhuma deixou rastro**: o `except`
        # levantava o 502 direto. A frase chegava na tela do operador e
        # morria ali.
        #
        # ⚠️ E É O QUE DESTRAVA O A10 E O A16: as duas perguntam *"o valor
        # que o ERP mostra é um que NÓS escrevemos?"*, e responder exige
        # saber QUANDO a ponte falhou e COM QUÊ. `exc_info=True` de
        # propósito -- `str(e)` num erro de pool do Harmonit é linha
        # genérica, e o traço é o que separa timeout de pool esgotado e de
        # 500 do ERP.
        log.warning("ficha da OS %s nao veio do Harmonit: %s",
                    numero_os, e, exc_info=True)
        raise HTTPException(
            status_code=502,
            detail=f"não deu para ler a OS {numero_os} no Harmonit agora: {e}")

    # 🔵 "Dados do chamado": as respostas do formulário, quando a OS veio de um.
    # ⚠️ Nulo quando a OS é do ERP -- e a tela diz isso, em vez de caixa vazia.
    linha = banco.um(
        """SELECT s.id, s.valores, f.titulo AS formulario,
                  (SELECT count(*) FROM formulario_arquivo a
                    WHERE a.solicitacao_id = s.id) AS anexos
             FROM solicitacao_os x
             JOIN formulario_solicitacao s ON s.id = x.solicitacao_id
             JOIN formulario f ON f.id = s.formulario_id
            WHERE x.numero_ordem = %s
            LIMIT 1""", (numero_os,))
    if not linha:
        linha = banco.um(
            """SELECT s.id, s.valores, f.titulo AS formulario,
                      (SELECT count(*) FROM formulario_arquivo a
                        WHERE a.solicitacao_id = s.id) AS anexos
                 FROM formulario_solicitacao s
                 JOIN formulario f ON f.id = s.formulario_id
                WHERE s.numero_ordem = %s
                LIMIT 1""", (str(numero_os),))

    # 🔵 As observacoes do painel (Bloco F) vao na mesma leitura: o card aberto
    # ja faz uma ida ao ERP, e uma segunda chamada para ler o nosso proprio
    # banco seria ida por nada.
    # ⚠️ E a mesma funcao que a rota `/observacoes` usa -- duas leituras do
    # mesmo dado em dois lugares divergiriam na primeira mudanca.
    ficha["observacoes"] = _recados_com_anexos(numero_os,
                                               eu=usuario.get("id"))
    # 🔵 11/11: o campo de texto que a etapa pede (Rastreamento / Devolução).
    # ⚠️ VAI NA MESMA LEITURA, pelo mesmo motivo das observações: o card aberto
    # já faz uma ida ao ERP, e uma segunda chamada para ler o nosso banco seria
    # ida por nada.
    # 🚨 Vão OS VALORES de toda chave que a OS tenha (não só a da etapa atual):
    # o rastreio escrito na 677 é justamente o que alguém quer ler depois, na
    # 15747 (Aguardando recebimento), quando o cliente pergunta onde está.
    ficha["campos_da_etapa"] = campo_etapa.atuais(numero_os)
    ficha["campos"] = campo_etapa.CAMPOS
    ficha["prioridades"] = passagem.PRIORIDADES
    ficha["chamado"] = None
    if linha:
        d = formularios_mod.uma(linha["id"])
        ficha["chamado"] = {
            "solicitacao_id": linha["id"],
            "formulario": linha["formulario"],
            "anexos": linha["anexos"],
            # 🚨 Os campos com RÓTULO, não as chaves do Bitrix: a tela do painel
            # não pode mostrar `COMPANY_UF_CRM_1646332310941` a ninguém.
            "respostas": (d or {}).get("respostas") or [],
        }
    return ficha


class FichaDoTecnicoInput(BaseModel):
    """Os campos que o operador MARCOU no modal de comparação."""
    campos: list[str] = Field(default_factory=list, max_length=80)


def _solicitacao_do_card(card_id: int) -> int:
    """A solicitação de credenciamento daquele card, ou 404 com o motivo.

    🚨 O CARD É A PORTA, e não o id da solicitação: 🔵 *"via botão do card
    aberto"*. Quem está no painel tem o card na frente, não o número da
    solicitação -- e pedir o segundo faria a tela ter de adivinhar a ligação.
    """
    card = banco.um(
        "SELECT solicitacao_id FROM pipeline_card WHERE id = %s", (card_id,))
    if not card:
        raise HTTPException(status_code=404, detail="Este chamado nao existe.")
    if not card["solicitacao_id"]:
        raise HTTPException(
            status_code=400,
            detail="Este card nao veio de formulario, entao nao ha o que "
                   "enviar para a ficha do tecnico.")
    return int(card["solicitacao_id"])


@app.get("/api/paineis/operacao/chamado/{card_id}/ficha-do-tecnico")
def diff_da_ficha_do_tecnico(card_id: int,
                             usuario: dict = Depends(auth.get_usuario)):
    """O que o botao MUDARIA na ficha do tecnico. 🚨 NAO GRAVA NADA.

    🔵 04/12, dele: *"via botão do card aberto, um modal em tela pode rodar
    comparação no ato, se tiver em branco nada faz com o campo da ficha
    interna"* e *"se não tiver cadastrado ja para e avisa operador"*.

    🚨 `GET` PORQUE NAO ESCREVE, e a permissao e a da ABA onde o card vive --
    quem ve o card pode ver a comparacao. Quem GRAVA e a rota `POST` ao lado,
    atras da `TEC_1.2`.

    🚨 E E POR ISSO QUE A RESPOSTA TRAZ `pode_gravar`. Regua `M14` (porta
    trancada): quem tem a aba e NAO tem a `TEC_1.2` recebe a comparacao com o
    motivo escrito e o botao desabilitado, nunca um botao que estoura 403
    depois de a pessoa escolher os campos.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    d = tecnico_ficha.diff_da_solicitacao(_solicitacao_do_card(card_id))
    d["card_id"] = card_id
    d["pode_gravar"] = registro_telas.pode_acessar(usuario, "TEC_1.2")
    if not d["pode_gravar"]:
        d["motivo_sem_gravar"] = (
            "voce pode ver a comparacao, mas nao tem permissao para escrever "
            "na ficha do tecnico (TEC_1.2). Peca a quem credencia.")
    return d


@app.post("/api/paineis/operacao/chamado/{card_id}/ficha-do-tecnico")
def gravar_ficha_do_tecnico(
        card_id: int, dados: FichaDoTecnicoInput,
        usuario: dict = Depends(auth.requer_tela("TEC_1.2"))):
    """Grava SO os campos marcados, cada um com sua linha de historico.

    🔵 *"esse historico de dados do campo não deve ser perdido, deve ficar
    internalizado na VPS, em breve puxaremos ele para outro a fazer"*.

    🚨 `TEC_1.2`, A CHAVE DE ESCRITA DA FICHA, e nao a permissao da aba: esta
    rota escreve no cadastro do tecnico, inclusive preco de custo. Ter o painel
    da Operacao aberto nao e autorizacao para mexer em quanto a casa paga.

    🚨 UMA TRANSACAO SO para o valor e o historico -- ver
    `tecnico_ficha.aplicar_da_solicitacao`. Historico gravado depois pode
    faltar se o processo cair no meio, e ai o valor antigo some sem registro.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    return tecnico_ficha.aplicar_da_solicitacao(
        _solicitacao_do_card(card_id), dados.campos,
        atendente_id=usuario.get("id"))


@app.get("/api/tecnicos/{contato_id}/historico-da-ficha")
def historico_da_ficha_do_tecnico(
        contato_id: int,
        usuario: dict = Depends(auth.requer_tela("TEC_1.1"))):
    """O que ja mudou nesta ficha, do mais novo para o mais velho.

    🔵 *"em breve puxaremos ele para outro a fazer"* -- a leitura existe desde
    ja, com o rotulo resolvido, para quem vier puxar nao ter de conhecer os
    nomes de coluna nem o formato `preco:<id>`.
    """
    return {"historico": tecnico_ficha.historico_da_ficha(contato_id)}


@app.get("/api/paineis/operacao/chamado/{card_id}/os")
def ficha_da_os_do_card(card_id: int,
                        usuario: dict = Depends(auth.get_usuario)):
    """A OS no Harmonit, para o card ABERTO de uma aba de pipeline.

    🔵 19/11, dele: *"nos cards do financeiro, aba1, faltam trazer os dados das
    OS para os cards, no menu da direita do card aberto"* · *"igual os cards
    que são de OS do operacional"*.

    🚨 O NÚMERO DA OS SAI DO CARD, não da consulta. O card já sabe qual OS é
    (`pipeline_card.numero_os`), e aceitar um `numero_os` de fora deixaria
    qualquer um ler qualquer OS tendo acesso a uma aba qualquer.

    ⚠️ A PERMISSÃO É A DO CARD, pela mesma régua de 05/11 que fez o
    `_exigir_aba` existir: a aba do card manda, e não uma tela fixa.

    🚨 CARD SEM OS É 404 COM A FRASE, e não ficha vazia: o chamado de verdade
    não tem OS, e a tela precisa distinguir *"não tem"* de *"não li"*.
    """
    _exigir_aba((pipeline.aba_do_card(card_id) or {}).get("codigo_tela"),
                usuario)
    linha = banco.um("SELECT numero_os FROM pipeline_card WHERE id = %s",
                     (card_id,))
    if not linha:
        raise HTTPException(status_code=404, detail="Este card não existe.")
    numero = linha.get("numero_os")
    if not numero:
        raise HTTPException(status_code=404,
                            detail="Este card não tem OS no Harmonit.")
    return _ficha_da_os(int(numero), usuario)


@app.get("/api/paineis/operacao/passagens")
def passagens_do_painel(
        numero_os: int = Query(0, ge=0),
        dias: int = Query(7, ge=1, le=90),
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """O log das passagens — de uma OS, ou de todo mundo nos últimos N dias.

    🔵 *"deve ter o log de quem faz o que SEMPRE"*. ⚠️ Um log que ninguém
    consegue ler não cumpre o pedido, e é por isso que esta rota existe junto
    com a escrita, e não "depois".
    """
    if numero_os:
        return {"numero_os": numero_os,
                "passagens": passagem.historico(numero_os)}
    return {"dias": dias, "passagens": passagem.quem_mexeu(dias)}


@app.put("/api/paineis/operacao/desde")
def definir_desde_do_painel(
        dados: DataMatrizDoPainel,
        usuario: dict = Depends(auth.requer_tela("PNL_1.1"))):
    """A data matriz do painel da Operação.

    🔵 D9 dele, 29/10: *"a data inicial é somente do Owner"* e *"não vamos
    retroagir mais do que o dia que pedi"*.

    🚨 A PERMISSÃO DA TELA NÃO BASTA AQUI, e é o ponto desta rota: `PNL_1.1`
    abre o painel para a operação inteira, e mover a data matriz muda o que
    **todos** veem. Então a tela é de quem tem a aba e a data é do owner — a
    mesma régua do carimbo do nome (05/10).
    """
    if not usuario.get("owner"):
        raise HTTPException(
            status_code=403,
            detail="Só o owner muda a data inicial do painel.")
    return paineis_mod.definir_data_matriz(dados.desde)


# ---------------------------------------------------- formulários próprios
#
# 🔵 Etapa 1 (22/10): os formulários genéricos, em `forms.movisat.com.br`.
#
# 🚨 TRÊS ROTAS PÚBLICAS, E SÃO ESSAS TRÊS. O nginx do host público só deixa
# passar `/f/`, `/pub/assets/` e `/api/publico/` -- todo o resto responde 403
# lá. Aqui elas também não ganham `Depends(auth...)`: formulário aberto é
# aberto, e o que protege o resto do painel é a permissão de cada rota, não a
# obscuridade do caminho.
#
# ⚠️ POR QUE UM BUNDLE SEPARADO (`frontend/dist_publico`): o bundle do painel
# publica `sourcemap: true`. Uma rota pública dentro do SPA faria qualquer
# anônimo baixar o painel inteiro COM o código-fonte. A pergunta foi dele
# (*"qual a mais segura para os links que terão acesso externos"*) e esta é a
# resposta.


def _etapas_publicas(d: dict) -> list | None:
    """As etapas da página, com os campos no nome de ORIGEM.

    🚨 A TRADUÇÃO ACONTECE AQUI, e é o motivo desta função existir: as etapas
    são escritas no `carregar_formularios.py` citando o `nosso_nome`
    (`veiculo-e-placa-...`), porque é o único dos dois nomes que uma pessoa
    revisa. Mas `nosso_nome` NÃO SAI para a internet -- é nome interno --, e a
    tela casa campo por `nome`. Então o que vai no ar é o nome de origem.

    ⚠️ Campo citado que não existe mais já parou na carga
    (`formularios.gravar_definicao`); aqui ele é só ignorado, porque uma
    etapa a menos na tela é melhor que a página inteira em branco.
    """
    etapas = d.get("etapas")
    if not etapas:
        return None
    de_nosso = {c["nosso_nome"]: c["nome"] for c in d["campos"]}
    saida = []
    for etapa in etapas:
        nomes = [de_nosso[n] for n in (etapa.get("campos") or [])
                 if n in de_nosso]
        saida.append({"titulo": etapa.get("titulo") or "", "campos": nomes})
    return saida


def _publico_do_formulario(d: dict, ip: str | None) -> dict:
    """O que a página pública pode ver -- e nada além.

    🚨 `nosso_nome`, `bitrix_id`, `problema_id` e companhia NÃO SAEM DAQUI.
    São nomes internos e números de catálogo do Harmonit; quem preenche o
    formulário não tem o que fazer com eles, e o que não sai não vaza.
    """
    return {
        "slug": d["slug"], "titulo": d["titulo"], "botao": d["botao"],
        "descricao": d["descricao"],
        # 🚨 `formato` E `etapas` SAO APRESENTACAO, nao permissao nem regra:
        # dizem a tela como se desenhar. A validacao do envio nao olha para
        # eles -- um POST cru sem etapa nenhuma e conferido igual.
        "formato": d.get("formato") or "classico",
        "etapas": _etapas_publicas(d),
        # 🚨 ESTA LINHA É O ELO QUE FALTOU EM 23/11, e o defeito foi medido ao
        # vivo: a coluna existia, a carga a escrevia, o `definicao()` a
        # devolvia, a suíte estava verde -- e a internet recebia a chave
        # AUSENTE, porque este payload é montado campo por campo. Resultado:
        # `def.busca_cliente === true` falso em todos, e o botão *Buscar*
        # sumiu também dos 6 que devem tê-lo.
        #
        # ⚠️ `bool()` de propósito: a tela decide com `=== true`, e chave
        # ausente ou nula mentiria dizendo "não procura" num formulário que
        # procura. Aqui a resposta é sempre sim ou não, nunca silêncio.
        "busca_cliente": bool(d.get("busca_cliente")),
        "campos": [{"nome": c["nome"], "rotulo": c["rotulo"], "tipo": c["tipo"],
                    "obrigatorio": c["obrigatorio"], "multiplo": c["multiplo"],
                    "visivel": c["visivel"], "opcoes": c["opcoes"],
                    "ajuda": c["ajuda"], "validacao": c.get("validacao"),
                    "fantasma": c.get("fantasma"), "linhas": c.get("linhas"),
                    "fonte": c.get("fonte")}
                   for c in d["campos"]],
        "regras": [{"lista": r["lista"]} for r in d["regras"]],
        "abertura": formularios_mod.abertura(),
        "desafio": (formularios_mod.novo_desafio()
                    if formularios_mod.exige_desafio(ip) else None),
    }


def _definicao_publica(slug: str) -> dict:
    """A definição que a INTERNET pode ver. 🔵 27/11.

    🚨 **A RECUSA DO FORMULÁRIO INTERNO É A MESMA DE SLUG INEXISTENTE**, e é de
    propósito: recusa diferente conta de fora que o formulário existe. Quem
    varresse `/f/<palpite>` separaria *"não existe"* de *"existe e é interno"*
    só pela resposta.

    ⚠️ As duas rotas públicas passam por aqui para a frase ter **um** dono. Até
    27/11 ela estava escrita duas vezes, e eu mesmo citei no plano a frase da
    rota de CONVITE (*"Este formulário não está publicado agora."*) achando que
    era desta -- texto repetido é texto que diverge.
    """
    try:
        d = formularios_mod.definicao(slug)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    if d.get("interno"):
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    return d


@app.get("/api/publico/formulario/{slug}")
def formulario_publico(slug: str, request: Request):
    return _publico_do_formulario(_definicao_publica(slug),
                                  ratelimit.ip_do_cliente(request))


@app.post("/api/publico/formulario/{slug}/cliente")
def cliente_do_formulario_publico(slug: str, request: Request,
                                  documento: str = Form(...),
                                  abertura: str = Form("")):
    """O botão *Buscar* do CNPJ. 🔵 Pedido dele, 29/10.

    🚨 Devolve `{achou, nome, varios}` e NADA ALÉM -- ver
    `formularios.cliente_por_documento`, que explica por que não chama o
    Harmonit e por que tem teto por hora.

    ⚠️ Exige o carimbo de abertura da página, como o envio: quem chama por fora
    da nossa página é exatamente quem não queremos consultando a base.
    """
    ip = ratelimit.ip_do_cliente(request)
    try:
        formularios_mod.definicao(slug)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    formularios_mod.conferir_abertura(abertura)
    return formularios_mod.cliente_por_documento(documento, ip=ip)


@app.post("/api/publico/formulario/{slug}/placa")
def conferir_placa_publica(slug: str, request: Request,
                           placa: str = Form(...),
                           abertura: str = Form("")):
    """Esta placa está ativa na WESO? 🔵 Regra dele, 29/10.

    Existe para a tela poder AVISAR na hora, em vez de deixar a pessoa
    preencher tudo e tomar a recusa no envio. ⚠️ A recusa de verdade continua
    sendo no POST do formulário -- aqui é só a mensagem.

    🚨 Devolve `{ativa, apelido}` e nada mais: não diz de quem é a placa. Dizer
    o cliente aqui faria desta rota um jeito de descobrir o dono de qualquer
    placa.
    """
    ip = ratelimit.ip_do_cliente(request)
    try:
        formularios_mod.definicao(slug)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    formularios_mod.conferir_abertura(abertura)
    if formularios_mod.passou_do_teto_de_buscas(ip):
        raise operacao.DadoInvalido("Muitas consultas seguidas. Tente mais tarde.")
    try:
        achado = (fpsl_ponte.conferir_placas([placa]) or {}).get(placa) or {}
    except Exception as e:  # noqa: BLE001
        log.warning("conferir placa %r: %s", placa, e)
        # ⚠️ "Não deu para conferir" NÃO é "inativa": a tela diz isso, e o
        # envio segue permitido (marcado).
        return {"conferiu": False}
    return {"conferiu": True, "ativa": bool(achado.get("ativa")),
            "apelido": achado.get("apelido")}


@app.get("/api/publico/desafio")
def desafio_publico():
    """Outra conta de somar, para quem errou a primeira."""
    return formularios_mod.novo_desafio()


@app.get("/api/publico/convite/{bilhete}")
def convite_publico(bilhete: str):
    """Os valores sugeridos daquele convite. 🔵 Pedido dele, 11/11:
    formularios *"pre-preenchidos quando abertos pelo botao dentro do chat"*.

    🚨 **E O UNICO JEITO DE O DADO DO CLIENTE CHEGAR A PAGINA**, e e de
    proposito: o que viaja na URL e um bilhete opaco. CNPJ e telefone na query
    string entrariam no `access.log`, no historico do navegador e em qualquer
    repasse do link -- ver a `migracoes/107_convite_de_formulario.sql`.

    ⚠️ **Nao exige o carimbo de abertura**, ao contrario das rotas de CNPJ e
    de placa: esta rode roda ANTES de a pagina ter carimbo, porque e ela que
    enche os campos na primeira pintura.

    ⚠️ **Bilhete que nao existe, vencido, ou de formulario desligado devolvem
    404 com a MESMA frase.** Distinguir contaria de fora quais convites
    existiram.
    """
    c = formularios_mod.convite(bilhete)
    if not c:
        raise HTTPException(status_code=404,
                            detail="Este link não vale mais.")
    return c


@app.post("/api/publico/formulario/{slug}", status_code=201)
async def enviar_formulario_publico(
        slug: str, request: Request,
        valores: str = Form("{}"),
        abertura: str = Form(""),
        isca: str = Form(""),
        convite: str = Form(""),
        desafio_token: str = Form(""),
        desafio_resposta: str = Form(""),
        duplicado: str = Form(""),
        campos: list[str] = Form(default=[]),
        arquivos: list[UploadFile] = File(default=[])):
    """O envio. 🚨 A VALIDAÇÃO É AQUI, e é o ponto do módulo inteiro.

    Medido em 22/10: o Bitrix aceitou `values=[]` vazio e criou o registro
    15620. Lá a validação toda era no navegador -- e navegador é do cliente.
    """
    # ⚠️ Import local, como em `/api/ligacoes/agente/enviar`: `json` não está
    # no topo deste arquivo, e as duas rotas que leem JSON de dentro de um
    # multipart o importam aqui. Pôr no topo agora seria mudar o arquivo além
    # do necessário; seguir o que já existe é o barato.
    import json

    ip = ratelimit.ip_do_cliente(request)
    # 🚨 A PORTA DE ESCRITA TAMBÉM, e é a que importa: um GET recusado com o
    # POST aberto deixaria a trava do `interno` valendo nada.
    d = _definicao_publica(slug)

    # 🚨 A ISCA RECUSA EM SILÊNCIO, e responde o mesmo "recebemos" de sempre:
    # robô que toma erro aprende a tentar de outro jeito. Nada é gravado.
    if (isca or "").strip():
        log.info("formulario %s: isca preenchida, envio descartado (ip %s)", slug, ip)
        return {"ok": True, "mensagem": "Recebemos sua solicitação. "
                                        "Em breve entraremos em contato."}

    formularios_mod.conferir_abertura(abertura)
    if formularios_mod.exige_desafio(ip):
        formularios_mod.conferir_desafio(desafio_token, desafio_resposta)

    try:
        enviados = json.loads(valores or "{}")
    except ValueError:
        raise operacao.DadoInvalido("Não entendi os dados enviados.")
    if not isinstance(enviados, dict):
        raise operacao.DadoInvalido("Não entendi os dados enviados.")

    # 🆕 10/12 (resposta 6 dele): OS já pedida no formulário de PAGAMENTO dos
    # técnicos -> 409 com a lista ANTES de gravar anexo (nada fica órfão no
    # disco). Os outros 14 formulários nunca entram (`conferir_envio` -> None).
    from . import pagamento_tecnicos
    aviso_de_duplicado = pagamento_tecnicos.conferir_envio(slug, enviados, duplicado)
    if aviso_de_duplicado:
        return JSONResponse(status_code=409, content=aviso_de_duplicado)

    # ⚠️ Os anexos chegam em duas listas paralelas (`campos` e `arquivos`),
    # porque multipart com nome de campo dinâmico não dá para declarar. O
    # servidor confere o par, e só aceita campo que EXISTE e é do tipo file.
    de_arquivo = {c["nome"] for c in d["campos"] if c["tipo"] == "file"}
    guardados: list[dict] = []
    por_campo: dict = {}
    total = 0
    for i, enviado in enumerate(arquivos or []):
        campo = campos[i] if i < len(campos) else ""
        if campo not in de_arquivo:
            raise operacao.DadoInvalido("Anexo em campo que não aceita arquivo.")
        dados = await enviado.read()
        total += len(dados)
        if total > formularios_mod.TETO_ENVIO:
            raise operacao.DadoInvalido(
                f"Os anexos somam mais de "
                f"{formularios_mod.TETO_ENVIO // (1024 * 1024)} MB.")
        guardado = formularios_mod.guardar_arquivo(enviado.filename or "arquivo", dados)
        guardado["campo"] = campo
        guardado["mime"] = enviado.content_type
        guardados.append(guardado)
        por_campo.setdefault(campo, []).append(guardado)

    limpo = formularios_mod.validar(d, enviados, por_campo)
    # 🔵 A REGRA DELE (29/10): chamado só para placa ativa na WESO. ⚠️ Depois do
    # `validar`, porque conferir placa de um envio que já seria recusado por
    # outro motivo é ida à ponte por nada.
    conferidas = formularios_mod.conferir_regra_da_placa(d, limpo)
    r = formularios_mod.registrar(d, limpo, guardados, ip=ip,
                                  placas_conferidas=conferidas)
    try:
        pagamento_tecnicos.depois_do_envio(slug, r["id"], enviados, duplicado)
    except Exception:  # noqa: BLE001 -- o pedido já foi gravado; o painel marca o duplicado
        log.exception("formulario %s: não substituí o pedido anterior", slug)
    formularios_mod.registrar_envio(ip)
    # 🔵 11/11: se este envio veio de um convite, o convite fica marcado.
    # ⚠️ NAO invalida o convite nem apaga nada: o rastro de quem convidou quem
    # e o que explica, depois, de onde saiu a solicitacao. E a propria funcao
    # engole o proprio erro -- marca de rastro que quebra o envio seria pior
    # que marca que falta.
    formularios_mod.marcar_convite_usado(convite, r["id"])

    # 🔵 05/11, DECISAO DELE: o envio NAO ABRE MAIS OS. A D4 de 29/10
    # (*"todo chamado de suporte abrira uma OS"*) foi invertida por ele no
    # mesmo dia em que pediu a coluna: *"O chamado e o cliente dizendo algo,
    # como: 'rastreador parou de pegar'. O chamado e para analisar e decidir
    # se realmente sera aberta OS."* O que nasce aqui e um CARD na coluna
    # `Chamados`, e a OS passa a ser gesto de gente, pelo botao Operacao.
    #
    # 🚨 A MAQUINARIA DE ABRIR OS CONTINUA VIVA E TESTADA (`chamado_os`, 27
    # travas): o que saiu foi a CHAMADA automatica. Tirar o `suporte` do
    # `PROBLEMA_POR_FORMULARIO` derrubaria ~23 dessas travas e levaria junto
    # o que o botao Operacao vai precisar.
    #
    # 🚨 A ORDEM E DELIBERADA E O CHAMADO VEM PRIMEIRO: o `registrar` acima
    # ja gravou, e so entao o card e criado. O pior caso vira 'o chamado esta
    # no banco e nao aparece na coluna' -- e nunca 'o cliente leu recebemos e
    # nada foi gravado'.
    #
    # 🚨 E NUNCA DERRUBA O ENVIO: o cliente do outro lado ja leu que foi
    # recebido, entao um erro meu aqui nao pode virar HTTP 500 num chamado
    # que esta no banco.
    try:
        # 🚨 O PORTAO AGORA E A ETAPA DE DESTINO DO FORMULARIO (migracao 106),
        # e nao mais o `PROBLEMA_POR_FORMULARIO`.
        #
        # 🔵 Dele, 11/11: *"fiz teste com form de aditivo e não abriu card no
        # contratual como foi pedido"*. 📏 Medido: o envio de aditivo dele
        # gerou a solicitacao 3437 e **nenhum card**, porque o portao exigia
        # estar no mapa de PROBLEMA do Harmonit -- que tem um slug so
        # (`suporte`). E card nao precisa de OS: a coluna `Chamados` existe
        # desde 29/10 para card SEM OS.
        #
        # 🚨 SAO DUAS COISAS DIFERENTES, e misturadas era o defeito:
        #   · abrir OS no Harmonit  -> `PROBLEMA_POR_FORMULARIO` (segue igual)
        #   · abrir CARD numa fila  -> `formulario.etapa_destino_id` (isto)
        #
        # ⚠️ Formulario SEM destino nao cria card, e isso e decisao dele por
        # formulario: o Contato e o `IDEIAS` nao tem fila.
        # 🚨 `formularios_mod`, E NAO `formularios`: neste arquivo o modulo entra com
        # outro NOME. O `try` que protege o envio ENGOLIU o NameError, entao a
        # rota respondia **201** e o card **nao nascia** -- o mesmo
        # silencio que o `try` existe para causar de proposito, agora
        # escondendo um erro meu em vez de um erro do banco.
        # ⚠️ QUEM ACHOU FOI A SUITE, nao a tela: na tela isso e um card
        # que simplesmente falta, e ninguem sabe que deveria estar la.
        destino = formularios_mod.etapa_de_destino(d["slug"])
        if destino:
            pipeline.criar(destino["aba_id"], destino["id"],
                           solicitacao_id=r["id"],
                           cliente_id=chamado_os.cliente_do_chamado(d, limpo),
                           atendente_id=None)
    except Exception:  # noqa: BLE001 -- ver a advertência acima
        log.exception("chamado %s gravado e o card da coluna estourou",
                      r["id"])

    return {"ok": True, "id": r["id"], "mensagem": r["mensagem"]}


# ---- o caminho INTERNO do formulário (27/11) ----
#
# 🔵 Dele, 27/11: o painel de Compras *"sera somente interno"*, e o envio
# *"talvez um botao de acao no chat interno? para forms internos igual no chat
# com clientes"*.
#
# 🚨 POR QUE DUAS ROTAS NOVAS, E NÃO UM PARÂMETRO NA PÚBLICA. A pública é
# protegida por isca, token de abertura, desafio e rate-limit -- e por NADA que
# exija login. Um painel "somente interno" alimentado por ela seria interno só
# por não ser divulgado, e `M7` diz que trava mede uso, não palavra.
#
# ⚠️ O que estas duas fazem DIFERENTE da pública, e só isso: exigem a tela
# `ATD_6.1`; dispensam isca, abertura e desafio (há login); aceitam **só**
# formulário `interno`; injetam o solicitante; e dão autoria ao card. A cadeia
# de gravação é a MESMA, na mesma ordem.


@app.get("/api/interno/formularios")
def formularios_internos(usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """A lista do botão **Solicitar** do chat interno.

    ⚠️ `ATD_6.1` e não `FRM_1.1`: a tela dos formulários é `owner`, e pedir
    compra não é tarefa de owner. Pendurar esta lista na permissão da `FRM_1.1`
    seria a porta trancada de sempre -- tela certa, permissão de outro.
    """
    return formularios_mod.internos()


@app.get("/api/interno/formulario/{slug}")
def definicao_do_formulario_interno(
        slug: str, usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """A definição que o modal do chat interno desenha.

    🚨 **NÃO SERVE `/api/formularios/{slug}/definicao`**, que já existe: aquela
    pede `FRM_1.1`, que é **owner**. Quem pede compra não é owner, e pendurar
    o modal naquela rota seria a porta trancada de sempre -- tela certa,
    permissão de outro ([[feedback_permissao_esconde_tela_nova]]).

    ⚠️ E ela recusa formulário que não é `interno` com a mesma frase das
    outras: esta porta é a do caminho interno, inteira, e não meio caminho.
    """
    try:
        d = formularios_mod.definicao(slug)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    if not d.get("interno"):
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    # ⚠️ A MESMA FORMA DA PÁGINA PÚBLICA, menos a `abertura` e o `desafio`:
    # aqui há login, e os dois existem para separar gente de robô anônimo.
    # 🚨 E **sem** o `id` do formulário nem o `bitrix_id`: quem tem o chat
    # interno não precisa deles, e campo a mais é campo a mais exposto.
    return {
        "slug": d["slug"], "titulo": d["titulo"], "setor": d["setor"],
        "botao": d["botao"], "descricao": d["descricao"],
        "formato": d["formato"], "etapas": d["etapas"],
        "busca_cliente": d["busca_cliente"],
        "campos": [{"nome": c["nome"], "rotulo": c["rotulo"], "tipo": c["tipo"],
                    "obrigatorio": c["obrigatorio"], "multiplo": c["multiplo"],
                    "visivel": c["visivel"], "opcoes": c["opcoes"],
                    "ajuda": c["ajuda"], "validacao": c.get("validacao"),
                    "fantasma": c.get("fantasma"), "linhas": c.get("linhas"),
                    "fonte": c.get("fonte")}
                   for c in d["campos"]],
        "regras": [{"lista": r["lista"]} for r in d["regras"]],
        # 🚨 O SOLICITANTE VEM DAQUI, JÁ PREENCHIDO, e a tela o mostra
        # TRAVADO. ⚠️ Mas quem manda é a rota de envio, que o injeta de novo a
        # partir da sessão: este campo é conveniência da tela, nunca a fonte.
        "solicitante": usuario["nome"],
    }


@app.post("/api/interno/formulario/{slug}", status_code=201)
async def enviar_formulario_interno(
        slug: str,
        valores: str = Form("{}"),
        campos: list[str] = Form(default=[]),
        arquivos: list[UploadFile] = File(default=[]),
        usuario: dict = Depends(auth.requer_tela("ATD_6.1"))):
    """O envio autenticado. A validação continua sendo a do SERVIDOR.

    🚨 Login diz QUEM, não diz que o dado presta. Em 22/10 o Bitrix aceitou
    `values=[]` e criou o registro 15620 porque lá a validação toda era no
    navegador -- e navegador é do cliente, logado ou não.
    """
    import json

    try:
        d = formularios_mod.definicao(slug)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    # 🚨 A PORTA INTERNA SERVE SÓ FORMULÁRIO INTERNO, e não é simetria
    # decorativa: sem esta recusa, quem tem o chat interno enviaria por aqui um
    # formulário de CLIENTE -- sem isca, sem desafio, sem rate-limit, e com o
    # nome dele injetado no lugar do nome do cliente.
    if not d.get("interno"):
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")

    try:
        enviados = json.loads(valores or "{}")
    except ValueError:
        raise operacao.DadoInvalido("Não entendi os dados enviados.")
    if not isinstance(enviados, dict):
        raise operacao.DadoInvalido("Não entendi os dados enviados.")

    # 🚨 O SOLICITANTE É INJETADO AQUI, DEPOIS DE LER O ENVIO E ANTES DO
    # `validar` -- e sobrescreve o que o navegador mandou.
    #
    # `CONTACT_NAME` é o TÍTULO do card fechado (`paineis._nome_do_chamado` lê
    # só `COMPANY_TITLE` e `CONTACT_NAME`). Se a rota confiasse na tela,
    # bastaria abrir o inspetor para registrar outra pessoa como quem pediu a
    # compra, e o card mostraria o nome dela.
    #
    # ⚠️ Só quando o formulário TEM esse campo: pôr chave que a definição não
    # conhece faria o `validar` descartá-la e gravaria nada -- mas um dia pode
    # existir formulário interno sem solicitante, e a rota não tem de supor.
    if any(c["nome"] == "CONTACT_NAME" for c in d["campos"]):
        enviados["CONTACT_NAME"] = usuario["nome"]

    de_arquivo = {c["nome"] for c in d["campos"] if c["tipo"] == "file"}
    guardados: list[dict] = []
    por_campo: dict = {}
    total = 0
    for i, enviado in enumerate(arquivos or []):
        campo = campos[i] if i < len(campos) else ""
        if campo not in de_arquivo:
            raise operacao.DadoInvalido("Anexo em campo que não aceita arquivo.")
        dados = await enviado.read()
        total += len(dados)
        if total > formularios_mod.TETO_ENVIO:
            raise operacao.DadoInvalido(
                f"Os anexos somam mais de "
                f"{formularios_mod.TETO_ENVIO // (1024 * 1024)} MB.")
        guardado = formularios_mod.guardar_arquivo(
            enviado.filename or "arquivo", dados)
        guardado["campo"] = campo
        guardado["mime"] = enviado.content_type
        guardados.append(guardado)
        por_campo.setdefault(campo, []).append(guardado)

    limpo = formularios_mod.validar(d, enviados, por_campo)
    r = formularios_mod.registrar(d, limpo, guardados, ip=None)

    # 🚨 A MESMA ORDEM DELIBERADA DA ROTA PÚBLICA: gravar primeiro, card
    # depois, e o card NUNCA derruba o envio. O pior caso vira *"está no banco
    # e não aparece na coluna"*, e nunca *"leu recebemos e nada foi gravado"*.
    card = None
    try:
        destino = formularios_mod.etapa_de_destino(d["slug"])
        if destino:
            # ⚠️ `cliente_id=None`: Compras não tem cliente, tem solicitante.
            # ⚠️ E `atendente_id` É QUEM CLICOU -- a rota pública manda `None`
            # porque não há quem. É em `pipeline_card.criado_por` que essa
            # autoria mora; `formulario_solicitacao` não tem coluna de autor
            # (medido em 27/11), e inventar uma guardaria o mesmo fato 2x.
            card = pipeline.criar(destino["aba_id"], destino["id"],
                                  solicitacao_id=r["id"],
                                  cliente_id=None,
                                  atendente_id=usuario["id"])
    except Exception:  # noqa: BLE001 -- ver a advertência acima
        log.exception("solicitacao interna %s gravada e o card estourou",
                      r["id"])

    # ⚠️ Devolve QUAL CARD NASCEU E EM QUE PAINEL: o modal diz isso à pessoa,
    # senão ela envia e não tem como saber se a sugestão chegou a algum lugar.
    return {"ok": True, "id": r["id"], "mensagem": r["mensagem"],
            "card_id": (card or {}).get("id"),
            "painel": d.get("painel")}


# ---- o painel (FRM_1.1) ----

@app.get("/api/formularios")
def listar_formularios(usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    return formularios_mod.lista_para_o_painel()


@app.get("/api/formularios/{slug}/definicao")
def definicao_do_formulario(slug: str,
                            usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    """A definição inteira, inclusive de formulário DESLIGADO -- é por aqui que
    ele confere o que vai publicar antes de ligar."""
    try:
        return formularios_mod.definicao(slug, so_ativo=False)
    except formularios_mod.FormularioNaoExiste:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")


class FormularioAtivo(BaseModel):
    ativo: bool


@app.put("/api/formularios/{codigo}/ativo")
def ligar_formulario(codigo: str, dados: FormularioAtivo,
                     usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    """🚨 SÓ O OWNER PUBLICA. Ligar um formulário é abrir uma porta para a
    internet, e a lista de quem pode fazer isso é de um."""
    _so_owner(usuario)
    linha = banco.um(
        """UPDATE formulario SET ativo = %s, atualizado_em = now()
            WHERE codigo = %s RETURNING codigo, slug, ativo""",
        (dados.ativo, codigo.upper()))
    if not linha:
        raise HTTPException(status_code=404, detail="Formulário não encontrado.")
    log.info("formulario %s %s por %s", linha["codigo"],
             "ligado" if linha["ativo"] else "desligado", usuario.get("login"))
    return linha


@app.get("/api/solicitacoes")
def listar_solicitacoes(formulario: str | None = None, estado: str | None = None,
                        antes_de: int | None = None, limite: int = 50,
                        usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    return formularios_mod.listar_solicitacoes(slug=formulario, estado=estado,
                                               limite=limite, antes_de=antes_de)


@app.get("/api/solicitacoes/{solicitacao_id}")
def ver_solicitacao(solicitacao_id: int,
                    usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    r = formularios_mod.uma(solicitacao_id)
    if not r:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return r


class EstadoDaSolicitacao(BaseModel):
    estado: str


@app.put("/api/solicitacoes/{solicitacao_id}/estado")
def mudar_estado_da_solicitacao(solicitacao_id: int, dados: EstadoDaSolicitacao,
                                usuario: dict = Depends(auth.requer_tela("FRM_1.1"))):
    return formularios_mod.definir_estado(solicitacao_id, dados.estado,
                                          _atendente_do_usuario(usuario))


@app.get("/api/solicitacoes/{solicitacao_id}/arquivo/{arquivo_id}")
def baixar_anexo_da_solicitacao(solicitacao_id: int, arquivo_id: int,
                                usuario: dict = Depends(auth.get_usuario)):
    """🚨 O HOST PÚBLICO NUNCA SERVE ANEXO -- quem envia é a internet, quem lê
    é a casa. E o caminho vem do BANCO, nunca da URL.

    🔵 27/11, ele: *"quem vê usa tudo"*. Até hoje esta rota exigia `FRM_1.1`,
    que é **owner** -- então mostrar o anexo no card daria 403 a quem tem o
    painel, a porta trancada de sempre: tela certa, permissão de outro.

    🚨 **DUAS PORTAS, E NENHUMA FECHOU.** Vale `FRM_1.1` (quem já entrava
    continua entrando) **ou** a tela da aba do card daquela solicitação.
    ⚠️ Solicitação que nunca virou card não tem aba: aí a única porta continua
    sendo a `FRM_1.1`, e "não achei aba" **não** vira "deixa passar".
    """
    if not registro_telas.pode_acessar(usuario, "FRM_1.1"):
        # 🔵 02/12: a lista cresceu para incluir a aba de todo card GERADO a
        # partir do card desta solicitação (`origem_card_id`). 🚨 Sem isto, o
        # card *"Termo assinado"* mostraria o anexo e o download daria **403**
        # para quem tem a Operação -- tela certa, permissão de outro.
        # ⚠️ Lista vazia continua sendo 403: *"não achei aba"* nunca vira
        # *"deixa passar"*.
        alcancam = pipeline.abas_que_alcancam_solicitacao(solicitacao_id)
        if not any(registro_telas.pode_acessar(usuario, c) for c in alcancam):
            raise HTTPException(
                status_code=403, detail="Sem permissão para este card.")
    r = formularios_mod.arquivo(solicitacao_id, arquivo_id)
    if not r:
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    caminho = pathlib.Path(r["caminho"])
    if not caminho.is_file():
        raise HTTPException(status_code=410, detail="O arquivo não está mais no disco.")
    # 🔵 02/12: *"link para baixar"* -- e PDF e imagem ABREM em vez de
    # baixar. 📏 Medido nos 21 anexos de producao: **todos** sao PDF ou
    # imagem, entao esta linha e o comportamento de 100% dos casos reais, e nao
    # um refinamento teorico. ⚠️ O resto (`.xlsx`, `.docx`, `.csv`) continua
    # baixando: abrir planilha no navegador nao abre nada.
    #
    # 🚨 O `mime` VEM DO BANCO E O CLIENTE O DECLAROU, entao ele nao decide
    # abrir: a lista de tipos que abrem e escrita aqui. Deixar o `content-type`
    # de quem envia escolher "inline" seria deixar a internet pedir para o
    # navegador executar o que ela mandou.
    tipo = (r["mime"] or "").lower()
    abre = tipo == "application/pdf" or tipo in (
        "image/png", "image/jpeg", "image/gif", "image/webp")
    # 🚨 09/12: NOME COM ACENTO QUEBRAVA O CABEÇALHO. Cabeçalho HTTP é
    # latin-1/ASCII; o "ã" de um PDF real ia cru e o cliente não decodificava
    # (o `teste_anexo_do_formulario_no_card` pegou com o anexo mais novo da
    # produção). Agora vai o nome ASCII de reserva em `filename` e o nome
    # verdadeiro em `filename*` (RFC 6266/5987), que todo navegador atual lê.
    import unicodedata
    from urllib.parse import quote
    nome = (r["nome_original"] or "anexo").replace('"', "")
    reserva = "".join(
        c for c in unicodedata.normalize("NFKD", nome).encode("ascii", "ignore")
        .decode("ascii") if 32 <= ord(c) < 127 and c not in '"\\') or "anexo"
    return FileResponse(
        caminho, media_type=r["mime"] or "application/octet-stream",
        headers={"content-disposition": "%s; filename=\"%s\"; filename*=UTF-8''%s" % (
            "inline" if abre else "attachment", reserva, quote(nome, safe=""))})


class DesafioSempre(BaseModel):
    ligado: bool


@app.get("/api/config/formulario-desafio")
def ver_desafio_do_formulario(usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    return {"desafio_sempre": formularios_mod.desafio_sempre()}


@app.put("/api/config/formulario-desafio")
def definir_desafio_do_formulario(dados: DesafioSempre,
                                  usuario: dict = Depends(auth.requer_tela("CFG_7.1"))):
    """⚠️ Interruptor do SISTEMA, por isso em `/config › Geral` -- e nasce
    desligado. Ligado, a conta de somar aparece em TODO envio; desligado, só
    depois de 5 envios do mesmo IP na hora."""
    return formularios_mod.definir_desafio_sempre(dados.ligado)


# ============================================================================
# SERVIÇO DOS TÉCNICOS — a aba 2 do Financeiro (PNL_1.6), 18/11
# ============================================================================
# 🔵 *"Nova aba2 no painel do Financeiro Movizap: 'Serviço dos técnicos'"*, com
# as cinco colunas do pagamento de técnico — da varredura automática até o
# arquivo do Procfy.
#
# 🔵 *"É possível fazer tudo no FPSL com as rotas e etc, mas o painel é aqui."*
# Os dados e os gestos moram no FPSL (3 tabelas + 12 rotas de ponte); daqui
# saem as chamadas, o orçamento e a tela.
#
# 🚨 **ANTES DO BLOCO DO FRONTEND DE PROPÓSITO.** O `spa` lá embaixo é um
# `@app.get("/{caminho:path}")`, e o FastAPI casa na ORDEM de registro: rota
# declarada depois dele nunca seria alcançada por GET.
#
# 🚨 A PERMISSÃO É A DA TELA, como no painel da Operação: quem alcança a
# `PNL_1.6` opera. ⚠️ E ela nasce **só owner** — esta tela move dinheiro e gera
# o arquivo que vai ao Procfy.
#
# 🚨 NENHUMA DESTAS ROTAS TOCA O HARMONIT: elas falam com a ponte do FPSL, que
# lê o cache de OS. O ERP esgota o pool todo dia.


class ArtefatosMarcados(BaseModel):
    artefatos: list[int]


class ArtefatoDevolvido(BaseModel):
    artefato_id: int = Field(..., ge=1)
    # ⚠️ Pequeno de propósito: 🔵 *"abrindo um campo de justificativa com campo
    # de texto pequeno"*. 🚨 E obrigatório — laranja sem motivo é cor sem
    # informação.
    justificativa: str = Field(..., min_length=1, max_length=400)


class LoteDevolvido(BaseModel):
    lote_id: int = Field(..., ge=1)
    # ⚠️ Obrigatória, igual à de um item: a mesma frase vai em todos os itens,
    # e é ela que o card da coluna 1 mostra em laranja.
    justificativa: str = Field(..., min_length=1, max_length=400)


class ComprovanteDoArtefato(BaseModel):
    artefato_id: int = Field(..., ge=1)
    arquivo: str | None = None
    valor: float | None = None
    dispensa: str | None = Field(default=None, max_length=400)


class DataInicialDaAba2(BaseModel):
    # 🔵 D6 dele, 23/11: *"use 16/11/2026 de inicio para o financeiro, não mexa
    # na data do OP"*.
    desde: str = Field(..., min_length=10, max_length=10)


@app.put("/api/paineis/servico-dos-tecnicos/desde")
def definir_desde_da_aba2(
        dados: DataInicialDaAba2,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """A data inicial da aba 2 do Financeiro. 🔵 D6 e D7 dele, 23/11.

    🚨 A PERMISSÃO DA TELA NÃO BASTA AQUI, e é o ponto desta rota: a `PNL_1.6`
    está concedida a três pessoas (Aline, Erika e Karla, desde 19/11), e mover
    a data muda o que **todas** veem -- e também o que a varredura da madrugada
    cria. Então a tela é de quem tem a aba e a data é do owner, a mesma régua
    da data matriz da Operação (`/api/paineis/operacao/desde`).

    ⚠️ **CHAVE PRÓPRIA, do outro lado.** A data vive no `config` do FPSL, não
    neste Postgres: quem precisa dela primeiro é a varredura, que roda lá. E
    ele foi explícito em não mexer na data da Operação -- compartilhar a chave
    faria mover uma mover a outra.
    """
    if not usuario.get("owner"):
        raise HTTPException(
            status_code=403,
            detail="Só o owner muda a data inicial desta aba.")
    return fpsl_ponte._pagamento("/desde", {"desde": dados.desde,
                                            "por": usuario.get("nome")})


@app.post("/api/paineis/servico-dos-tecnicos/varrer")
def varrer_servicos(usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """A varredura à mão. A automática roda às **05:10**, no cron do FPSL
    (`scripts/varrer_pagamento.py`, 25/11).

    🚨 O HORÁRIO NÃO É ESCOLHA ESTÉTICA: a varredura lê `os_historico`, que o
    cache WESO escreve às 04:15 e o Harmonit às 04:50. Antes disso ela varreria
    o cache de ONTEM; em cima, disputaria escrita no mesmo SQLite.

    ⚠️ Sem janela de propósito: quem clica quer o que houver, não as últimas
    24h — e a primeira rodada precisa do cache inteiro.
    """
    return fpsl_ponte._pagamento("/varrer", {"horas": None})


@app.post("/api/paineis/servico-dos-tecnicos/preparar")
def preparar_servicos(dados: ArtefatosMarcados,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"Os itens flegados e clicados em preparar, vão gerar novo card do
    técnico, agora preparando para pagamento."*"""
    # 🆕 16/12 (dele: *"só as aprovadas seguem"*): a regra é da ROTA, não só da tela. Serviço sem pedido aprovado
    # na coluna Pagamento técnicos não entra em lote.
    from . import pagamento_tecnicos
    try:
        fora = pagamento_tecnicos.sem_pedido_aprovado(dados.artefatos)
    except pagamento_tecnicos.Recusa as e:
        raise HTTPException(status_code=502, detail=str(e))
    if fora:
        raise HTTPException(status_code=422, detail=(
            "Só serviço de pedido aprovado segue. Sem pedido aprovado: OS " + ", ".join(map(str, fora)) + "."))
    return fpsl_ponte.preparar_pagamentos(dados.artefatos,
                                          por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/conferir/{artefato_id}")
def conferir_servico(artefato_id: int,
                     usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """A situação da OS para o operador dar ciente, com a **porta dupla**:
    a etapa NOSSA 2322 *ou* uma das três situações do Harmonit."""
    return fpsl_ponte.conferir_situacao(artefato_id)


@app.post("/api/paineis/servico-dos-tecnicos/ciente/{artefato_id}")
def ciente_do_servico(artefato_id: int,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    return fpsl_ponte.dar_ciente(artefato_id, por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/devolver")
def devolver_servico(dados: ArtefatoDevolvido,
                     usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🚨 Sempre para a coluna 1, de qualquer etapa — 🔵 *"veja que aqui não
    retorna para a anterior e sim para o 1"*."""
    return fpsl_ponte.devolver_artefato(dados.artefato_id, dados.justificativa,
                                        por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/devolver-lote")
def devolver_lote_do_servico(
        dados: LoteDevolvido,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"Excluir o card inteiro devolvendo tudo à coluna 1, com
    justificativa única"* -- tarefa 2.4.

    🚨 Vale de QUALQUER coluna, inclusive da 5: 🔵 *"veja que aqui não retorna
    para a anterior e sim para o 1"*. O lote sai do quadro sozinho, porque os
    cards vêm dos artefatos.
    """
    return fpsl_ponte.devolver_lote(dados.lote_id, dados.justificativa,
                                    por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/reabrir/{lote_id}")
def reabrir_lote_do_servico(
        lote_id: int,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"Reabrir na coluna 5 e gerar o arquivo de novo"* -- tarefa 2.5.

    🚨 O lote volta para a Validação com ciente e comprovante INTACTOS: não é
    devolver (2.4), é gerar o arquivo outra vez.
    """
    return fpsl_ponte.reabrir_lote(lote_id, por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/auditar/{lote_id}")
def auditar_servico(lote_id: int,
                    usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"irá mover o card somente com os cientes de situação e não negados
    para a próxima coluna"*."""
    return fpsl_ponte.auditar_lote(lote_id, por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/datascope/{artefato_id}")
def datascope_do_servico(artefato_id: int,
                         usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """A situação no DataScope. ⚠️ **SÓ LEITURA** — a correção é outra rota, e
    🔵 ele decidiu que ela abre modal antes de escrever: `change_state` dispara
    os webhooks deles e manda push ao técnico que enviou a resposta."""
    return fpsl_ponte.datascope_do_artefato(artefato_id)


@app.get("/api/paineis/servico-dos-tecnicos/os/{artefato_id}")
def os_do_artefato(artefato_id: int,
                   usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """A OS no Harmonit do artefato de pagamento — os quatro temas da Operação.

    🔵 19/11, dele: *"faltam várias coisas (...) como a aba1 apresenta"*. A aba
    1 ganhou esta caixa no mesmo dia (*"igual os cards que são de OS do
    operacional"*); aqui **todo** artefato é uma OS, e a tela mostrava só o
    número.

    🚨 O NÚMERO SAI DO ARTEFATO, NÃO DA CONSULTA — a régua da rota irmã de
    19/11. Esta função não aceita `numero_os` de fora: quem alcança a
    `PNL_1.6` só lê as OS que já estão no quadro dela.

    ⚠️ A permissão é a da TELA, e a `/api/paineis/operacao/ficha` continua
    exigindo `PNL_1.1` — é por isso que esta rota existe em vez de afrouxar
    aquela.

    🚨 ARTEFATO QUE NÃO ESTÁ NO QUADRO É 404 COM A FRASE: ficha vazia seria
    indistinguível de OS sem dados, e quem lê concluiria que não há o que ver.
    """
    try:
        quadro = fpsl_ponte.quadro_do_pagamento()
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=502, detail=str(e))
    numero = None
    for coluna in quadro.get("colunas") or []:
        for card in coluna.get("cards") or []:
            for a in card.get("artefatos") or []:
                if int(a.get("id") or 0) == artefato_id:
                    numero = a.get("numero_os")
    if not numero:
        raise HTTPException(
            status_code=404,
            detail="Este artefato de pagamento não está no quadro.")
    return _ficha_da_os(int(numero), usuario)


def _artefato_no_quadro(artefato_id: int) -> dict:
    """O artefato de pagamento, achado NO QUADRO — ou 404 com a frase.

    🚨 **O QUADRO É A ÚNICA PORTA.** Não existe consulta por id solto: quem
    alcança a `PNL_1.6` só mexe no que já está no quadro dela, e é esta função
    que cobra isso. Sem ela, um id digitado na URL alcançaria artefato de outro
    corte de data -- e, no caso do anexo, gravaria comprovante num artefato que
    a tela nem mostra.

    ⚠️ **502, não quadro vazio**, quando o FPSL não responde: vazio silencioso
    faria o operador concluir que o artefato não existe.
    """
    try:
        quadro = fpsl_ponte.quadro_do_pagamento()
    except fpsl_ponte.FpslIndisponivel as e:
        raise HTTPException(status_code=502, detail=str(e))
    for coluna in quadro.get("colunas") or []:
        for card in coluna.get("cards") or []:
            for a in card.get("artefatos") or []:
                if int(a.get("id") or 0) == artefato_id:
                    return a
    raise HTTPException(
        status_code=404,
        detail="Este artefato de pagamento não está no quadro.")


@app.post("/api/paineis/servico-dos-tecnicos/anexo/{artefato_id}",
          status_code=201)
async def anexar_comprovante_do_servico(
        artefato_id: int, arquivo: UploadFile = File(...),
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """O comprovante do pagamento, em arquivo.

    🔵 *"haverá campo para que em cada 1 dos artefatos de pagamento seja
    inserido anexo que comprove o pagamento"*, e 🔵 24/11: **anexo completo,
    não só PDF**.

    🚨 **A TELA RECEBE UM ID, NUNCA UM CAMINHO** -- a régua dos outros três
    anexos do projeto: caminho vindo da tela faria `../../.env` virar anexo.

    🚨 **O ARTEFATO É CONFERIDO PELO QUADRO ANTES DE GRAVAR**: ele vive no
    SQLite do FPSL e esta tabela é Postgres, então não há chave estrangeira
    para recusar id inventado -- a recusa é esta.

    ⚠️ Devolve também a `referencia` (`anexo:<id>`), que é o que a tela manda
    no passo seguinte para o `comprovante` guardar no FPSL. Nenhum byte
    atravessa a ponte.
    """
    _artefato_no_quadro(artefato_id)
    dados = await arquivo.read()
    linha = pagamento_anexo.guardar(artefato_id, arquivo.filename, dados,
                                    arquivo.content_type,
                                    por=usuario.get("nome"))
    return {"ok": True, "id": linha["id"],
            "nome_original": linha["nome_original"], "bytes": linha["bytes"],
            "referencia": pagamento_anexo.referencia(linha["id"])}


@app.get("/api/paineis/servico-dos-tecnicos/anexo/{anexo_id}")
def baixar_comprovante_do_servico(
        anexo_id: int,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """O arquivo do comprovante.

    🚨 **410, NÃO 500, QUANDO O ARQUIVO SUMIU DO DISCO** -- e isso acontece:
    esta pasta **não tem backup**, como as outras três de anexo. A linha no
    banco sobrevive ao que o disco perdeu, e a tela precisa dizer "o arquivo
    não está mais aqui" em vez de estourar. É a régua do
    `/api/paineis/operacao/anexo/{anexo_id}`.
    """
    achado = pagamento_anexo.anexo(anexo_id)
    if not achado:
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    caminho = pathlib.Path(achado["caminho"])
    if not caminho.is_file():
        raise HTTPException(
            status_code=410,
            detail="O arquivo não está mais no disco. Esta pasta não tem "
                   "backup -- o registro ficou, o arquivo não.")
    return FileResponse(caminho, filename=achado["nome_original"],
                        media_type=achado["mime"] or "application/octet-stream")


@app.post("/api/paineis/servico-dos-tecnicos/comprovante")
def comprovante_do_servico(dados: ComprovanteDoArtefato,
                           usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"haverá campo para que em cada 1 dos artefatos de pagamento seja
    inserido anexo que comprove o pagamento. Após o envio do anexo, abre o
    campo que pede o valor inserido no documento."*"""
    return fpsl_ponte.guardar_comprovante(
        dados.artefato_id, arquivo=dados.arquivo, valor=dados.valor,
        dispensa=dados.dispensa, por=usuario.get("nome"))


@app.post("/api/paineis/servico-dos-tecnicos/revalidar/{lote_id}")
def revalidar_servico(lote_id: int,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 O botão **[ atualizar ]** de todo card: *"para rodar novamente as
    verificações daquele card, caso algum ajuste tenha sido feito depos que ele
    nasceu"*. 🚨 Não move nada."""
    return fpsl_ponte.revalidar_lote(lote_id, por=usuario.get("nome"))


def _tecnico_do_lote(lote_id: int):
    """O `tecnico_id` do card daquele lote, lido DO QUADRO.

    🚨 **O QUADRO É A ÚNICA PORTA**, a mesma régua do `_artefato_no_quadro`: o
    lote vive no SQLite do FPSL e quem opera a `PNL_1.6` só mexe no que está no
    quadro dela.

    ⚠️ Devolve `None` quando não achar, e quem chama segue sem a ficha: o
    arquivo do Procfy sai **com a coluna em branco**, que é a decisão dele --
    *"se não tiver, sai em branco mesmo"*. Falhar aqui impediria o trabalho por
    causa de um dado que ele já disse ser opcional.
    """
    try:
        quadro = fpsl_ponte.quadro_do_pagamento()
    except fpsl_ponte.FpslIndisponivel:
        return None
    for coluna in quadro.get("colunas") or []:
        for card in coluna.get("cards") or []:
            if int(card.get("lote_id") or 0) == lote_id:
                return card.get("tecnico_id") or None
    return None


@app.get("/api/paineis/servico-dos-tecnicos/previa/{lote_id}")
def previa_do_servico(lote_id: int,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"dentro deles um resumo dos artefatos que vão para pagamento"*.
    ⚠️ Leitura: ver o resumo não move card."""
    return fpsl_ponte.previa_do_arquivo(
        lote_id, tecnico_id=_tecnico_do_lote(lote_id))


@app.post("/api/paineis/servico-dos-tecnicos/montar-arquivo/{lote_id}")
def montar_arquivo_do_servico(
        lote_id: int, usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"o botão de ação da vez é 'Montar Arquivo'"*.

    ⚠️ Gera **mesmo com os quatro campos do Procfy em branco** — 🔵 decisão
    dele de 18/11: *"pode gerar com elas em branco nesse momento, pois podem
    preencher a mão por informação confidencial ou depois nos passar"*. A
    resposta diz quais colunas saíram vazias.
    """
    # 🔵 25/11: *"do procfy da para pegar esses dados da ficha do tecnico se
    # tiver, se não sai em branco mesmo"* -- o Modo de pagamento e a Conta
    # bancária saem da ficha daquele técnico quando ela estiver preenchida.
    return fpsl_ponte.montar_arquivo(lote_id, por=usuario.get("nome"),
                                     tecnico_id=_tecnico_do_lote(lote_id))


# 🚨 O NOME DO TECNICO NAO VAI CRU PARA O NOME DO ARQUIVO. O nosso contato se
# chama `Franck | Campinas - SP`, e `|` e caractere PROIBIDO em nome de arquivo
# no Windows -- `: * ? " < > / \\` tambem. E aspas ou quebra de linha
# quebrariam o proprio cabecalho `Content-Disposition`.
# ⚠️ Nao se apaga o nome: ele continua dizendo de quem e o arquivo, que e o
# pedido dele (*"o arquivo de cada card - ou seja de cada tecnico"*).
_PROIBIDO_EM_NOME = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def _nome_de_arquivo(texto: str) -> str:
    limpo = _PROIBIDO_EM_NOME.sub("_", str(texto)).strip(" ._")
    limpo = re.sub(r"\s+", "_", limpo)
    limpo = re.sub(r"_+", "_", limpo)
    return limpo[:60] or "tecnico"


# ===========================================================================
# AS CINCO CHAVES DO PROCFY — a tela que faltava (25/11, passo 4b)
# ===========================================================================
# 📏 O DEFEITO, medido: as cinco chaves sao LIDAS pelo gerador do arquivo
# (`fpsl_ponte.CHAVES_DO_PROCFY`), vivem na tabela `config` -- e **nenhuma rota
# as escrevia**. Ninguem conseguia preenche-las, nem o owner, e o arquivo saia
# com as cinco colunas em branco sem caminho para mudar isso.
#
# 🚨 E o mesmo defeito do `pipeline_card.termo` no passo 3: **coluna sem tela e
# dado inalcancavel**. La o campo entrou no mesmo passo da coluna; aqui a coluna
# existia sozinha havia dias.
#
# 🔵 Preencher continua OPCIONAL, decisao dele de 18/11: *"pode gerar com elas
# em branco nesse momento, pois podem preencher a mao por informacao
# confidencial ou depois nos passar"*. O que muda e passar a ser POSSIVEL.
#
# ⚠️ A permissao e a da PROPRIA ABA (`PNL_1.6`), nao a do `/config`: quem
# prepara o pagamento e quem sabe esses valores, e exigir `CFG_7.1` daria a
# chave do sistema a quem so precisa de cinco campos.
# 🚨 E a rota NAO E UM GRAVADOR GENERICO DE `config`: so as cinco chaves do
# Procfy entram. Sem essa guarda, uma rota de painel escreveria qualquer chave
# do sistema -- inclusive interruptores.
TETO_DA_CHAVE_DO_PROCFY = 200


class ConfigDoProcfy(BaseModel):
    """Os cinco campos, todos opcionais.

    ⚠️ **Ausente e diferente de vazio**, e a diferenca importa: campo que nao
    veio fica como estava (a tela pode mandar um so), e campo que veio vazio
    LIMPA. Tratar ausencia como "apague" perderia o que a pessoa ja preencheu.
    """
    model_config = {"extra": "forbid"}

    procfy_categoria: str | None = Field(default=None,
                                         max_length=TETO_DA_CHAVE_DO_PROCFY)
    procfy_conta_bancaria: str | None = Field(default=None,
                                              max_length=TETO_DA_CHAVE_DO_PROCFY)
    procfy_modo_pagamento: str | None = Field(default=None,
                                              max_length=TETO_DA_CHAVE_DO_PROCFY)
    procfy_centro_de_custo: str | None = Field(default=None,
                                               max_length=TETO_DA_CHAVE_DO_PROCFY)
    procfy_tags: str | None = Field(default=None,
                                    max_length=TETO_DA_CHAVE_DO_PROCFY)


def _config_do_procfy_agora() -> dict:
    """As cinco, sempre as cinco.

    ⚠️ Chave que nao existe sai como cadeia vazia em vez de desaparecer: a tela
    precisa desenhar os cinco campos no primeiro acesso -- que e exatamente o
    estado de hoje, com nenhuma das cinco gravada.
    """
    achadas = {l["chave"]: (l["valor"] or "") for l in banco.varios(
        "SELECT chave, valor FROM config WHERE chave = ANY(%s)",
        (list(fpsl_ponte.CHAVES_DO_PROCFY),))}
    return {c: achadas.get(c, "") for c in fpsl_ponte.CHAVES_DO_PROCFY}


@app.get("/api/paineis/servico-dos-tecnicos/config-procfy")
def ler_config_do_procfy(
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """Os cinco valores que vao para as colunas de cadastro do arquivo."""
    return _config_do_procfy_agora()


@app.put("/api/paineis/servico-dos-tecnicos/config-procfy")
def gravar_config_do_procfy(
        dados: ConfigDoProcfy,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """Grava o que veio, deixa como estava o que nao veio."""
    mandados = dados.model_dump(exclude_unset=True)
    for chave, valor in mandados.items():
        banco.executar(
            """INSERT INTO config (chave, valor, descricao, atualizado_em)
               VALUES (%s, %s, %s, now())
               ON CONFLICT (chave) DO UPDATE
                  SET valor = EXCLUDED.valor, atualizado_em = now()""",
            (chave, (valor or "").strip(),
             "Coluna de cadastro do arquivo do Procfy (aba 2 do Financeiro, "
             "PNL_1.6). Vazia e legitimo: o arquivo sai e diz quais colunas "
             "sairam em branco."))
    if mandados:
        log.info("config do Procfy: %s por %s",
                 ", ".join(sorted(mandados)), usuario.get("nome"))
    return _config_do_procfy_agora()


class EscritaNoDatascope(BaseModel):
    ligada: bool


@app.get("/api/paineis/servico-dos-tecnicos/datascope-escrita")
def ler_escrita_no_datascope_do_servico(
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """O interruptor da correcao de situacao, para a tela saber se oferece."""
    return fpsl_ponte.escrita_no_datascope()


@app.put("/api/paineis/servico-dos-tecnicos/datascope-escrita")
def gravar_escrita_no_datascope_do_servico(
        dados: EscritaNoDatascope,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🚨 Liga/desliga a ESCRITA em sistema de terceiro.

    ⚠️ O interruptor fica na propria tela, e nao na `CFG_7.1`: e a convencao
    desta frente, e quem corrige situacao e quem entende a consequencia.
    """
    r = fpsl_ponte.definir_escrita_no_datascope(dados.ligada)
    log.info("escrita no DataScope %s por %s",
             "ligada" if dados.ligada else "desligada", usuario.get("nome"))
    return r


@app.post("/api/paineis/servico-dos-tecnicos/datascope-aprovar/{artefato_id}")
def aprovar_no_datascope_do_servico(
        artefato_id: int,
        usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """Corrige a situacao no DataScope para "Aprovado analise tecnica".

    🚨 **ESCREVE EM SISTEMA DE TERCEIRO**: dispara os webhooks deles e manda
    push para o tecnico que enviou a resposta. A tela abre modal antes
    (🔵 decisao dele), e o interruptor acima tem de estar ligado.
    ⚠️ Recusa do FPSL vira **400 com a frase**, nao 500: "está desligada",
    "está em movimentacao" e "sem resposta no DataScope" sao respostas, nao
    falhas nossas.
    """
    r = fpsl_ponte.aprovar_no_datascope(artefato_id, por=usuario.get("nome"))
    if not r.get("ok"):
        raise HTTPException(status_code=400,
                            detail=r.get("motivo") or "não deu para corrigir")
    return r


@app.get("/api/paineis/servico-dos-tecnicos/arquivo/{lote_id}")
def baixar_arquivo_do_servico(
        lote_id: int, usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """O `.xlsx` do lote. 🚨 **Quem monta o binário é este lado** — a ponte do
    FPSL fala JSON e nada mais; abrir um caminho de download lá exporia o FPSL
    a quem só deveria falar com o painel.

    ⚠️ `openpyxl` é importado AQUI e não no topo: ele só é preciso nesta rota, e
    um import no topo faria o módulo inteiro depender dele para subir.
    """
    import io as _io

    from fastapi.responses import StreamingResponse
    from openpyxl import Workbook

    montado = fpsl_ponte.previa_do_arquivo(lote_id)
    if not montado.get("ok"):
        raise HTTPException(
            status_code=400,
            detail=montado.get("motivo")
            or "não deu para montar o arquivo deste lote")
    # 🚨 SEM LINHA NENHUMA NAO SAI ARQUIVO. Antes, `linhas` vazia dava
    # `colunas = []` e a planilha saia SEM CABECALHO -- o Procfy recusaria, e
    # longe daqui.
    if not montado.get("linhas"):
        raise HTTPException(
            status_code=400,
            detail="este lote não tem nenhuma linha para o arquivo")
    # 🚨 A ORDEM DAS COLUNAS VEM DA REGRA, NAO DO DADO (25/11). 🔵 Ele: *"o
    # arquivo precisa ser gerado corretamente - como na regra"*. O FPSL manda
    # `colunas` (a ordem lida do `modelo_importacao_procfy.xlsx`, 14 colunas);
    # antes isto era `list(linhas[0].keys())`, a ordem de insercao do primeiro
    # dicionario, e bastava reordenar o dicionario do outro lado para o arquivo
    # mudar em silencio.
    # ⚠️ A ponte antiga pode nao mandar `colunas`; nesse caso o cabecalho ainda
    # sai do dado, e e dito no log em vez de parecer normal.
    colunas = list(montado.get("colunas") or [])
    if not colunas:
        colunas = list(montado["linhas"][0].keys())
        log.warning("arquivo do Procfy: a ponte nao mandou `colunas`; "
                    "cabecalho saiu da ordem do dado")
    livro = Workbook()
    folha = livro.active
    folha.title = "Lançamentos"
    folha.append(colunas)
    for linha in montado["linhas"]:
        # 🚨 LINHA QUE NAO CASA COM A REGRA NAO SAI CALADA. Coluna faltando
        # viraria celula vazia e coluna sobrando seria descartada -- nos dois
        # casos o arquivo chega torto ao Procfy e o erro aparece lA, na
        # importacao, onde ninguem sabe de onde veio.
        faltando = [c for c in colunas if c not in linha]
        sobrando = [c for c in linha if c not in colunas]
        if faltando or sobrando:
            raise HTTPException(
                status_code=500,
                detail="o arquivo não casa com a regra do Procfy: "
                       + ("faltando " + ", ".join(faltando) + ". "
                          if faltando else "")
                       + ("sobrando " + ", ".join(sobrando) + "."
                          if sobrando else ""))
        folha.append([linha[c] for c in colunas])
    buffer = _io.BytesIO()
    livro.save(buffer)
    buffer.seek(0)
    tecnico = _nome_de_arquivo(montado.get("tecnico") or "tecnico")
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument."
                   "spreadsheetml.sheet",
        headers={"Content-Disposition":
                 f'attachment; filename="procfy_{tecnico}.xlsx"'})


@app.post("/api/paineis/servico-dos-tecnicos/enviar/{lote_id}")
def enviar_do_servico(lote_id: int,
                      usuario: dict = Depends(auth.requer_tela("PNL_1.6"))):
    """🔵 *"Depois de ter o arquivo gerado e baixado, os artefatos de valores
    usados nesse arquivo ficam neste card que vai para a próxima coluna."*"""
    r = fpsl_ponte.enviar_pagamento(lote_id, por=usuario.get("nome"))
    # 🆕 16/12 (dele, etapa 6: "ok"): marcar o pagamento como enviado CONCLUI os pedidos pagos na hora, sem
    # depender de alguém lembrar do "Concluir os pagos". ⚠️ O envio vale mesmo se a conclusão falhar: o
    # motivo vai dito, e o botão da coluna continua lá.
    from . import pagamento_tecnicos
    if isinstance(r, dict):
        try:
            r["pedidos_concluidos"] = pagamento_tecnicos.concluir_pagos(_atendente_do_usuario(usuario)).get("pagos")
        except Exception as e:  # noqa: BLE001
            r["pedidos_concluidos"] = None
            r["pedidos_erro"] = str(e)
    return r


# ---------------------------------------------------------------------------
# 🆕 10/12: ROTAS NOVAS EM ARQUIVOS PRÓPRIOS. Este `main.py` ficou grande e
# cada envio dele precisa do Iago; as rotas novas do sprint de 10/12 moram em
# três módulos com `APIRouter`, um por frente (Financeiro, Operação, Resumos),
# para frentes em paralelo não editarem o mesmo arquivo.
# 🚨 INCLUÍDOS AQUI, ANTES DO BLOCO DO FRONTEND: o `spa` lá embaixo é um
# `@app.get("/{caminho:path}")`, e o FastAPI casa na ORDEM de registro -- um
# router incluído depois dele seria engolido pelo curinga.
from .rotas_financeiro_1012 import router as _rotas_financeiro_1012  # noqa: E402
from .rotas_operacao_1012 import router as _rotas_operacao_1012  # noqa: E402
from .rotas_resumos_1012 import router as _rotas_resumos_1012  # noqa: E402
from .rotas_catalogo_1012 import router as _rotas_catalogo_1012  # noqa: E402
from .rotas_grupo_1012 import router as _rotas_grupo_1012  # noqa: E402
# 🆕 18/12: venda de equipamento (30 d), checklist do Financeiro (30 e) e perfil de cores.
from .rotas_venda_1812 import router as _rotas_venda_1812  # noqa: E402
from .rotas_checklist_fin_1812 import router as _rotas_checklist_fin_1812  # noqa: E402
from .rotas_cores_1812 import router as _rotas_cores_1812  # noqa: E402
from .rotas_chamado_os_1012 import router as _rotas_chamado_os_1012  # noqa: E402
from .rotas_pagamento_tecnicos_1012 import router as _rotas_pagamento_tecnicos_1012  # noqa: E402
from .rotas_orcamento_1012 import router as _rotas_orcamento_1012  # noqa: E402
from .rotas_avisos_1112 import router as _rotas_avisos_1112  # noqa: E402
from .rotas_estoque_1512 import router as _rotas_estoque_1512  # noqa: E402
from .rotas_compras_1512 import router as _rotas_compras_1512  # noqa: E402
from .rotas_estoque_1612 import router as _rotas_estoque_1612  # noqa: E402
from .rotas_historico_1612 import router as _rotas_historico_1612  # noqa: E402

app.include_router(_rotas_financeiro_1012)
app.include_router(_rotas_operacao_1012)
app.include_router(_rotas_resumos_1012)
app.include_router(_rotas_catalogo_1012)
app.include_router(_rotas_grupo_1012)
app.include_router(_rotas_venda_1812)
app.include_router(_rotas_checklist_fin_1812)
app.include_router(_rotas_cores_1812)
app.include_router(_rotas_chamado_os_1012)
app.include_router(_rotas_pagamento_tecnicos_1012)
app.include_router(_rotas_orcamento_1012)
app.include_router(_rotas_avisos_1112)
app.include_router(_rotas_estoque_1512)
app.include_router(_rotas_compras_1512)
app.include_router(_rotas_estoque_1612)
app.include_router(_rotas_historico_1612)


# ------------------------------------------------- a página pública do form
PUBLICO = RAIZ / "frontend" / "dist_publico"

if PUBLICO.exists():
    app.mount("/pub/assets", StaticFiles(directory=PUBLICO / "assets"),
              name="pub_assets")

    @app.get("/f/{slug}")
    def pagina_do_formulario(slug: str):
        """A página do formulário. 🚨 O MESMO `index.html` para todos os slugs:
        quem busca a definição é a página, pela rota de API -- e é ela que dá
        404 quando o formulário não existe ou está desligado."""
        return FileResponse(PUBLICO / "index.html",
                            headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- frontend

if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{caminho:path}")
    def spa(caminho: str):
        """Toda rota que não é /api cai no index -- o roteamento é do Vue."""
        # /api que não casou com rota real NÃO pode virar index.html: o fetch
        # receberia HTML com status 200 e quebraria num JSON.parse longe da
        # causa. 404 em JSON diz a verdade onde o erro nasceu.
        if caminho == "api" or caminho.startswith("api/"):
            raise HTTPException(status_code=404, detail="Rota de API inexistente.")

        # `caminho` vem do cliente. Sem esta trava, "../../.env" seria servido
        # como arquivo estático: resolver e exigir que fique dentro do dist.
        raiz = FRONTEND.resolve()
        arquivo = (FRONTEND / caminho).resolve()
        if caminho and arquivo.is_file() and arquivo.is_relative_to(raiz):
            return FileResponse(arquivo)
        # 🚨 O `index.html` NÃO PODE SER GUARDADO PELO NAVEGADOR. Medido em
        # 27/08: ele saía com `last-modified` e `etag`, e SEM `Cache-Control`.
        # Sem esse cabeçalho o navegador aplica cache heurístico -- guarda por
        # uma fração do tempo desde a última modificação e serve do disco SEM
        # revalidar. Como o index é quem aponta para o bundle com hash, um
        # index velho prende o usuário numa versão antiga inteira, e a única
        # saída vira `Ctrl+Shift+R`.
        #
        # ⚠️ `no-cache` NÃO É "não guarde": é "guarde, mas pergunte antes de
        # usar". O 304 continua acontecendo e a resposta continua barata -- o
        # que acaba é o navegador decidir sozinho que não precisa perguntar.
        #
        # ⚠️ Os ARQUIVOS de /assets não entram aqui de propósito: eles têm hash
        # no nome, então nome novo é arquivo novo, e cache longo neles é o que
        # faz a página abrir rápido.
        return FileResponse(FRONTEND / "index.html",
                            headers={"Cache-Control": "no-cache"})
