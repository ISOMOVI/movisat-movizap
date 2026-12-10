"""O "Tentar de novo" do agendamento no Harmonit (09/12/2026, noite).

Pendência §3.8 de 09/12: o botão do mockup não entrou porque não havia rota.
🚨 A regra que importa: repete SÓ as OS sem compromisso -- a que já foi nunca
ganha um segundo (o defeito dos compromissos em dobro, #2248/#2186).

🚨 Escrito ANTES do código (M17.1). A ponte do Harmonit é fingida na borda
(`fpsl_ponte.agendar_tecnico`) e o interruptor vem por `cfg` -- nada vai ao
Harmonit e a `config` de produção não é tocada. Sentinelas em 2099, apagadas
antes e depois.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import agendamento, banco, fpsl_ponte  # noqa: E402

FONE = "+5599933390000"
NOME = "zz tecnico tentar 0912"
OS_FOI, OS_FALTA = 99_909_120, 99_909_121
LIGADO = {agendamento.CHAVE_ESCREVE_HARMONIT: "true"}


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM agendamento WHERE cliente_nome = %s", (NOME,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 = %s", (FONE,))
    banco.executar("DELETE FROM contato WHERE nome = %s", (NOME,))


@pytest.fixture()
def ag():
    limpar()
    canal = banco.um("SELECT id FROM canal WHERE instancia = 'atendimento'")
    if not canal:
        pytest.skip("canal atendimento não cadastrado")
    try:
        contato = banco.um("INSERT INTO contato (nome, origem) VALUES (%s, 'movizap') RETURNING id", (NOME,))["id"]
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"contato mínimo recusado: {e}")
    conversa = banco.um("INSERT INTO conversa (canal_id, telefone_e164, estado) "
                        "VALUES (%s, %s, 'nova') RETURNING id", (canal["id"], FONE))["id"]
    aid = banco.um(
        """INSERT INTO agendamento (conversa_id, tecnico_contato_id, cliente_harmonit_id,
                                    cliente_nome, inicio, estado, harmonit_erro, criado_por)
           VALUES (%s, %s, 'zz', %s, %s, 'confirmado', 'OS 99909121: recusou', (SELECT min(id) FROM atendente))
           RETURNING id""",
        (conversa, contato, NOME, datetime(2099, 1, 5, 12, tzinfo=timezone.utc)))["id"]
    banco.executar("INSERT INTO agendamento_os (agendamento_id, numero_os, harmonit_agendamento_id) "
                   "VALUES (%s, %s, 555)", (aid, OS_FOI))
    banco.executar("INSERT INTO agendamento_os (agendamento_id, numero_os) VALUES (%s, %s)",
                   (aid, OS_FALTA))
    yield aid
    limpar()


def _ponte(chamadas, ok=True):
    def agendar_tecnico(**k):
        chamadas.append(k["numero_os"])
        return ({"ok": True, "numero_os": k["numero_os"], "agendamento_id": 777,
                 "vinculo_id": 1, "vinculo_criado": True} if ok
                else {"ok": False, "numero_os": k["numero_os"], "motivo": "técnico sem vínculo"})
    return agendar_tecnico


def test_repete_so_a_os_sem_compromisso_e_limpa_o_erro(ag, monkeypatch):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "agendar_tecnico", _ponte(chamadas))
    r = agendamento.tentar_de_novo_no_harmonit(ag, cfg=LIGADO)
    assert chamadas == [OS_FALTA], "a OS que já foi NÃO pode ganhar um segundo compromisso"
    assert r["quantas_foram"] == 1 and r["erro"] is None
    linha = banco.um("SELECT harmonit_erro, harmonit_agendamento_id FROM agendamento WHERE id = %s", (ag,))
    assert linha["harmonit_erro"] is None
    assert banco.um("SELECT harmonit_agendamento_id FROM agendamento_os WHERE agendamento_id = %s "
                    "AND numero_os = %s", (ag, OS_FALTA))["harmonit_agendamento_id"] == 777
    # de novo: não há pendente, nada é chamado
    chamadas.clear()
    assert agendamento.tentar_de_novo_no_harmonit(ag, cfg=LIGADO)["pendentes"] == 0
    assert chamadas == []


def test_recusa_de_novo_grava_o_motivo(ag, monkeypatch):
    monkeypatch.setattr(fpsl_ponte, "agendar_tecnico", _ponte([], ok=False))
    r = agendamento.tentar_de_novo_no_harmonit(ag, cfg=LIGADO)
    assert r["quantas_foram"] == 0 and "técnico sem vínculo" in r["erro"]
    assert "técnico sem vínculo" in banco.um("SELECT harmonit_erro FROM agendamento WHERE id = %s",
                                            (ag,))["harmonit_erro"]


def test_desligado_ou_cancelado_nao_vai(ag, monkeypatch):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "agendar_tecnico", _ponte(chamadas))
    assert agendamento.tentar_de_novo_no_harmonit(ag, cfg={})["ligado"] is False
    banco.executar("UPDATE agendamento SET estado = 'cancelado' WHERE id = %s", (ag,))
    with pytest.raises(ValueError):
        agendamento.tentar_de_novo_no_harmonit(ag, cfg=LIGADO)
    assert chamadas == []
