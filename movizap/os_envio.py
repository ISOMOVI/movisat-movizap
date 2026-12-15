"""Enviar a OS ao cliente, por WhatsApp ou por e-mail (tela OPE_1.1). 14/12/2026.

🔵 Dele, 14/12: *"coloque enviar via Whatsapp e e-mail, como botões apenas, que enviam para o
contato do cliente que vem na OS -igual do harmonit-"*; e no Finalizar, a flag *"Enviar OS ao
Cliente"*. A OS impressa que vai é a enxuta: logo, o serviço, o cliente e o veículo -- sem itens.

· O destino é o contato GRAVADO NA OS (celular, senão telefone; e-mail). Nunca o cadastro.
· WhatsApp: sai pelo canal de atendimento (`evolution.enviar_midia`), como documento PDF.
· E-mail: sai da primeira caixa conectada de quem clicou (`enviar.enviar`), com o PDF anexo.
· Enviado, a OS registra (`os/<n>/enviada`) -- é o FPSL interno quem guarda o fato.
🚨 Nada aqui decide regra da OS: lê a ficha pela passagem e devolve o que aconteceu.
"""
import base64
import json
import pathlib
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from movizap import ponte_fpsl_interno as ponte

FUSO = ZoneInfo("America/Sao_Paulo")
LOGO = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "public" / "movisat-logo.png"
RODAPE = "MOVISAT · CNPJ 12.585.917/0001-84 · (19) 7428-2223"


class Recusa(Exception):
    """Não dá para enviar, com a frase que a tela mostra."""


def _l(s) -> str:
    """As fontes embutidas do PDF são latin-1: o que não couber vira '?' em vez de derrubar o envio."""
    return str(s if s is not None else "").replace("—", "-").replace("·", "-").replace("→", ">").encode("latin-1", "replace").decode("latin-1")


def _quando(iso, so_data=False) -> str:
    if not iso:
        return "-"
    try:
        t = datetime.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    if t.tzinfo is not None:
        t = t.astimezone(FUSO)
    return t.strftime("%d/%m/%Y" if so_data else "%d/%m/%Y %H:%M")


def ler_ficha(usuario: dict, numero: int) -> dict:
    r = ponte.repassar(usuario, "GET", f"os/{numero}", "", b"", None)
    if r.status_code == 404:
        raise Recusa("OS não existe.")
    if r.status_code != 200:
        raise Recusa("Não consegui ler a OS.")
    return r.json()


def pdf_da_os(ficha: dict) -> bytes:
    """A OS enxuta, em uma página: logo no canto superior esquerdo, o serviço, o cliente e o veículo."""
    from fpdf import FPDF

    o = ficha["os"]
    tecs = ficha.get("tecnicos") or []
    tec = next((t for t in tecs if t.get("responsavel")), tecs[0] if tecs else None)
    equip = " - ".join(e["id_aparelho"] for e in (ficha.get("equipamentos") or []) if e.get("status") not in ("trocado", "desinstalado"))
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    if LOGO.exists():
        pdf.image(str(LOGO), x=15, y=12, h=13)
    pdf.set_xy(15, 12)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 7, _l(f"Ordem de Serviço Nº {o['numero']}"), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, _l(f"aberta em {_quando(o.get('solicitado_em'), True)}" + (f" - termo {o['termo']}" if o.get("termo") else "")), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_line_width(0.5)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())

    def titulo(t):
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(51, 65, 85)
        pdf.cell(0, 5, _l(t.upper()), new_x="LMARGIN", new_y="NEXT")
        pdf.set_line_width(0.3)
        pdf.line(15, pdf.get_y(), 195, pdf.get_y())
        pdf.ln(1.5)
        pdf.set_text_color(0, 0, 0)

    def par(a, b):
        y = pdf.get_y()
        for x, (rot, val) in ((15, a), (105, b)):
            if rot is None:
                continue
            pdf.set_xy(x, y)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(pdf.get_string_width(_l(rot)) + 1.5, 5.5, _l(rot))
            pdf.set_text_color(0, 0, 0)
            pdf.cell(88 - pdf.get_string_width(_l(rot)), 5.5, _l(val or "-")[:60])
        pdf.set_xy(15, y + 5.5)

    titulo("O serviço")
    par(("Tipo:", o.get("tipo")), ("Serviço:", o.get("produto_descricao")))
    par(("Situação:", o.get("situacao") or o.get("status")), ("Agendado:", _quando(tec.get("data_inicial")) if tec and tec.get("data_inicial") else "-"))
    par(("Técnico:", tec["nome"] if tec else "-"), ("Prioridade:", o.get("prioridade")))
    if o.get("descricao"):
        pdf.ln(1.5)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.multi_cell(0, 5, _l(o["descricao"]), border=1, new_x="LMARGIN", new_y="NEXT")
    titulo("Cliente")
    contato = " - ".join(x for x in (o.get("contato_nome"), o.get("contato_celular") or o.get("contato_telefone") or o.get("cliente_telefone")) if x)
    par(("", (o.get("cliente_nome") or "") + (f" - cód. {o['cliente_codigo']}" if o.get("cliente_codigo") else "")), ("Contato:", contato))
    endereco = " - ".join(x for x in (", ".join(y for y in (o.get("endereco"), o.get("numero_end")) if y), o.get("complemento"), o.get("bairro")) if x)
    cidade = " - ".join(x for x in ("/".join(y for y in (o.get("cidade"), o.get("uf")) if y), o.get("cep")) if x)
    par(("", endereco), ("", cidade))
    titulo("Veículo")
    par(("Placa:", o.get("placa")), ("Veículo:", o.get("veiculo")))
    par(("Ano:", f"{o.get('ano') or '-'} - Cor: {o.get('cor') or '-'}"), ("Chassi:", o.get("chassi")))
    par(("Equipamento:", equip), (None, None))
    pdf.ln(8)
    pdf.set_line_width(0.2)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 4, _l(RODAPE))
    return bytes(pdf.output())


def pdf_do_checklist(usuario: dict, ficha: dict):
    """O checklist do técnico em PDF (respostas por etapa, fotos e assinaturas), para seguir junto da OS.
    🔵 Dele: "o checklist do técnico vai ser enviado junto ao cliente quando clicar em finalizar".
    Vale a resposta mais recente que não foi devolvida. Sem checklist, devolve None (a OS vai sozinha)."""
    from fpdf import FPDF
    import io

    ck = next((c for c in (ficha.get("checklists") or []) if c.get("estado") != "devolvido"), None)
    if not ck:
        return None
    o = ficha["os"]
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, 15)
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    if LOGO.exists():
        pdf.image(str(LOGO), x=15, y=12, h=13)
    pdf.set_xy(15, 12)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 7, _l(f"Checklist do serviço - OS Nº {o['numero']}"), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, _l(" - ".join(x for x in (o.get("cliente_nome"), o.get("placa"), f"técnico {ck.get('tecnico')}" if ck.get("tecnico") else "", f"enviado em {_quando(ck.get('enviado_em'))}") if x)),
             align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_line_width(0.5)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())

    def imagem(arq_id):
        r = ponte.repassar(usuario, "GET", f"checklist/arquivo/{arq_id}", "", b"", None)
        return r.content if r.status_code == 200 else None

    for e in ck.get("etapas") or []:
        if not (e.get("valores") or e.get("fotos") or e.get("assinaturas")):
            continue
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(51, 65, 85)
        pdf.cell(0, 5, _l(e["titulo"].upper()), new_x="LMARGIN", new_y="NEXT")
        pdf.set_line_width(0.3)
        pdf.line(15, pdf.get_y(), 195, pdf.get_y())
        pdf.ln(1.5)
        pdf.set_text_color(0, 0, 0)
        for v in e.get("valores") or []:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(85, 5.5, _l(v["rotulo"])[:52])
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(0, 5.5, _l(v["valor"]), new_x="LMARGIN", new_y="NEXT")
        coluna = 0
        topo = None
        for a in (e.get("fotos") or []) + (e.get("assinaturas") or []):
            dados = imagem(a["id"])
            if not dados:
                continue
            if coluna == 0:
                if pdf.get_y() > 215:
                    pdf.add_page()
                pdf.ln(2)
                topo = pdf.get_y()
            x = 15 + coluna * 92
            try:
                pdf.image(io.BytesIO(dados), x=x, y=topo, w=86, h=58, keep_aspect_ratio=True)
            except Exception:          # arquivo que não é imagem legível: fica só a legenda
                pass
            pdf.set_xy(x, topo + 59)
            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(86, 4, _l(a["rotulo"])[:60])
            pdf.set_text_color(0, 0, 0)
            coluna = (coluna + 1) % 2
            if coluna == 0:
                pdf.set_xy(15, topo + 65)
        if coluna == 1:
            pdf.set_xy(15, topo + 65)
    return bytes(pdf.output())


def numero_e164(bruto) -> str:
    """Só dígitos, com o 55 na frente quando veio sem o país (10 ou 11 dígitos)."""
    d = re.sub(r"\D", "", str(bruto or ""))
    if len(d) in (10, 11):
        d = "55" + d
    return d if 12 <= len(d) <= 13 else ""


def enviar(usuario: dict, numero: int, por: str, atendente_id: int | None) -> dict:
    if por not in ("whatsapp", "email"):
        raise Recusa("Envio desconhecido.")
    ficha = ler_ficha(usuario, numero)
    o = ficha["os"]
    if o.get("status_codigo") == 18:
        raise Recusa("A OS está excluída.")
    pdf = pdf_da_os(ficha)
    ck = pdf_do_checklist(usuario, ficha)          # o checklist do técnico segue junto, quando a OS tem um
    nome_ck = f"Checklist_OS_{numero}.pdf"
    nome = f"OS_{numero}.pdf"
    texto = f"Olá! Segue a Ordem de Serviço nº {numero} da Movisat ({o.get('produto_descricao') or 'serviço'}" + (f", veículo {o['placa']}" if o.get("placa") else "") + ")."
    if por == "whatsapp":
        from movizap import evolution
        from movizap.config import settings
        destino = numero_e164(o.get("contato_celular") or o.get("contato_telefone"))
        if not destino:
            raise Recusa("A OS não tem celular de contato válido para o WhatsApp.")
        try:
            evolution.enviar_midia(settings.evolution_instancia, destino, base64.b64encode(pdf).decode(), "application/pdf", nome, texto)
            if ck:
                evolution.enviar_midia(settings.evolution_instancia, destino, base64.b64encode(ck).decode(), "application/pdf", nome_ck, "Checklist do serviço.")
        except evolution.ErroEvolution as e:
            raise Recusa(f"O WhatsApp recusou o envio: {e}")
        mostrado = "+" + destino
    else:
        from movizap import email_contas, enviar as envio_email
        destino = (o.get("contato_email") or "").strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", destino):
            raise Recusa("A OS não tem e-mail de contato válido.")
        caixas = (email_contas.abas_do_atendente(atendente_id) or {}).get("caixas") if atendente_id else []
        if not caixas:
            raise Recusa("Você não tem caixa de e-mail conectada no MoviZap para enviar.")
        conta_id = caixas[0].get("conta_id") or caixas[0].get("id")
        try:
            anexos = [envio_email.guardar_anexo(nome, pdf)["id"]] + ([envio_email.guardar_anexo(nome_ck, ck)["id"]] if ck else [])
            envio_email.enviar(conta_id, destino, f"Ordem de Serviço nº {numero} - Movisat", texto, atendente_id=atendente_id, anexos=anexos)
        except envio_email.EnvioRecusado as e:
            raise Recusa(str(e))
        mostrado = destino
    r = ponte.repassar(usuario, "POST", f"os/{numero}/enviada", "", json.dumps({"por_onde": "WhatsApp" if por == "whatsapp" else "E-mail", "destino": mostrado}).encode(), "application/json")
    return {"ok": True, "destino": mostrado, "registrado": r.status_code == 200, "checklist": bool(ck)}
