"""VISITA IMPRODUTIVA (18/12) — o card que o Painel operacional abre no Financeiro.

🔵 Dele (lista de 17/12): *botão "Visita improdutiva" ao lado de "Mover em
grupo", que pede uma ou mais OS e abre card "Visita Improdutiva" na "Nova
solicitação" do Financeiro*.

🚨 UM CARD POR ENVIO, com todas as OS dentro (leitura minha do pedido: ele
escreveu "abre card", no singular, para "uma ou mais OS").

🚨 NADA AQUI FALA COM O HARMONIT: a OS não muda de situação, não ganha linha e
não é lida. O que nasce é uma solicitação do formulário interno
`visita-improdutiva` (migração 162) e o card dela, pelo motor de sempre.

⚠️ O cliente vem da tela, que o tira do card da OS no quadro. É rótulo do
card, não vínculo: `cliente_id` fica nulo, como no card de Compras.
"""
import logging

from . import formularios, pipeline
from .operacao import DadoInvalido

log = logging.getLogger("movizap.visita_improdutiva")

SLUG = "visita-improdutiva"
TETO_DE_OS = 30
TETO_DA_OBSERVACAO = 2000
TETO_DO_CLIENTE = 200


def normalizar(numeros) -> list[int]:
    """Os números de OS, inteiros e positivos, sem repetir e na ordem dada."""
    vistos: list[int] = []
    for bruto in (numeros or []):
        try:
            n = int(str(bruto).strip())
        except (TypeError, ValueError):
            raise DadoInvalido(f"'{bruto}' não é um número de OS.")
        if n <= 0:
            raise DadoInvalido(f"'{bruto}' não é um número de OS.")
        if n not in vistos:
            vistos.append(n)
    if not vistos:
        raise DadoInvalido("Informe ao menos uma OS.")
    if len(vistos) > TETO_DE_OS:
        raise DadoInvalido(
            f"São {len(vistos)} OS; um card leva até {TETO_DE_OS}.")
    return vistos


def abrir(numeros, observacao: str | None, cliente: str | None,
          usuario: dict) -> dict:
    """Abre o card "Visita Improdutiva" na "Nova solicitação" do Financeiro."""
    lista = normalizar(numeros)

    try:
        d = formularios.definicao(SLUG)
    except formularios.FormularioNaoExiste:
        raise DadoInvalido(
            "O formulário de visita improdutiva está desligado.")
    # 🚨 O DESTINO SE CONFERE ANTES DE GRAVAR: solicitação gravada sem card é
    # pedido que ninguém vê, e aqui não há página de "recebemos" que o desculpe.
    destino = formularios.etapa_de_destino(SLUG)
    if not destino:
        raise DadoInvalido(
            "A coluna de destino no Financeiro não existe ou está desligada.")

    enviados = {
        "OS": "OS " + ", ".join(str(n) for n in lista),
        # 🚨 Quem abriu é quem está logado, nunca o que a tela mandou.
        "CONTACT_NAME": usuario["nome"],
    }
    obs = (observacao or "").strip()
    if obs:
        enviados["OBSERVACAO"] = obs[:TETO_DA_OBSERVACAO]
    nome = (cliente or "").strip()
    if nome:
        enviados["COMPANY_TITLE"] = nome[:TETO_DO_CLIENTE]

    limpo = formularios.validar(d, enviados, {})
    r = formularios.registrar(d, limpo, [], ip=None)
    card = pipeline.criar(destino["aba_id"], destino["id"],
                          solicitacao_id=r["id"], cliente_id=None,
                          atendente_id=usuario.get("id"))
    log.info("visita improdutiva: card %s (solicitacao %s) com %s OS, por %s",
             card["id"], r["id"], len(lista), usuario.get("id"))
    return {"ok": True, "card_id": card["id"], "solicitacao_id": r["id"],
            "numeros": lista, "etapa": destino["titulo"],
            "painel": destino["painel"]}
