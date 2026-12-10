"""O Início pessoal (09/12/2026): recado "como você está hoje?", resumos só do
atendente e o canal Atendimento.

🔵 Dele: *"ali um atalho para ajuste do status uma mensagem de 'como se sente
hoje?' igual tem no whatsapp e tinha no MSN - mesma regra do whatsapp ... os
resumos de conversa devem ser do atendente apenas e informar se o canal
Atendimento está logado ou deslogado - em caso de deslogado informar 'Acione
iago'"*.

🚨 Escrito ANTES do código (M17.1). Pessoas de sentinela, apagadas antes e
depois (a suíte escreve no banco de PRODUÇÃO).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, chat, inicio, main, recado  # noqa: E402

LOGIN = "teste_recado_0912"


def limpar():
    banco.abrir()
    ids = [r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE login LIKE %s", (LOGIN + "%",))]
    if len(ids) == 2:
        banco.executar("DELETE FROM chat_sala WHERE par = %s", (chat._chave_do_par(*ids),))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


@pytest.fixture()
def duas():
    limpar()
    ids = [banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
        (f"Teste Recado {i}", f"{LOGIN}_{i}", f"{LOGIN}_{i}@movisat.com.br"))["id"] for i in (1, 2)]
    yield ids
    limpar()


def cab(login):
    return {"Authorization": f"Bearer {auth.criar_token(login)}"}


# ------------------------------------------------------------------ o recado
def test_recado_tem_o_teto_do_whatsapp(duas):
    a, _ = duas
    with pytest.raises(recado.RecadoInvalido):
        recado.definir(a, "x" * 140, "24h")
    recado.definir(a, "x" * 139, "24h")
    assert len(recado.do_atendente(a)["texto"]) == 139


def test_validades_como_no_whatsapp(duas):
    a, _ = duas
    agora = datetime.now(timezone.utc)
    recado.definir(a, "Em reunião", "24h")
    ate = recado.do_atendente(a)["ate"]
    assert timedelta(hours=23) < ate - agora <= timedelta(hours=24, minutes=1)
    recado.definir(a, "De férias", "7d")
    assert recado.do_atendente(a)["ate"] - agora > timedelta(days=6)
    recado.definir(a, "Sempre aqui", "sempre")
    assert recado.do_atendente(a)["ate"] is None
    with pytest.raises(recado.RecadoInvalido):
        recado.definir(a, "x", "1 ano")


def test_o_padrao_e_ate_trocar_igual_whatsapp(duas):
    """🔵 09/12, decisão dele: *"até ela trocar, igual whatsapp"*."""
    a, _ = duas
    recado.definir(a, "Sem prazo")
    assert recado.do_atendente(a)["ate"] is None
    # ⚠️ A releitura fica DENTRO do `with`: ao sair, o app desliga e fecha o
    # pool do banco (o mesmo tropeço que o `teste_permissao_paineis` anota).
    with TestClient(main.app) as c:
        r = c.put("/api/eu/recado", headers=cab(LOGIN + "_1"), json={"texto": "Pela rota"})
        assert r.status_code == 200, r.text
        assert recado.do_atendente(a)["ate"] is None


def test_recado_vencido_some_e_vazio_apaga(duas):
    a, _ = duas
    recado.definir(a, "Velho", "24h")
    banco.executar("UPDATE atendente SET recado_ate = now() - interval '1 minute' WHERE id = %s", (a,))
    assert recado.do_atendente(a) is None
    assert recado.de_varios([a]) == {}
    recado.definir(a, "Novo", "sempre")
    recado.definir(a, "   ", "sempre")
    assert recado.do_atendente(a) is None


def test_o_colega_ve_o_recado_na_lista_e_nos_membros_do_chat(duas):
    a, b = duas
    recado.definir(b, "Almoçando, volto 13h", "24h")
    chat.abrir_direta(a, b)
    sala = [s for s in chat.salas(a) if s.get("com_id") == b][0]
    assert sala["com_recado"] == "Almoçando, volto 13h"
    membros = {m["atendente_id"]: m for m in chat.membros(sala["id"], a)}
    assert membros[b]["recado"] == "Almoçando, volto 13h"


def test_a_rota_grava_o_proprio_recado_e_o_inicio_devolve(duas):
    a, _ = duas
    with TestClient(main.app) as c:
        r = c.put("/api/eu/recado", headers=cab(LOGIN + "_1"),
                  json={"texto": "Focada no Financeiro", "validade": "7d"})
        assert r.status_code == 200, r.text
        longo = c.put("/api/eu/recado", headers=cab(LOGIN + "_1"),
                      json={"texto": "x" * 140, "validade": "24h"})
        assert longo.status_code == 422
        ini = c.get("/api/inicio", headers=cab(LOGIN + "_1"))
    assert ini.status_code == 200
    assert ini.json()["eu"]["recado"]["texto"] == "Focada no Financeiro"


# ----------------------------------------------------- os resumos e o canal
def test_os_resumos_sao_so_do_atendente_mesmo_para_o_owner(duas):
    a, _ = duas
    for owner in (False, True):
        r = inicio.resumo(a, owner=owner)
        assert "atencao" not in r, "resumo da casa inteira não entra mais"
        assert "equipe" not in r["desfecho"]
        chaves = {i["chave"] for i in r["meu_dia"]}
        assert {"minhas", "acompanho", "adiadas"} <= chaves
        # 📏 sentinela sem conversa nenhuma: tudo zero, embora a casa tenha conversa aberta
        assert all(i["valor"] == 0 for i in r["meu_dia"]), r["meu_dia"]


def test_o_canal_atendimento_aparece_para_todo_mundo(duas):
    a, _ = duas
    r = inicio.resumo(a, owner=False)
    canal = r["canal_atendimento"]
    assert canal["estado"] in {"conectado", "desconectado", "pareando", "aguardando_qr", None}
    assert isinstance(canal["conectado"], bool)
