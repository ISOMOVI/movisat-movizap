"""HTML seguro para o corpo do e-mail escrito no painel (09/12/2026, E4).

A barra de formatação do compositor produz HTML (negrito, itálico, lista,
link, imagem inline). Antes de virar e-mail -- ou rascunho no Gmail --, o HTML
passa por aqui: fica só o que um e-mail precisa.

🚨 LISTA DO QUE PODE, não do que não pode: tag fora da lista some (o texto de
dentro fica, menos em script/style/iframe/object/embed, que somem inteiros);
atributo `on*` some; `href`/`src` só com esquema seguro (`http`, `https`,
`mailto`, `tel` no link; `cid:` e `https` na imagem).
"""
from html import escape
from html.parser import HTMLParser

PERMITIDAS = {
    "p", "div", "span", "br", "b", "strong", "i", "em", "u", "s", "ul", "ol",
    "li", "a", "img", "blockquote", "h1", "h2", "h3", "pre", "code", "hr",
    "table", "thead", "tbody", "tr", "td", "th", "font", "sub", "sup",
}
VAZIAS = {"br", "img", "hr"}
DESCARTAR_INTEIRO = {"script", "style", "iframe", "object", "embed", "noscript", "template"}
ATRIBUTOS = {
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "width", "height", "style"},
    "*": {"style", "align", "colspan", "rowspan", "color"},
}
ESQUEMAS_LINK = ("http://", "https://", "mailto:", "tel:")
ESQUEMAS_IMG = ("cid:", "https://")


def _atributo_ok(tag: str, nome: str, valor: str) -> bool:
    nome = nome.lower()
    if nome.startswith("on"):
        return False
    if nome not in ATRIBUTOS.get(tag, set()) | ATRIBUTOS["*"]:
        return False
    v = (valor or "").strip().lower()
    if nome == "href":
        return v.startswith(ESQUEMAS_LINK)
    if nome == "src":
        return v.startswith(ESQUEMAS_IMG)
    if nome == "style":
        return "expression(" not in v and "url(" not in v and "javascript:" not in v
    return True


class _Limpador(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.saida: list[str] = []
        self.pular = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DESCARTAR_INTEIRO:
            self.pular += 1
            return
        if self.pular or tag not in PERMITIDAS:
            return
        partes = [f'{n}="{escape(v or "", quote=True)}"'
                  for n, v in attrs if _atributo_ok(tag, n, v or "")]
        if tag == "a":
            partes.append('rel="noopener noreferrer"')
        self.saida.append(f"<{tag}{(' ' + ' '.join(partes)) if partes else ''}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DESCARTAR_INTEIRO:
            self.pular = max(0, self.pular - 1)
            return
        if self.pular or tag not in PERMITIDAS or tag in VAZIAS:
            return
        self.saida.append(f"</{tag}>")

    def handle_data(self, dados):
        if not self.pular:
            self.saida.append(escape(dados, quote=False))


def seguro(html: str | None) -> str:
    if not html:
        return ""
    p = _Limpador()
    p.feed(html)
    p.close()
    return "".join(p.saida)
