"""O Início na VARIANTE aprovada (09/12/2026): a lista única "Para fazer".

🔵 Dele, 09/12: *"mockup 'Início — variante: uma lista única de pendências'
aprovado"*. A lista junta: minhas conversas aguardando (Abrir), menções no
chat interno (Responder) e agendamentos de hoje (Ver).

🚨 Escrito ANTES do código (M17.1). Pessoas e conversa de sentinela, apagadas
antes e depois (a suíte escreve no banco de PRODUÇÃO). Agendamento NÃO se cria
aqui: a linha nova entraria na tela de todo mundo e no envio ao Harmonit; a
prova dos agendamentos compara VALOR com `agendamento.do_dia`, só leitura.
"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import agendamento, auth, banco, chat, inicio, main  # noqa: E402

LOGIN = "zz_teste_parafazer_0912"
FONE = "+5599933370000"
PREFIXO = "+559993337%"


def limpar():
    banco.abrir()
    ids = [r["id"] for r in banco.varios(
        "SELECT id FROM atendente WHERE login LIKE %s", (LOGIN + "%",))]
    if len(ids) == 2:
        banco.executar("DELETE FROM chat_sala WHERE par = %s", (chat._chave_do_par(*ids),))
    banco.executar(
        """DELETE FROM mensagem WHERE conversa_id IN
           (SELECT id FROM conversa WHERE telefone_e164 LIKE %s)""", (PREFIXO,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 LIKE %s", (PREFIXO,))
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
        (f"Teste ParaFazer {i}", f"{LOGIN}_{i}", f"{LOGIN}_{i}@exemplo.invalid"))["id"]
        for i in (1, 2)]
    yield ids
    limpar()


def _conversa(dono, ultima_direcao, estado="humano", adiada=None):
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    n = banco.um("SELECT count(*) AS n FROM conversa WHERE telefone_e164 LIKE %s",
                 (PREFIXO,))["n"]
    fone = FONE[:-2] + f"{n:02d}"
    cid = banco.um(
        """INSERT INTO conversa (canal_id, telefone_e164, estado, atendente_id,
                                 adiada_ate, nome_whatsapp)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (canal["id"], fone, estado, dono, adiada, f"Cliente {n}"))["id"]
    banco.executar(
        """INSERT INTO mensagem (conversa_id, id_externo, direcao, autor, tipo,
                                 conteudo, criada_em)
           VALUES (%s, %s, 'entrada', 'cliente', 'texto', 'primeira', now() - interval '10 minutes')""",
        (cid, fone + "a"))
    banco.executar(
        """INSERT INTO mensagem (conversa_id, id_externo, direcao, autor, tipo,
                                 conteudo, criada_em)
           VALUES (%s, %s, %s, %s, 'texto', %s, now() - interval '5 minutes')""",
        (cid, fone + "b", ultima_direcao,
         "cliente" if ultima_direcao == "entrada" else "atendente",
         "Consegue me mandar o boleto?" if ultima_direcao == "entrada" else "Já mando"))
    return cid


# ----------------------------------------------------------------- conversas
def test_minhas_conversas_aguardando_com_nome_e_trecho(duas):
    a, b = duas
    espera = _conversa(a, "entrada")
    respondida = _conversa(a, "saida")
    adiada = _conversa(a, "entrada", estado="adiada",
                       adiada=datetime(2099, 1, 1, tzinfo=ZoneInfo("UTC")))
    do_outro = _conversa(b, "entrada")
    lista = inicio.resumo(a)["para_fazer"]["conversas"]
    ids = [c["id"] for c in lista]
    assert espera in ids
    assert respondida not in ids, "última mensagem é nossa: não está esperando"
    assert adiada not in ids, "adiada que não venceu foi adiada de propósito"
    assert do_outro not in ids, "a lista é pessoal"
    item = next(c for c in lista if c["id"] == espera)
    assert item["titulo"].startswith("Cliente ")
    assert item["detalhe"] == "Consegue me mandar o boleto?"
    assert item["desde"] is not None


# ------------------------------------------------------------------ menções
def test_mencao_nao_lida_entra_e_some_ao_ler(duas):
    a, b = duas
    chat.abrir_direta(a, b)
    sala = [s for s in chat.salas(a) if s.get("com_id") == b][0]["id"]
    chat.escrever(sala, b, "@Teste pode confirmar a OS?", mencionados=[a])
    mencoes = inicio.resumo(a, ver_chat=True)["para_fazer"]["mencoes"]
    m = next(x for x in mencoes if x["sala_id"] == sala)
    assert m["autor"] == "Teste ParaFazer 2"
    assert m["detalhe"] == "@Teste pode confirmar a OS?"
    # quem escreveu não é chamado
    assert all(x["sala_id"] != sala
               for x in inicio.resumo(b, ver_chat=True)["para_fazer"]["mencoes"])
    chat.marcar_lido(sala, a)
    assert all(x["sala_id"] != sala
               for x in inicio.resumo(a, ver_chat=True)["para_fazer"]["mencoes"])


def test_sem_o_chat_interno_as_mencoes_nem_se_consultam(duas):
    a, b = duas
    chat.abrir_direta(a, b)
    sala = [s for s in chat.salas(a) if s.get("com_id") == b][0]["id"]
    chat.escrever(sala, b, "@Teste oi", mencionados=[a])
    assert inicio.resumo(a, ver_chat=False)["para_fazer"]["mencoes"] == []


# ------------------------------------------------------------- agendamentos
def test_agendamentos_de_hoje_batem_com_a_tela_de_agendamentos(duas):
    """Comparação por VALOR com `agendamento.do_dia` (só leitura)."""
    a, _ = duas
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    esperados = [x["id"] for x in agendamento.do_dia(hoje)
                 if x["estado"] != "cancelado" and not x.get("cancelado_em")]
    obtidos = [x["id"] for x in inicio.resumo(a, ver_agendamentos=True)["para_fazer"]["agendamentos"]]
    assert obtidos == esperados[:inicio.TETO_PARA_FAZER]
    assert inicio.resumo(a, ver_agendamentos=False)["para_fazer"]["agendamentos"] == []


# ---------------------------------------------------------------- permissão
def test_sem_valor_explicito_a_permissao_de_quem_pede_decide(duas):
    """O padrão é a MESMA regra das rotas: `telas.pode_acessar` do usuário que
    `auth.buscar_usuario` monta. Comparado por valor, para os dois códigos."""
    from movizap import telas
    a, _ = duas
    usuario = auth.buscar_usuario(LOGIN + "_1")
    assert usuario is not None
    for codigo in ("ATD_6.1", "ATD_7.1"):
        assert inicio._pode_abrir(a, False, codigo) is telas.pode_acessar(usuario, codigo)
        assert inicio._pode_abrir(a, True, codigo) is True
    assert inicio._pode_abrir(None, False, "ATD_7.1") is False
    if not telas.pode_acessar(usuario, "ATD_7.1"):
        assert inicio.resumo(a)["para_fazer"]["agendamentos"] == []


# --------------------------------------------------------------------- rota
def test_a_rota_entrega_a_lista_e_respeita_a_permissao(duas):
    a, b = duas
    _conversa(a, "entrada")
    with TestClient(main.app) as c:
        r = c.get("/api/inicio",
                  headers={"Authorization": f"Bearer {auth.criar_token(LOGIN + '_1')}"})
    assert r.status_code == 200, r.text
    pf = r.json()["para_fazer"]
    assert set(pf) == {"conversas", "mencoes", "agendamentos"}
    assert len(pf["conversas"]) == 1
