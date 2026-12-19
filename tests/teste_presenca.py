"""Presença — status por tempo, offline não recebe, afastamento, fim de expediente.

🔵 Pedidos dele em 24/09 (ver `movizap/presenca.py`).

🚨 NENHUM TESTE LIGA A REGRA NO BANCO. A suíte roda em produção e o laço do
serviço lê a mesma `config`: ligar a regra aqui mandaria atendentes REAIS para
offline no minuto seguinte. A régua é passada com `forcar=True` e `somente=`
as linhas do teste, e a config é trocada só dentro do processo (monkeypatch).

🚨 Escreve em `atendente`, `conversa`, `transferencia` e `mensagem`. Logins
`zz_teste_pres_`, telefones de DDD inexistente; tudo apagado no fim.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import automacao, banco, conversas, evolution, operacao, presenca  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

LOGIN = "zz_teste_pres_"
FONE = "+559995556%"


def limpar():
    ids = "(SELECT id FROM conversa WHERE telefone_e164 LIKE %s)"
    banco.executar(f"DELETE FROM mensagem WHERE conversa_id IN {ids}", (FONE,))
    banco.executar(f"DELETE FROM transferencia WHERE conversa_id IN {ids}", (FONE,))
    banco.executar(f"DELETE FROM conversa_participante WHERE conversa_id IN {ids}", (FONE,))
    banco.executar("DELETE FROM conversa WHERE telefone_e164 LIKE %s", (FONE,))
    banco.executar(
        "DELETE FROM atendente_jornada WHERE atendente_id IN "
        "(SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    limpar()
    yield
    limpar()
    banco.fechar()


@pytest.fixture(autouse=True)
def sem_enviar(monkeypatch):
    """🚨 Nenhum teste manda mensagem de verdade."""
    enviadas = []

    def falso(instancia, numero, texto, citando=None, mencionados=None):
        enviadas.append({"numero": numero, "texto": texto})
        return {"id_externo": f"zz-pres-{len(enviadas)}", "status": "PENDING", "bruto": {}}

    monkeypatch.setattr(evolution, "enviar_texto", falso)
    yield enviadas


def config_falsa(monkeypatch, **extra):
    cfg = {"regra_ligada": True, "minutos_ausente": 15, "minutos_offline": 60,
           "mensagem_ligada": False, "mensagem_texto": ""}
    cfg.update(extra)
    monkeypatch.setattr(presenca, "config", lambda: dict(cfg))
    return cfg


_seq = [0]


def dar_login(aid, quando):
    """Carimba `logou_em` (migracao 109) na hora que o teste quiser.

    🔵 13/11: a borda da jornada deixou de acordar quem nao logou -- *"o foco
    e evitar enviar conversa para operadora que nao logou hoje"*. Sem este
    carimbo, todo teste de borda passaria a provar o caso "nao logou".
    """
    banco.executar("UPDATE atendente SET logou_em = %s WHERE id = %s",
                   (quando, aid))


def novo_atendente(parado_ha_min=None, estado="disponivel", automatico=False):
    _seq[0] += 1
    a = operacao.criar_atendente(f"Zz Pres {_seq[0]}", f"{LOGIN}{_seq[0]}",
                                 f"{LOGIN}{_seq[0]}@teste.invalid")
    banco.executar(
        """UPDATE atendente SET estado = %s, estado_automatico = %s,
                  ultima_acao_em = CASE WHEN %s::int IS NULL THEN NULL
                                        ELSE now() - make_interval(mins => %s::int) END
            WHERE id = %s""",
        (estado, automatico, parado_ha_min, parado_ha_min, a["id"]))
    return a["id"]


def estado_de(aid):
    return banco.um("SELECT estado, estado_automatico, afastamento_motivo "
                    "FROM atendente WHERE id = %s", (aid,))


def nova_conversa(dono=None, n=[0]):
    n[0] += 1
    canal = banco.um("SELECT id FROM canal WHERE tipo = 'atendimento' AND ativo LIMIT 1")
    if not canal:
        pytest.skip("nenhum canal de atendimento ativo")
    return banco.um(
        """INSERT INTO conversa (canal_id, telefone_e164, estado, atendente_id)
           VALUES (%s, %s, %s, %s) RETURNING id""",
        (canal["id"], f"+55999555600{n[0]:02d}", "humano" if dono else "nova", dono))["id"]


# ------------------------------------------------------------ a regra de tempo

class TestRegraDeTempo:
    def test_15_min_parado_vira_ausente_e_1h_vira_offline(self, monkeypatch):
        config_falsa(monkeypatch)
        ativo = novo_atendente(parado_ha_min=5)
        parado = novo_atendente(parado_ha_min=20)
        sumido = novo_atendente(parado_ha_min=120)
        r = presenca.aplicar_regra(forcar=True, somente=[ativo, parado, sumido])
        assert estado_de(ativo)["estado"] == "disponivel"
        assert estado_de(parado)["estado"] == "ausente"
        assert estado_de(sumido)["estado"] == "offline"
        assert set(r["ausentes"]) == {parado} and set(r["offline"]) == {sumido}
        assert estado_de(parado)["estado_automatico"] is True

    # ------------------------------------------- dentro da jornada (19/10)
    #
    # 🔵 A regra dele, em duas voltas no mesmo dia. Primeiro *"o status dos
    # atendentes devem permanecer online ou ausente quando logados dentro da
    # jornada"*; depois, fechando: *"dentro da jornada cadastrada, IMPOSSÍVEL
    # ficar fora do expediente, e se for colocado offline, volta
    # automaticamente ao enviar mensagem para online"*.
    #
    # 🚨 O que estes testes defendem é a SEPARAÇÃO entre duas perguntas que
    # pareciam uma: o que a TELA diz (dentro da jornada, no máximo "ausente") e
    # quem RECEBE conversa (a trava de painel fechado, que vive em
    # `teste_distribuicao.py`). O `ausente` continua: 30 min sem escrever é
    # real, e dizer "disponível" para quem largou a aba aberta seria a tela
    # mentindo.

    def _com_jornada(self, aid, inicio="00:00", fim="23:59"):
        """Jornada que cobre o dia inteiro nos 7 dias: o teste não pode
        depender do dia da semana em que a suíte roda."""
        for dia in range(7):
            banco.executar(
                """INSERT INTO atendente_jornada (atendente_id, dia_semana, inicio, fim)
                   VALUES (%s, %s, %s, %s)""", (aid, dia, inicio, fim))

    def _painel_visto(self, aid, ha_min=0):
        banco.executar(
            "UPDATE atendente SET painel_visto_em = now() - make_interval(mins => %s) "
            "WHERE id = %s", (ha_min, aid))

    def test_logado_dentro_da_jornada_nao_cai_em_offline(self, monkeypatch):
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300)
        self._com_jornada(aid)
        self._painel_visto(aid, ha_min=0)
        r = presenca.aplicar_regra(forcar=True, somente=[aid])
        assert aid not in r["offline"]
        assert estado_de(aid)["estado"] == "ausente", "ausente sim; offline não"

    def test_mas_continua_virando_ausente(self, monkeypatch):
        """O painel aberto não é ação: 30 min sem escrever é ausente."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=20)
        self._com_jornada(aid)
        self._painel_visto(aid, ha_min=0)
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "ausente"

    def test_painel_fechado_NAO_muda_mais_o_estado(self, monkeypatch):
        """🚨 ESTE TESTE AFIRMAVA O CONTRÁRIO há algumas horas, e foi ele que
        marcou a diferença entre a minha primeira leitura e a regra dele.

        De manhã a proteção valia só com o painel aberto, e quem fechava a aba
        voltava a cair em offline. À tarde ele fechou a regra: dentro da jornada
        é **impossível** ficar fora do expediente, painel aberto ou fechado. O
        painel passou a decidir outra coisa -- quem sai da FILA --, e isso se
        prova em `teste_distribuicao.py`, não aqui."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300)
        self._com_jornada(aid)
        self._painel_visto(aid, ha_min=120)  # fechou a aba há duas horas
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "ausente", "dentro da jornada, o teto é ausente"

    # ---------------------------------------- "impossível" quer dizer impossível

    def test_escolher_fora_do_expediente_dentro_do_turno_e_recusado(self, monkeypatch):
        aid = novo_atendente(parado_ha_min=5)
        self._com_jornada(aid)
        with pytest.raises(operacao.DadoInvalido) as e:
            presenca.definir_estado_manual(aid, "offline")
        # A frase tem de dizer o CAMINHO, não só o "não".
        assert "Em pausa" in str(e.value)
        assert estado_de(aid)["estado"] == "disponivel"

    def test_fora_do_turno_escolher_offline_continua_valendo(self, monkeypatch):
        """A trava é da jornada, não do botão: sábado, domingo e depois das 18h a
        escolha volta a ser dela."""
        aid = novo_atendente(parado_ha_min=5)  # sem jornada cadastrada
        presenca.definir_estado_manual(aid, "offline")
        assert estado_de(aid)["estado"] == "offline"

    def test_offline_dentro_da_jornada_volta_a_disponivel_na_primeira_acao(self):
        """🔵 *"se for colocado offline, volta automaticamente ao enviar
        mensagem para online"* -- inclusive quando foi a pessoa que escolheu, o
        que antes de 19/10 o `registrar_acao` nunca desfazia."""
        aid = novo_atendente(parado_ha_min=90, estado="offline", automatico=False)
        self._com_jornada(aid)
        presenca.registrar_acao(aid)
        assert estado_de(aid)["estado"] == "disponivel"

    def test_mas_em_pausa_escolhido_a_mao_continua_de_pe(self):
        """🚨 Só `offline` é desfeito. Quem põe pausa, escreve uma mensagem e
        volta ao café não quer ser devolvido a disponível -- e desfazer isso
        apagaria o único estado de uso que sobrou depois da 068."""
        aid = novo_atendente(parado_ha_min=90, estado="ausente", automatico=False)
        self._com_jornada(aid)
        presenca.registrar_acao(aid)
        assert estado_de(aid)["estado"] == "ausente"

    def test_a_regua_CURA_o_offline_que_outro_caminho_gravou(self, monkeypatch):
        """🚨 O curativo. A régua não *causar* offline não basta: o cadastro, a
        reativação e a borda de fim de quem tem dois turnos gravam offline
        dentro da jornada, e depois da trava a pessoa não pode se consertar à
        mão. Sem este UPDATE, "impossível" seria intenção, não invariante."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=5, estado="offline", automatico=False)
        self._com_jornada(aid)
        r = presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "disponivel"
        assert aid in r["curados"]

    def test_curado_que_ja_estava_parado_sai_ausente_na_MESMA_passada(self, monkeypatch):
        """🚨 A ordem dentro da régua é o desenho, e isto foi medido ao vivo:
        com o curativo no FIM, três pessoas que nunca abriram o painel ficaram
        um minuto inteiro aparecendo como **Disponível**. Com ele no meio
        (offline -> curativo -> ausente), a mesma passada já as põe em pausa."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300, estado="offline", automatico=True)
        self._com_jornada(aid)
        r = presenca.aplicar_regra(forcar=True, somente=[aid])
        assert aid in r["curados"]
        assert aid in r["ausentes"]
        assert estado_de(aid)["estado"] == "ausente"

    def test_quem_esta_afastado_NAO_e_curado_nem_acordado(self, monkeypatch):
        """Férias não viram expediente. O afastado continua logando (é o caminho
        do `definir_minha_volta`), e sem este filtro uma nota o poria
        `disponivel` com o afastamento de pé."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=5, estado="offline", automatico=False)
        self._com_jornada(aid)
        banco.executar(
            "UPDATE atendente SET afastamento_motivo = %s WHERE id = %s",
            ("férias", aid))
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "offline", "o curativo tem de pular o afastado"
        presenca.registrar_acao(aid)
        assert estado_de(aid)["estado"] == "offline", "a ação também"

    def test_a_borda_de_inicio_nao_acorda_quem_esta_afastado(self):
        """Defeito ANTERIOR a hoje, que estava latente: a borda põe todo mundo
        da jornada em `disponivel` e não filtrava afastamento -- a régua
        corrigia em 60 min pondo offline. Com a regra nova ela não corrige
        mais, e o afastado ficaria disponível o dia inteiro."""
        aid = novo_atendente(parado_ha_min=5, estado="offline", automatico=True)
        self._com_jornada(aid, inicio="00:00", fim="23:59")
        banco.executar(
            "UPDATE atendente SET afastamento_motivo = %s WHERE id = %s",
            ("licença", aid))
        agora = datetime.now(timezone.utc)
        presenca.aplicar_jornada(agora=agora, desde=agora - timedelta(days=1),
                                 forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "offline"

    def test_sem_jornada_cadastrada_a_regra_e_a_de_antes(self, monkeypatch):
        """Jornada vazia é 'ninguém disse quando', não '24 h por dia'."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300)
        self._painel_visto(aid, ha_min=0)
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "offline"

    def _fuso_da_pessoa(self, aid):
        """🚨 O MESMO FUSO QUE `operacao.em_jornada` USA, e não o do processo.

        📏 Em 12/11, varrendo as 24 h pelo `TZ`, a trava abaixo reprovou com
        `TZ=UTC` e `TZ=Europe/Lisbon` e passou nas outras: ela montava a
        janela em `datetime.now(timezone.utc).astimezone()` -- hora local do
        PROCESSO -- e o código resolve em `atendente.fuso`, com
        `America/Sao_Paulo` como padrão. Quando os dois coincidem passa;
        quando divergem, a janela que devia estar fechada ainda está aberta e
        a regra para em `ausente` em vez de `offline`.

        ⚠️ É a mesma família do defeito de 11/11 no `teste_agendamento`
        (`a.inicio::date` resolvido no fuso da sessão e a pergunta feita em
        UTC), e a mesma cura: tirar a medida de onde o código a tira.
        """
        from zoneinfo import ZoneInfo
        linha = banco.um("SELECT fuso FROM atendente WHERE id = %s", (aid,))
        try:
            return ZoneInfo((linha or {}).get("fuso") or "America/Sao_Paulo")
        except Exception:  # noqa: BLE001
            return ZoneInfo("America/Sao_Paulo")

    def test_fora_da_jornada_cai_mesmo_com_painel_aberto(self, monkeypatch):
        """Jornada que não contém a hora de agora: sem proteção nenhuma."""
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300)
        agora = datetime.now(timezone.utc).astimezone(self._fuso_da_pessoa(aid))
        fim = (agora - timedelta(minutes=10)).time().replace(microsecond=0)
        if fim.hour == 0 and fim.minute < 20:
            pytest.skip("virada do dia: a janela de teste não cabe")
        self._com_jornada(aid, inicio="00:00", fim=fim.strftime("%H:%M"))
        self._painel_visto(aid, ha_min=0)
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "offline"

    def test_o_carimbo_do_painel_nao_e_acao_de_atendimento(self):
        """🚨 Se o carimbo contasse como ação, abrir a Caixa devolveria
        qualquer um a 'disponível' e a régua nunca mais marcaria ninguém."""
        aid = novo_atendente(parado_ha_min=90, estado="ausente", automatico=True)
        antes = banco.um("SELECT ultima_acao_em FROM atendente WHERE id = %s", (aid,))
        presenca.registrar_painel_aberto(aid)
        depois = banco.um("SELECT ultima_acao_em, painel_visto_em FROM atendente "
                          "WHERE id = %s", (aid,))
        assert depois["ultima_acao_em"] == antes["ultima_acao_em"]
        assert depois["painel_visto_em"] is not None
        assert estado_de(aid)["estado"] == "ausente"

    def test_o_carimbo_nao_e_regravado_a_cada_passada(self):
        """O painel pede a lista a cada 8 s: uma escrita por minuto basta."""
        aid = novo_atendente(parado_ha_min=5)
        presenca.registrar_painel_aberto(aid)
        primeiro = banco.um("SELECT painel_visto_em FROM atendente WHERE id = %s",
                            (aid,))["painel_visto_em"]
        presenca.registrar_painel_aberto(aid)
        segundo = banco.um("SELECT painel_visto_em FROM atendente WHERE id = %s",
                           (aid,))["painel_visto_em"]
        assert primeiro == segundo

    def test_regra_desligada_nao_mexe_em_ninguem(self, monkeypatch):
        config_falsa(monkeypatch, regra_ligada=False)
        sumido = novo_atendente(parado_ha_min=120)
        presenca.aplicar_regra(somente=[sumido])
        assert estado_de(sumido)["estado"] == "disponivel"

    def test_quem_nunca_agiu_nao_cai(self, monkeypatch):
        """NULL = sem ponto de partida. Não é 'parado desde sempre'."""
        config_falsa(monkeypatch)
        novo = novo_atendente(parado_ha_min=None)
        presenca.aplicar_regra(forcar=True, somente=[novo])
        assert estado_de(novo)["estado"] == "disponivel"

    def test_acao_desfaz_o_que_a_regra_fez(self):
        aid = novo_atendente(parado_ha_min=30, estado="ausente", automatico=True)
        presenca.registrar_acao(aid)
        assert estado_de(aid)["estado"] == "disponivel"

    def test_acao_nao_desfaz_o_que_a_pessoa_escolheu(self):
        aid = novo_atendente(parado_ha_min=30, estado="ausente", automatico=False)
        presenca.registrar_acao(aid)
        assert estado_de(aid)["estado"] == "ausente"

    def test_escolher_disponivel_conta_como_acao(self, monkeypatch):
        config_falsa(monkeypatch)
        aid = novo_atendente(parado_ha_min=300, estado="offline", automatico=True)
        presenca.definir_estado_manual(aid, "disponivel")
        presenca.aplicar_regra(forcar=True, somente=[aid])
        assert estado_de(aid)["estado"] == "disponivel"

    def test_offline_tem_de_ser_maior_que_ausente(self):
        with pytest.raises(operacao.DadoInvalido):
            presenca.definir_config(False, 60, 15, False, "")

    def test_mensagem_ligada_sem_texto_e_recusada(self):
        with pytest.raises(operacao.DadoInvalido):
            presenca.definir_config(False, 15, 60, True, "   ")


def test_sempre_online_e_so_do_owner():
    import psycopg
    aid = novo_atendente()
    with pytest.raises(psycopg.errors.CheckViolation):
        presenca.definir_sempre_online(aid, True)


# ------------------------------------------------------------ offline não recebe

class TestOfflineNaoRecebe:
    def test_transferir_para_offline_e_recusado_com_a_frase_dele(self):
        dono = novo_atendente()
        destino = novo_atendente(estado="offline")
        cid = nova_conversa(dono)
        r = conversas.transferir(cid, None, destino, "manual", de_atendente_id=dono)
        assert r == {"ok": False, "motivo": presenca.MENSAGEM_OFFLINE}
        assert presenca.MENSAGEM_OFFLINE == (
            "O atendente escolhido está offline e não poderá continuar o atendimento.")

    def test_transferir_para_disponivel_passa(self):
        dono = novo_atendente()
        destino = novo_atendente()
        cid = nova_conversa(dono)
        assert conversas.transferir(cid, None, destino, "manual", de_atendente_id=dono)["ok"]


# ------------------------------------------------------------ afastamento

def dias(aid, n):
    """Hoje + n no fuso da pessoa -- a mesma régua que `presenca` usa."""
    return presenca._hoje_de(aid) + timedelta(days=n)


class TestAfastamento:
    def test_com_conversa_aberta_exige_destino(self):
        aid = novo_atendente()
        nova_conversa(aid)
        with pytest.raises(operacao.DadoInvalido):
            presenca.afastar(aid, "Férias", dias(aid, 1), None)
        assert estado_de(aid)["estado"] == "disponivel"

    def test_afastar_transfere_tudo_e_deixa_offline(self):
        aid = novo_atendente()
        colega = novo_atendente()
        c1, c2 = nova_conversa(aid), nova_conversa(aid)
        r = presenca.afastar(aid, "Férias", dias(aid, 1), colega)
        assert r == {"ok": True, "agendado": False, "transferidas": 2}
        donos = {x["atendente_id"] for x in banco.varios(
            "SELECT atendente_id FROM conversa WHERE id = ANY(%s)", ([c1, c2],))}
        assert donos == {colega}
        assert estado_de(aid)["estado"] == "offline"
        assert estado_de(aid)["afastamento_motivo"] == "Férias"

    def test_nao_transfere_para_quem_esta_offline(self):
        aid = novo_atendente()
        fora = novo_atendente(estado="offline")
        nova_conversa(aid)
        with pytest.raises(operacao.DadoInvalido):
            presenca.afastar(aid, "Licença", dias(aid, 1), fora)

    def test_retornar_volta_disponivel(self):
        aid = novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 1), None)
        presenca.retornar(aid)
        e = estado_de(aid)
        assert e["estado"] == "disponivel" and e["afastamento_motivo"] is None

    # 🔵 25/09: *"um calendário já indica a saída e a volta, daí volta"*.
    def test_a_volta_e_obrigatoria(self):
        aid = novo_atendente()
        with pytest.raises(operacao.DadoInvalido, match="volta"):
            presenca.afastar(aid, "Férias", None, None)

    def test_a_volta_vem_depois_da_saida(self):
        aid = novo_atendente()
        with pytest.raises(operacao.DadoInvalido, match="depois"):
            presenca.afastar(aid, "Férias", dias(aid, 0), None)

    def test_saida_no_passado_e_recusada(self):
        aid = novo_atendente()
        with pytest.raises(operacao.DadoInvalido):
            presenca.afastar(aid, "Férias", dias(aid, 3), None, de=dias(aid, -1))


class TestAfastamentoMarcado:
    """🔵 25/09: as conversas passam ao substituto *"no dia da saída"*."""

    def test_marcar_nao_afasta_hoje(self):
        """🚨 O PORQUÊ DAS COLUNAS `afasta_*`: gravado em `afastamento_motivo`,
        o afastamento da semana que vem afastaria a pessoa agora."""
        aid, colega = novo_atendente(), novo_atendente()
        r = presenca.afastar(aid, "Férias", dias(aid, 5), colega, de=dias(aid, 2))
        assert r["agendado"] is True
        e = estado_de(aid)
        assert e["estado"] == "disponivel" and e["afastamento_motivo"] is None
        assert presenca.pode_receber(aid) == (True, "")
        assert banco.um("SELECT afasta_em FROM atendente WHERE id = %s",
                        (aid,))["afasta_em"] == dias(aid, 2)

    def test_marcar_exige_substituto(self):
        aid = novo_atendente()
        with pytest.raises(operacao.DadoInvalido, match="receber"):
            presenca.afastar(aid, "Férias", dias(aid, 5), None, de=dias(aid, 2))

    def _chegou_o_dia(self, aid):
        banco.executar("UPDATE atendente SET afasta_em = %s WHERE id = %s",
                       (dias(aid, 0), aid))
        return presenca.aplicar_afastamentos(somente=[aid])

    def test_no_dia_da_saida_transfere_ao_substituto(self):
        aid, colega = novo_atendente(), novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 5), colega, de=dias(aid, 2))
        cid = nova_conversa(aid)
        r = self._chegou_o_dia(aid)
        assert r["iniciados"] == [aid]
        assert banco.um("SELECT atendente_id FROM conversa WHERE id = %s",
                        (cid,))["atendente_id"] == colega
        linha = banco.um("SELECT estado, afastamento_motivo, afastado_ate, afasta_em "
                         "FROM atendente WHERE id = %s", (aid,))
        assert linha["estado"] == "offline" and linha["afastamento_motivo"] == "Férias"
        assert linha["afastado_ate"] == dias(aid, 5) and linha["afasta_em"] is None

    def test_substituto_offline_no_dia_manda_para_a_fila(self):
        aid, colega = novo_atendente(), novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 5), colega, de=dias(aid, 2))
        cid = nova_conversa(aid)
        banco.executar("UPDATE atendente SET estado = 'offline' WHERE id = %s", (colega,))
        self._chegou_o_dia(aid)
        conversa = banco.um("SELECT atendente_id, estado FROM conversa WHERE id = %s", (cid,))
        assert conversa["atendente_id"] is None and conversa["estado"] == "fila"
        nota = banco.um("SELECT conteudo FROM mensagem WHERE conversa_id = %s "
                        "AND tipo = 'nota' AND autor = 'sistema'", (cid,))
        assert nota and "afastamento" in nota["conteudo"]

    def test_no_dia_da_volta_encerra_e_fica_offline(self):
        aid = novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 1), None)
        banco.executar("UPDATE atendente SET afastado_ate = %s WHERE id = %s",
                       (dias(aid, 0), aid))
        r = presenca.aplicar_afastamentos(somente=[aid])
        assert r["encerrados"] == [aid]
        e = estado_de(aid)
        assert e["afastamento_motivo"] is None and e["estado"] == "offline"


class TestAfastadoNaBarra:
    """🔵 25/09: barra travada; a volta é pela Minha conta."""

    def test_afastado_nao_escolhe_estado(self):
        aid = novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 3), None)
        with pytest.raises(operacao.DadoInvalido, match="Minha conta"):
            presenca.definir_estado_manual(aid, "disponivel")
        assert estado_de(aid)["afastamento_motivo"] == "Férias"

    def test_volta_para_ontem_encerra(self):
        """*"ela loga e vai na configuração dela e coloca o dia de ontem"*."""
        aid = novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 3), None)
        assert presenca.definir_minha_volta(aid, dias(aid, -1))["encerrado"] is True
        e = estado_de(aid)
        assert e["afastamento_motivo"] is None and e["estado"] == "disponivel"

    def test_volta_mais_tarde_so_muda_a_data(self):
        aid = novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 3), None)
        presenca.definir_minha_volta(aid, dias(aid, 10))
        assert banco.um("SELECT afastado_ate FROM atendente WHERE id = %s",
                        (aid,))["afastado_ate"] == dias(aid, 10)

    def test_marcado_com_volta_hoje_e_cancelado(self):
        aid, colega = novo_atendente(), novo_atendente()
        presenca.afastar(aid, "Férias", dias(aid, 5), colega, de=dias(aid, 2))
        presenca.definir_minha_volta(aid, dias(aid, 0))
        assert banco.um("SELECT afasta_em FROM atendente WHERE id = %s",
                        (aid,))["afasta_em"] is None

    def test_quem_nao_esta_afastado_e_recusado(self):
        aid = novo_atendente()
        with pytest.raises(operacao.DadoInvalido):
            presenca.definir_minha_volta(aid, dias(aid, 1))


# ------------------------------------------------------ jornada controla estado

def _dar_jornada(aid, dia_semana, inicio="08:00", fim="18:00"):
    banco.executar(
        "INSERT INTO atendente_jornada (atendente_id, dia_semana, inicio, fim) "
        "VALUES (%s, %s, %s, %s)", (aid, dia_semana, inicio, fim))


# 2026-10-05 é uma SEGUNDA. Em São Paulo (UTC-3): 11:00Z = 08:00 (início),
# 21:00Z = 18:00 (fim), 15:00Z = 12:00 (meio do turno). DOW de segunda = 1.
_UTC = timezone.utc
_SEG = 1
_INICIO_Z = datetime(2026, 10, 5, 11, 0, tzinfo=_UTC)
_MEIO_Z = datetime(2026, 10, 5, 15, 0, tzinfo=_UTC)
_FIM_Z = datetime(2026, 10, 5, 21, 0, tzinfo=_UTC)
_UM_MIN = timedelta(minutes=1)


class TestJornadaControlaEstado:
    """🔵 05/10: o estado vira pelas bordas da jornada -- disponível no início,
    offline no fim -- e SÓ nas bordas (no meio não toca)."""

    def test_o_inicio_do_turno_poe_disponivel_e_zera_o_relogio(self):
        # Entrou a noite offline/parado; ao cruzar as 08:00, volta disponível.
        # 🔵 13/11: **e logou hoje** -- sem isso a borda nao acorda mais ninguem.
        aid = novo_atendente(parado_ha_min=600, estado="offline", automatico=True)
        _dar_jornada(aid, _SEG)
        dar_login(aid, _INICIO_Z - timedelta(minutes=10))
        r = presenca.aplicar_jornada(agora=_INICIO_Z, desde=_INICIO_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert aid in r["ligados"]
        assert estado_de(aid)["estado"] == "disponivel"
        # Relógio zerado: a inatividade logo depois NÃO o derruba.
        r2 = presenca.aplicar_regra(agora=_INICIO_Z, forcar=True, somente=[aid])
        assert aid not in r2["offline"] and aid not in r2["ausentes"]

    def test_quem_NAO_logou_hoje_nao_e_acordado_pela_borda(self):
        """🔵 13/11, DECISAO DELE: *"a regra precisa verificar se esta logada de
        fato"*.

        🚨 ESTE E O CASO QUE ELE VIU NA TELA: a Ludmila faltou e apareceu
        online assim mesmo, porque a borda das 08:00 punha `disponivel` em todo
        mundo que tinha jornada cadastrada. Agora nao poe -- e e este teste que
        impede a regra de voltar.
        """
        aid = novo_atendente(parado_ha_min=600, estado="offline", automatico=True)
        _dar_jornada(aid, _SEG)
        # Sem `dar_login`: `logou_em` NULO, que e "nao logou desde a 109".
        r = presenca.aplicar_jornada(agora=_INICIO_Z, desde=_INICIO_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert aid not in r["ligados"]
        assert estado_de(aid)["estado"] == "offline"

    def test_quem_logou_ONTEM_tambem_nao_e_acordado(self):
        """⚠️ O token do MoviZap morre na virada do dia: login de ontem nao e
        sessao de hoje. Sem esta trava, bastaria ter logado uma vez na vida."""
        aid = novo_atendente(parado_ha_min=600, estado="offline", automatico=True)
        _dar_jornada(aid, _SEG)
        dar_login(aid, _INICIO_Z - timedelta(days=1))
        r = presenca.aplicar_jornada(agora=_INICIO_Z, desde=_INICIO_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert aid not in r["ligados"]

    def test_o_fim_do_turno_poe_offline(self):
        aid = novo_atendente(estado="disponivel")
        _dar_jornada(aid, _SEG)
        r = presenca.aplicar_jornada(agora=_FIM_Z, desde=_FIM_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert aid in r["deslogados"]
        assert estado_de(aid)["estado"] == "offline"

    def test_no_meio_do_turno_nao_toca_na_escolha_manual(self):
        # 🔵 19/10: era `nao_perturbe`, que saiu do produto na 068. `ausente`
        # é agora o único estado de uso escolhível, e serve ao mesmo propósito
        # aqui: provar que a borda da jornada NÃO dispara no meio do turno e
        # portanto não desfaz escolha nenhuma.
        aid = novo_atendente(estado="ausente")
        _dar_jornada(aid, _SEG)
        r = presenca.aplicar_jornada(agora=_MEIO_Z, desde=_MEIO_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert r["ligados"] == [] and r["deslogados"] == []
        assert estado_de(aid)["estado"] == "ausente"

    def test_owner_sempre_online_nao_cai_no_fim(self):
        aid = novo_atendente(estado="disponivel")
        # `owner` é coluna gerada de `perfil = 'owner'`; não se escreve direto.
        banco.executar("UPDATE atendente SET perfil = 'owner', sempre_online = true "
                       "WHERE id = %s", (aid,))
        _dar_jornada(aid, _SEG)
        r = presenca.aplicar_jornada(agora=_FIM_Z, desde=_FIM_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert aid not in r["deslogados"]
        assert estado_de(aid)["estado"] == "disponivel"

    def test_sem_jornada_no_dia_nao_muda_nada(self):
        # Jornada só de TERÇA (DOW 2); na segunda, nenhuma borda.
        aid = novo_atendente(estado="disponivel")
        _dar_jornada(aid, 2)
        r = presenca.aplicar_jornada(agora=_INICIO_Z, desde=_INICIO_Z - _UM_MIN,
                                     forcar=True, somente=[aid])
        assert r["ligados"] == [] and r["deslogados"] == []

    def test_em_jornada_agora_pega_so_quem_tem_turno_cobrindo_agora(self):
        """🔵 05/10: o conjunto, em uma consulta, que a Caixa e o chat usam para
        o rótulo do offline ("Ausente" dentro do turno)."""
        from movizap import operacao
        dentro = novo_atendente()
        fora = novo_atendente()
        for d in range(7):  # turno cobrindo qualquer dia/hora
            _dar_jornada(dentro, d, "00:00", "23:59")
        r = operacao.em_jornada_agora([dentro, fora])
        assert dentro in r
        assert fora not in r
        assert operacao.em_jornada_agora([]) == set()

    def test_desligada_nao_faz_nada(self, monkeypatch):
        # Config monkeypatchado (independe do estado real da produção, que a
        # Fase 2 liga): sem `forcar` e desligada, a régua não mexe.
        config_falsa(monkeypatch, jornada_controla_estado=False)
        aid = novo_atendente(estado="offline", automatico=True)
        _dar_jornada(aid, _SEG)
        r = presenca.aplicar_jornada(agora=_INICIO_Z, desde=_INICIO_Z - _UM_MIN,
                                     somente=[aid])
        assert r["ligada"] is False
        assert estado_de(aid)["estado"] == "offline"


# ------------------------------------------------------------ fim de expediente

class TestFimDeExpediente:
    """🆕 18/12, dele: *"ligar ela para novas conversas, as que já estiverem com
    dono, a mensagem de fora do expediente não aparece"*. A regra de 24/09 era a
    inversa (só conversa com dono, pela jornada do dono)."""

    def _preparar(self, monkeypatch, equipe_no_turno=False):
        config_falsa(monkeypatch, mensagem_ligada=True, mensagem_texto="Encerramos por hoje.")
        monkeypatch.setattr(operacao, "jornada_ativa", lambda: True)
        # ⚠️ Simulado: a equipe REAL do banco tem jornada, e o resultado não pode
        # depender da hora em que a suíte roda.
        monkeypatch.setattr(automacao, "equipe_em_expediente", lambda: equipe_no_turno)

    def test_desligada_nao_manda(self, monkeypatch, sem_enviar):
        config_falsa(monkeypatch)
        cid = nova_conversa(None)
        assert automacao.fora_do_expediente(cid)["enviou"] is False
        assert sem_enviar == []

    def test_conversa_nova_fora_do_expediente_recebe_uma_vez(self, monkeypatch, sem_enviar):
        self._preparar(monkeypatch)
        cid = nova_conversa(None)
        assert automacao.fora_do_expediente(cid)["enviou"] is True
        assert automacao.fora_do_expediente(cid) == {"enviou": False, "motivo": "ja avisada"}
        assert [m["texto"] for m in sem_enviar] == ["Encerramos por hoje."]

    def test_conversa_com_dono_nao_recebe(self, monkeypatch, sem_enviar):
        self._preparar(monkeypatch)
        cid = nova_conversa(novo_atendente())
        assert automacao.fora_do_expediente(cid) == {"enviou": False, "motivo": "com dono"}
        assert sem_enviar == []

    def test_conversa_nova_no_expediente_nao_recebe(self, monkeypatch, sem_enviar):
        self._preparar(monkeypatch, equipe_no_turno=True)
        cid = nova_conversa(None)
        assert automacao.fora_do_expediente(cid)["motivo"] == "no expediente"
        assert sem_enviar == []

    def test_jornada_desligada_nao_manda(self, monkeypatch, sem_enviar):
        self._preparar(monkeypatch)
        monkeypatch.setattr(operacao, "jornada_ativa", lambda: False)
        cid = nova_conversa(None)
        assert automacao.fora_do_expediente(cid)["motivo"] == "jornada desligada"

    def test_equipe_em_expediente_olha_o_turno_de_quem_tem_jornada(self, monkeypatch):
        """A régua real: aberta se ALGUÉM ativo com jornada está no turno; sem
        ninguém com jornada, conta como aberta (senão a mensagem sairia sempre)."""
        monkeypatch.setattr(operacao, "em_jornada_agora", lambda ids: {ids[0]} if ids else set())
        assert automacao.equipe_em_expediente() is True
        monkeypatch.setattr(operacao, "em_jornada_agora", lambda ids: set())
        assert automacao.equipe_em_expediente() is False


# ------------------------------------------------------------ o fuso da jornada

def test_em_jornada_usa_o_fuso_da_pessoa():
    """🚨 Até 24/09 comparava a hora UTC com a jornada local: 10:00 de
    Brasília (13:00 UTC) contava como fora de 08:00-12:00."""
    aid = novo_atendente()
    operacao.definir_jornada(aid, [{"dia_semana": 4, "inicio": "08:00", "fim": "12:00"}])
    quinta_10h_brasilia = datetime(2026, 9, 24, 13, 0, tzinfo=timezone.utc)
    assert operacao.em_jornada(aid, quinta_10h_brasilia) is True
    quinta_13h_brasilia = datetime(2026, 9, 24, 16, 0, tzinfo=timezone.utc)
    assert operacao.em_jornada(aid, quinta_13h_brasilia) is False


# ------------------------------------------------------------ achados da auditoria (24/09)

class TestAchadosDaAuditoria:
    def test_quem_esta_offline_nao_herda_a_conversa(self):
        """Herdar é receber: o dono sai e quem estava offline não fica com ela."""
        dono = novo_atendente()
        fora = novo_atendente(estado="offline")
        presente = novo_atendente()
        cid = nova_conversa(dono)
        banco.executar(
            "INSERT INTO conversa_participante (conversa_id, atendente_id, entrou_em) "
            "VALUES (%s, %s, now() - interval '2 hours'), (%s, %s, now() - interval '1 hour')",
            (cid, fora, cid, presente))
        r = conversas.sair(cid, dono)
        assert r["novo_dono"] == presente

    def test_ninguem_disponivel_para_herdar_volta_para_a_fila(self):
        dono = novo_atendente()
        fora = novo_atendente(estado="offline")
        cid = nova_conversa(dono)
        banco.executar(
            "INSERT INTO conversa_participante (conversa_id, atendente_id) VALUES (%s, %s)",
            (cid, fora))
        assert conversas.sair(cid, dono)["para_fila"] is True

    def test_email_repetido_e_recusado_com_frase(self):
        _seq[0] += 1
        email = f"{LOGIN}dup{_seq[0]}@teste.invalid"
        operacao.criar_atendente("Zz Dup A", f"{LOGIN}dupa{_seq[0]}", email)
        with pytest.raises(operacao.DadoInvalido, match="e-mail"):
            operacao.criar_atendente("Zz Dup B", f"{LOGIN}dupb{_seq[0]}", email.upper())
