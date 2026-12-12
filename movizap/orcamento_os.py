"""O orçamento grava o valor na OS ao ser salvo (11/12/2026).

🔵 Dele (11/12): *"proponha regra que altere o orçamento, no ato de salvá-lo já
dispara alteração do valor para a OS"* · *"com isso libero o financeiro e
previno recall de orçamento com OS"* · e, aprovada a proposta: *"siga com as
duas propostas"*.

O CAMINHO: `orcamento.valores_por_os` reparte as linhas entre as OS do
orçamento -> para cada OS, `fpsl_ponte.gravar_valores_de_servico` (o FPSL fala
com o Harmonit, altera a linha de PAGAMENTO DE TECNICO e a de KM, relê e
confirma) -> o resultado fica em `orcamento.os_gravacao`, e é o que a tela
mostra.

🚨 O ORÇAMENTO NUNCA DEPENDE DISTO: ele já foi salvo quando esta função roda, e
nada aqui levanta. OS que não mudou vira "OS não atualizada" com o motivo, e há
"gravar de novo".
🚨 INTERRUPTOR (`config.orcamento_escreve_os`): nasce DESLIGADO. Desligado,
nada é escrito e nada é dito na tela.
⚠️ CANCELAR o orçamento NÃO mexe na OS: só o vínculo sai.
"""
import json
import logging

from . import banco, orcamento

log = logging.getLogger("movizap.orcamento.os")

CHAVE = "orcamento_escreve_os"


def ligado() -> bool:
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE,))
    return bool(linha) and str(linha["valor"]).strip() == "1"


def definir(ligar: bool) -> bool:
    banco.executar(
        """INSERT INTO config (chave, valor, atualizado_em) VALUES (%s, %s, now())
           ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor, atualizado_em = now()""",
        (CHAVE, "1" if ligar else "0"))
    return ligado()


def _guardar(orcamento_id: int, saida: dict) -> None:
    banco.executar(
        "UPDATE orcamento SET os_gravacao = %s, os_gravada_em = now() WHERE id = %s",
        (json.dumps(saida, ensure_ascii=False), orcamento_id))


def gravar(orcamento_id: int, *, por: str | None = None) -> dict:
    """Grava na(s) OS o que o orçamento diz. Devolve `{"ligado", "os": [...],
    "motivo"}`; cada item de `os` traz `numero_os`, `ok`, `mudou`, `motivo` e
    os valores pedidos. 🚨 Nunca levanta."""
    try:
        if not ligado():
            return {"ligado": False, "os": []}
        guardado = orcamento.por_id(orcamento_id)
        if not guardado:
            return {"ligado": True, "os": [], "motivo": "orçamento não encontrado"}
        if guardado.get("cancelado_em"):
            return {"ligado": True, "os": [], "motivo": "orçamento cancelado não grava na OS"}
        plano = orcamento.valores_por_os(guardado["itens"], guardado.get("ordens_os"))
        if plano.get("indefinido"):
            saida = {"ligado": True, "os": [], "motivo": plano["indefinido"]}
            _guardar(orcamento_id, saida)
            return saida

        from . import fpsl_ponte
        detalhe = f"orçamento nº {guardado['numero']} v{guardado.get('versao') or 1}"
        linhas = []
        for numero_os, v in plano["por_os"].items():
            r = fpsl_ponte.gravar_valores_de_servico(
                numero_os, v["pagamento"] / 100, v["km"] / 100, por=por, detalhe=detalhe)
            linhas.append({
                "numero_os": numero_os, "ok": bool(r.get("ok")),
                "mudou": bool(r.get("mudou")), "motivo": r.get("motivo"),
                "causa": r.get("causa"),
                "pagamento_centavos": v["pagamento"], "km_centavos": v["km"]})
            if not r.get("ok"):
                log.warning("orçamento nº %s: a OS %s não foi atualizada: %s",
                            guardado["numero"], numero_os, r.get("motivo"))
        saida = {"ligado": True, "os": linhas}
        _guardar(orcamento_id, saida)
        return saida
    except Exception as e:  # noqa: BLE001 -- o orçamento já está salvo
        log.exception("orçamento %s: a gravação na OS quebrou", orcamento_id)
        return {"ligado": True, "os": [],
                "motivo": f"não consegui gravar na OS agora ({e.__class__.__name__})"}
