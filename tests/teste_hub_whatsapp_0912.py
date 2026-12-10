"""Hub de anexos e participantes do grupo, lado WhatsApp (09/12/2026).

🔵 Dele: *"verifique de ter acesso ao contato dos grupos e fichas de anexos no
whatsapp e interno também, o hub de anexos; também a partir dele, andar nas
mídias, por tipo, para esquerda e direita"*.

🚨 O `@lid`: medido em 09/12, `telefone.normalizar("138712345678901@lid")`
devolve `+138712345678901` -- um TELEFONE INVENTADO. Participante só com `@lid`
tem de sair "sem número", nunca com esse número.

Escrito ANTES do código (M17.1). Nada sai da máquina: o Evolution é duplo.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, conversas, evolution, main  # noqa: E402
from movizap.config import settings  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

JID = "999999999999990@g.us"
FONE_CONTATO = "+5599955570001"
FONE_DIRETA = "+5599955570002"
LID_SO = "138712345678901@lid"
MARCA = "zz-hub-0912"


def limpar():
    banco.abrir()   # o TestClient fecha o pool no shutdown do app
    banco.executar("DELETE FROM mensagem WHERE conversa_id IN (SELECT id FROM conversa "
                   "WHERE grupo_jid = %s OR telefone_e164 LIKE %s)", (JID, "+559995557%"))
    banco.executar("DELETE FROM midia WHERE caminho LIKE %s", (f"/tmp/{MARCA}%",))
    banco.executar("DELETE FROM conversa WHERE grupo_jid = %s OR telefone_e164 LIKE %s",
                   (JID, "+559995557%"))
    banco.executar("DELETE FROM contato_telefone WHERE e164 LIKE %s", ("+559995557%",))
    banco.executar("DELETE FROM contato WHERE nome = %s", ("Zz Cadastrado do hub",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    banco.abrir()
    limpar()


@pytest.fixture()
def canal():
    limpar()
    linha = banco.um("SELECT id FROM canal WHERE tipo = 'atendimento' AND ativo ORDER BY id LIMIT 1")
    if not linha:
        pytest.skip("sem canal de atendimento ativo")
    yield linha["id"]
    limpar()


def _grupo(canal_id):
    with banco.cursor() as cur:
        return conversas.garantir_conversa(cur, canal_id, None, grupo_jid=JID,
                                           grupo_nome="zz grupo do hub")


def _midia(conversa_id, mime, nome):
    return banco.um("INSERT INTO midia (conversa_id, mime, tamanho, caminho, nome_original) "
                    "VALUES (%s, %s, 10, %s, %s) RETURNING id",
                    (conversa_id, mime, f"/tmp/{MARCA}-{nome}", nome))["id"]


def _msg(conversa_id, tipo, midia_id, minuto, direcao="entrada", autor="cliente", apagada=False):
    banco.executar(
        "INSERT INTO mensagem (conversa_id, direcao, autor, tipo, midia_id, conteudo, criada_em, "
        "recebida_em, apagada_em) VALUES (%s, %s, %s, %s, %s, %s, now(), "
        "now() - make_interval(mins => %s), CASE WHEN %s THEN now() END)",
        (conversa_id, direcao, autor, tipo, midia_id, f"legenda {tipo}", 100 - minuto, apagada))


class TestAnexos:
    def test_lista_por_tipo_em_ordem_e_sem_apagada(self, canal):
        cid = _grupo(canal)
        _msg(cid, "imagem", _midia(cid, "image/jpeg", "a.jpg"), 1)
        _msg(cid, "documento", _midia(cid, "image/png", "print.png"), 2)   # doc que é imagem
        _msg(cid, "audio", _midia(cid, "audio/ogg", "v.ogg"), 3)
        _msg(cid, "figurinha", _midia(cid, "image/webp", "f.webp"), 4)
        _msg(cid, "documento", _midia(cid, "application/pdf", "nf.pdf"), 5)
        _msg(cid, "video", _midia(cid, "video/mp4", "c.mp4"), 6)
        _msg(cid, "imagem", _midia(cid, "image/jpeg", "apagada.jpg"), 7, apagada=True)
        _msg(cid, "texto", None, 8)
        a = conversas.anexos_da_conversa(cid)
        assert [x["tipo"] for x in a] == ["imagem", "imagem", "audio", "figurinha", "documento", "video"]
        assert a[1]["nome"] == "print.png"
        assert all(x["midia_id"] for x in a)
        assert "apagada.jpg" not in [x["nome"] for x in a]

    def test_a_rota_devolve_os_anexos(self, canal):
        cid = _grupo(canal)
        _msg(cid, "imagem", _midia(cid, "image/jpeg", "r.jpg"), 1)
        with TestClient(main.app) as c:
            r = c.get(f"/api/conversas/{cid}/anexos",
                      headers={"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"})
        assert r.status_code == 200, r.text
        assert [x["nome"] for x in r.json()["anexos"]] == ["r.jpg"]


class TestParticipantes:
    def _evolution(self, monkeypatch):
        monkeypatch.setattr(evolution, "participantes_do_grupo", lambda i, j: [
            {"lid": "1@lid", "jid": FONE_CONTATO.lstrip("+") + "@s.whatsapp.net", "nome": "Perfil A", "admin": True},
            {"lid": "2@lid", "jid": FONE_DIRETA.lstrip("+") + "@s.whatsapp.net", "nome": "Perfil B", "admin": False},
            {"lid": LID_SO, "jid": LID_SO, "nome": None, "admin": False},
        ])

    def test_contato_conversa_e_lid_sem_numero(self, canal, monkeypatch):
        cid = _grupo(canal)
        ct = banco.um("INSERT INTO contato (nome, origem) VALUES ('Zz Cadastrado do hub', 'movizap') "
                      "RETURNING id")["id"]
        banco.executar("INSERT INTO contato_telefone (contato_id, e164, bruto) VALUES (%s, %s, %s)",
                       (ct, FONE_CONTATO, FONE_CONTATO))
        with banco.cursor() as cur:
            direta = conversas.garantir_conversa(cur, canal, FONE_DIRETA)
        self._evolution(monkeypatch)
        p = {x["telefone"] or x["nome"]: x for x in conversas.participantes_com_contato(cid)}
        a = p[FONE_CONTATO]
        assert a["contato_id"] == ct and a["nome"] == "Zz Cadastrado do hub" and a["admin"] is True
        b = p[FONE_DIRETA]
        assert b["conversa_id"] == direta and b["contato_id"] is None
        so_lid = [x for x in p.values() if x["sem_numero"]]
        assert len(so_lid) == 1
        assert so_lid[0]["telefone"] is None
        assert "138712345678901" not in so_lid[0]["nome"] and "@lid" not in so_lid[0]["nome"]

    def test_a_lista_do_arroba_nao_inventa_telefone_do_lid(self, canal, monkeypatch):
        cid = _grupo(canal)
        self._evolution(monkeypatch)
        nomes = [x["nome"] for x in conversas.quem_da_para_chamar(cid)]
        assert not [n for n in nomes if "138712345678901" in n]

    def test_a_rota_de_participantes(self, canal, monkeypatch):
        cid = _grupo(canal)
        self._evolution(monkeypatch)
        with TestClient(main.app) as c:
            r = c.get(f"/api/conversas/{cid}/participantes-grupo",
                      headers={"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"})
        assert r.status_code == 200, r.text
        assert len(r.json()["participantes"]) == 3
