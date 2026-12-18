"""O `fileName` que vai para o Evolution tem extensão que ele sabe ler.

🚨 17/12: o Evolution 2.3.8 ignora o `mimetype` do pedido e deriva o tipo pela
extensão do `fileName`. `.jfif` virava `mimetype: false` e a imagem nunca tinha
recibo de entrega (3 de 3 em 30 dias). Teste puro: não abre banco nem rede.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import evolution  # noqa: E402


@pytest.mark.parametrize("mime, nome, esperado", [
    ("image/jpeg", "foto.jfif", "foto.jpg"),           # o caso medido
    ("IMAGE/JPEG", "download.jfif", "download.jpg"),
    ("image/jpeg", "foto.JPG", "foto.JPG"),            # extensão boa não se toca
    ("image/jpeg", "a.b.jpeg", "a.b.jpeg"),
    ("image/jpeg", "semext", "semext.jpg"),
    ("image/jpeg", "", "arquivo.jpg"),
    ("image/jpeg", ".jfif", "imagem.jpg"),
    ("image/png", "x.jfif", "x.png"),
    ("image/png", "x.png", "x.png"),
    ("image/gif", "x.gif", "x.gif"),                   # GIF: decisão em aberto, não mexe
    ("application/pdf", "OS 12.pdf", "OS 12.pdf"),     # documento: o nome é o que o cliente vê
    ("audio/ogg; codecs=opus", "v.ogg", "v.ogg"),
    (None, None, "arquivo"),
])
def test_nome_para_evolution(mime, nome, esperado):
    assert evolution.nome_para_evolution(mime, nome) == esperado


def test_enviar_midia_manda_o_nome_corrigido(monkeypatch):
    """O elo: a função nova é de fato usada no corpo do pedido."""
    visto = {}

    def pedir(metodo, caminho, corpo=None, **_):
        visto.update(corpo or {})
        return {"key": {"id": "X"}, "status": "PENDING"}

    monkeypatch.setattr(evolution, "_pedir", pedir)
    evolution.enviar_midia("zz_teste", "+5518999990000", "AAAA", "image/jpeg", "comprovante.jfif", "oi")
    assert visto["fileName"] == "comprovante.jpg"
    assert visto["mimetype"] == "image/jpeg"
    assert visto["mediatype"] == "image"
