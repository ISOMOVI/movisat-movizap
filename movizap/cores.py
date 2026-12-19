"""O PERFIL DE CORES da pessoa (18/12/2026) — a conta do servidor.

Mockup de 18/12 (`C:\\code\\movizap_painel\\mockup\\perfil_de_cores.html`): a
pessoa escolhe a cor do MENU, a do DESTAQUE e o acabamento (fosco, brilhante,
neon); letra do menu, item ativo, selo e o tom do destaque são CALCULADOS para
todo texto passar 4,5:1.

🚨 É A MESMA CONTA DE `frontend/src/util/cores.js`, passo a passo. A tela
calcula para mostrar e aplicar; o servidor recalcula para RECUSAR o que não
passa (`validar`). As duas são conferidas contra os mesmos casos
(`frontend/src/util/cores_casos_1812.json`).

⚠️ Arredondamento: o JavaScript usa `Math.round` (meio para cima) e o `%` dele
mantém o sinal do dividendo. O `round` do Python arredonda meio para o PAR e o
`%` dá resto positivo -- aqui os dois são feitos do jeito do JavaScript, senão
um hex sairia diferente num caso de borda e o servidor recusaria o que a tela
mostrou como certo.
"""
from __future__ import annotations

import math
import re

ACABAMENTOS = ("fosco", "brilhante", "neon")
MINIMO = 4.5

BRANCO = (255, 255, 255)
PRETO_SUAVE = (17, 17, 17)
PRETO = (0, 0, 0)
CINZA_CLARO = (241, 245, 249)
ERRO = (220, 38, 38)


def _round(x: float) -> int:
    return math.floor(x + 0.5)


def hsl2rgb(h: float, s: float, l: float) -> tuple:
    s /= 100
    l /= 100

    def k(n):
        return math.fmod(n + h / 30, 12)

    a = s * min(l, 1 - l)

    def f(n):
        return l - a * max(-1, min(k(n) - 3, min(9 - k(n), 1)))

    return (_round(f(0) * 255), _round(f(8) * 255), _round(f(4) * 255))


def rgb2hsl(rgb) -> dict:
    r, g, b = (v / 255 for v in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    h = 0.0
    l = (mx + mn) / 2
    s = 0 if d == 0 else d / (1 - abs(2 * l - 1))
    if d != 0:
        if mx == r:
            h = math.fmod((g - b) / d, 6)
        elif mx == g:
            h = (b - r) / d + 2
        else:
            h = (r - g) / d + 4
        h *= 60
        if h < 0:
            h += 360
    return {"h": _round(h) % 360, "s": _round(s * 100), "l": _round(l * 100)}


def hexa(rgb) -> str:
    return "#" + "".join(f"{v:02X}" for v in rgb)


def de_hex(t) -> tuple | None:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(t or "").strip())
    if not m:
        return None
    n = int(m.group(1), 16)
    return ((n >> 16) & 255, (n >> 8) & 255, n & 255)


def _lum(rgb) -> float:
    def c(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * c(r) + 0.7152 * c(g) + 0.0722 * c(b)


def contraste(a, b) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _mistura(cima, baixo, a) -> tuple:
    return tuple(_round(v * a + baixo[i] * (1 - a)) for i, v in enumerate(cima))


def _rgba(rgb, a) -> str:
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {a})"


def letra_para(fundos) -> dict:
    def pior(c):
        return min(contraste(c, f) for f in fundos)
    w, p, k = pior(BRANCO), pior(PRETO_SUAVE), pior(PRETO)
    if w >= 4.5 and w >= p:
        return {"cor": BRANCO, "razao": w, "nome": "branca"}
    if p >= 4.5:
        return {"cor": PRETO_SUAVE, "razao": p, "nome": "preta"}
    if w >= 4.5:
        return {"cor": BRANCO, "razao": w, "nome": "branca"}
    if k >= 4.5 or k >= w:
        return {"cor": PRETO, "razao": k, "nome": "preta"}
    return {"cor": BRANCO, "razao": w, "nome": "branca"}


def efetiva(c: dict, acabamento: str) -> dict:
    if acabamento == "neon":
        return {"h": c["h"], "s": 100, "l": max(52, min(62, 56 if c["l"] < 30 else c["l"]))}
    if acabamento == "brilhante":
        return {"h": c["h"], "s": max(c["s"], min(100, c["s"] + 12)), "l": c["l"]}
    return dict(c)


def cor_aplicada(codigo, acabamento) -> tuple:
    """A cor que o acabamento aplica. Sem mudança (fosco), vale o código EXATO escolhido."""
    rgb = de_hex(codigo)
    c = rgb2hsl(rgb)
    e = efetiva(c, acabamento)
    return rgb if e == c else hsl2rgb(e["h"], e["s"], e["l"])


def normalizar(c) -> dict | None:
    if not isinstance(c, dict):
        return None
    menu, destaque = de_hex(c.get("menu")), de_hex(c.get("destaque"))
    if not menu or not destaque:
        return None
    acab = c.get("acabamento") if c.get("acabamento") in ACABAMENTOS else "fosco"
    return {"menu": hexa(menu), "destaque": hexa(destaque), "acabamento": acab}


def calcular(entrada) -> dict | None:
    c = normalizar(entrada)
    if not c:
        return None
    neon = c["acabamento"] == "neon"
    brilho = c["acabamento"] == "brilhante"
    m = efetiva(rgb2hsl(de_hex(c["menu"])), c["acabamento"])
    d = efetiva(rgb2hsl(de_hex(c["destaque"])), c["acabamento"])
    m_rgb = cor_aplicada(c["menu"], c["acabamento"])
    d_rgb = cor_aplicada(c["destaque"], c["acabamento"])
    v: dict = {}
    linhas: list = []

    def linha(onde, letra, fundo, razao):
        linhas.append({"onde": onde, "letra": hexa(letra), "fundo": hexa(fundo), "razao": razao})

    if neon:
        topo, pe = hsl2rgb(m["h"], 45, 9), hsl2rgb(m["h"], 45, 5)
        ml = m["l"]
        while ml < 92 and contraste(m_rgb, _mistura(m_rgb, topo, 0.14)) < 4.6:
            ml += 1
            m_rgb = hsl2rgb(m["h"], m["s"], ml)
        letra = (230, 234, 242)
        ativo = _mistura(m_rgb, topo, 0.14)
        selo = letra_para([m_rgb])
        fundos = [topo, pe]
        v["--menu-fundo"] = f"linear-gradient(180deg, {hexa(topo)}, {hexa(pe)})"
        v["--menu-texto"] = hexa(letra)
        v["--menu-texto-forte"] = hexa(m_rgb)
        v["--menu-rotulo"] = hexa(m_rgb)
        v["--menu-hover"] = "rgba(255, 255, 255, .08)"
        v["--menu-borda"] = _rgba(m_rgb, 0.35)
        v["--menu-borda-forte"] = _rgba(m_rgb, 0.55)
        v["--menu-ativo-fundo"] = hexa(ativo)
        v["--menu-ativo-barra"] = hexa(m_rgb)
        v["--menu-selo-fundo"] = hexa(m_rgb)
        v["--menu-selo-texto"] = hexa(selo["cor"])
        v["--menu-selo-ativo"] = hexa(m_rgb)
        v["--menu-logo-inverte"] = "1"
        linha("Letra do menu", letra, topo, min(contraste(letra, topo), contraste(letra, pe)))
        linha("Rótulo de grupo", m_rgb, topo, min(contraste(m_rgb, topo), contraste(m_rgb, pe)))
        linha("Item ativo do menu", m_rgb, ativo, contraste(m_rgb, ativo))
        linha("Selo de não lidas", selo["cor"], m_rgb, selo["razao"])
    else:
        escolhida, topo, pe, delta = None, m_rgb, m_rgb, 0
        for dl in ((7, 5, 3, 1, 0) if brilho else (0,)):
            t = _mistura(BRANCO, hsl2rgb(m["h"], m["s"], min(96, m["l"] + dl)), 0.10) if dl else m_rgb
            p = hsl2rgb(m["h"], m["s"], max(2, m["l"] - dl)) if dl else m_rgb
            l = letra_para([t, p, m_rgb])
            escolhida, topo, pe, delta = l, t, p, dl
            if l["razao"] >= 4.5:
                break
        letra = escolhida["cor"]
        clara = escolhida["nome"] == "branca"
        fundos = [topo, pe, m_rgb]
        v["--menu-fundo"] = (f"linear-gradient(180deg, {hexa(topo)} 0%, {hexa(m_rgb)} 45%, {hexa(pe)} 100%)"
                             if delta else hexa(m_rgb))
        v["--menu-texto"] = hexa(letra)
        v["--menu-texto-forte"] = hexa(letra)
        v["--menu-rotulo"] = hexa(letra)
        v["--menu-hover"] = "rgba(255, 255, 255, .14)" if clara else "rgba(0, 0, 0, .08)"
        v["--menu-borda"] = "rgba(255, 255, 255, .28)" if clara else "rgba(0, 0, 0, .22)"
        v["--menu-borda-forte"] = "rgba(255, 255, 255, .45)" if clara else "rgba(0, 0, 0, .40)"
        v["--menu-ativo-barra"] = hexa(letra)
        v["--menu-logo-inverte"] = "1" if clara else "0"
        veu = _mistura(letra, m_rgb, 0.20)
        if contraste(letra, veu) < 4.5:
            veu = _mistura(PRETO if clara else BRANCO, m_rgb, 0.22)
        v["--menu-ativo-fundo"] = hexa(veu)
        selo = letra_para([letra])
        v["--menu-selo-fundo"] = hexa(letra)
        v["--menu-selo-texto"] = hexa(selo["cor"])
        v["--menu-selo-ativo"] = hexa(letra)
        linha("Letra do menu", letra, m_rgb, escolhida["razao"])
        linha("Item ativo do menu", letra, veu, contraste(letra, veu))
        linha("Selo de não lidas", selo["cor"], letra, selo["razao"])

    def separa(cor):
        return min(contraste(cor, f) for f in fundos)
    v["--menu-selo-mencao"] = hexa(ERRO) if separa(ERRO) >= separa(PRETO_SUAVE) else hexa(PRETO_SUAVE)

    suave = hsl2rgb(d["h"], min(d["s"], 90), 96)
    borda = hsl2rgb(d["h"], min(d["s"], 80), 82)
    al, acento = d["l"], d_rgb

    def passa(cor):
        return (contraste(cor, BRANCO) >= 4.5 and contraste(cor, CINZA_CLARO) >= 4.5
                and contraste(cor, suave) >= 4.5)
    while al > 4 and not passa(acento):
        al -= 1
        acento = hsl2rgb(d["h"], d["s"], al)
    hover = hsl2rgb(d["h"], d["s"], max(2, al - 8))
    v["--acento"] = hexa(acento)
    v["--acento-hover"] = hexa(hover)
    v["--acento-suave"] = hexa(suave)
    v["--acento-borda"] = hexa(borda)
    v["--acento-texto"] = "#FFFFFF"
    v["--foco"] = f"0 0 0 3px {_rgba(acento, 0.28)}"
    linha("Letra do botão", BRANCO, acento, contraste(BRANCO, acento))
    linha("Botão com o mouse em cima", BRANCO, hover, contraste(BRANCO, hover))
    linha("Destaque sobre cinza claro", acento, CINZA_CLARO, contraste(acento, CINZA_CLARO))
    linha("Destaque na linha selecionada", acento, suave, contraste(acento, suave))
    return {"cores": c, "vars": v, "linhas": linhas,
            "menu_efetivo": hexa(m_rgb), "destaque_efetivo": hexa(d_rgb)}


def validar(entrada) -> dict:
    """`{"ok": True, "cores": ...}` ou `{"ok": False, "motivo": ...}`.

    🚨 Recusa cor que não é código de 6 dígitos, acabamento fora da lista e
    QUALQUER par da tabela abaixo de 4,5:1 -- a tela não deixa chegar aqui,
    mas a regra é do servidor.
    """
    if not isinstance(entrada, dict):
        return {"ok": False, "motivo": "Cores em formato desconhecido."}
    for campo in ("menu", "destaque"):
        if not de_hex(entrada.get(campo)):
            return {"ok": False, "motivo": f"A cor do {campo} precisa ser um código como #2563EB."}
    if entrada.get("acabamento") not in ACABAMENTOS:
        return {"ok": False, "motivo": "O acabamento é fosco, brilhante ou neon."}
    r = calcular(entrada)
    ruins = [l for l in r["linhas"] if l["razao"] < MINIMO]
    if ruins:
        return {"ok": False, "motivo": "Pouco contraste em: " + ", ".join(l["onde"] for l in ruins) + "."}
    return {"ok": True, "cores": r["cores"]}
