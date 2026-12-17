# -*- coding: utf-8 -*-
r"""Histórico de alterações das abas do painel Financeiro (16/12/2026).

🔵 Dele, 16/12: *"nas abas financeiro, em ambas, botão para ver o histórico de logs de
alteração, botão sutil, pode ser um ícone"*.

SÓ LEITURA, e só do que o MoviZap já registra:
  · `pipeline_passagem` -- cada chegada e cada mudança de coluna de um card (quem, quando, de, para);
  · o desfecho do card (`pipeline_card.desfecho*`) -- quem finalizou e como;
  · na aba Serviço dos técnicos, `pagamento_pedido_log` -- cada mudança de estado de um pedido
    de pagamento (aprovado, devolvido, descartado, substituído, pago), com o motivo.

🆕 16/12 (11:50), dele: *"não encontrei o ícone para verificar os logs de alteração nos cards das
etapas do fechamento técnico - proponha e corrija se precisar"*. O que acontece com o SERVIÇO
(preparar, devolver, ciente, comprovante, arquivo, valor atualizado...) é registrado pelo FPSL em
`pagamento_evento`, e o FPSL não tem rota de leitura desse registro. O MoviZap o LÊ direto do arquivo
do banco do FPSL, aberto SÓ PARA LEITURA (`mode=ro`): o FPSL não é alterado nem reiniciado.
⚠️ É acoplamento ao arquivo e às duas tabelas do FPSL (`pagamento_evento`, `pagamento_artefato`): se
o arquivo mudar de lugar ou a leitura falhar, nada cai -- a resposta diz em `fora` que não leu.
"""
import sqlite3

from . import banco, pipeline

FPSL_DB = "/home/claude/fpsl_weso/data/fpsl.db"
ACAO_DO_SERVICO = {
    "preparar": "preparou para pagamento", "devolver": "devolveu à Movimentação", "devolver_lote": "devolveu o lote",
    "ciente": "marcou ciente", "auditar": "auditou", "revalidar": "revalidou", "atualizar_valor": "valor atualizado",
    "comprovante": "anexou o comprovante", "montar_arquivo": "montou o arquivo do Procfy", "reabrir": "reabriu o lote",
    "enviar": "marcou o pagamento como enviado", "trazer_por_pedido": "entrou pelo pedido do técnico",
    "gravar_valor_na_os": "gravou o valor na OS", "definir_desde": "mudou a data de corte", "adotar_tecnico": "técnico adotado",
    "datascope": "leu o DataScope", "datascope_aprovar": "aprovou no DataScope",
}
SEM_FPSL = "O registro dos serviços (preparar, devolver, comprovante, arquivo) não foi possível ler agora."


def _do_fpsl(artefatos: list[int] | None, limite: int) -> list[dict] | None:
    """Os eventos do FPSL. `artefatos=None` = todos (o histórico da aba); lista = os desses serviços e dos
    lotes deles. `None` na saída = não deu para ler (arquivo fora de alcance, tabela diferente)."""
    try:
        con = sqlite3.connect(f"file:{FPSL_DB}?mode=ro", uri=True, timeout=2)
    except sqlite3.Error:
        return None
    try:
        base = """SELECT e.em, e.por, e.acao, e.de, e.para, e.detalhe, e.lote_id, a.numero_os
                    FROM pagamento_evento e LEFT JOIN pagamento_artefato a ON a.id = e.artefato_id"""
        if artefatos is None:
            linhas = con.execute(base + " ORDER BY e.em DESC, e.id DESC LIMIT ?", (limite,)).fetchall()
        else:
            ids = [int(x) for x in artefatos][:500]
            if not ids:
                return []
            marcas = ",".join("?" * len(ids))
            lotes = [r[0] for r in con.execute(
                f"SELECT DISTINCT lote_id FROM pagamento_artefato WHERE id IN ({marcas}) AND lote_id IS NOT NULL", ids)]
            onde = f"e.artefato_id IN ({marcas})"
            if lotes:
                onde += f" OR (e.artefato_id IS NULL AND e.lote_id IN ({','.join('?' * len(lotes))}))"
            linhas = con.execute(base + f" WHERE {onde} ORDER BY e.em DESC, e.id DESC LIMIT ?", (*ids, *lotes, limite)).fetchall()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    saida = []
    for em, por, acao, de, para, detalhe, lote, numero_os in linhas:
        alvo = f"OS {numero_os}" if numero_os else (f"lote {lote}" if lote else "todos os serviços")
        resto = " · ".join(x for x in (_legivel(para), detalhe) if x)
        saida.append({"quando": em, "quem": por, "acao": "servico", "alvo": alvo, "de": _legivel(de),
                      "para": ACAO_DO_SERVICO.get(acao, acao), "detalhe": resto or None})
    return saida


COLUNAS = {"movimentacao": "Movimentação", "preparacao": "Preparação", "validacao": "Validação",
           "procfy": "Procfy", "enviado": "Pagamento enviado"}


def _legivel(valor):
    """🆕 16/12 (dele: "histórico: ok"): o que o FPSL grava cru vira o que a tela usa -- a coluna pelo nome
    ("preparacao" -> "Preparação") e o par "pagamento + km" em reais. O que não é um dos dois fica como veio."""
    import re
    if not isinstance(valor, str):
        return valor
    if valor in COLUNAS:
        return COLUNAS[valor]
    m = re.fullmatch(r"(\d+)\.(\d{2}) \+ (\d+)\.(\d{2})", valor.strip())
    if not m:
        return valor
    def reais(inteiro, cent):
        return "R$ " + f"{int(inteiro):,}".replace(",", ".") + "," + cent
    return f"{reais(m.group(1), m.group(2))} + {reais(m.group(3), m.group(4))} de km"


def _iso(valor):
    """A hora para ORDENAR. ⚠️ O Postgres entrega data com fuso -03:00 e o FPSL escreve texto em UTC: comparar
    os dois como texto erraria a ordem em até 3 horas. Tudo vira data com fuso antes de comparar."""
    import datetime as dt
    if isinstance(valor, dt.datetime):
        d = valor
    else:
        try:
            d = dt.datetime.fromisoformat(str(valor))
        except ValueError:
            return dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _dos_pedidos(ids: list[int] | None, limite: int) -> list[dict]:
    """O registro de estado dos pedidos de pagamento. `ids=None` = todos."""
    from . import pagamento_tecnicos as pt
    if not pt._tem_tabela() or ids == []:
        return []
    onde, valores = "", [pt.CAMPO["nome"], pt.CAMPO["sobrenome"]]
    if ids is not None:
        onde = "WHERE l.solicitacao_id = ANY(%s)"
        valores.append([int(x) for x in ids][:500])
    pedidos = banco.varios(
        f"""SELECT l.em AS quando, a.nome AS quem, 'pedido' AS acao,
                   'pedido #' || l.solicitacao_id || ' · ' || btrim(COALESCE(s.valores->>%s, '') || ' ' ||
                       COALESCE(s.valores->>%s, '')) AS alvo,
                   NULL::text AS de, l.estado AS para, l.motivo AS detalhe
              FROM pagamento_pedido_log l
              JOIN formulario_solicitacao s ON s.id = l.solicitacao_id
              LEFT JOIN atendente a ON a.id = l.por
              {onde}
             ORDER BY l.em DESC, l.id DESC LIMIT %s""", (*valores, limite))
    for e in pedidos:
        e["para"] = ESTADO_DO_PEDIDO.get(e["para"], e["para"])
    return pedidos


def do_card(artefatos: list[int], pedidos: list[int], limite: int = 200) -> dict:
    """O histórico de UM card da aba do fechamento técnico: os serviços (e o lote) dele, ou os pedidos dele."""
    eventos, fora = [], None
    if artefatos:
        do_fpsl = _do_fpsl(artefatos, limite + 1)
        if do_fpsl is None:
            fora = SEM_FPSL
        else:
            eventos += do_fpsl
    if pedidos:
        eventos += _dos_pedidos(pedidos, limite + 1)
    eventos.sort(key=lambda e: _iso(e["quando"]), reverse=True)
    return {"aba": "PNL_1.6", "titulo": None, "eventos": eventos[:limite], "tem_mais": len(eventos) > limite,
            "limite": limite, "fora": fora}

ABAS = ("PNL_1.4", "PNL_1.6")
LIMITE = 200
ESTADO_DO_PEDIDO = {"aprovado": "aprovou", "aberto": "voltou para conferência", "devolvido": "devolveu ao técnico",
                    "descartado": "descartou", "substituido": "substituiu", "pago": "marcou como pago"}


class AbaSemHistorico(LookupError):
    """Código de tela que não é uma das duas abas do Financeiro."""


def do_painel(codigo_tela: str, limite: int = LIMITE) -> dict:
    if codigo_tela not in ABAS:
        raise AbaSemHistorico(codigo_tela)
    aba = banco.um("SELECT id, titulo FROM painel_aba WHERE codigo_tela = %s", (codigo_tela,))
    if not aba:
        raise AbaSemHistorico(codigo_tela)
    limite = max(1, min(int(limite or LIMITE), 500))
    alvo = """COALESCE(NULLIF(btrim(c.titulo), ''), f.titulo, 'card') ||
              CASE WHEN c.numero_os IS NOT NULL THEN ' · OS ' || c.numero_os ELSE '' END || ' · #' || c.id"""
    de_card = """FROM pipeline_card c
                 LEFT JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
                 LEFT JOIN formulario f ON f.id = s.formulario_id"""
    eventos = banco.varios(
        f"""SELECT p.em AS quando, a.nome AS quem,
                   CASE WHEN p.de_etapa IS NULL THEN 'chegou' ELSE 'moveu' END AS acao,
                   {alvo} AS alvo, p.de_titulo AS de, p.para_titulo AS para, NULL::text AS detalhe
              FROM pipeline_passagem p JOIN pipeline_card c ON c.id = p.card_id
              LEFT JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
              LEFT JOIN formulario f ON f.id = s.formulario_id
              LEFT JOIN atendente a ON a.id = p.quem
             WHERE c.aba_id = %s
             ORDER BY p.em DESC, p.id DESC LIMIT %s""", (aba["id"], limite + 1))
    eventos += banco.varios(
        f"""SELECT c.desfecho_em AS quando, a.nome AS quem, 'finalizou' AS acao,
                   {alvo} AS alvo, NULL::text AS de, c.desfecho AS para, NULL::text AS detalhe
              {de_card}
              LEFT JOIN atendente a ON a.id = c.desfecho_por
             WHERE c.aba_id = %s AND c.desfecho IS NOT NULL
             ORDER BY c.desfecho_em DESC LIMIT %s""", (aba["id"], limite + 1))
    for e in eventos:
        if e["acao"] == "finalizou":
            e["para"] = pipeline.DESFECHOS.get(e["para"], e["para"])
    fora = None
    if codigo_tela == "PNL_1.6":
        eventos += _dos_pedidos(None, limite + 1)
        do_fpsl = _do_fpsl(None, limite + 1)
        if do_fpsl is None:
            fora = SEM_FPSL
        else:
            eventos += do_fpsl
    eventos.sort(key=lambda e: _iso(e["quando"]), reverse=True)
    return {"aba": codigo_tela, "titulo": aba["titulo"], "eventos": eventos[:limite],
            "tem_mais": len(eventos) > limite, "limite": limite, "fora": fora}
