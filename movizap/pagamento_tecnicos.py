"""Pagamento técnicos — os pedidos do formulário agrupados por técnico e semana.

🔵 10/12/2026, dele (mockup aprovado: *"mockup perfeito"*), as 9 respostas:
1. *"o fechamento é semanal, pago toda sexta-feira ou último dia útil da semana,
   então o trabalho dessa semana será pago amanhã"* -> grupo = técnico × DIA DE
   PAGAMENTO (a sexta da semana do pedido; pedido de sábado/domingo vai para a
   sexta seguinte; pedido aberto de semana que já passou entra no próximo
   pagamento, com selo). ⚠️ Feriado NÃO entra: não há calendário no sistema
   (`horas_uteis.py` mede o mesmo); quando houver, é aqui (`dia_de_pagamento`).
2. *"estando certo e com valor batendo com a OS, tranquilo"* -> orçamento da
   numeração antiga (fora do MoviZap) NÃO é divergência quando as OS estão no
   Serviço dos técnicos e o valor bate com o ERP.
3. os pedidos abertos vão para a coluna -> `scripts/pagamento_tecnicos_levar_1012.py`.
4. *"até pela regra que usuários não podem ser técnicos pagos"* -> pedido de
   usuário interno (nome de atendente, sem ficha de técnico) e de teste vão para
   "À parte" e NÃO somam.
5. *"a operadora precisa saber o que diverge para arrumar"* -> não há regra de
   quem ganha: cada divergência é dita CAMPO A CAMPO (pedido × orçamento × ERP).
6. duplicado -> o pedido diz "a OS N também foi pedida no #M em dd/mm" e a tela
   oferece substituir o anterior por este (o anterior fica no log, não some).
7. o formulário NÃO muda.
8. *"aprova com notificação na tela se operador ler e concordar ou eliminar o
   que não estiver de acordo"* -> `previa_do_preparar`: o Preparar do Serviço dos
   técnicos lista o que diverge e a operadora concorda ou tira do lote.
9. *"um grupo chamado 'sem técnico identificado' apenas para visual, não
   possível gerar pagamentos"* -> `grupos()['sem_tecnico']`, sem ação nenhuma.

As chaves do formulário são os campos do Bitrix (formulário 336,
`pagamento-tecnicos`) -- ver `CAMPO`. O ERP é o quadro do Serviço dos técnicos
(`fpsl_ponte.quadro_do_pagamento`): pagamento + km por OS.

🚨 NADA AQUI PAGA, ENVIA OU ESCREVE NO ERP. Grava só o estado do pedido
(`pagamento_pedido`, migração 146) e anda o card do pipeline.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
import unicodedata

from . import banco

log = logging.getLogger("movizap.pagamento_tecnicos")

FUSO = dt.timezone(dt.timedelta(hours=-3))
SLUG = "pagamento-tecnicos"
CHAVE_ETAPA = "pagamento_tecnicos_etapa_id"

CAMPO = {
    "nome": "CONTACT_NAME",
    "sobrenome": "CONTACT_LAST_NAME",
    "cpf": "CONTACT_UF_CRM_1646331183902",
    "cnpj": "CONTACT_UF_CRM_1647878128",
    "orcamentos": "DEAL_UF_CRM_DEAL_1729011424110",
    "os": "DEAL_UF_CRM_DEAL_1707489721530",
    "valor": "DEAL_UF_CRM_DEAL_1704743556137",
    "detalhe": "DEAL_COMMENTS",
}

ESTADOS = ("aberto", "aprovado", "descartado", "devolvido", "substituido", "pago")
FORA_DA_SOMA = ("descartado", "substituido")


class Recusa(Exception):
    """Recusa com frase para a tela."""


# ----------------------------------------------------------------- os campos
def digitos(texto) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def numeros(valor) -> list[int]:
    """`["17166", "17167,17168"]`, `"17150 17151"` -> [17166, 17167, 17168]."""
    if valor is None:
        return []
    itens = valor if isinstance(valor, list) else [valor]
    saida: list[int] = []
    for item in itens:
        for pedaco in re.findall(r"\d+", str(item)):
            n = int(pedaco)
            if n and n not in saida:
                saida.append(n)
    return saida


def centavos(texto) -> int | None:
    """Dinheiro escrito pelo técnico: "1.010,10", "156,60", "R$ 300", "239.40".
    🚨 Inteiros, nunca float: centavo some em soma de float."""
    s = re.sub(r"[^\d,.]", "", str(texto or ""))
    if not s:
        return None
    if "," in s:
        inteiro, _, frac = s.replace(".", "").rpartition(",")
    elif "." in s and len(s.rsplit(".", 1)[1]) == 2:
        inteiro, _, frac = s.rpartition(".")
        inteiro = inteiro.replace(".", "")
    else:
        inteiro, frac = s.replace(".", ""), ""
    frac = (frac + "00")[:2]
    try:
        return int(inteiro or "0") * 100 + int(frac)
    except ValueError:
        return None


def brl(c: int | None) -> str:
    if c is None:
        return "—"
    s = f"{abs(c) // 100:,}".replace(",", ".")
    return f"{'-' if c < 0 else ''}R$ {s},{abs(c) % 100:02d}"


def _sem_acento(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def mascarar(doc: str) -> str:
    d = digitos(doc)
    if len(d) == 11:
        return "***.***.***-" + d[-2:]
    if len(d) == 14:
        return "**.***.***/" + d[8:12] + "-**"
    return ""


# -------------------------------------------------------- o dia de pagamento
def dia_de_pagamento(dia: dt.date) -> dt.date:
    """A sexta da semana do dia (seg–sex); sábado e domingo vão à sexta seguinte."""
    wd = dia.weekday()
    return dia + dt.timedelta(days=(4 - wd) if wd <= 4 else (11 - wd))


def _data_local(quando) -> dt.date:
    if isinstance(quando, dt.datetime):
        if quando.tzinfo:
            quando = quando.astimezone(FUSO)
        return quando.date()
    return quando


# ------------------------------------------------------------- a conferência
def normalizar(sol: dict) -> dict:
    v = sol.get("valores") or {}
    nome = " ".join(x for x in (str(v.get(CAMPO["nome"]) or "").strip(),
                                str(v.get(CAMPO["sobrenome"]) or "").strip()) if x)
    # "Franck Salustiano" + "Salustiano" não vira "Franck Salustiano Salustiano"
    partes = nome.split()
    if len(partes) >= 2 and partes[-1] == partes[-2]:
        nome = " ".join(partes[:-1])
    return {
        "id": sol["id"],
        "criada_em": sol.get("criada_em"),
        "data": _data_local(sol.get("criada_em")) if sol.get("criada_em") else None,
        "nome": nome,
        "cpf": digitos(v.get(CAMPO["cpf"])),
        "cnpj": digitos(v.get(CAMPO["cnpj"])),
        "orcamentos": numeros(v.get(CAMPO["orcamentos"])),
        "os": numeros(v.get(CAMPO["os"])),
        "valor": centavos(v.get(CAMPO["valor"])),
        "valor_texto": str(v.get(CAMPO["valor"]) or ""),
        "detalhe": str(v.get(CAMPO["detalhe"]) or "").strip(),
        "card_id": sol.get("card_id"),
        "etapa_id": sol.get("etapa_id"),
        "desfecho": sol.get("desfecho"),
    }


def eh_teste(p: dict) -> bool:
    n = _sem_acento(p.get("nome"))
    return n.startswith("zz teste") or n.split()[:1] == ["teste"] or "zz teste" in n


def _interno(p: dict, internos: set) -> bool:
    n = _sem_acento(p.get("nome"))
    primeiro = n.split()[0] if n else ""
    return bool(n) and (n in internos or primeiro in internos)


def conferir_pedido(p: dict, *, ficha: dict | None, orcamentos: dict,
                    artefatos: dict | None, outros: list[dict]) -> dict:
    """As divergências de UM pedido, campo a campo. `info` não trava nada."""
    div: list[dict] = []
    info: list[str] = []

    def d(campo, texto, pedido=None, outro=None, fonte=None):
        div.append({"campo": campo, "texto": texto, "pedido": pedido,
                    "outro": outro, "fonte": fonte})

    # o orçamento
    orc_os: list[int] = []
    orc_total = 0
    orc_achados = 0
    for n in p["orcamentos"]:
        o = orcamentos.get(n)
        if not o:
            info.append(f"orçamento {n} fora do MoviZap (numeração antiga)")
            continue
        if o.get("cancelado"):
            d("orcamento", f"orçamento {n} foi cancelado", n, None, "orçamento")
            continue
        orc_achados += 1
        orc_total += int(o.get("total_centavos") or 0)
        orc_os += [int(x) for x in (o.get("ordens_os") or [])]
        if ficha and o.get("tecnico_contato_id") and o["tecnico_contato_id"] != ficha["contato_id"]:
            d("tecnico", f"orçamento {n} é de outro técnico", p["nome"],
              o.get("tecnico_nome") or f"contato {o['tecnico_contato_id']}", "orçamento")
    if orc_achados:
        so_pedido = [x for x in p["os"] if x not in orc_os]
        so_orc = [x for x in orc_os if x not in p["os"]]
        if so_pedido:
            d("os", "OS no pedido e fora do orçamento: " + ", ".join(map(str, so_pedido)),
              p["os"], orc_os, "orçamento")
        if so_orc:
            d("os", "OS do orçamento que o pedido não trouxe: " + ", ".join(map(str, so_orc)),
              p["os"], orc_os, "orçamento")
        if p["valor"] is not None and p["valor"] != orc_total:
            d("valor", f"pedido {brl(p['valor'])}, orçamento {brl(orc_total)} "
                       f"({'a mais' if p['valor'] > orc_total else 'a menos'} "
                       f"{brl(abs(p['valor'] - orc_total))})",
              p["valor"], orc_total, "orçamento")

    # o ERP (Serviço dos técnicos)
    erp_total = None
    if artefatos is None:
        info.append("o ERP não respondeu agora: valor do ERP não conferido")
    else:
        fora = [x for x in p["os"] if x not in artefatos]
        if fora:
            d("os_erp", "OS fora do Serviço dos técnicos: " + ", ".join(map(str, fora)),
              fora, None, "ERP")
        dentro = [artefatos[x] for x in p["os"] if x in artefatos]
        if dentro:
            erp_total = sum(int(round((a.get("valor_pagamento") or 0) * 100))
                            + int(round((a.get("valor_km") or 0) * 100)) for a in dentro)
        for x in p["os"]:
            a = artefatos.get(x)
            if not a:
                continue
            # 🆕 11/12, dele: *"exiba ela neste, mas informe isso"*.
            if a.get("antes_do_corte"):
                info.append(f"OS {x} é anterior à data de corte do Serviço dos técnicos"
                            + (f" ({a['data_os'][:10]})" if a.get("data_os") else "")
                            + ": entrou pelo pedido do técnico")
            if a.get("tecnico_id") is None:
                info.append(f"OS {x} sem técnico no ERP: o pedido aponta {p['nome'] or 'o técnico'}")
            elif ficha and ficha.get("harmonit_tecnico_id") and a["tecnico_id"] != ficha["harmonit_tecnico_id"]:
                d("tecnico", f"OS {x} é de outro técnico no ERP ({a.get('tecnico_nome') or a['tecnico_id']})",
                  p["nome"], a.get("tecnico_nome"), "ERP")
        if dentro and not fora and p["valor"] is not None and erp_total != p["valor"]:
            d("valor", f"pedido {brl(p['valor'])}, ERP {brl(erp_total)} "
                       f"({'a mais' if p['valor'] > erp_total else 'a menos'} "
                       f"{brl(abs(p['valor'] - erp_total))})",
              p["valor"], erp_total, "ERP")

    if p["valor"] is None:
        d("valor", f"valor do pedido ilegível: \"{p['valor_texto']}\"", p["valor_texto"], None, "pedido")

    # o duplicado: a mesma OS em outro pedido que não foi descartado/substituído
    duplicado = []
    for o in outros:
        comuns = [x for x in p["os"] if x in o["os"]]
        if comuns:
            duplicado.append({"pedido_id": o["id"], "os": comuns,
                              "data": o["data"].strftime("%d/%m") if o.get("data") else "",
                              "anterior": o["id"] < p["id"]})
    for dup in duplicado:
        d("duplicado", f"OS {', '.join(map(str, dup['os']))} também pedida no #{dup['pedido_id']}"
                       f"{' em ' + dup['data'] if dup['data'] else ''}",
          p["id"], dup["pedido_id"], "pedidos")

    return {"divergencias": div, "info": info, "duplicado": duplicado,
            "erp_centavos": erp_total, "orcamento_centavos": orc_total if orc_achados else None,
            "conferido": not div}


def montar(solicitacoes: list[dict], *, fichas: dict, orcamentos: dict,
           artefatos: dict | None, internos: set, estados: dict,
           etapa_id: int | None, hoje: dt.date,
           de: dt.date | None = None, ate: dt.date | None = None) -> dict:
    """Os grupos da coluna. Puro: tudo que lê vem por parâmetro (o teste usa o
    formato REAL das linhas).

    🆕 16/12 (dele: *"filtro de data do formulário pedido"*): `de`/`ate` filtram pela DATA DO PEDIDO
    (o dia em que o formulário chegou, no nosso fuso; os dois dias entram). O filtro vale para o que a
    coluna MOSTRA e soma; a conferência de duplicado continua olhando todos os pedidos. O que ficou
    fora é contado (`fora_do_periodo`)."""
    proximo = dia_de_pagamento(hoje)
    todos = [normalizar(s) for s in solicitacoes]
    for p in todos:
        e = estados.get(p["id"]) or {}
        p["estado"] = e.get("estado") or "aberto"
        p["motivo"] = e.get("motivo")
        p["substituido_por"] = e.get("substituido_por")
        # 🆕 18/12 (item 30 b dele: filtro pela data da APROVAÇÃO no card da Movimentação): só o pedido
        # que ESTÁ aprovado tem data de aprovação; desfeito ou devolvido depois não conta.
        aprov = e.get("aprovado_em") if p["estado"] == "aprovado" else None
        p["aprovado_data"] = _data_local(aprov) if aprov else None
    vivos = [p for p in todos if p["estado"] not in FORA_DA_SOMA]
    na_coluna = [p for p in todos if etapa_id and p["etapa_id"] == etapa_id and not p["desfecho"]]
    total_na_coluna = len(na_coluna)
    if de or ate:
        na_coluna = [p for p in na_coluna
                     if p["data"] and (not de or p["data"] >= de) and (not ate or p["data"] <= ate)]

    grupos: dict[int, dict] = {}
    sem_tecnico = {"titulo": "sem técnico identificado", "pedidos": [], "pedido_centavos": 0}
    a_parte: list[dict] = []
    for p in na_coluna:
        ficha = fichas.get(p["cpf"]) or fichas.get(p["cnpj"])
        outros = [o for o in vivos if o["id"] != p["id"]]
        c = conferir_pedido(p, ficha=ficha, orcamentos=orcamentos,
                            artefatos=artefatos, outros=outros)
        pag = dia_de_pagamento(p["data"]) if p["data"] else proximo
        linha = {
            "id": p["id"], "card_id": p["card_id"],
            "data": p["data"].strftime("%d/%m") if p["data"] else "",
            # 16/12: a data inteira, para o filtro "de/até" do card aberto do técnico.
            "data_iso": p["data"].isoformat() if p["data"] else None,
            # 🆕 18/12: o dia da aprovação (no nosso fuso), para o filtro "da aprovação" da Movimentação.
            "aprovado_iso": p["aprovado_data"].isoformat() if p.get("aprovado_data") else None,
            "nome": p["nome"], "os": p["os"], "orcamentos": p["orcamentos"],
            "valor_centavos": p["valor"], "valor": brl(p["valor"]),
            "detalhe": p["detalhe"], "estado": p["estado"], "motivo": p["motivo"],
            "substituido_por": p["substituido_por"],
            "erp_centavos": c["erp_centavos"], "erp": brl(c["erp_centavos"]),
            "divergencias": c["divergencias"], "info": c["info"],
            "duplicado": c["duplicado"], "conferido": c["conferido"],
            "atrasado_de": pag.strftime("%d/%m") if pag < proximo else None,
            # 🆕 16/12 (fluxo): OS do pedido que não está nos serviços (aprovar não a leva a lugar nenhum), e as
            # que JÁ saíram da Movimentação (aprovação com serviço adiante não se desfaz).
            "sem_servico": [n for n in p["os"] if artefatos is not None and n not in artefatos],
            "ja_seguiu": [{"numero_os": n, "coluna": artefatos[n].get("coluna")} for n in p["os"]
                          if artefatos and n in artefatos and artefatos[n].get("coluna") not in (None, "movimentacao")],
        }
        linha["pode_desfazer"] = not linha["ja_seguiu"]
        if eh_teste(p):
            a_parte.append({**linha, "por_que": "pedido de teste"})
            continue
        if not ficha:
            if _interno(p, internos):
                a_parte.append({**linha, "por_que": "usuário interno não é técnico pago"})
            else:
                sem_tecnico["pedidos"].append(linha)
                if p["estado"] not in FORA_DA_SOMA and p["valor"]:
                    sem_tecnico["pedido_centavos"] += p["valor"]
            continue
        g = grupos.setdefault(ficha["contato_id"], {
            "tecnico_contato_id": ficha["contato_id"], "tecnico": ficha.get("nome") or p["nome"],
            "harmonit_tecnico_id": ficha.get("harmonit_tecnico_id"),
            "documento": mascarar(p["cpf"] or p["cnpj"]),
            "dia_de_pagamento": proximo.strftime("%d/%m"),
            "pedidos": [], "pedido_centavos": 0, "erp_centavos": 0,
            "aprovado_centavos": 0, "conferidos": 0, "para_resolver": 0, "aprovados": 0,
            "os": 0, "encerrados": [],
        })
        g["pedidos"].append(linha)
        if p["estado"] in FORA_DA_SOMA:
            continue
        g["os"] += len(p["os"])
        g["pedido_centavos"] += p["valor"] or 0
        g["erp_centavos"] += c["erp_centavos"] or 0
        if p["estado"] == "aprovado":
            g["aprovados"] += 1
            g["aprovado_centavos"] += p["valor"] or 0
        elif c["conferido"]:
            g["conferidos"] += 1
        else:
            g["para_resolver"] += 1
    # 🆕 16/12 (dele, etapa 6: "ok"): os pedidos ENCERRADOS do técnico (pagos, descartados) ficam no card dele,
    # só para consulta. Não somam e não voltam para a lista de trabalho.
    for p in todos:
        if not (etapa_id and p["etapa_id"] == etapa_id and p["desfecho"]):
            continue
        ficha = fichas.get(p["cpf"]) or fichas.get(p["cnpj"])
        g = grupos.get(ficha["contato_id"]) if ficha else None
        if g is not None:
            g["encerrados"].append({"id": p["id"], "data": p["data"].strftime("%d/%m") if p["data"] else "",
                                    "os": p["os"], "valor": brl(p["valor"]), "estado": p["estado"], "motivo": p["motivo"],
                                    # ⚠️ Pedido finalizado antes de 10/12 não tem estado gravado ("aberto"): quem diz como
                                    # ele terminou é o desfecho do card. Sem isto a lista de encerrados dizia "aberto".
                                    "desfecho": DESFECHO_POR_EXTENSO.get(p["desfecho"], p["desfecho"])})
    lista = sorted(grupos.values(), key=lambda g: _sem_acento(g["tecnico"]))
    for g in lista:
        g["pedido"] = brl(g["pedido_centavos"])
        g["erp"] = brl(g["erp_centavos"])
        g["aprovado"] = brl(g["aprovado_centavos"])
    sem_tecnico["pedido"] = brl(sem_tecnico["pedido_centavos"])
    return {
        "dia_de_pagamento": proximo.strftime("%d/%m"),
        "grupos": lista,
        "sem_tecnico": sem_tecnico,
        "a_parte": a_parte,
        "pedidos": sum(len(g["pedidos"]) for g in lista),
        "pedido_centavos": sum(g["pedido_centavos"] for g in lista),
        "erp_centavos": sum(g["erp_centavos"] for g in lista),
        "pedido": brl(sum(g["pedido_centavos"] for g in lista)),
        "erp": brl(sum(g["erp_centavos"] for g in lista)),
        "erp_respondeu": artefatos is not None,
        "periodo": {"de": de.isoformat() if de else None, "ate": ate.isoformat() if ate else None},
        "fora_do_periodo": total_na_coluna - len(na_coluna),
    }


def previa_do_preparar(ids_artefatos: list[int], *, artefatos_por_id: dict,
                       pedidos: list[dict]) -> dict:
    """🔵 Resposta 8: o que o lote leva SEM acordo -- OS sem pedido aprovado, ou
    com pedido que diverge. Nada é barrado: a tela mostra e a operadora
    concorda ou tira. `pedidos` = linhas de `montar()` (grupos e sem técnico)."""
    por_os: dict[int, dict] = {}
    for p in pedidos:
        if p["estado"] in FORA_DA_SOMA:
            continue
        for x in p["os"]:
            por_os.setdefault(x, p)
    pendencias = []
    for aid in ids_artefatos:
        a = artefatos_por_id.get(int(aid))
        if not a:
            pendencias.append({"artefato_id": aid, "numero_os": None,
                               "texto": "artefato não está mais no quadro"})
            continue
        if a.get("tecnico_id") is None:
            pendencias.append({"artefato_id": aid, "numero_os": a["numero_os"],
                               "texto": "sem técnico identificado: não gera pagamento",
                               "trava": True})
            continue
        # 🆕 16/12 (dele): *"só as aprovadas seguem"*. Deixou de ser aviso e virou TRAVA: serviço sem pedido
        # aprovado não entra no lote (a rota do Preparar recusa o mesmo, `sem_pedido_aprovado`).
        p = por_os.get(a["numero_os"])
        if not p:
            pendencias.append({"artefato_id": aid, "numero_os": a["numero_os"], "trava": True,
                               "texto": "sem pedido aprovado: o técnico não pediu o pagamento desta OS"})
        elif p["estado"] != "aprovado":
            pendencias.append({"artefato_id": aid, "numero_os": a["numero_os"], "trava": True,
                               "pedido_id": p["id"], "texto": f"pedido #{p['id']} ainda sem pedido aprovado na coluna Pagamento técnicos"})
    return {"pendencias": pendencias,
            "sem_pendencia": [aid for aid in ids_artefatos
                              if not any(x["artefato_id"] == aid for x in pendencias)]}


# ------------------------------------------------------------ a leitura real
def etapa_id() -> int | None:
    """A coluna "Pagamento técnicos" (migração 146). Sem a migração: None, e
    tudo se comporta como antes."""
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_ETAPA,))
    except Exception:  # noqa: BLE001
        return None
    try:
        return int(linha["valor"]) if linha and linha.get("valor") else None
    except (TypeError, ValueError):
        return None


def _tem_tabela() -> bool:
    return bool(banco.um("SELECT to_regclass('pagamento_pedido') AS t")["t"])


_ERP_LIDO: dict = {"em": None}


def _artefatos_do_erp() -> dict | None:
    from . import fpsl_ponte
    try:
        q = fpsl_ponte.quadro_do_pagamento()
    except Exception as e:  # noqa: BLE001
        log.warning("pagamento técnicos: o quadro do ERP não respondeu: %s", e)
        _ERP_LIDO["em"] = None
        return None
    # 16/12: de QUANDO são os valores do ERP -- o carimbo da varredura do FPSL que os trouxe.
    _ERP_LIDO["em"] = q.get("varrido_em")
    saida: dict[int, dict] = {}
    for col in q.get("colunas") or []:
        for card in col.get("cards") or []:
            for a in card.get("artefatos") or []:
                if a.get("numero_os"):
                    saida[int(a["numero_os"])] = {**a, "coluna": col.get("chave")}
    return saida


# 🆕 11/12, dele: *"Se tiver alguma OS antes [do corte] exiba ela neste, mas
# informe isso - e se houver pedido de técnico de OS antes da data corte,
# consulte apenas ela - para as próximas"*. Pedido ABERTO NA COLUNA cuja OS não
# está no Serviço dos técnicos faz o MoviZap pedir ao FPSL só aquela OS.
# ⚠️ OS que o FPSL não tem (sem valor, fora do cache, número errado) seria
# pedida de novo a cada abertura da tela: a memória abaixo espera 10 min.
_PEDIDAS: dict[int, float] = {}
_ESPERA_S = 600


def _trazer_os_dos_pedidos(solicitacoes: list[dict], estados: dict,
                           artefatos: dict | None, etapa: int | None,
                           agora: float | None = None) -> dict | None:
    """Devolve os artefatos, relidos se alguma OS de pedido entrou no quadro.
    🚨 Nunca levanta: a tela do pagamento não cai porque a ponte falhou."""
    if artefatos is None or not etapa:
        return artefatos
    import time
    agora = time.monotonic() if agora is None else agora
    por_pedido: dict[int, list[int]] = {}
    for s in solicitacoes:
        if s.get("etapa_id") != etapa or s.get("desfecho"):
            continue
        if ((estados.get(s["id"]) or {}).get("estado") or "aberto") in FORA_DA_SOMA + ("pago",):
            continue
        p = normalizar(s)
        if eh_teste(p):
            continue
        for n in p["os"]:
            if n not in artefatos and agora - _PEDIDAS.get(n, -1e12) > _ESPERA_S:
                por_pedido.setdefault(s["id"], []).append(n)
    if not por_pedido:
        return artefatos
    from . import fpsl_ponte
    entrou = False
    for pedido_id, numeros in por_pedido.items():
        for n in numeros:
            _PEDIDAS[n] = agora
        try:
            r = fpsl_ponte.trazer_os_do_pedido(numeros, pedido=f"pedido #{pedido_id}",
                                               por="pagamento técnicos")
        except Exception as e:  # noqa: BLE001
            log.warning("pedido %s: não consegui trazer as OS %s: %s", pedido_id, numeros, e)
            continue
        if not r.get("ok"):
            log.warning("pedido %s: o FPSL não trouxe as OS %s: %s", pedido_id, numeros,
                        r.get("motivo"))
            continue
        if "no_quadro" in (r.get("os") or {}).values():
            entrou = True
    return _artefatos_do_erp() if entrou else artefatos


def carregar() -> dict:
    """Lê o banco e o ERP no formato que `montar` recebe."""
    solicitacoes = banco.varios(
        """SELECT s.id, s.criada_em, s.valores, c.id AS card_id, c.etapa_id, c.desfecho
             FROM formulario_solicitacao s
             JOIN formulario f ON f.id = s.formulario_id
             LEFT JOIN pipeline_card c ON c.solicitacao_id = s.id
            WHERE f.slug = %s ORDER BY s.id""", (SLUG,))
    fichas: dict[str, dict] = {}
    for f in banco.varios(
            """SELECT f.contato_id, f.cpf, f.cnpj, c.nome, c.harmonit_tecnico_id
                 FROM tecnico_ficha f JOIN contato c ON c.id = f.contato_id"""):
        for doc in (digitos(f["cpf"]), digitos(f["cnpj"])):
            if doc and set(doc) != {"0"}:  # zero não é documento
                fichas.setdefault(doc, f)
    orcamentos = {o["numero"]: {**o, "cancelado": o["cancelado_em"] is not None}
                  for o in banco.varios(
                      """SELECT o.numero, o.tecnico_contato_id, o.total_centavos, o.ordens_os,
                                o.cancelado_em, c.nome AS tecnico_nome
                           FROM orcamento o LEFT JOIN contato c ON c.id = o.tecnico_contato_id""")}
    internos = set()
    for a in banco.varios("SELECT nome FROM atendente"):
        n = _sem_acento(a["nome"])
        if n:
            internos.add(n)
            if len(n.split()) == 1:
                internos.add(n)
    estados = {}
    if _tem_tabela():
        # 🆕 18/12: `aprovado_em` = a última vez que o pedido foi APROVADO (log); pedido aprovado antes de
        # existir o log cai no `atualizado_em`, que é quando o estado atual foi gravado.
        estados = {e["solicitacao_id"]: e for e in banco.varios(
            """SELECT p.solicitacao_id, p.estado, p.motivo, p.substituido_por,
                      COALESCE((SELECT max(l.em) FROM pagamento_pedido_log l
                                 WHERE l.solicitacao_id = p.solicitacao_id
                                   AND l.estado = 'aprovado'),
                               CASE WHEN p.estado = 'aprovado' THEN p.atualizado_em END)
                          AS aprovado_em
                 FROM pagamento_pedido p""")}
    artefatos = _trazer_os_dos_pedidos(solicitacoes, estados, _artefatos_do_erp(), etapa_id())
    return {"solicitacoes": solicitacoes, "fichas": fichas, "orcamentos": orcamentos,
            "artefatos": artefatos, "internos": internos, "estados": estados}


def grupos(hoje: dt.date | None = None, de: dt.date | None = None, ate: dt.date | None = None) -> dict:
    d = carregar()
    saida = montar(d["solicitacoes"], fichas=d["fichas"], orcamentos=d["orcamentos"],
                   artefatos=d["artefatos"], internos=d["internos"], estados=d["estados"],
                   etapa_id=etapa_id(), hoje=hoje or dt.datetime.now(FUSO).date(), de=de, ate=ate)
    # 🆕 16/12 (dele: *"a data atual da origem dos valores"*): quando o ERP foi lido pela última vez.
    saida["erp_lido_em"] = _ERP_LIDO["em"] if d["artefatos"] is not None else None
    return saida


def por_tecnico(hoje: dt.date | None = None) -> dict:
    """Para o Serviço dos técnicos: por técnico do ERP, o que ele pediu."""
    g = grupos(hoje)
    saida: dict[str, dict] = {}
    # 🆕 17/12 (auditoria do Financeiro): O PEDIDO POR OS. O card da Movimentação
    # comparava o total pedido pelo técnico (todos os pedidos) com o ERP só das
    # OS que estavam nele -- desde 16/12 só o pedido APROVADO segue, então o
    # card tem uma parte das OS e o selo "pedido difere do ERP" saía falso
    # (Franck: R$ 2.126,40 pedidos x R$ 680,00 no card, e o aprovado batia).
    # Com este índice a tela soma só os pedidos das OS que o card tem, e usa a
    # MESMA comparação pedido x ERP que a coluna Pagamento técnicos já faz.
    # 🚨 Inclui o grupo SEM cadastro no Harmonit: sem isso o card "não
    # cadastrados no Harmonit" dizia "não há a quem pagar" com pedido aprovado.
    por_os: dict[str, list] = {}
    for grupo in g["grupos"]:
        for p in grupo["pedidos"]:
            if p["estado"] in FORA_DA_SOMA:
                continue
            resumo = {"id": p["id"], "tecnico": grupo.get("tecnico"),
                      "os": sorted(p["os"]), "estado": p["estado"],
                      "valor_centavos": p["valor_centavos"], "valor": p["valor"],
                      "erp_centavos": p.get("erp_centavos"),
                      # 🆕 18/12: os dias do pedido e da aprovação (ISO, nosso fuso), para o filtro do card.
                      "pedido_iso": p.get("data_iso"), "aprovado_iso": p.get("aprovado_iso")}
            for numero in p["os"]:
                por_os.setdefault(str(numero), []).append(resumo)
    for grupo in g["grupos"]:
        if not grupo.get("harmonit_tecnico_id"):
            continue
        os_pedidas = sorted({x for p in grupo["pedidos"] if p["estado"] not in FORA_DA_SOMA
                             for x in p["os"]})
        saida[str(grupo["harmonit_tecnico_id"])] = {
            "pedido": grupo["pedido"], "pedido_centavos": grupo["pedido_centavos"],
            "aprovado": grupo["aprovado"], "aprovado_centavos": grupo["aprovado_centavos"],
            "os_pedidas": os_pedidas, "para_resolver": grupo["para_resolver"],
            "dia_de_pagamento": grupo["dia_de_pagamento"]}
    return {"tecnicos": saida, "dia_de_pagamento": g["dia_de_pagamento"], "por_os": por_os}


def previa(ids_artefatos: list[int], hoje: dt.date | None = None) -> dict:
    d = carregar()
    g = montar(d["solicitacoes"], fichas=d["fichas"], orcamentos=d["orcamentos"],
               artefatos=d["artefatos"], internos=d["internos"], estados=d["estados"],
               etapa_id=etapa_id(), hoje=hoje or dt.datetime.now(FUSO).date())
    pedidos = [p for grupo in g["grupos"] for p in grupo["pedidos"]] + g["sem_tecnico"]["pedidos"]
    por_id = {int(a["id"]): a for a in (d["artefatos"] or {}).values() if a.get("id")}
    return previa_do_preparar([int(x) for x in ids_artefatos], artefatos_por_id=por_id,
                              pedidos=pedidos)


# ------------------------------------------------------------- a escrita
def _registrar(cur, solicitacao_id: int, estado: str, motivo: str | None,
               atendente_id: int | None, substituido_por: int | None = None) -> None:
    cur.execute(
        """INSERT INTO pagamento_pedido (solicitacao_id, estado, motivo, substituido_por,
                                         atualizado_por, atualizado_em)
           VALUES (%s, %s, %s, %s, %s, now())
           ON CONFLICT (solicitacao_id) DO UPDATE
              SET estado = EXCLUDED.estado, motivo = EXCLUDED.motivo,
                  substituido_por = EXCLUDED.substituido_por,
                  atualizado_por = EXCLUDED.atualizado_por, atualizado_em = now()""",
        (solicitacao_id, estado, motivo, substituido_por, atendente_id))
    cur.execute(
        """INSERT INTO pagamento_pedido_log (solicitacao_id, estado, motivo, substituido_por, por)
           VALUES (%s, %s, %s, %s, %s)""",
        (solicitacao_id, estado, motivo, substituido_por, atendente_id))


def _pedido_da_coluna(solicitacao_id: int) -> dict:
    if not _tem_tabela():
        raise Recusa("A tabela dos pedidos ainda não existe (migração 146).")
    linha = banco.um(
        """SELECT s.id, c.id AS card_id, c.etapa_id, c.desfecho
             FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id
             LEFT JOIN pipeline_card c ON c.solicitacao_id = s.id
            WHERE s.id = %s AND f.slug = %s""", (int(solicitacao_id), SLUG))
    if not linha:
        raise Recusa("Este pedido de pagamento não existe.")
    return linha


DESFECHO_POR_EXTENSO = {"resolvido": "atendimento feito", "nao_atendido": "não atendido", "virou_os": "virou OS"}
COLUNA_POR_EXTENSO = {"movimentacao": "Movimentação", "preparacao": "Preparação", "validacao": "Validação",
                      "procfy": "Procfy", "enviado": "Pagamento enviado"}


def _linha_do_pedido(solicitacao_id: int) -> dict | None:
    """A linha do pedido como a coluna a mostra (com a conferência e o que já seguiu). None se não está na coluna."""
    g = grupos()
    for p in [x for grupo in g.get("grupos") or [] for x in grupo["pedidos"]] + list((g.get("sem_tecnico") or {}).get("pedidos") or []):
        if p["id"] == int(solicitacao_id):
            return p
    return None


def sem_pedido_aprovado(ids_artefatos: list[int]) -> list[int]:
    """🆕 16/12 (dele: *"só as aprovadas seguem"*): as OS, entre os serviços pedidos, que NÃO têm pedido aprovado.
    Levanta `Recusa` se o ERP não respondeu: sem conferir, não se prepara."""
    artefatos = _artefatos_do_erp()
    if artefatos is None:
        raise Recusa("O ERP não respondeu agora; tente de novo em alguns minutos.")
    por_id = {int(a["id"]): n for n, a in artefatos.items() if a.get("id") is not None}
    aprovadas = os_aprovadas()
    return sorted({por_id[int(i)] for i in ids_artefatos if int(i) in por_id and por_id[int(i)] not in aprovadas})


# ── 17/12 (dele, na auditoria do Financeiro) ──────────────────────────────
# 🔵 *"na aba movimentação tem card de técnico sem cadastro, não pode aprovar técnico sem cadastro na etapa
# anterior"* e *"quando o pedido é aprovado, o pedido é aprovado portanto o dele segue"*.
#
# 1. SEM CADASTRO NO HARMONIT NÃO SE APROVA. A trava existia uma etapa depois (o card sem técnico não prepara), e
#    o pedido aprovado ficava parado na Movimentação dizendo "não há a quem pagar".
# 2. O VALOR APROVADO SEGUE. O dinheiro que vai ao arquivo do Procfy é o da OS no Harmonit (lido pelo FPSL); o
#    MoviZap não tem onde sobrepor. Então, ao aprovar um pedido cujo valor difere do ERP, o valor do pedido é
#    GRAVADO NA OS pela mesma porta do orçamento (`fpsl_ponte.gravar_valores_de_servico`: só linha `cobrar:
#    false`, tudo ou nada, relê para provar, recusa OS que já entrou em lote).
#    🚨 A REPARTIÇÃO entre pagamento e km sai do ORÇAMENTO que o pedido cita, e só quando ele diz o MESMO valor
#    e as MESMAS OS do pedido. Fora disso a aprovação é RECUSADA com o que fazer: aprovar e deixar a OS com outro
#    valor seria o pedido "aprovado" pagando o que não se aprovou.
#    🚨 GRAVA ANTES DE REGISTRAR: se a OS não aceitar, o pedido não fica aprovado.
#    ⚠️ Interruptor próprio (`config.pagamento_aprovado_escreve_os`), separado do `orcamento_escreve_os`.
CHAVE_VALOR_SEGUE = "pagamento_aprovado_escreve_os"


def valor_aprovado_grava_na_os() -> bool:
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_VALOR_SEGUE,))
    return bool(linha) and str(linha["valor"]).strip() == "1"


def _grupo_e_linha(solicitacao_id: int) -> tuple[dict | None, dict | None]:
    """O grupo (técnico) e a linha do pedido como a coluna os mostra. `(None, linha)` = pedido sem técnico
    identificado; `(None, None)` = não está na coluna."""
    g = grupos()
    for grupo in g.get("grupos") or []:
        for p in grupo["pedidos"]:
            if p["id"] == int(solicitacao_id):
                return grupo, p
    for p in (g.get("sem_tecnico") or {}).get("pedidos") or []:
        if p["id"] == int(solicitacao_id):
            return None, p
    return None, None


def _exigir_cadastro_do_tecnico(grupo: dict | None) -> None:
    if grupo is None:
        raise Recusa("Este pedido não tem técnico identificado. Identifique o técnico antes de aprovar.")
    # 🔵 28/12, dele: *"para não precisar mais é só não precisar mesmo. Não há trava, o cadastro fica
    # aqui, o credenciamento vai para o cad dele mesmo ... não precisamos mais do harmonit"*. A regra de
    # 17/12 (*"não pode aprovar técnico sem cadastro"*) continua valendo pelo cadastro DAQUI: o pedido só
    # tem grupo quando o CPF/CNPJ dele casa com uma ficha de técnico do MoviZap. O vínculo com o Harmonit
    # (`harmonit_tecnico_id`) deixou de ser condição.


def _orcamento_por_numero(numero: int) -> dict | None:
    from . import orcamento
    linha = banco.um("SELECT id FROM orcamento WHERE numero = %s ORDER BY id DESC LIMIT 1", (int(numero),))
    return orcamento.por_id(linha["id"]) if linha else None


def plano_do_valor_aprovado(linha: dict, *, ler_orcamento) -> dict:
    """O que gravar na OS para o valor do pedido seguir. PURA: `ler_orcamento(numero)` devolve o orçamento com
    os itens, ou None. Devolve `{"precisa": False}` (pedido e ERP já batem, ou não dá para comparar),
    `{"precisa": True, "por_os": {os: {"pagamento", "km"}}, "detalhe"}` ou `{"precisa": True, "recusa": frase}`."""
    from . import orcamento
    valor, erp = linha.get("valor_centavos"), linha.get("erp_centavos")
    if valor is None or erp is None or int(valor) == int(erp):
        return {"precisa": False}
    cabeca = f"O pedido vale {brl(int(valor))} e a OS está com {brl(int(erp))} no ERP. "
    saida = (" Para o valor aprovado seguir: corrija o orçamento para o valor do pedido, ou ajuste a OS no "
             "Harmonit, ou devolva ao técnico para ele gerar outro pedido.")

    def recusa(porque: str) -> dict:
        return {"precisa": True, "recusa": cabeca + porque + saida}

    numeros = list(linha.get("orcamentos") or [])
    if not numeros:
        return recusa("O pedido não cita orçamento, e sem ele não sei repartir o valor entre pagamento e km.")
    por_os: dict[int, dict] = {}
    nomes = []
    for n in numeros:
        o = ler_orcamento(n)
        if not o:
            return recusa(f"O orçamento {n} não está no MoviZap.")
        if o.get("cancelado_em"):
            return recusa(f"O orçamento {n} foi cancelado.")
        plano = orcamento.valores_por_os(o.get("itens") or [], o.get("ordens_os"))
        if plano.get("indefinido"):
            return recusa(f"No orçamento {n}, {plano['indefinido']}.")
        for numero_os, v in plano["por_os"].items():
            if int(numero_os) in por_os:
                return recusa(f"A OS {numero_os} aparece em mais de um orçamento do pedido.")
            por_os[int(numero_os)] = {"pagamento": int(v["pagamento"]), "km": int(v["km"])}
        nomes.append(f"nº {n}")
    if sorted(por_os) != sorted(int(x) for x in linha.get("os") or []):
        return recusa("As OS do orçamento não são as mesmas do pedido.")
    total = sum(v["pagamento"] + v["km"] for v in por_os.values())
    if total != int(valor):
        return recusa(f"O orçamento soma {brl(total)}, não o valor do pedido.")
    return {"precisa": True, "por_os": por_os,
            "detalhe": f"pedido #{linha['id']} aprovado (orçamento {', '.join(nomes)})"}


def _levar_valor_aprovado(linha: dict | None, atendente_id: int | None) -> dict | None:
    """Grava na(s) OS o valor do pedido que está sendo aprovado. None = nada a gravar. Levanta `Recusa` se o
    valor não tem como seguir ou se a OS não aceitou -- e aí o pedido NÃO é aprovado."""
    if not linha or not valor_aprovado_grava_na_os():
        return None
    plano = plano_do_valor_aprovado(linha, ler_orcamento=_orcamento_por_numero)
    if not plano["precisa"]:
        return None
    if plano.get("recusa"):
        raise Recusa(plano["recusa"])
    from . import fpsl_ponte
    quem = banco.um("SELECT nome FROM atendente WHERE id = %s", (atendente_id,)) if atendente_id else None
    por = (quem or {}).get("nome")
    feitas = []
    for numero_os, v in sorted(plano["por_os"].items()):
        r = fpsl_ponte.gravar_valores_de_servico(numero_os, v["pagamento"] / 100, v["km"] / 100,
                                                 por=por, detalhe=plano["detalhe"])
        if not r.get("ok"):
            ja = (" Já gravadas antes da falha: OS " + ", ".join(str(x["numero_os"]) for x in feitas) + ".") if feitas else ""
            raise Recusa(f"Não consegui gravar o valor aprovado na OS {numero_os}: "
                         f"{r.get('motivo') or 'o FPSL recusou'}.{ja} O pedido não foi aprovado.")
        feitas.append({"numero_os": numero_os, "pagamento_centavos": v["pagamento"], "km_centavos": v["km"],
                       "mudou": bool(r.get("mudou"))})
    log.info("pedido %s aprovado: valor gravado na(s) OS %s", linha["id"], [x["numero_os"] for x in feitas])
    try:
        # o quadro do FPSL relê só estas OS, para a tela mostrar o valor novo sem esperar a varredura
        fpsl_ponte.trazer_os_do_pedido([x["numero_os"] for x in feitas], pedido=f"pedido #{linha['id']}", por=por)
    except Exception as e:  # noqa: BLE001 -- a gravação já foi; reler é cortesia
        log.warning("pedido %s: gravei o valor e não consegui reler o quadro: %s", linha["id"], e)
    return {"os": feitas}


def mudar_estado(solicitacao_id: int, estado: str, motivo: str | None,
                 atendente_id: int | None) -> dict:
    """aprovado | aberto (desfaz) | devolvido (com motivo) | descartado (com
    motivo; o card vai para *Não atendido*)."""
    if estado not in ("aprovado", "aberto", "devolvido", "descartado"):
        raise Recusa("Estado desconhecido.")
    motivo = (motivo or "").strip() or None
    if estado in ("devolvido", "descartado") and not motivo:
        raise Recusa("Diga o motivo: ele fica no registro do pedido.")
    p = _pedido_da_coluna(solicitacao_id)
    valor_na_os = None
    if estado in ("aprovado", "aberto"):
        grupo, linha = _grupo_e_linha(p["id"])
        # 🆕 17/12: técnico sem cadastro não se aprova. 28/12: o cadastro que vale é a ficha daqui, não o Harmonit.
        if estado == "aprovado" and linha is not None:
            _exigir_cadastro_do_tecnico(grupo)
        # 🆕 16/12, dele: *"o objetivo não é aprovar com divergência ... por isso ele pode aprovar justificando
        # ou alterar à mão ou pedir para gerar outro pedido"*. Aprovar o que diverge EXIGE a justificativa.
        if estado == "aprovado" and linha and not linha.get("conferido") and not motivo:
            quais = "; ".join(x["texto"] for x in linha.get("divergencias") or []) or "pedido sem conferência"
            raise Recusa(f"Este pedido tem divergência ({quais}). Para aprovar assim, escreva a justificativa; "
                         "ou corrija o orçamento ou a OS, ou devolva ao técnico para ele gerar outro pedido.")
        # 🆕 16/12: aprovação cujo serviço já seguiu não se desfaz -- o pedido voltaria a aberto com o
        # serviço adiante. Primeiro o serviço volta à Movimentação.
        if estado == "aberto" and linha and linha.get("estado") == "aprovado" and not linha.get("pode_desfazer", True):
            onde = ", ".join(f"OS {x['numero_os']} em {COLUNA_POR_EXTENSO.get(x['coluna'], x['coluna'])}" for x in linha["ja_seguiu"])
            raise Recusa(f"Este pedido já tem serviço adiante ({onde}). Devolva o serviço à Movimentação antes de desfazer a aprovação.")
        # 🆕 17/12: o valor aprovado segue -- grava na OS ANTES de registrar a aprovação.
        if estado == "aprovado":
            valor_na_os = _levar_valor_aprovado(linha, atendente_id)
    with banco.cursor() as cur:
        _registrar(cur, p["id"], estado, motivo, atendente_id)
    if estado == "descartado" and p.get("card_id") and not p.get("desfecho"):
        from . import pipeline
        pipeline.finalizar(p["card_id"], "nao_atendido", atendente_id)
    return {"ok": True, "id": p["id"], "estado": estado, "valor_na_os": valor_na_os}


def aprovar_conferidos(tecnico_contato_id: int, atendente_id: int | None,
                       de: dt.date | None = None, ate: dt.date | None = None) -> dict:
    """"Aprovar os conferidos": só os SEM divergência do grupo.
    🆕 16/12: com o filtro de data do card aberto, aprova só os pedidos DO PERÍODO que a pessoa está vendo
    (dele: *"cada técnico é um fechamento"*)."""
    g = grupos(de=de, ate=ate)
    grupo = next((x for x in g["grupos"] if x["tecnico_contato_id"] == int(tecnico_contato_id)), None)
    if not grupo:
        raise Recusa("Este técnico não tem pedidos na coluna.")
    _exigir_cadastro_do_tecnico(grupo)          # 17/12: sem cadastro não se aprova (28/12: o cadastro daqui)
    alvo = [p for p in grupo["pedidos"] if p["estado"] == "aberto" and p["conferido"]]
    if not alvo:
        raise Recusa("Nenhum pedido conferido e ainda aberto neste grupo.")
    with banco.cursor() as cur:
        for p in alvo:
            _registrar(cur, p["id"], "aprovado", "aprovado com os conferidos", atendente_id)
    return {"ok": True, "aprovados": [p["id"] for p in alvo]}


def substituir(novo_id: int, anterior_id: int, atendente_id: int | None,
               motivo: str | None = None) -> dict:
    """🔵 Resposta 6: o anterior é SUBSTITUÍDO pelo novo -- fica no log, sai da
    soma; se o card dele ainda está aberto, vai para *Não atendido*."""
    if int(novo_id) == int(anterior_id):
        raise Recusa("Um pedido não substitui a si mesmo.")
    novo = _pedido_da_coluna(novo_id)
    ant = _pedido_da_coluna(anterior_id)
    with banco.cursor() as cur:
        _registrar(cur, ant["id"], "substituido", motivo or f"substituído pelo #{novo['id']}",
                   atendente_id, substituido_por=novo["id"])
    if ant.get("card_id") and not ant.get("desfecho"):
        from . import pipeline
        pipeline.finalizar(ant["card_id"], "nao_atendido", atendente_id)
    return {"ok": True, "substituido": ant["id"], "por": novo["id"]}


# ------------------------------------------- o duplicado no FORMULÁRIO (6)
# 🔵 Resposta 6 dele: *"avisa que já foi pedido com log na tela do form ... ou
# talvez avisar que já foi e perguntar se quer substituir o primeiro pelo
# segundo"*. O envio do formulário PÚBLICO de pagamento confere as OS antes de
# gravar; repetindo OS de um pedido vivo, devolve a lista e a pessoa escolhe:
# `substituir` (o anterior vira "substituído", fica no log) ou `manter` (envia
# assim mesmo; o painel marca o duplicado). 🚨 SÓ o `pagamento-tecnicos`: os
# outros 14 formulários nunca passam por aqui (`conferir_envio` devolve None).
# 🔒 O formulário é público: detalhe (número, data, estado, log) só do pedido
# do MESMO documento; de outro técnico, só "esta OS já foi pedida".
DECISOES = ("substituir", "manter")
ROTULO = {"aberto": "em conferência no Financeiro", "aprovado": "aprovado no Financeiro",
          "devolvido": "devolvido para correção", "pago": "pago",
          "descartado": "descartado", "substituido": "substituído"}


def _quando(m) -> str:
    if not m:
        return ""
    if isinstance(m, dt.datetime) and m.tzinfo:
        m = m.astimezone(FUSO)
    return m.strftime("%d/%m %H:%M")


def duplicados_de(valores: dict, existentes: list[dict], estados: dict,
                  logs: dict) -> list[dict]:
    """Puro. `existentes` = solicitações do formulário (formato do banco)."""
    os_novas = numeros((valores or {}).get(CAMPO["os"]))
    if not os_novas:
        return []
    doc_novo = {digitos((valores or {}).get(CAMPO["cpf"])),
                digitos((valores or {}).get(CAMPO["cnpj"]))} - {""}
    saida = []
    for e in existentes:
        estado = (estados.get(e["id"]) or {}).get("estado") or "aberto"
        if estado in FORA_DA_SOMA:
            continue
        v = e.get("valores") or {}
        comuns = [x for x in os_novas if x in numeros(v.get(CAMPO["os"]))]
        if not comuns:
            continue
        doc_ant = {digitos(v.get(CAMPO["cpf"])), digitos(v.get(CAMPO["cnpj"]))} - {""}
        if not (doc_novo & doc_ant):
            saida.append({"os": comuns, "mesmo_tecnico": False})
            continue
        historico = [{"quando": _quando(e.get("criada_em")), "o_que": "enviado"}]
        historico += [{"quando": _quando(x.get("em")),
                       "o_que": ROTULO.get(x.get("estado"), x.get("estado"))
                       + (f" — {x['motivo']}" if x.get("motivo") else "")}
                      for x in logs.get(e["id"], [])][-5:]
        saida.append({"pedido_id": e["id"], "os": comuns, "mesmo_tecnico": True,
                      "data": _data_local(e["criada_em"]).strftime("%d/%m") if e.get("criada_em") else "",
                      "estado": ROTULO.get(estado, estado),
                      "pode_substituir": estado in ("aberto", "devolvido"),
                      "log": historico})
    return saida


def checar_duplicados(valores: dict, excluir: int | None = None) -> list[dict]:
    existentes = banco.varios(
        """SELECT s.id, s.criada_em, s.valores
             FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id
            WHERE f.slug = %s AND s.id <> %s ORDER BY s.id""", (SLUG, int(excluir or 0)))
    estados, logs = {}, {}
    if _tem_tabela():
        estados = {e["solicitacao_id"]: e for e in banco.varios(
            "SELECT solicitacao_id, estado FROM pagamento_pedido")}
        for x in banco.varios(
                "SELECT solicitacao_id, estado, motivo, em FROM pagamento_pedido_log ORDER BY em, id"):
            logs.setdefault(x["solicitacao_id"], []).append(x)
    return duplicados_de(valores, existentes, estados, logs)


def conferir_envio(slug: str, valores: dict, decisao: str | None) -> dict | None:
    """Chamado pela rota de envio ANTES de gravar anexo ou pedido.
    None = segue o envio; dict = o corpo do 409 para a tela perguntar."""
    if slug != SLUG or (decisao or "") in DECISOES:
        return None
    dups = checar_duplicados(valores)
    if not dups:
        return None
    return {"duplicados": dups,
            "detail": "Esta solicitação repete OS que já foram pedidas. Confira antes de enviar."}


def depois_do_envio(slug: str, novo_id: int, valores: dict, decisao: str | None) -> list[int]:
    """Chamado pela rota DEPOIS de gravar: com `substituir`, os pedidos
    anteriores do mesmo técnico (ainda substituíveis) viram "substituído"."""
    if slug != SLUG or decisao != "substituir":
        return []
    feitos = []
    for d in checar_duplicados(valores, excluir=novo_id):
        if d.get("mesmo_tecnico") and d.get("pode_substituir"):
            try:
                substituir(novo_id, d["pedido_id"], None,
                           motivo=f"substituído pelo #{novo_id}: o técnico confirmou no formulário")
                feitos.append(d["pedido_id"])
            except Recusa as e:  # o envio já foi gravado: registra e segue
                log.warning("pedido %s: não substituí o #%s: %s", novo_id, d["pedido_id"], e)
    return feitos


def concluir_pagos(atendente_id: int | None) -> dict:
    """Pedido APROVADO cujas OS estão todas em *Enviado* no Serviço dos
    técnicos = pago: estado `pago` e o card vai para *Atendimento feito*."""
    d = carregar()
    art = d["artefatos"]
    if art is None:
        raise Recusa("O ERP não respondeu agora; tente de novo em alguns minutos.")
    pid = etapa_id()
    feitos = []
    for s in d["solicitacoes"]:
        e = d["estados"].get(s["id"]) or {}
        if e.get("estado") != "aprovado" or s.get("etapa_id") != pid or s.get("desfecho"):
            continue
        os_ = numeros((s.get("valores") or {}).get(CAMPO["os"]))
        if os_ and all((art.get(x) or {}).get("coluna") == "enviado" for x in os_):
            with banco.cursor() as cur:
                _registrar(cur, s["id"], "pago", "OS em Enviado no Serviço dos técnicos", atendente_id)
            if s.get("card_id"):
                from . import pipeline
                pipeline.finalizar(s["card_id"], "resolvido", atendente_id)
            feitos.append(s["id"])
    return {"ok": True, "pagos": feitos}


# ── 16/12/2026: a coluna mora na aba Serviço dos técnicos, e a Movimentação só traz o aprovado ──
# 🔵 Dele: *"O botão 'aprovar' são os itens que aparecerão na coluna movimentação apenas. Então na
# coluna movimentação só aparece os valores que foram clicados em aprovados pelo operador. Os itens
# aprovados, se forem antes da data de corte, consultam mesmo assim."*
def os_aprovadas() -> set[int]:
    """As OS dos pedidos em estado `aprovado` que seguem vivos (card sem desfecho).
    ⚠️ A data de corte NÃO entra aqui: OS aprovada anterior ao corte conta (quem a traz para o
    quadro é o `_trazer_os_dos_pedidos`)."""
    if not _tem_tabela():
        return set()
    linhas = banco.varios(
        """SELECT s.valores
             FROM formulario_solicitacao s
             JOIN formulario f ON f.id = s.formulario_id
             JOIN pagamento_pedido p ON p.solicitacao_id = s.id
             LEFT JOIN pipeline_card c ON c.solicitacao_id = s.id
            WHERE f.slug = %s AND p.estado = 'aprovado' AND c.desfecho IS NULL""", (SLUG,))
    return {n for l in linhas for n in numeros((l["valores"] or {}).get(CAMPO["os"]))}


def pedidos_na_coluna() -> int:
    """Quantos pedidos estão na coluna "Pagamento técnicos" (card sem desfecho)."""
    etapa = etapa_id()
    if not etapa:
        return 0
    return banco.um(
        """SELECT count(*) AS n FROM pipeline_card c
             JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
             JOIN formulario f ON f.id = s.formulario_id
            WHERE f.slug = %s AND c.etapa_id = %s AND c.desfecho IS NULL""", (SLUG, etapa))["n"]


def so_aprovados_na_movimentacao(quadro: dict, aprovadas: set[int]) -> int:
    """Deixa na coluna Movimentação só os serviços cuja OS está em pedido aprovado. Refaz os totais
    do card, tira o card que ficou sem serviço e devolve QUANTOS serviços ficaram de fora (a tela
    conta, não esconde calada). As outras colunas não mudam: o que já foi preparado segue o fluxo."""
    fora = 0
    lista: list[dict] = []
    for coluna in quadro.get("colunas") or []:
        if coluna.get("chave") != "movimentacao":
            continue
        cards = []
        for card in coluna.get("cards") or []:
            todos = card.get("artefatos") or []
            ficam = [a for a in todos if a.get("numero_os") in aprovadas]
            fora += len(todos) - len(ficam)
            # 🆕 16/12 (dele: *"pode ter um ícone para visualizar isso ... para não perder eles, mas a regra é
            # eles pedirem"*): o que ficou fora vai numa lista SÓ DE CONSULTA.
            lista += [{"numero_os": a.get("numero_os"), "tecnico": a.get("tecnico_provisorio") or card.get("tecnico_nome"),
                       "cliente": a.get("cliente"), "data_os": a.get("data_os"),
                       "valor_pagamento": a.get("valor_pagamento"), "valor_km": a.get("valor_km")}
                      for a in todos if a.get("numero_os") not in aprovadas]
            if not ficam:
                continue
            card["artefatos"] = ficam
            card["total_pagamento"] = round(sum(float(a.get("valor_pagamento") or 0) for a in ficam), 2)
            card["total_km"] = round(sum(float(a.get("valor_km") or 0) for a in ficam), 2)
            cards.append(card)
        coluna["cards"] = cards
        coluna["total"] = len(cards)
    quadro["sem_aprovacao_lista"] = lista
    return fora
