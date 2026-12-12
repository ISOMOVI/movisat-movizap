"""F23 — editar o orçamento, os últimos do técnico e o resumo do dia (10/12).

🔵 Dele (10/12): *"editar os orçamentos pela tela de orçamentos e reenviar ao
técnico e fixar a alteração mesmo - contudo, se já tiver saído da etapa 1 do
serviço de fechamento dos técnicos - aba 2 financeiro - não poderá editar, pois
irá dar conflito - alterações e criações geram logs internos sempre"* · *"outra
aba para o técnico contendo os últimos 5 orçamentos dele"* · *"a aba agendar,
aparece um breve resumo dos agendamentos no período escolhido daquele dia, para
o operador ver o que tem a fazer e não colidir"*.

Rotas SÓ desta frente. 🚨 Mesma tela de quem EMITE orçamento (`ATD_1.2`) para
editar, ver os últimos e o resumo do dia -- quem emite é quem corrige.
🚨 DE QUEM É O TÉCNICO NÃO VEM DO NAVEGADOR: a rota recebe a conversa e o
servidor descobre o técnico (a mesma régua do catálogo e da calculadora de KM).
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth, banco, conversas
from . import orcamento as orcamento_mod
from . import orcamento_os

router = APIRouter()
FUSO = ZoneInfo("America/Sao_Paulo")


def _tecnico_da_conversa(conversa_id: int | None) -> int | None:
    """O contato da conversa, se ela for de técnico (mesma consulta do main)."""
    if not conversa_id:
        return None
    linha = banco.um(
        "SELECT ct.id FROM conversa c JOIN contato ct ON ct.id = c.contato_id "
        " WHERE c.id = %s AND ct.relacao = 'tecnico'", (int(conversa_id),))
    return linha["id"] if linha else None


def _em_reais(linha: dict) -> dict:
    return {**linha, "preco_unit": orcamento_mod.reais(int(linha["preco_unit_centavos"])),
            "quantidade": str(linha["quantidade"]).replace(".", ",")}


@router.get("/api/orcamentos/{orcamento_id}/edicao")
def edicao_do_orcamento(orcamento_id: int,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O que a tela de editar precisa: o orçamento, a trava, o histórico e o
    catálogo do técnico DELE (para trocar/adicionar linhas)."""
    guardado = orcamento_mod.por_id(orcamento_id)
    if not guardado:
        raise HTTPException(status_code=404, detail="Orçamento não encontrado.")
    disponivel = orcamento_mod.tem_log()
    trava = (orcamento_mod.trava_de_edicao(guardado) if disponivel
             else "edição indisponível: falta a migração 147")
    return {
        "orcamento": {**guardado, "itens": [_em_reais(i) for i in guardado["itens"]]},
        "editavel": trava is None,
        "trava": trava,
        "historico": orcamento_mod.historico(orcamento_id),
        # 🆕 11/12: com o interruptor ligado, salvar grava o valor na OS -- a
        # tela pede a OS de cada linha e mostra o resultado.
        "escreve_os": orcamento_os.ligado(),
        "catalogo": orcamento_mod.catalogo(guardado.get("tecnico_contato_id")),
    }


class EdicaoDeOrcamento(BaseModel):
    itens: list[dict] = Field(..., min_length=1, max_length=30)
    ordens: list[int] = Field(default_factory=list, max_length=30)
    motivo: str = Field(default="", max_length=500)


@router.put("/api/orcamentos/{orcamento_id}")
def editar_orcamento(orcamento_id: int, entrada: EdicaoDeOrcamento,
                     usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Edita (mesmo número, versão + 1), loga e REENVIA o PDF na conversa do
    técnico. Travado (já saiu da etapa 1, cancelado, FPSL sem resposta) é 409."""
    guardado = orcamento_mod.por_id(orcamento_id)
    if not guardado:
        raise HTTPException(status_code=404, detail="Orçamento não encontrado.")
    conversa_id = guardado.get("conversa_id")

    def enviar(dados, mime, nome, legenda):
        return conversas.responder_com_arquivo(
            conversa_id, dados, mime, nome, legenda, usuario.get("id"))

    try:
        return orcamento_mod.editar(
            orcamento_id, itens=entrada.itens, ordens=entrada.ordens,
            motivo=entrada.motivo, atendente_id=usuario.get("id"),
            enviar_na_conversa=enviar if conversa_id else None,
            gravar_na_os=lambda oid: orcamento_os.gravar(oid, por=usuario.get("nome")))
    except PermissionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except orcamento_mod.SemNumeracao as e:
        raise HTTPException(status_code=503, detail=str(e))
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/api/orcamentos/{orcamento_id}/gravar-na-os")
def gravar_orcamento_na_os(orcamento_id: int,
                           usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """🆕 11/12: "gravar de novo" -- quando a OS não foi atualizada ao salvar
    (Harmonit fora do ar, OS com duas linhas que alguém acertou depois). Mesma
    regra do salvar; com o interruptor desligado devolve `ligado: False`."""
    if not orcamento_mod.por_id(orcamento_id):
        raise HTTPException(status_code=404, detail="Orçamento não encontrado.")
    return orcamento_os.gravar(orcamento_id, por=usuario.get("nome"))


class EscreveOs(BaseModel):
    ligado: bool


@router.get("/api/config/orcamento-escreve-os")
def ler_escreve_os(usuario: dict = Depends(auth.requer_tela("CFG_13.1"))):
    """O interruptor "salvar o orçamento grava o valor na OS", na mesma aba da
    numeração (`CFG_13.1`)."""
    return {"ligado": orcamento_os.ligado()}


@router.put("/api/config/orcamento-escreve-os")
def gravar_escreve_os(entrada: EscreveOs,
                      usuario: dict = Depends(auth.requer_tela("CFG_13.1"))):
    return {"ligado": orcamento_os.definir(entrada.ligado)}


@router.get("/api/orcamento/ultimos")
def ultimos_orcamentos(conversa_id: int,
                       usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """Os 5 orçamentos mais recentes do técnico DESTA conversa, com a trava."""
    tecnico = _tecnico_da_conversa(conversa_id)
    if not tecnico:
        return {"tecnico_contato_id": None, "orcamentos": []}
    return {"tecnico_contato_id": tecnico,
            "orcamentos": orcamento_mod.ultimos_do_tecnico(tecnico, 5)}


def _hora(texto: str | None, padrao: time) -> time:
    if not texto:
        return padrao
    try:
        h, m = str(texto).split(":")[:2]
        return time(int(h), int(m))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Hora no formato HH:MM.")


# ⚠️ NÃO `/api/agendamentos/do-dia`: o `/api/agendamentos/{agendamento_id}` do
# main vem antes e engolia esta (varredura de sombra, 10/12).
@router.get("/api/agenda/do-dia")
def agendamentos_do_dia(data: date, de: str | None = None, ate: str | None = None,
                        conversa_id: int | None = None,
                        usuario: dict = Depends(auth.requer_tela("ATD_1.2"))):
    """O resumo do período escolhido: os compromissos NÃO cancelados que tocam a
    janela, de todos os técnicos. `mesmo_tecnico` marca os do técnico desta
    conversa -- é o choque que a tela avisa (avisa, não impede)."""
    # ⚠️ O FUSO É EXPLÍCITO: `inicio` é timestamptz, e hora sem fuso seria lida
    # no fuso da sessão do banco -- o resumo das 08:00 sairia com 3 h de erro.
    inicio = datetime.combine(data, _hora(de, time(0, 0)), tzinfo=FUSO)
    fim = datetime.combine(data, _hora(ate, time(23, 59)), tzinfo=FUSO)
    if fim <= inicio:
        fim = inicio + timedelta(hours=1)
    tecnico = _tecnico_da_conversa(conversa_id)
    linhas = banco.varios(
        """SELECT a.id, a.inicio, a.fim, a.estado, a.cliente_nome,
                  a.tecnico_contato_id, c.nome AS tecnico_nome,
                  COALESCE((SELECT array_agg(ao.numero_os ORDER BY ao.numero_os)
                              FROM agendamento_os ao WHERE ao.agendamento_id = a.id),
                           '{}') AS ordens
             FROM agendamento a
             LEFT JOIN contato c ON c.id = a.tecnico_contato_id
            WHERE a.cancelado_em IS NULL
              AND a.inicio < %s
              AND COALESCE(a.fim, a.inicio + interval '1 hour') > %s
            ORDER BY a.inicio, a.id""",
        (fim, inicio))
    for l in linhas:
        l["mesmo_tecnico"] = bool(tecnico and l["tecnico_contato_id"] == tecnico)
    return {"data": data.isoformat(), "de": inicio.strftime("%H:%M"),
            "ate": fim.strftime("%H:%M"), "agendamentos": linhas}
