"""Sair do grupo e figurinhas (09/12/2026). Decisões dele de hoje:
(6) "Sair do grupo": só owner e admin; confirmação dupla (a segunda pede o nome
    do grupo ou SAIR); evento na conversa com o autor; a conversa fica marcada
    e não aceita envio.
(11) Figurinhas: salvar a recebida na minha coleção e reenviar; o envio CONTA
    na trava de ritmo como qualquer envio; a coleção aceita um pacote "da casa".

Escrito ANTES do código (M17.1). Evolution é duplo na BORDA: nunca se sai de
grupo de verdade nem se envia figurinha. Os casos que precisam do banco PULAM
enquanto a migração 141 não estiver aplicada (a casa aplica à mão).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, conversas, evolution, main, trava_disparo  # noqa: E402
from movizap.config import settings  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

JID = "999999999999981@g.us"
FONE = "+5599955580081"
LOGIN = "teste_saida_grupo"
MARCA = "zz-fig-0912"


# ----------------------------------------------------------------- a borda
class TestBordaDaEvolution:
    def test_sair_do_grupo_e_DELETE_leaveGroup_com_o_jid_na_query(self, monkeypatch):
        visto = []
        monkeypatch.setattr(evolution, "_pedir",
                            lambda m, c, corpo=None, params=None: visto.append((m, c, corpo, params)) or {})
        evolution.sair_do_grupo("atendimento", JID)
        assert visto == [("DELETE", "/group/leaveGroup/atendimento", None, {"groupJid": JID})]

    def test_figurinha_e_POST_sendSticker_com_number_e_sticker(self, monkeypatch):
        visto = []

        def falso(m, c, corpo=None, params=None):
            visto.append((m, c, corpo))
            return {"key": {"id": "ABC"}, "status": "PENDING"}

        monkeypatch.setattr(evolution, "_pedir", falso)
        r = evolution.enviar_figurinha("atendimento", JID, "UklGRg==")
        assert visto[0][0] == "POST" and visto[0][1] == "/message/sendSticker/atendimento"
        assert visto[0][2]["sticker"] == "UklGRg==" and visto[0][2]["number"]
        assert r["id_externo"] == "ABC"


class TestConfirmacao:
    def test_nome_do_grupo_ou_SAIR(self):
        assert conversas.confirma_saida("Equipe Campinas", " equipe campinas ")
        assert conversas.confirma_saida("Equipe Campinas", "SAIR")
        assert conversas.confirma_saida("Equipe Campinas", "sair")
        assert not conversas.confirma_saida("Equipe Campinas", "")
        assert not conversas.confirma_saida("Equipe Campinas", "Equipe")
        assert not conversas.confirma_saida(None, "")


# ----------------------------------------------------------------- o banco

@pytest.fixture(scope="module", autouse=True)
def _pool_aberto_no_modulo():
    """O shutdown do TestClient fecha o pool no meio do teste; aqui ele fica aberto."""
    fechar_real = banco.fechar
    banco.fechar = lambda: None
    banco.abrir()
    yield
    banco.fechar = fechar_real


def _migracao_141():
    banco.abrir()
    return bool(banco.um(
        "SELECT 1 FROM information_schema.columns WHERE table_name='conversa' "
        "AND column_name='saimos_do_grupo_em'")) and bool(banco.um(
        "SELECT 1 FROM information_schema.tables WHERE table_name='figurinha'"))


def limpar():
    banco.abrir()
    if banco.um("SELECT 1 FROM information_schema.tables WHERE table_name='figurinha'"):
        banco.executar("DELETE FROM figurinha WHERE midia_id IN (SELECT id FROM midia WHERE caminho LIKE %s)",
                       (f"/tmp/{MARCA}%",))
    banco.executar("DELETE FROM mensagem WHERE conversa_id IN (SELECT id FROM conversa "
                   "WHERE grupo_jid = %s OR telefone_e164 = %s)", (JID, FONE))
    banco.executar("DELETE FROM midia WHERE caminho LIKE %s", (f"/tmp/{MARCA}%",))
    banco.executar("DELETE FROM conversa WHERE grupo_jid = %s OR telefone_e164 = %s", (JID, FONE))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


precisa_141 = pytest.mark.skipif(not ENV.exists() or not _migracao_141(),
                                 reason="migração 141 ainda não aplicada (a casa aplica à mão)")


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
                                           grupo_nome="Zz Grupo da Saida")


def owner():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@precisa_141
class TestSairDoGrupo:
    def test_atendimento_nao_ve_nem_sai(self, canal, monkeypatch):
        cid = _grupo(canal)
        banco.executar("INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
                       "VALUES ('Teste Saida', %s, %s, 'x', 'atendimento', true)", (LOGIN, LOGIN + "@movisat.com.br"))
        chamou = []
        monkeypatch.setattr(evolution, "sair_do_grupo", lambda i, j: chamou.append(j))
        with TestClient(main.app) as c:
            r = c.post(f"/api/conversas/{cid}/sair-do-grupo", json={"confirmacao": "SAIR"},
                       headers={"Authorization": f"Bearer {auth.criar_token(LOGIN)}"})
        assert r.status_code == 403
        assert chamou == []

    def test_confirmacao_errada_nao_sai(self, canal, monkeypatch):
        cid = _grupo(canal)
        chamou = []
        monkeypatch.setattr(evolution, "sair_do_grupo", lambda i, j: chamou.append(j))
        with TestClient(main.app) as c:
            r = c.post(f"/api/conversas/{cid}/sair-do-grupo", json={"confirmacao": "talvez"}, headers=owner())
        assert r.status_code == 422
        assert chamou == []

    def test_sai_marca_registra_e_trava_o_envio(self, canal, monkeypatch):
        cid = _grupo(canal)
        chamou = []
        monkeypatch.setattr(evolution, "sair_do_grupo", lambda i, j: chamou.append(j) or {})
        monkeypatch.setattr(evolution, "enviar_texto", lambda *a, **k: pytest.fail("enviou depois de sair"))
        with TestClient(main.app) as c:
            r = c.post(f"/api/conversas/{cid}/sair-do-grupo",
                       json={"confirmacao": "zz grupo da saida"}, headers=owner())
            assert r.status_code == 200, r.text
            assert chamou == [JID]
            linha = banco.um("SELECT saimos_do_grupo_em, saimos_do_grupo_por FROM conversa WHERE id = %s", (cid,))
            assert linha["saimos_do_grupo_em"] is not None
            ev = banco.um("SELECT evento, conteudo FROM mensagem WHERE conversa_id = %s AND evento = 'saiu' "
                          "ORDER BY id DESC LIMIT 1", (cid,))
            assert ev and "saiu do grupo" in ev["conteudo"]
            assert conversas.saimos_do_grupo(cid) is True
            with pytest.raises(Exception) as e:
                main._recusa_se_bloqueada(cid)
            assert getattr(e.value, "status_code", None) == 409
            r2 = c.get(f"/api/conversas/{cid}/participantes-grupo", headers=owner())
            assert r2.json().get("saimos_em")


@precisa_141
class TestFigurinhas:
    def _recebida(self, cid):
        mid = banco.um("INSERT INTO midia (conversa_id, mime, tamanho, caminho, nome_original, hash) "
                       "VALUES (%s, 'image/webp', 4, %s, 'f.webp', %s) RETURNING id",
                       (cid, f"/tmp/{MARCA}.webp", MARCA))["id"]
        Path(f"/tmp/{MARCA}.webp").write_bytes(b"RIFF")
        msg = banco.um("INSERT INTO mensagem (conversa_id, direcao, autor, tipo, midia_id, criada_em) "
                       "VALUES (%s, 'entrada', 'cliente', 'figurinha', %s, now()) RETURNING id", (cid, mid))["id"]
        return mid, msg

    def test_salvar_listar_e_nao_duplicar(self, canal):
        cid = _grupo(canal)
        mid, msg = self._recebida(cid)
        with TestClient(main.app) as c:
            r1 = c.post("/api/figurinhas", json={"mensagem_id": msg}, headers=owner())
            r2 = c.post("/api/figurinhas", json={"mensagem_id": msg}, headers=owner())
            assert r1.status_code == 200 and r2.status_code == 200
            lista = c.get("/api/figurinhas", headers=owner()).json()["figurinhas"]
        minhas = [f for f in lista if f["midia_id"] == mid]
        assert len(minhas) == 1 and minhas[0]["da_casa"] is False

    def test_so_figurinha_recebida_se_salva(self, canal):
        cid = _grupo(canal)
        txt = banco.um("INSERT INTO mensagem (conversa_id, direcao, autor, tipo, conteudo, criada_em) "
                       "VALUES (%s, 'entrada', 'cliente', 'texto', 'oi', now()) RETURNING id", (cid,))["id"]
        with TestClient(main.app) as c:
            r = c.post("/api/figurinhas", json={"mensagem_id": txt}, headers=owner())
        assert r.status_code == 422

    def test_enviar_passa_pela_trava_e_grava_o_balao(self, canal, monkeypatch):
        with banco.cursor() as cur:
            cid = conversas.garantir_conversa(cur, canal, FONE)
        mid, msg = self._recebida(cid)
        eu = banco.um("SELECT id FROM atendente WHERE login = %s", (settings.admin_login,))
        if not eu:
            pytest.skip("o owner não tem linha de atendente")
        banco.executar("UPDATE conversa SET atendente_id = %s, estado = 'humano' WHERE id = %s", (eu["id"], cid))
        conferidas = []
        monkeypatch.setattr(trava_disparo, "conferir",
                            lambda conversa_id, atendente_id, *a, **k: conferidas.append(conversa_id) or None)
        monkeypatch.setattr(evolution, "enviar_figurinha",
                            lambda inst, destino, b64: {"id_externo": f"{MARCA}-out", "status": "PENDING", "bruto": {}})
        with TestClient(main.app) as c:
            fid = c.post("/api/figurinhas", json={"mensagem_id": msg}, headers=owner()).json()["id"]
            r = c.post(f"/api/conversas/{cid}/figurinha", json={"figurinha_id": fid}, headers=owner())
        assert r.status_code == 200, r.text
        assert conferidas == [cid], "o envio de figurinha não passou pela trava de ritmo"
        saida = banco.um("SELECT tipo, direcao, midia_id FROM mensagem WHERE id_externo = %s", (f"{MARCA}-out",))
        assert saida == {"tipo": "figurinha", "direcao": "saida", "midia_id": mid}
