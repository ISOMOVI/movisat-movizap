"""O checklist do técnico pelo LINK da OS: a borda pública e o envio ao técnico. 14/12/2026.

🔵 Dele, 14/12: *"cada técnico vai receber o link para preencher a OS no navegador mesmo"*; o link
*"já vai ser específico para aquela OS e depois expirará"*; *"dentro da OS o operador clica em gerar
link, ele gera e clica em enviar ao técnico, ao fazer isso abre a conversa dele do movizap já com o
link no corpo de texto"*.

Quem guarda o link, a validade e a resposta é o FPSL interno (`fpsl_interno/checklist.py`). Aqui mora
só a BORDA:
  · `abrir` / `responder`: o que a página pública (`forms.movisat.com.br/f/checklist?c=<token>`) chama,
    sem login. O token é o segredo; inválido, vencido, usado ou cancelado devolvem a MESMA frase.
  · `para_o_tecnico`: o link desta OS, o telefone do técnico (da ficha dele no MoviZap) e o texto
    pronto, para a Caixa de entrada abrir a conversa com ele.
🚨 Nenhuma regra do checklist mora aqui. O corpo do envio é repassado como chegou.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from movizap import banco, ponte_fpsl_interno as ponte
from movizap.config import settings

FUSO = ZoneInfo("America/Sao_Paulo")
FORMATO_DO_TOKEN = re.compile(r"[A-Za-z0-9_-]{20,80}")
TETO_DO_ENVIO = 28 * 1024 * 1024           # o nginx do domínio público corta em 30 MB; as fotos chegam reduzidas pelo aparelho
NAO_VALE = "Este link não vale mais."
PUBLICO = {"nome": "link do checklist"}     # quem "age" na passagem quando não há pessoa logada


class NaoVale(Exception):
    """404 com a frase única."""


class Recusa(Exception):
    """422 com a frase do FPSL interno (o que falta no checklist) ou daqui."""


def _detalhe(r) -> str:
    try:
        d = r.json().get("detail")
    except ValueError:
        d = None
    return d if isinstance(d, str) else "Não foi possível concluir."


def abrir(token: str) -> dict:
    if not FORMATO_DO_TOKEN.fullmatch(token or ""):
        raise NaoVale()
    r = ponte.repassar(PUBLICO, "GET", f"checklist/link/{token}", "", b"", None)
    if r.status_code == 404:
        raise NaoVale()
    if r.status_code != 200:
        raise Recusa("Não foi possível abrir o checklist agora. Tente de novo em instantes.")
    return r.json()


def responder(token: str, corpo: bytes, tipo: str | None) -> dict:
    if not FORMATO_DO_TOKEN.fullmatch(token or ""):
        raise NaoVale()
    if not corpo or not (tipo or "").startswith("multipart/form-data"):
        raise Recusa("Envio inválido.")
    if len(corpo) > TETO_DO_ENVIO:
        raise Recusa("O envio passou de 28 MB. Tire as fotos extras e tente de novo.")
    r = ponte.repassar(PUBLICO, "POST", f"checklist/link/{token}/resposta", "", corpo, tipo)
    if r.status_code == 404:
        raise NaoVale()
    if r.status_code != 200:
        raise Recusa(_detalhe(r))
    return {"id": r.json().get("id")}


def endereco(token: str) -> str:
    base = (getattr(settings, "formularios_base_url", "") or "https://forms.movisat.com.br").rstrip("/")
    return f"{base}/f/checklist?c={token}"


def _quando(iso) -> str:
    try:
        t = datetime.fromisoformat(str(iso))
    except ValueError:
        return str(iso or "")
    return (t.astimezone(FUSO) if t.tzinfo else t).strftime("%d/%m %H:%M")


def telefone_do_tecnico(tecnico_id) -> str | None:
    """O telefone principal do técnico, pela ficha dele no MoviZap (o contato ligado ao id de origem do técnico)."""
    if not tecnico_id:
        return None
    r = banco.um("""SELECT (SELECT t.e164 FROM contato_telefone t WHERE t.contato_id = c.id ORDER BY t.principal DESC, t.id LIMIT 1) AS telefone
                      FROM contato c WHERE c.harmonit_tecnico_id = %s ORDER BY c.ativo DESC, c.id LIMIT 1""", (int(tecnico_id),))
    return (r or {}).get("telefone") or None


def para_o_tecnico(usuario: dict, numero: int, modelo: str = "") -> dict:
    """Gera (ou pega) o link desta OS e devolve o que a tela precisa para abrir a conversa do técnico com o texto pronto."""
    from urllib.parse import quote
    r = ponte.repassar(usuario, "POST", f"os/{numero}/checklist/link", ("modelo=" + quote(modelo.strip())) if (modelo or "").strip() else "", b"{}", "application/json")      # o TIPO de checklist escolhido (vazio = o que vale para a OS)
    if r.status_code != 200:
        raise Recusa(_detalhe(r))
    link = r.json()
    f = ponte.repassar(usuario, "GET", f"os/{numero}", "", b"", None)
    if f.status_code != 200:
        raise Recusa("Não consegui ler a OS.")
    ficha = f.json(); o = ficha["os"]
    tecs = ficha.get("tecnicos") or []
    tec = next((t for t in tecs if t.get("responsavel")), tecs[0] if tecs else None)
    url = endereco(link["token"])
    partes = " · ".join(str(x) for x in (o.get("produto_descricao"), o.get("placa"), o.get("cliente_nome")) if x)
    texto = (f"Olá{', ' + tec['nome'].split()[0] if tec and tec.get('nome') else ''}! Segue o checklist da OS {numero} ({partes}).\n"
             f"Preencha pelo link, que vale até {_quando(link['expira_em'])}:\n{url}")
    return {"link": url, "expira_em": link["expira_em"], "modelo": link.get("modelo"), "modelo_titulo": link.get("modelo_titulo"), "tecnico": tec["nome"] if tec else None,
            "telefone": telefone_do_tecnico(tec.get("tecnico_id")) if tec else None, "texto": texto}
