"""E-mail, 09/12/2026 (blocos E1 a E4 do levantamento `email_gmail_091226.md`).

🔵 Decisões dele, 09/12: D1 *"Owner e admin"* penduram caixa em qualquer pessoa;
D2 só @movisat.com.br; D3 *"Sim, uma vez"* (escopos novos: autocompletar,
filtros, férias); D5 instantâneo depois. D4 sem resposta (desfazer envio: E5).

🚨 Escrito ANTES do código (M17.1). O Google é um duplo na BORDA: as chamadas
HTTP (`httpx`) de `gmail`, `gmail_extra` e `google_auth`. Nenhum teste fala
com o Google e nenhum lê caixa de ninguém (LGPD): as caixas aqui são de
sentinela e nunca existiram.
"""
import base64
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main  # noqa: E402
from movizap.config import settings  # noqa: E402

LOGIN = "teste_email_0912"
CAIXA = "zz.teste.email0912@movisat.com.br"
CAIXA2 = "zz.teste.email0912b@movisat.com.br"
CHAVE_TESTE = "x" * 32  # trocada por uma Fernet válida no fixture


class Resp:
    def __init__(self, status=200, corpo=None):
        self.status_code = status
        self._corpo = corpo if corpo is not None else {}
        self.text = json.dumps(self._corpo)
        self.content = self.text.encode()
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._corpo


def limpar():
    banco.abrir()
    if banco.um("SELECT 1 AS x FROM information_schema.tables WHERE table_name='email_envio_agendado'"):
        banco.executar("DELETE FROM email_envio_agendado WHERE conta_id IN "
                       "(SELECT id FROM email_conta WHERE endereco LIKE 'zz.teste.email0912%%')")
    banco.executar("DELETE FROM email_mensagem WHERE conta_id IN "
                   "(SELECT id FROM email_conta WHERE endereco LIKE 'zz.teste.email0912%%')")
    banco.executar("DELETE FROM email_marcador WHERE conta_id IN "
                   "(SELECT id FROM email_conta WHERE endereco LIKE 'zz.teste.email0912%%')")
    banco.executar("DELETE FROM email_conta WHERE endereco LIKE 'zz.teste.email0912%%'")
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    from cryptography.fernet import Fernet
    antes = settings.email_cifra if hasattr(settings, "email_cifra") else None
    settings.email_cifra = Fernet.generate_key().decode()
    limpar()
    yield
    limpar()
    settings.email_cifra = antes


def _pessoa(sufixo, perfil):
    return banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', %s, true) RETURNING id",
        (f"Teste Email {sufixo}", f"{LOGIN}_{sufixo}", f"{LOGIN}_{sufixo}@movisat.com.br", perfil))["id"]


@pytest.fixture(scope="module")
def gente():
    banco.abrir()
    return {"admin": _pessoa("adm", "admin"), "comum": _pessoa("com", "atendimento"),
            "alvo": _pessoa("alvo", "atendimento")}


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


def cab(login):
    return {"Authorization": f"Bearer {auth.criar_token(login)}"}


def _conta(atendente_id, endereco=CAIXA, refresh=None, via="oauth", escopos=None):
    banco.abrir()
    return banco.um(
        "INSERT INTO email_conta (atendente_id, endereco, provedor, refresh_token, puxar_desde, ativa, via, escopos) "
        "VALUES (%s, %s, 'gmail', %s, DATE '2026-01-01', true, %s, %s) RETURNING id",
        (atendente_id, endereco, refresh, via, escopos))["id"]


# ============================================================================
# E1 — a cifra do refresh token
# ============================================================================
def test_cifra_ida_e_volta_e_texto_antigo_passa():
    from movizap import cifra
    c = cifra.cifrar("1//segredo-de-teste")
    assert c.startswith("enc1:") and "segredo" not in c
    assert cifra.decifrar(c) == "1//segredo-de-teste"
    # o token guardado ANTES da cifra continua valendo até o script cifrar
    assert cifra.decifrar("1//texto-puro-antigo") == "1//texto-puro-antigo"
    assert cifra.decifrar(None) is None


def test_token_cifrado_vai_decifrado_ao_google(monkeypatch, gente):
    from movizap import cifra, gmail
    cid = _conta(gente["alvo"], refresh=cifra.cifrar("1//real"))
    pedidos = []
    monkeypatch.setattr(gmail.httpx, "post", lambda url, **kw: pedidos.append(kw) or Resp(200, {"access_token": "at"}))
    conta = banco.um("SELECT id, endereco, refresh_token FROM email_conta WHERE id=%s", (cid,))
    assert gmail._token_de_acesso(conta) == "at"
    assert pedidos[0]["data"]["refresh_token"] == "1//real"
    banco.executar("DELETE FROM email_conta WHERE id=%s", (cid,))


def test_recusa_do_google_marca_reconectar_e_nao_some(monkeypatch, gente):
    from movizap import cifra, gmail
    cid = _conta(gente["alvo"], refresh=cifra.cifrar("1//revogado"))
    monkeypatch.setattr(gmail.httpx, "post", lambda url, **kw: Resp(400, {"error": "invalid_grant"}))
    conta = banco.um("SELECT id, endereco, refresh_token FROM email_conta WHERE id=%s", (cid,))
    with pytest.raises(gmail.GmailIndisponivel):
        gmail._token_de_acesso(conta)
    linha = banco.um("SELECT ativa, estado FROM email_conta WHERE id=%s", (cid,))
    assert linha["ativa"] is False and linha["estado"] == "reconectar"
    banco.executar("DELETE FROM email_conta WHERE id=%s", (cid,))


def test_conectar_caixa_grava_cifrado_com_via_e_escopos(monkeypatch, gente):
    from movizap import google_auth, gmail  # noqa: F401
    from jose import jwt
    import time
    estado = jwt.encode({"tipo": "movizap_caixa_state", "atendente_id": gente["alvo"],
                         "exp": int(time.time()) + 600}, settings.jwt_secret, algorithm=auth.ALGORITMO)
    corpo_id = base64.urlsafe_b64encode(json.dumps({"email": CAIXA2}).encode()).decode().rstrip("=")
    monkeypatch.setattr(google_auth.httpx, "post", lambda url, **kw: Resp(200, {
        "refresh_token": "1//novo", "id_token": f"a.{corpo_id}.b",
        "scope": "https://www.googleapis.com/auth/gmail.modify https://www.googleapis.com/auth/gmail.send"}))
    google_auth.conectar_caixa("codigo", estado)
    linha = banco.um("SELECT refresh_token, via, escopos, estado FROM email_conta "
                     "WHERE atendente_id=%s AND endereco=%s", (gente["alvo"], CAIXA2))
    assert linha["refresh_token"].startswith("enc1:")
    assert linha["via"] == "oauth" and linha["estado"] == "ok"
    assert "gmail.modify" in linha["escopos"]
    banco.executar("DELETE FROM email_conta WHERE endereco=%s", (CAIXA2,))


# ============================================================================
# E1 — pendurar caixa (D1: owner e admin; D2: só o domínio)
# ============================================================================
def test_quem_nao_e_owner_nem_admin_nao_pendura(cliente, gente):
    r = cliente.post("/api/email/contas/pendurar", headers=cab(f"{LOGIN}_com"),
                     json={"atendente_id": gente["alvo"], "endereco": CAIXA})
    assert r.status_code == 403


def test_fora_do_dominio_e_recusado(cliente, gente):
    r = cliente.post("/api/email/contas/pendurar", headers=cab(f"{LOGIN}_adm"),
                     json={"atendente_id": gente["alvo"], "endereco": "alguem@gmail.com"})
    assert r.status_code == 422


def test_admin_pendura_pela_delegacao_e_a_caixa_vira_aba_do_alvo(cliente, gente, monkeypatch):
    from movizap import gmail
    monkeypatch.setattr(gmail, "_token_delegado", lambda endereco, escopos=None: "tok")
    r = cliente.post("/api/email/contas/pendurar", headers=cab(f"{LOGIN}_adm"),
                     json={"atendente_id": gente["alvo"], "endereco": CAIXA})
    assert r.status_code == 200, r.text
    linha = banco.um("SELECT via, pendurada_por, ativa, refresh_token FROM email_conta "
                     "WHERE atendente_id=%s AND endereco=%s", (gente["alvo"], CAIXA))
    assert linha["via"] == "delegacao" and linha["pendurada_por"] == gente["admin"]
    assert linha["ativa"] is True and linha["refresh_token"] is None
    abas = cliente.get("/api/email/caixas", headers=cab(f"{LOGIN}_alvo")).json()
    assert CAIXA in [c["endereco"] for c in abas["caixas"]]
    aba = next(c for c in abas["caixas"] if c["endereco"] == CAIXA)
    assert aba["via"] == "delegacao" and aba["estado"] == "ok"


def test_delegacao_recusada_nao_pendura(cliente, gente, monkeypatch):
    from movizap import gmail

    def recusa(endereco, escopos=None):
        raise gmail.GmailIndisponivel("recusou")
    monkeypatch.setattr(gmail, "_token_delegado", recusa)
    r = cliente.post("/api/email/contas/pendurar", headers=cab(f"{LOGIN}_adm"),
                     json={"atendente_id": gente["alvo"], "endereco": CAIXA2})
    assert r.status_code == 422
    assert not banco.um("SELECT 1 AS x FROM email_conta WHERE endereco=%s", (CAIXA2,))


def test_caixa_recusada_aparece_para_reconectar(cliente, gente):
    cid = _conta(gente["alvo"], endereco=CAIXA2, refresh="enc1:x")
    banco.executar("UPDATE email_conta SET ativa=false, estado='reconectar' WHERE id=%s", (cid,))
    abas = cliente.get("/api/email/caixas", headers=cab(f"{LOGIN}_alvo")).json()
    assert CAIXA2 not in [c["endereco"] for c in abas["caixas"]]
    assert CAIXA2 in [c["endereco"] for c in abas["precisam_reconectar"]]
    banco.executar("DELETE FROM email_conta WHERE id=%s", (cid,))


def test_ficha_interna_mostra_as_contas_google_sem_token(cliente, gente):
    r = cliente.get(f"/api/atendentes/{gente['alvo']}/contas-google",
                    headers=cab(settings.admin_login))
    assert r.status_code == 200, r.text
    contas = r.json()["contas"]
    linha = next(c for c in contas if c["endereco"] == CAIXA)
    assert linha["via"] == "delegacao" and linha["pendurada_por_nome"]
    assert "refresh_token" not in linha
    assert "escopos_faltando" in linha


def test_despendurar_tira_a_aba(cliente, gente):
    cid = banco.um("SELECT id FROM email_conta WHERE atendente_id=%s AND endereco=%s",
                   (gente["alvo"], CAIXA))["id"]
    assert cliente.post(f"/api/email/contas/{cid}/despendurar",
                        headers=cab(f"{LOGIN}_com")).status_code == 403
    r = cliente.post(f"/api/email/contas/{cid}/despendurar", headers=cab(f"{LOGIN}_adm"))
    assert r.status_code == 200
    abas = cliente.get("/api/email/caixas", headers=cab(f"{LOGIN}_alvo")).json()
    assert CAIXA not in [c["endereco"] for c in abas["caixas"]]
    linha = banco.um("SELECT ativa, estado, removida_por FROM email_conta WHERE id=%s", (cid,))
    assert linha["ativa"] is False and linha["estado"] == "removida"
    assert linha["removida_por"] == gente["admin"]


# ============================================================================
# E3/E4 — recursos do Gmail (sem escopo novo)
# ============================================================================
@pytest.fixture()
def minha_caixa(gente):
    cid = _conta(gente["comum"], endereco=CAIXA, refresh="1//t",
                 escopos="https://www.googleapis.com/auth/gmail.modify https://www.googleapis.com/auth/gmail.send")
    yield cid
    banco.executar("DELETE FROM email_envio_agendado WHERE conta_id=%s", (cid,))
    banco.executar("DELETE FROM email_mensagem WHERE conta_id=%s", (cid,))
    banco.executar("DELETE FROM email_marcador WHERE conta_id=%s", (cid,))
    banco.executar("DELETE FROM email_conta WHERE id=%s", (cid,))


@pytest.fixture()
def google(monkeypatch):
    """O Google inteiro na borda: token e API."""
    from movizap import gmail, gmail_extra
    chamadas = []
    respostas = {}
    monkeypatch.setattr(gmail.httpx, "post", lambda url, **kw: Resp(200, {"access_token": "at"}))

    def req(metodo, url, **kw):
        chamadas.append({"metodo": metodo, "url": url, **kw})
        for chave, resp in respostas.items():
            if chave in url and (resp[0] is None or resp[0] == metodo):
                return Resp(resp[1], resp[2])
        return Resp(200, {})
    monkeypatch.setattr(gmail_extra.httpx, "request", req)
    return {"chamadas": chamadas, "respostas": respostas}


def test_busca_passa_os_operadores_do_gmail(cliente, minha_caixa, google):
    banco.executar("INSERT INTO email_mensagem (conta_id, id_externo, thread_externa, remetente, assunto, lida) "
                   "VALUES (%s, 'g1', 't1', 'a@x.com', 'Local', true)", (minha_caixa,))
    google["respostas"]["/messages?"] = (None, 200, {"messages": [{"id": "g1"}, {"id": "g2"}],
                                                     "nextPageToken": "p2"})
    google["respostas"]["/messages/g2"] = (None, 200, {"id": "g2", "snippet": "oi", "payload": {"headers": [
        {"name": "From", "value": "b@y.com"}, {"name": "Subject", "value": "Remota"}]}})
    r = cliente.get(f"/api/email/busca-gmail?conta_id={minha_caixa}&q=from:a@x.com has:attachment",
                    headers=cab(f"{LOGIN}_com"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert "from%3Aa%40x.com" in google["chamadas"][0]["url"] or google["chamadas"][0].get("params", {}).get("q") == "from:a@x.com has:attachment"
    assert [m["assunto"] for m in d["mensagens"]] == ["Local"]
    assert d["fora_do_espelho"][0]["assunto"] == "Remota"
    assert d["proxima"] == "p2"


def test_criar_e_aplicar_marcador(cliente, minha_caixa, google, monkeypatch):
    from movizap import gmail
    mid = banco.um("INSERT INTO email_mensagem (conta_id, id_externo, thread_externa, assunto, lida) "
                   "VALUES (%s, 'g9', 't9', 'x', true) RETURNING id", (minha_caixa,))["id"]
    google["respostas"]["/labels"] = ("POST", 200, {"id": "Label_77", "name": "Clientes VIP"})
    r = cliente.post("/api/email/marcadores", headers=cab(f"{LOGIN}_com"),
                     json={"conta_id": minha_caixa, "nome": "Clientes VIP"})
    assert r.status_code == 200, r.text
    assert banco.um("SELECT nome FROM email_marcador WHERE conta_id=%s AND id_externo='Label_77'",
                    (minha_caixa,))["nome"] == "Clientes VIP"
    tocou = []
    monkeypatch.setattr(gmail, "_modificar_no_gmail", lambda linha, poe, tira, o_que: tocou.append((poe, tira)))
    r = cliente.post(f"/api/email/mensagens/{mid}/marcadores", headers=cab(f"{LOGIN}_com"),
                     json={"poe": ["Label_77"], "tira": []})
    assert r.status_code == 200, r.text
    assert tocou == [(["Label_77"], [])]


def test_rascunho_sincroniza_com_o_gmail(cliente, minha_caixa, google):
    google["respostas"]["/drafts"] = ("POST", 200, {"id": "r1", "message": {"id": "m1"}})
    r = cliente.post("/api/email/rascunhos", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Rascunho", "corpo": "oi",
        "html": "<b>oi</b><script>alert(1)</script>"})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == "r1"
    enviado = next(c for c in google["chamadas"] if c["metodo"] == "POST" and c["url"].endswith("/drafts"))
    bruto = base64.urlsafe_b64decode(enviado["json"]["message"]["raw"]).decode(errors="replace")
    assert "Rascunho" in bruto and "<script" not in bruto
    google["respostas"]["/drafts?"] = ("GET", 200, {"drafts": [{"id": "r1", "message": {"id": "m1"}}]})
    google["respostas"]["/drafts/r1"] = ("GET", 200, {"id": "r1", "message": {"id": "m1", "payload": {"headers": [
        {"name": "To", "value": "c@d.com"}, {"name": "Subject", "value": "Rascunho"}]}}})
    lista = cliente.get(f"/api/email/rascunhos?conta_id={minha_caixa}", headers=cab(f"{LOGIN}_com")).json()
    assert lista["rascunhos"][0]["assunto"] == "Rascunho"
    assert cliente.delete(f"/api/email/rascunhos/r1?conta_id={minha_caixa}",
                          headers=cab(f"{LOGIN}_com")).status_code == 200
    assert any(c["metodo"] == "DELETE" and c["url"].endswith("/drafts/r1") for c in google["chamadas"])


def test_html_seguro_tira_script_e_evento():
    from movizap import email_html
    limpo = email_html.seguro('<p onclick="x()">a</p><script>y()</script><a href="javascript:z()">l</a>'
                              '<img src="cid:abc"><b>ok</b>')
    assert "script" not in limpo and "onclick" not in limpo and "javascript:" not in limpo
    assert "<b>ok</b>" in limpo and 'src="cid:abc"' in limpo


def test_imagem_inline_vai_como_parte_relacionada(tmp_path, monkeypatch):
    from movizap import enviar
    monkeypatch.setattr(enviar, "PASTA_ANEXOS", tmp_path)
    ident = enviar.guardar_anexo("foto.png", b"\x89PNG\r\n\x1a\nfalso")["id"]
    msg = enviar.montar({"endereco": CAIXA}, para="c@d.com", assunto="Com imagem", corpo="veja",
                        html='<p>veja</p><img src="cid:img1">', inline=[{"id": ident, "cid": "img1"}])
    bruto = msg.as_string()
    assert "Content-ID: <img1>" in bruto
    assert 'src="cid:img1"' in bruto


def test_paginacao_sem_teto(cliente, minha_caixa):
    for i in range(5):
        banco.executar("INSERT INTO email_mensagem (conta_id, id_externo, thread_externa, assunto, lida, arquivada, enviado_em) "
                       "VALUES (%s, %s, %s, %s, true, false, now() - (%s || ' minutes')::interval)",
                       (minha_caixa, f"p{i}", f"pt{i}", f"M{i}", str(i)))
    # sem rótulo INBOX a mensagem cai em "Arquivadas" (o filtro da Entrada exige INBOX)
    p1 = cliente.get(f"/api/email/mensagens?conta_id={minha_caixa}&caixa=arquivadas&limite=2", headers=cab(f"{LOGIN}_com")).json()
    p2 = cliente.get(f"/api/email/mensagens?conta_id={minha_caixa}&caixa=arquivadas&limite=2&deslocamento=2",
                     headers=cab(f"{LOGIN}_com")).json()
    assert [m["assunto"] for m in p1["mensagens"]] == ["M0", "M1"]
    assert [m["assunto"] for m in p2["mensagens"]] == ["M2", "M3"]


# ============================================================================
# D3 — os escopos novos (autocompletar, filtros, férias)
# ============================================================================
def test_autocompletar_sem_escopo_usa_so_o_que_ja_temos(cliente, minha_caixa, google):
    banco.executar("INSERT INTO email_mensagem (conta_id, id_externo, thread_externa, remetente, remetente_nome, assunto, lida) "
                   "VALUES (%s, 'ac1', 'act1', 'fulano.zz@exemplo.com', 'Fulano ZZ', 'x', true)", (minha_caixa,))
    r = cliente.get(f"/api/email/contatos?conta_id={minha_caixa}&q=fulano.zz", headers=cab(f"{LOGIN}_com"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert "fulano.zz@exemplo.com" in [c["email"] for c in d["contatos"]]
    assert d["reconectar_para_mais"] is True
    assert not any("people.googleapis" in c["url"] for c in google["chamadas"])


def test_filtros_e_ferias_sem_escopo_pedem_reconectar(cliente, minha_caixa, google):
    assert cliente.get(f"/api/email/filtros?conta_id={minha_caixa}", headers=cab(f"{LOGIN}_com")).status_code == 409
    assert cliente.get(f"/api/email/ferias?conta_id={minha_caixa}", headers=cab(f"{LOGIN}_com")).status_code == 409
    assert google["chamadas"] == []


def test_com_escopo_filtros_ferias_e_contatos_do_google(cliente, gente, google):
    from movizap import gmail_extra
    cid = _conta(gente["comum"], endereco=CAIXA2, refresh="1//t",
                 escopos=" ".join(["https://www.googleapis.com/auth/gmail.modify"] + list(gmail_extra.ESCOPOS_NOVOS)))
    try:
        google["respostas"]["/settings/filters"] = ("GET", 200, {"filter": [{"id": "f1", "criteria": {"from": "a@b.com"},
                                                                            "action": {"addLabelIds": ["STARRED"]}}]})
        d = cliente.get(f"/api/email/filtros?conta_id={cid}", headers=cab(f"{LOGIN}_com")).json()
        assert d["filtros"][0]["id"] == "f1"
        google["respostas"]["/settings/vacation"] = ("PUT", 200, {"enableAutoReply": True, "responseSubject": "Férias"})
        r = cliente.put(f"/api/email/ferias?conta_id={cid}", headers=cab(f"{LOGIN}_com"),
                        json={"ligada": True, "assunto": "Férias", "mensagem": "Volto dia 5"})
        assert r.status_code == 200, r.text
        put = next(c for c in google["chamadas"] if c["metodo"] == "PUT")
        assert put["json"]["enableAutoReply"] is True and put["json"]["responseSubject"] == "Férias"
        google["respostas"]["people.googleapis.com"] = ("GET", 200, {"results": [{"person": {
            "emailAddresses": [{"value": "contato.google@exemplo.com"}], "names": [{"displayName": "Contato G"}]}}]})
        c = cliente.get(f"/api/email/contatos?conta_id={cid}&q=contato", headers=cab(f"{LOGIN}_com")).json()
        assert "contato.google@exemplo.com" in [x["email"] for x in c["contatos"]]
        assert c["reconectar_para_mais"] is False
    finally:
        banco.executar("DELETE FROM email_conta WHERE id=%s", (cid,))


def test_escopo_da_caixa_pede_os_novos_na_proxima_conexao():
    from movizap import google_auth, gmail_extra
    for e in gmail_extra.ESCOPOS_NOVOS:
        assert e in google_auth.ESCOPO_CAIXA


def test_delegacao_nao_pede_escopo_novo_no_token_de_sempre():
    """🚨 Pedir escopo não autorizado no Admin Console derruba a delegação
    INTEIRA (unauthorized_client). Os novos só vão no pedido do recurso."""
    from movizap import gmail, gmail_extra
    for e in gmail_extra.ESCOPOS_NOVOS:
        assert e not in gmail.ESCOPOS_SA


# ============================================================================
# E5 — desfazer envio (10 s) e agendar envio. Nada sai de verdade: o Gmail é
# duplo na borda (`enviar.httpx.post` e o token em `gmail.httpx.post`).
# ============================================================================
@pytest.fixture()
def envio_falso(monkeypatch):
    from movizap import enviar, gmail, email_agendado
    enviados = []
    # ⚠️ `enviar.httpx` e `gmail.httpx` são o MESMO módulo: um duplo só, que
    # responde pela URL (a troca do token e o envio).
    def post(url, **kw):
        if url == gmail.TROCAR:
            return Resp(200, {"access_token": "at"})
        enviados.append(kw.get("json"))
        return Resp(200, {"id": "env1", "threadId": "t"})
    monkeypatch.setattr(enviar.httpx, "post", post)
    # o timer não roda no teste: o despacho é chamado à mão
    monkeypatch.setattr(email_agendado, "armar_timer", lambda *a, **k: None)
    return enviados


def test_desfazer_poe_na_fila_e_cancelar_impede_a_saida(cliente, minha_caixa, envio_falso):
    from movizap import email_agendado
    r = cliente.post("/api/email/enviar", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Desfazível", "corpo": "x", "desfazer": True})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["tipo"] == "desfazer" and envio_falso == []
    assert cliente.post(f"/api/email/agendados/{d['agendado_id']}/cancelar",
                        headers=cab(f"{LOGIN}_com")).status_code == 200
    banco.executar("UPDATE email_envio_agendado SET enviar_em = now() - interval '1 minute' WHERE id=%s",
                   (d["agendado_id"],))
    assert email_agendado.despachar(d["agendado_id"])["ok"] is False
    assert envio_falso == []
    banco.executar("DELETE FROM email_envio_agendado WHERE conta_id=%s", (minha_caixa,))


def test_despacho_manda_uma_vez_so(cliente, minha_caixa, envio_falso):
    from movizap import email_agendado
    d = cliente.post("/api/email/enviar", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Sai uma vez", "corpo": "x", "desfazer": True}).json()
    banco.executar("UPDATE email_envio_agendado SET enviar_em = now() - interval '1 second' WHERE id=%s",
                   (d["agendado_id"],))
    primeiro = email_agendado.despachar(d["agendado_id"])
    assert primeiro["ok"] is True, primeiro
    assert email_agendado.despachar(d["agendado_id"])["ok"] is False      # timer e cron disputando
    assert len(envio_falso) == 1
    assert cliente.post(f"/api/email/agendados/{d['agendado_id']}/cancelar",
                        headers=cab(f"{LOGIN}_com")).status_code == 409
    linha = banco.um("SELECT estado, id_externo FROM email_envio_agendado WHERE id=%s", (d["agendado_id"],))
    assert linha["estado"] == "enviado" and linha["id_externo"] == "env1"
    banco.executar("DELETE FROM email_envio_agendado WHERE conta_id=%s", (minha_caixa,))


def test_agendar_recusa_passado_lista_e_edita(cliente, minha_caixa, envio_falso):
    from datetime import datetime, timedelta, timezone
    passado = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    r = cliente.post("/api/email/enviar", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Velho", "corpo": "x", "agendar_para": passado})
    assert r.status_code == 422
    futuro = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    d = cliente.post("/api/email/enviar", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Amanhã", "corpo": "x", "agendar_para": futuro}).json()
    assert d["tipo"] == "agendado"
    lista = cliente.get(f"/api/email/agendados?conta_id={minha_caixa}", headers=cab(f"{LOGIN}_com")).json()
    assert [a["assunto"] for a in lista["agendados"]] == ["Amanhã"]
    assert lista["desfazer_s"] == 10
    r = cliente.put(f"/api/email/agendados/{d['agendado_id']}", headers=cab(f"{LOGIN}_com"),
                    json={"assunto": "Amanhã cedo", "para": "c@d.com", "corpo": "x"})
    assert r.status_code == 200, r.text
    lista = cliente.get(f"/api/email/agendados?conta_id={minha_caixa}", headers=cab(f"{LOGIN}_com")).json()
    assert lista["agendados"][0]["assunto"] == "Amanhã cedo"
    assert envio_falso == []
    banco.executar("DELETE FROM email_envio_agendado WHERE conta_id=%s", (minha_caixa,))


def test_falha_do_gmail_fica_escrita_na_linha(cliente, minha_caixa, monkeypatch):
    from movizap import enviar, gmail, email_agendado
    monkeypatch.setattr(enviar.httpx, "post", lambda url, **kw: Resp(200, {"access_token": "at"})
                        if url == gmail.TROCAR else Resp(500, {}))
    monkeypatch.setattr(email_agendado, "armar_timer", lambda *a, **k: None)
    d = cliente.post("/api/email/enviar", headers=cab(f"{LOGIN}_com"), json={
        "conta_id": minha_caixa, "para": "c@d.com", "assunto": "Vai falhar", "corpo": "x", "desfazer": True}).json()
    banco.executar("UPDATE email_envio_agendado SET enviar_em = now() - interval '1 second' WHERE id=%s",
                   (d["agendado_id"],))
    assert email_agendado.despachar_vencidos()["enviados"] == 0
    linha = banco.um("SELECT estado, motivo FROM email_envio_agendado WHERE id=%s", (d["agendado_id"],))
    assert linha["estado"] == "falhou" and "500" in linha["motivo"]
    banco.executar("DELETE FROM email_envio_agendado WHERE conta_id=%s", (minha_caixa,))
