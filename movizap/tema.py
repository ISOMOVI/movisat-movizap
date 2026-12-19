"""Temas do painel por época (17/12/2026) — mockups aprovados por ele: *"100% aprovado"*.

🔵 As regras dele, do dia:
  · *"temas nascem ligados e com datas programadas, usuario pode desligar e
    alterar manualmente tbm se quiser, ou ligar e deixar automatico conforme 20
    dias antes das datas de cada tema e 1 depois"* · *"de todos nascem no
    automatico ativado o tema"*;
  · *"Se o tema estiver aplicado, cores não podem ser alteradas, somente a fonte
    com aviso"* (a trava mora na rota da aparência) -- 🔵 TROCADA por ele em
    18/12: *"ao chegar na data do tema, muda para automático e reativa ele -
    permitindo a troca de cor"*. Com tema no ar a cor pode ser trocada (perfil
    de cores, `/api/eu/cores`), e quem desligou ou escolheu à mão volta ao
    automático quando a janela de um tema começa (`_efetivo`);
  · winks *"moderadamente - igual era no MSN"*: pacote de 4 por tema.

O que cada um vê: na PRÓPRIA tela, o menu, os cantos, a borda, a barra do chat e
o Enviar; os COLEGAS veem o enfeite em volta da foto e os winks enviados.

Sem migração: a escolha mora em `preferencia_atendente` (chave `tema`), e
AUSÊNCIA DE LINHA É "auto" -- é assim que todos nascem com o tema ligado.

⚠️ Quando duas épocas se cruzam, a anterior vai até 1 dia depois da sua data e
só então entra a seguinte. "Início de ano" não tem data: ocupa de 03/01 até a
véspera do tema seguinte, no máximo 31/01. "Aniversário" só existe à mão: o
painel não guarda data de nascimento. Finados não tem tema.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import banco

CHAVE = "tema"
ANTES, DEPOIS = 20, 1
PREFIXO_WINK = "[wink] "
PAUSA_WINK_S = 60

# id -> (nome, os 4 winks). A ordem é a da tela.
TEMAS = {
    "natal": ("Natal", ("Neve", "Presente", "Sino", "Estrela")),
    "ano-novo": ("Ano novo", ("Fogos", "Brinde", "Contagem", "Confete dourado")),
    "inicio": ("Início de ano", ("Broto", "Sol nascendo", "Foguete", "Meta batida")),
    "carnaval": ("Carnaval", ("Confete", "Serpentina", "Máscara", "Batucada")),
    "pascoa": ("Páscoa", ("Ovo surpresa", "Coelho", "Cenoura", "Chocolate")),
    "aniversario": ("Aniversário", ("Balões", "Bolo", "Parabéns", "Presente")),
    "tiradentes": ("Tiradentes", ("Bandeira", "Laço", "Sino", "Estrela")),
    "trabalho": ("Dia do Trabalho", ("Aplauso", "Engrenagens", "Troféu", "Café")),
    "nove-julho": ("Revolução Constitucionalista (SP)", ("Bandeira paulista", "Estrela", "Obelisco", "9 de julho")),
    "independencia": ("Independência", ("Bandeira", "Fogos", "Losango", "Desfile")),
    "aparecida": ("Nossa Senhora Aparecida", ("Estrelas", "Flores", "Luz", "Manto")),
    "republica": ("Proclamação da República", ("Bandeira", "Estrela", "Faixa", "Fogos")),
    "consciencia": ("Consciência Negra", ("Sol", "Tambor", "Faixa tricolor", "Estrela")),
}
_FIXAS = (("ano-novo", 1, 1), ("tiradentes", 4, 21), ("trabalho", 5, 1), ("nove-julho", 7, 9),
          ("independencia", 9, 7), ("aparecida", 10, 12), ("republica", 11, 15),
          ("consciencia", 11, 20), ("natal", 12, 25))


def hoje() -> date:
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mes = (h + m - 7 * n + 114) // 31
    dia = (h + m - 7 * n + 114) % 31 + 1
    return date(ano, mes, dia)


def _datas(ano: int) -> list[tuple[date, str]]:
    p = pascoa(ano)
    return [(date(ano, m, d), i) for i, m, d in _FIXAS] + [(p - timedelta(days=47), "carnaval"), (p, "pascoa")]


def janelas(dia: date) -> list[dict]:
    """As épocas em volta de `dia`, em ordem, já sem cruzamento."""
    eventos = sorted(_datas(dia.year - 1) + _datas(dia.year) + _datas(dia.year + 1))
    saida, fim_anterior = [], None
    for data, tema_id in eventos:
        inicio, fim = data - timedelta(days=ANTES), data + timedelta(days=DEPOIS)
        if fim_anterior and inicio <= fim_anterior:
            inicio = fim_anterior + timedelta(days=1)
        saida.append({"id": tema_id, "data": data, "inicio": inicio, "fim": fim})
        fim_anterior = fim
    # "Início de ano": de 03/01 até a véspera do tema seguinte, no máximo 31/01.
    for ano in (dia.year, dia.year + 1):
        inicio = date(ano, 1, 3)
        proximos = [j["inicio"] for j in saida if j["inicio"] > inicio]
        fim = min(date(ano, 1, 31), (min(proximos) - timedelta(days=1)) if proximos else date(ano, 1, 31))
        if fim >= inicio:
            saida.append({"id": "inicio", "data": None, "inicio": inicio, "fim": fim})
    return sorted(saida, key=lambda j: j["inicio"])


def do_dia(dia: date | None = None) -> str | None:
    dia = dia or hoje()
    for j in janelas(dia):
        if j["inicio"] <= dia <= j["fim"]:
            return j["id"]
    return None


def _valido(valor: str | None) -> str:
    return valor if valor in TEMAS or valor == "nenhum" else "auto"


def _dia_da(escolhido_em) -> date | None:
    if isinstance(escolhido_em, datetime):
        return escolhido_em.astimezone(ZoneInfo("America/Sao_Paulo")).date()
    if isinstance(escolhido_em, date):
        return escolhido_em
    return None


def _efetivo(valor: str | None, escolhido_em, dia: date) -> str:
    """🆕 18/12, dele: *"mesmo que a opção esteja desativada, ao chegar na data do
    tema, muda para automático e reativa ele"*.

    "Sem tema" e o tema escolhido à mão valem ATÉ COMEÇAR A JANELA DE UM TEMA
    depois do dia da escolha; daí em diante vale "auto". ⚠️ Lido na hora, sem
    reescrever o banco: escolher de novo (mesmo dentro da janela) grava a data
    nova, e a escolha vale até a próxima janela começar.
    ⚠️ Sem data da escolha (linha antiga, teste) a escolha vale como antes.
    """
    m = _valido(valor)
    escolhido = _dia_da(escolhido_em)
    if m == "auto" or escolhido is None:
        return m
    if any(escolhido < j["inicio"] <= dia for j in janelas(dia)):
        return "auto"
    return m


def modo(atendente_id: int | None, dia: date | None = None) -> str:
    """"auto" (como todos nascem), "nenhum" ou o id de um tema escolhido à mão."""
    if not atendente_id:
        return "auto"
    linha = banco.um("SELECT valor, atualizado_em FROM preferencia_atendente WHERE atendente_id = %s AND chave = %s",
                     (atendente_id, CHAVE))
    if not linha:
        return "auto"
    return _efetivo(linha.get("valor"), linha.get("atualizado_em"), dia or hoje())


def _ativo_pelo_modo(m: str, dia: date) -> str | None:
    if m == "nenhum":
        return None
    return do_dia(dia) if m == "auto" else m


def ativo(atendente_id: int | None, dia: date | None = None) -> str | None:
    """O tema que vale para esta pessoa hoje (ou nenhum)."""
    dia = dia or hoje()
    return _ativo_pelo_modo(modo(atendente_id, dia), dia)


def de_varios(ids: list[int], dia: date | None = None) -> dict[int, str | None]:
    """O tema de cada pessoa, numa consulta só (é o que os colegas veem em volta da foto)."""
    ids = [i for i in dict.fromkeys(ids) if i]
    if not ids:
        return {}
    dia = dia or hoje()
    gravados = {l["atendente_id"]: l for l in banco.varios(
        "SELECT atendente_id, valor, atualizado_em FROM preferencia_atendente WHERE chave = %s AND atendente_id = ANY(%s)",
        (CHAVE, ids))}
    return {i: _ativo_pelo_modo(_efetivo((gravados.get(i) or {}).get("valor"),
                                         (gravados.get(i) or {}).get("atualizado_em"), dia), dia)
            for i in ids}


def definir(atendente_id: int, novo: str) -> dict:
    if novo != "auto" and novo != "nenhum" and novo not in TEMAS:
        return {"ok": False, "motivo": "Tema desconhecido."}
    banco.executar(
        """INSERT INTO preferencia_atendente (atendente_id, chave, valor) VALUES (%s, %s, %s)
           ON CONFLICT (atendente_id, chave) DO UPDATE SET valor = EXCLUDED.valor, atualizado_em = now()""",
        (atendente_id, CHAVE, novo))
    return {"ok": True, **resumo(atendente_id)}


def _br(d: date) -> str:
    return d.strftime("%d/%m")


def resumo(atendente_id: int | None, dia: date | None = None) -> dict:
    """O que a Minha conta mostra: o modo, o tema no ar e a programação."""
    dia = dia or hoje()
    m = modo(atendente_id, dia)
    proximas = {}
    for j in janelas(dia):
        if j["fim"] >= dia and j["id"] not in proximas:
            proximas[j["id"]] = j
    programa = []
    for tema_id, (nome, winks) in TEMAS.items():
        j = proximas.get(tema_id)
        programa.append({
            "id": tema_id, "nome": nome, "winks": list(winks),
            "data": (_br(j["data"]) if j and j["data"] else None),
            "janela": (f"{_br(j['inicio'])} a {_br(j['fim'])}" if j else "só escolhendo à mão"),
            "no_ar": bool(j and j["inicio"] <= dia <= j["fim"]),
        })
    return {"modo": m, "ativo": _ativo_pelo_modo(m, dia), "do_dia": do_dia(dia), "temas": programa}


def texto_do_wink(tema_id: str, indice: int) -> str:
    nome, winks = TEMAS[tema_id]
    return f"{PREFIXO_WINK}{nome} · {winks[indice]}"


def enviar_wink(sala_id: int, eu: int, indice: int) -> dict:
    """Um wink do tema que EU tenho aplicado. No máximo um por minuto em cada conversa."""
    from . import chat
    tema_id = ativo(eu)
    if not tema_id:
        return {"ok": False, "status": 409, "motivo": "Os winks vêm com o tema: ligue um tema em Minha conta."}
    if indice not in (0, 1, 2, 3):
        return {"ok": False, "status": 422, "motivo": "Wink desconhecido."}
    recente = banco.um(
        """SELECT 1 AS tem FROM chat_mensagem
            WHERE sala_id = %s AND texto LIKE %s AND criada_em > now() - make_interval(secs => %s)
            LIMIT 1""", (sala_id, PREFIXO_WINK + "%", PAUSA_WINK_S))
    if recente:
        return {"ok": False, "status": 429, "motivo": "Já saiu um wink nesta conversa há menos de um minuto."}
    r = chat.escrever(sala_id, eu, texto_do_wink(tema_id, indice))
    if not r.get("ok"):
        return {"ok": False, "status": 409, "motivo": r.get("motivo") or "Não consegui enviar o wink."}
    return {**r, "tema": tema_id, "indice": indice}
