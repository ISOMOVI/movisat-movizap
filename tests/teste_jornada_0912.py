"""Jornada (09/12): "Iniciar turno" e "Pausa".

🔵 Dele, 09/12 (pergunta 5 de `Desktop\\propostas_091226.md`): *"isso assim como
botão de pausa que impede novas conversas também e muda o status para Ausente"*.

- sem turno iniciado hoje, a pessoa não recebe conversa pela FILA;
- em pausa (manual), não recebe NOVAS conversas e o estado vira `ausente`;
- "Voltar" devolve ao disponível e à fila;
- a pausa passa do limite → só AVISO (nada muda sozinho);
- 🆕 10/12, dele: o 1º login do dia inicia o turno (o play deixa de ser
  obrigatório para começar; segue sendo a volta da pausa).

🚨 Escrito ANTES do código (M17.1). A trava da fila é testada com os conjuntos
passados à mão (vale antes da migração 142); o resto pula sem a 142.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, distribuicao, main, operacao  # noqa: E402
from movizap.config import settings  # noqa: E402

LOGIN = "zz_jornada_0912_"
_seq = [0]


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()


def pessoa():
    _seq[0] += 1
    a = operacao.criar_atendente(f"Zz Jornada {_seq[0]}", f"{LOGIN}{_seq[0]}",
                                 f"{LOGIN}{_seq[0]}@teste.invalid")
    banco.executar("UPDATE atendente SET estado = 'disponivel', logou_em = now() "
                   "WHERE id = %s", (a["id"],))
    return a["id"]


def tem_migracao():
    from movizap import jornada
    return jornada.disponivel()


# ---------------------------------------------------------------- a trava da fila
def test_sem_turno_iniciado_nao_recebe_da_fila():
    a = pessoa()
    ok, motivo = distribuicao._pode_receber_da_fila(a, {a}, iniciados=set(), pausados=set())
    assert not ok and "turno" in motivo


def test_em_pausa_nao_recebe_da_fila():
    a = pessoa()
    ok, motivo = distribuicao._pode_receber_da_fila(a, {a}, iniciados={a}, pausados={a})
    assert not ok and "pausa" in motivo


def test_turno_iniciado_e_sem_pausa_recebe():
    a = pessoa()
    assert distribuicao._pode_receber_da_fila(a, {a}, iniciados={a}, pausados=set()) == (True, "")


def test_o_que_ja_barrava_continua_barrando():
    a = pessoa()
    banco.executar("UPDATE atendente SET estado = 'offline' WHERE id = %s", (a,))
    ok, _ = distribuicao._pode_receber_da_fila(a, {a}, iniciados={a}, pausados=set())
    assert not ok
    b = pessoa()
    ok, motivo = distribuicao._pode_receber_da_fila(b, set(), iniciados={b}, pausados=set())
    assert not ok and "logou" in motivo


# ---------------------------------------------------------------- com a migração 142
def test_iniciar_pausar_voltar():
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada
    a = pessoa()
    assert a not in jornada.turno_iniciado_hoje([a])
    jornada.iniciar_turno(a)
    assert a in jornada.turno_iniciado_hoje([a])
    assert distribuicao._pode_receber_da_fila(a, {a})[0]

    jornada.pausar(a)
    linha = banco.um("SELECT estado, estado_automatico, pausa_desde FROM atendente WHERE id = %s", (a,))
    assert linha["estado"] == "ausente" and linha["estado_automatico"] is False
    assert linha["pausa_desde"] is not None
    assert a in jornada.em_pausa([a])
    assert not distribuicao._pode_receber_da_fila(a, {a})[0]

    jornada.voltar(a)
    linha = banco.um("SELECT estado, pausa_desde FROM atendente WHERE id = %s", (a,))
    assert linha["estado"] == "disponivel" and linha["pausa_desde"] is None
    assert distribuicao._pode_receber_da_fila(a, {a})[0]


def test_pausa_dura_ate_o_play_sem_limite():
    """🔵 09/12, dele: *"até que o usuário volte e dê o play novamente"*. A
    pausa não tem limite nem aviso de limite: 20 minutos ou 8 horas, ela só
    acaba no Voltar (ou no Iniciar turno)."""
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada
    a = pessoa()
    jornada.iniciar_turno(a)
    jornada.pausar(a)
    banco.executar("UPDATE atendente SET pausa_desde = now() - interval '8 hours' WHERE id = %s", (a,))
    s = jornada.situacao(a)
    assert s["em_pausa"] and s["minutos_em_pausa"] >= 480
    assert "pausa_excedida" not in s and "limite_pausa_min" not in s
    assert not hasattr(jornada, "limite_pausa")
    # nada muda sozinho: continua em pausa e ausente
    assert banco.um("SELECT estado FROM atendente WHERE id = %s", (a,))["estado"] == "ausente"


def test_pausa_nao_tira_as_conversas_que_ja_sao_dela():
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada
    a = pessoa()
    jornada.iniciar_turno(a)
    canal = banco.um("SELECT id FROM canal WHERE tipo = 'atendimento' AND ativo LIMIT 1")
    if not canal:
        pytest.skip("sem canal")
    cid = banco.um("INSERT INTO conversa (canal_id, telefone_e164, estado, tipo, atendente_id) "
                   "VALUES (%s, '+5599955599901', 'humano', 'direta', %s) RETURNING id",
                   (canal["id"], a))["id"]
    try:
        jornada.pausar(a)
        assert banco.um("SELECT atendente_id FROM conversa WHERE id = %s", (cid,))["atendente_id"] == a
    finally:
        banco.executar("DELETE FROM conversa WHERE id = %s", (cid,))


# ------------------------------------------- 10/12: o 1º login do dia inicia o turno
def test_primeiro_login_do_dia_inicia_o_turno():
    """🔵 Dele, 10/12: *"o primeiro login do dia já inicia o turno"*."""
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada, presenca
    a = pessoa()
    assert a not in jornada.turno_iniciado_hoje([a])
    presenca.registrar_login(a)
    assert a in jornada.turno_iniciado_hoje([a])


def test_login_seguinte_nao_mexe_no_turno_nem_na_pausa():
    """O 2º login do dia não reinicia o turno nem tira da pausa: a pausa
    continua durando até o play."""
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada, presenca
    a = pessoa()
    presenca.registrar_login(a)
    antes = banco.um("SELECT turno_iniciado_em FROM atendente_dia WHERE atendente_id = %s "
                     "AND turno_iniciado_em IS NOT NULL", (a,))["turno_iniciado_em"]
    jornada.pausar(a)
    presenca.registrar_login(a)
    depois = banco.um("SELECT turno_iniciado_em FROM atendente_dia WHERE atendente_id = %s "
                      "AND turno_iniciado_em IS NOT NULL", (a,))["turno_iniciado_em"]
    assert depois == antes
    assert a in jornada.em_pausa([a])


def test_primeiro_login_do_dia_tira_a_pausa_esquecida():
    """Pausa de ontem sem play: o 1º login de hoje começa o turno limpo."""
    if not tem_migracao():
        pytest.skip("migração 142 não aplicada")
    from movizap import jornada, presenca
    a = pessoa()
    banco.executar("UPDATE atendente SET pausa_desde = now() - interval '1 day' "
                   "WHERE id = %s", (a,))
    presenca.registrar_login(a)
    assert a in jornada.turno_iniciado_hoje([a])
    assert a not in jornada.em_pausa([a])


# ---------------------------------------------------------------- as rotas
def test_rotas_da_jornada_existem():
    with TestClient(main.app) as c:
        a = pessoa()
        login = banco.um("SELECT login FROM atendente WHERE id = %s", (a,))["login"]
        h = {"Authorization": f"Bearer {auth.criar_token(login)}"}
        r = c.get("/api/eu/jornada", headers=h)
        assert r.status_code == 200, r.text
        corpo = r.json()
        for k in ("disponivel", "turno_iniciado", "em_pausa"):
            assert k in corpo
        assert "limite_pausa_min" not in corpo
        if corpo["disponivel"]:
            assert c.post("/api/eu/turno", headers=h).json()["turno_iniciado"] is True
            assert c.post("/api/eu/pausa", headers=h).json()["em_pausa"] is True
            assert c.delete("/api/eu/pausa", headers=h).json()["em_pausa"] is False
        # o Notificador recebe o estado da pausa junto
        n = c.get("/api/eu/notificacoes", headers=h).json()
        assert "pausa" in n


def test_a_geral_nao_tem_mais_limite_de_pausa():
    """09/12: sem limite, a linha "limite da pausa" sai da Geral (CFG_7.1)."""
    with TestClient(main.app) as c:
        h = {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}
        r = c.get("/api/config/presenca", headers=h)
        assert r.status_code == 200, r.text
        assert "limite_pausa_min" not in r.json()
