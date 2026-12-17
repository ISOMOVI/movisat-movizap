# -*- coding: utf-8 -*-
r"""Enviar a OS ao cliente (14/12, OPE_1.1) -- por HTTP, no app de verdade.

🔵 Dele, 14/12: *"enviar via Whatsapp e e-mail, como botões apenas, que enviam para o
contato do cliente que vem na OS"*; a OS impressa *"não precisa dos itens"*, com a logo.
O que se protege:
  · sem login, 401; logado sem a tela OPE_1.1, 403 -- e nada sai;
  · o destino é o contato GRAVADO NA OS (celular / e-mail), não o cadastro;
  · WhatsApp sai como documento PDF pelo canal de atendimento; e-mail sai da caixa de quem clicou;
  · OS sem contato válido, excluída ou inexistente é recusada com a frase (422), e nada sai;
  · enviado, a OS registra o envio (`os/<n>/enviada`);
  · o PDF é um PDF de uma página, com o número da OS, sem os itens.
🚨 Os duplos ficam NA BORDA: a rede do FPSL interno, o Evolution e o Gmail.
"""
import base64
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, evolution, main, os_envio  # noqa: E402
from movizap import email_contas, enviar as envio_email  # noqa: E402
from movizap import ponte_fpsl_interno as ponte  # noqa: E402

ROTA = "/api/operacional/os/17251/enviar"
OWNER = {"id": 1, "nome": "Dono de Teste", "owner": True, "permissoes": []}
COMUM = {"id": 2, "nome": "Atendente de Teste", "owner": False, "permissoes": ["atendimento"], "telas_concedidas": []}


def ficha(**muda):
    o = {"numero": 17251, "status_codigo": 1, "status": "Agendado", "termo": 8990, "tipo": "Ordem de Serviço", "produto_descricao": "INSTALAÇÃO",
         "situacao": "Serviço Agendado", "prioridade": "Normal", "descricao": "Instalação: ABC1D23 | TERMO 8990", "solicitado_em": "2026-12-12T12:58:00+00:00",
         "cliente_nome": "Pastelaria Velasco", "cliente_codigo": "30652", "cliente_telefone": "1932220000", "contato_nome": "Iago", "contato_celular": "(18) 99999-0000",
         "contato_telefone": None, "contato_email": "contato@exemplo.test", "endereco": "Rua José Paulino", "numero_end": "2278", "complemento": None,
         "bairro": "Vila Itapura", "cidade": "Campinas", "uf": "SP", "cep": "13023-102", "placa": "ABC1D23", "veiculo": "FIAT/STRADA", "ano": "2024/2025",
         "cor": "BRANCA", "chassi": None}
    o.update(muda)
    return {"os": o, "itens": [{"codigo": "P-090", "descricao": "ITEM QUE NAO PODE SAIR NO PDF", "quantidade": 1, "valor_cent": 110000}],
            "tecnicos": [{"nome": "Franck", "data_inicial": "2026-12-15T09:00", "responsavel": 1}],
            "equipamentos": [{"id_aparelho": "356354871998424", "status": "a instalar"}]}


class _Resp:
    content = b"\xff\xd8\xffnao-e-imagem-de-verdade"
    def __init__(self, status, corpo): self.status_code, self._c = status, corpo
    def json(self): return self._c


@pytest.fixture()
def borda(monkeypatch):
    b = {"ficha": ficha(), "status": 200, "interno": [], "whats": [], "email": [], "anexos": {},
         # 16/12: as bordas das regras do "Não enviei" (o que o WhatsApp responde e o alerta ao Iago)
         "tem_whats": True, "recusas": [], "estado": "open", "alertas": [], "canal": {"id": 1, "nome": "Atendimento"}}

    def repassar(usuario, metodo, caminho, query, corpo, tipo):
        b["interno"].append((metodo, caminho, json.loads(corpo) if corpo else None, usuario.get("nome")))
        return _Resp(b["status"], b["ficha"]) if metodo == "GET" else _Resp(200, {"ok": True})

    def midia(instancia, numero, dados, mime, nome, legenda=""):
        if b["recusas"]:
            raise evolution.ErroEvolution(b["recusas"].pop(0), 400)
        b["whats"].append({"instancia": instancia, "numero": numero, "pdf": base64.b64decode(dados), "mime": mime, "nome": nome, "legenda": legenda})
        return {"key": {"id": "X"}}

    def guardar(nome, dados):
        b["anexos"]["a1"] = (nome, dados); return {"id": "a1", "nome": nome, "tamanho": len(dados)}

    def mandar(conta_id, para, assunto, corpo, atendente_id=None, anexos=None, **_):
        b["email"].append({"conta": conta_id, "para": para, "assunto": assunto, "atendente": atendente_id, "anexos": anexos}); return {"ok": True}

    monkeypatch.setattr(ponte, "repassar", repassar)
    monkeypatch.setattr(evolution, "enviar_midia", midia)
    from movizap import disparo_etapa
    monkeypatch.setattr(evolution, "tem_whatsapp", lambda instancia, numero: b["tem_whats"])
    monkeypatch.setattr(evolution, "estado", lambda instancia: b["estado"])
    monkeypatch.setattr(disparo_etapa, "_canal_de_atendimento", lambda: b["canal"])
    monkeypatch.setattr(disparo_etapa, "_FALHAS_DE_ENVIO", [])
    # ⚠️ O alerta é gravado, não enviado: o de verdade manda WhatsApp ao Iago e arma a trava de 60 min no banco.
    monkeypatch.setattr(disparo_etapa, "avisar_iago",
                        lambda causa, motivo, numero_os, situacao_id: b["alertas"].append((causa, numero_os, situacao_id)) or True)
    monkeypatch.setattr(envio_email, "guardar_anexo", guardar)
    monkeypatch.setattr(envio_email, "enviar", mandar)
    monkeypatch.setattr(email_contas, "abas_do_atendente", lambda eu: {"caixas": [{"id": 7, "endereco": "eu@exemplo.test"}], "precisam_reconectar": []})
    monkeypatch.setattr(main, "_atendente_do_usuario", lambda u: 33)
    return b


@pytest.fixture()
def como(monkeypatch):
    def entrar(usuario):
        main.app.dependency_overrides[auth.get_usuario] = lambda: usuario
    yield entrar
    main.app.dependency_overrides.pop(auth.get_usuario, None)


cli = TestClient(main.app)


def test_sem_login_e_401_e_nada_sai(borda):
    assert cli.post(ROTA, json={"por": "whatsapp"}).status_code == 401
    assert borda["interno"] == [] and borda["whats"] == []


def test_sem_a_tela_e_403_e_nada_sai(borda, como):
    como(COMUM)
    assert cli.post(ROTA, json={"por": "whatsapp"}).status_code == 403
    assert borda["interno"] == [] and borda["whats"] == []


def test_whatsapp_vai_para_o_celular_gravado_na_os_como_pdf_e_a_os_registra(borda, como):
    como(OWNER)
    r = cli.post(ROTA, json={"por": "whatsapp"})
    assert r.status_code == 200 and r.json() == {"ok": True, "destino": "+5518999990000", "registrado": True, "checklist": False}
    (w,) = borda["whats"]
    assert w["numero"] == "5518999990000" and w["mime"] == "application/pdf" and w["nome"] == "OS_17251.pdf"   # o celular DA OS, não o telefone do cadastro
    assert w["pdf"].startswith(b"%PDF") and "17251" in w["legenda"] and "ABC1D23" in w["legenda"]
    assert borda["interno"][0][:2] == ("GET", "os/17251")
    assert borda["interno"][-1] == ("POST", "os/17251/enviada", {"por_onde": "WhatsApp", "destino": "+5518999990000"}, "Dono de Teste")
    assert borda["email"] == []


def test_email_sai_da_caixa_de_quem_clicou_com_o_pdf_anexo(borda, como):
    como(OWNER)
    r = cli.post(ROTA, json={"por": "email"})
    assert r.status_code == 200 and r.json()["destino"] == "contato@exemplo.test"
    (e,) = borda["email"]
    assert e == {"conta": 7, "para": "contato@exemplo.test", "assunto": "Ordem de Serviço nº 17251 - Movisat", "atendente": 33, "anexos": ["a1"]}
    assert borda["anexos"]["a1"][0] == "OS_17251.pdf" and borda["anexos"]["a1"][1].startswith(b"%PDF")
    assert borda["interno"][-1][2] == {"por_onde": "E-mail", "destino": "contato@exemplo.test"} and borda["whats"] == []


@pytest.mark.parametrize("muda,por,frase", [
    ({"contato_celular": None, "contato_telefone": None}, "whatsapp", "não tem celular de contato"),
    ({"contato_celular": "123"}, "whatsapp", "não tem celular de contato"),
    ({"contato_email": None}, "email", "não tem e-mail de contato"),
    ({"contato_email": "sem arroba"}, "email", "não tem e-mail de contato"),
    ({"status_codigo": 18}, "whatsapp", "excluída"),
])
def test_recusa_com_a_frase_e_nada_sai(borda, como, muda, por, frase):
    como(OWNER); borda["ficha"] = ficha(**muda)
    r = cli.post(ROTA, json={"por": por})
    assert r.status_code == 422 and frase in r.json()["detail"]
    assert borda["whats"] == [] and borda["email"] == [] and not any(m == "POST" for m, *_ in borda["interno"])


def test_os_que_nao_existe_e_422(borda, como):
    como(OWNER); borda["status"] = 404
    r = cli.post(ROTA, json={"por": "whatsapp"})
    assert r.status_code == 422 and "não existe" in r.json()["detail"] and borda["whats"] == []


def test_sem_caixa_de_email_conectada_e_recusado(borda, como, monkeypatch):
    como(OWNER)
    monkeypatch.setattr(email_contas, "abas_do_atendente", lambda eu: {"caixas": [], "precisam_reconectar": []})
    r = cli.post(ROTA, json={"por": "email"})
    assert r.status_code == 422 and "caixa de e-mail" in r.json()["detail"] and borda["email"] == []


def test_envio_desconhecido_e_422(borda, como):
    como(OWNER)
    assert cli.post(ROTA, json={"por": "sms"}).status_code == 422 and borda["interno"] == []


def test_o_pdf_e_a_os_enxuta_uma_pagina_sem_os_itens():
    pdf = os_envio.pdf_da_os(ficha())
    assert pdf.startswith(b"%PDF") and b"/Count 1" in pdf
    import re, zlib
    texto = b"".join(zlib.decompress(m) for m in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S) if m[:2] in (b"x\x9c", b"x\xda", b"x\x01"))
    assert b"17251" in texto and b"ABC1D23" in texto and b"Pastelaria Velasco" in texto and b"356354871998424" in texto
    assert b"ITEM QUE NAO PODE SAIR" not in texto


def test_numero_ganha_o_55_quando_vem_sem_pais():
    assert os_envio.numero_e164("(18) 99999-0000") == "5518999990000"
    assert os_envio.numero_e164("+55 18 99999-0000") == "5518999990000"
    assert os_envio.numero_e164("1932220000") == "551932220000"
    assert os_envio.numero_e164("123") == "" and os_envio.numero_e164(None) == ""


def test_a_rota_fica_antes_do_curinga_da_spa():
    caminhos = [getattr(r, "path", "") for r in main.app.routes]
    assert caminhos.index("/api/operacional/os/{numero}/enviar") < caminhos.index("/{caminho:path}")


def test_com_checklist_recebido_o_pdf_dele_segue_junto_da_os(borda, como):
    """🔵 Dele: "o checklist do técnico vai ser enviado junto ao cliente quando clicar em finalizar"."""
    como(OWNER)
    borda["ficha"]["checklists"] = [
        {"id": 8, "estado": "devolvido", "tecnico": "Franck", "enviado_em": "2026-12-15T12:00:00+00:00", "etapas": [{"titulo": "DEVOLVIDO NAO SAI", "valores": [{"rotulo": "x", "valor": "y"}], "fotos": [], "assinaturas": []}]},
        {"id": 9, "estado": "recebido", "tecnico": "Franck", "enviado_em": "2026-12-15T13:42:00+00:00",
         "etapas": [{"titulo": "O veículo antes", "valores": [{"rotulo": "Odômetro / KM do veículo", "valor": "48210"}], "fotos": [{"id": 31, "rotulo": "Frente/Lateral"}], "assinaturas": []}]}]
    r = cli.post(ROTA, json={"por": "whatsapp"})
    assert r.status_code == 200 and r.json()["checklist"] is True
    os_pdf, ck_pdf = borda["whats"]
    assert os_pdf["nome"] == "OS_17251.pdf" and ck_pdf["nome"] == "Checklist_OS_17251.pdf" and ck_pdf["pdf"].startswith(b"%PDF") and ck_pdf["numero"] == "5518999990000"
    import re, zlib
    texto = b"".join(zlib.decompress(m) for m in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", ck_pdf["pdf"], re.S) if m[:2] in (b"x\x9c", b"x\xda", b"x\x01"))
    assert b"48210" in texto and b"Frente/Lateral" in texto and b"DEVOLVIDO NAO SAI" not in texto
    assert ("GET", "checklist/arquivo/31") in [(m, c) for m, c, *_ in borda["interno"]]
    borda["whats"].clear(); borda["email"].clear()
    assert cli.post(ROTA, json={"por": "email"}).status_code == 200 and len(borda["email"][0]["anexos"]) == 2


# ── 16/12/2026: ERRO DE ENVIO COM AS REGRAS DO "NÃO ENVIEI" DOS CARDS ──────
# 🔵 Dele: *"OS num arquivo e checklist no outro, se der erro de envio, mesmas regras dos disparos de
# cards para o operador"*. As regras: confere o canal e se o número tem WhatsApp ANTES de mandar; uma
# tentativa a mais quando o WhatsApp recusa; a frase diz o motivo, QUEM resolve e como; e o que é do
# Iago ele recebe na hora.
def _enviada(borda):
    return any(m == "POST" and c.endswith("/enviada") for m, c, *_ in borda["interno"])


def test_numero_sem_whatsapp_nao_envia_e_diz_que_o_operador_resolve(borda, como):
    como(OWNER); borda["tem_whats"] = False
    r = cli.post(ROTA, json={"por": "whatsapp"})
    d = r.json()["detail"]
    assert r.status_code == 422 and d.startswith("Não enviei: ") and "+5518999990000" in d and "não tem WhatsApp" in d
    assert "Você pode resolver." in d and "Corrija o celular de contato na OS" in d
    assert borda["whats"] == [] and not _enviada(borda) and borda["alertas"] == [], "erro do operador não alerta o Iago"


def test_sem_saber_se_tem_whatsapp_o_envio_segue(borda, como):
    como(OWNER); borda["tem_whats"] = None
    assert cli.post(ROTA, json={"por": "whatsapp"}).status_code == 200 and len(borda["whats"]) == 1


def test_sem_canal_de_atendimento_e_do_iago_e_ele_e_avisado(borda, como):
    como(OWNER); borda["canal"] = None
    d = cli.post(ROTA, json={"por": "whatsapp"}).json()["detail"]
    assert "sem canal de atendimento conectado" in d and "Precisa do Iago." in d and "O Iago já recebeu este aviso pelo WhatsApp." in d
    assert borda["whats"] == [] and borda["alertas"] == [("sem_canal", 17251, "envio da OS")]


def test_recusa_do_whatsapp_tenta_mais_uma_vez_e_envia(borda, como):
    como(OWNER); borda["recusas"] = ["Bad Request"]
    r = cli.post(ROTA, json={"por": "whatsapp"})
    assert r.status_code == 200 and len(borda["whats"]) == 1 and _enviada(borda) and borda["alertas"] == []


def test_duas_recusas_viram_nao_enviei_do_iago_com_o_motivo(borda, como):
    como(OWNER); borda["recusas"] = ["Bad Request", "Bad Request"]
    r = cli.post(ROTA, json={"por": "whatsapp"})
    d = r.json()["detail"]
    assert r.status_code == 422 and "o WhatsApp recusou duas vezes" in d and "Bad Request" in d and "Precisa do Iago." in d
    assert borda["whats"] == [] and not _enviada(borda) and borda["alertas"] == [("envio", 17251, "envio da OS")]


def test_canal_caido_depois_da_recusa_nao_tenta_de_novo(borda, como):
    como(OWNER); borda["recusas"] = ["timeout"]; borda["estado"] = "close"
    r = cli.post(ROTA, json={"por": "whatsapp"})
    assert r.status_code == 422 and r.json()["detail"].startswith("Não enviei: ") and borda["whats"] == []
    assert borda["recusas"] == [], "só a primeira tentativa saiu"


def test_email_recusado_diz_o_motivo_e_que_o_operador_resolve(borda, como, monkeypatch):
    como(OWNER)
    def recusa(*a, **k):
        raise envio_email.EnvioRecusado("O Gmail recusou o envio (403).")
    monkeypatch.setattr(envio_email, "enviar", recusa)
    d = cli.post(ROTA, json={"por": "email"}).json()["detail"]
    assert d.startswith("Não enviei: ") and "O Gmail recusou o envio (403)" in d and "Você pode resolver." in d
    assert not _enviada(borda) and borda["alertas"] == []
