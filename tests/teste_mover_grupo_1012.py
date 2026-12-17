# -*- coding: utf-8 -*-
r"""MOVER EM GRUPO (10/12) — vários cards, as regras do card sozinho, UM aviso por cliente.

🔵 Dele: *"mover tickets em grupo a partir do filtro de número de termo ou
cliente e a mensagem enviada ser somente referente ao grupo, mas informando as
placas e OS envolvidas"*.

🚨 NADA SAI DE VERDADE: a escrita no Harmonit (`gravar_situacao_da_os`), a
ficha (`ficha_da_os`), o WhatsApp (`iniciar_conversa`) e o aviso ao Iago são
dublados NA BORDA e contados. As OS são de sentinela (99.906.3xx) e saem antes
e depois; a etapa 677 é de PRODUÇÃO e volta como estava.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, disparo_etapa, main, passagem  # noqa: E402
from movizap.config import settings  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ETAPA = 677
BASE = 99_906_300
OS = [BASE + i for i in range(1, 8)]
TEL_A = "+5518998116168"
TEL_B = "+5518998116169"
DESC = "Transferencia: {placa} | FIAT UNO | 007563342 (Suntech ST310) | TERMO 8952 | O.S: {os}"
PLACAS = {OS[0]: "TJN 0B09", OS[1]: "ABC 1D23", OS[2]: "XYZ 9K87",
          OS[3]: "QWE 4R56", OS[4]: "RTY 7U89", OS[5]: "UIO 1P23", OS[6]: "PAS 4D56"}


def _limpar():
    banco.executar("DELETE FROM os_observacao WHERE numero_os = ANY(%s)", (OS,))
    banco.executar("DELETE FROM os_passagem WHERE numero_os = ANY(%s)", (OS,))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    antes = disparo_etapa.da_etapa(ETAPA)
    _limpar()
    yield
    banco.abrir()
    _limpar()
    if antes:   # a etapa de PRODUÇÃO volta como estava
        banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s "
                       "WHERE situacao_id = %s", (antes["texto"], antes["ativo"], ETAPA))


@pytest.fixture(autouse=True)
def entre():
    _limpar()
    yield
    _limpar()


def _etapa(texto="Olá {{Contato: Primeiro nome}}! Suas OS:\n{{Grupo: OS e placas}}",
           ativo=True):
    banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s WHERE situacao_id = %s",
                   (texto, ativo, ETAPA))


def _borda(monkeypatch, recusar=(), sem_termo=(), telefone=None, whatsapp_cai=False,
           recusa_sem_levantar=False):
    """Dubla as 4 bordas e devolve o que foi chamado."""
    from movizap import conversas, evolution, fpsl_ponte
    chamado = {"erp": [], "envios": [], "iago": []}
    telefone = telefone or {}

    def gravar(numero, para, situacao_esperada=None):
        chamado["erp"].append(numero)
        if numero in recusar:
            return {"ok": False, "numero_os": numero, "de": 251, "para": para,
                    "motivo": "o Harmonit recusou"}
        return {"ok": True, "numero_os": numero, "de": 251, "para": para}

    def ficha(numero):
        desc = DESC.format(placa=PLACAS[numero], os=numero)
        if numero in sem_termo:
            desc = desc.replace(" | TERMO 8952", "")
        return {"cliente_telefone": telefone.get(numero, TEL_A), "cliente": "Pastel Teste",
                "descricao": desc, "produto_descricao": "TRANSFERENCIA"}

    def iniciar(canal_id, numero, texto, atendente_id):
        chamado["envios"].append({"numero": numero, "texto": texto})
        if whatsapp_cai:
            raise RuntimeError("whatsapp fora do ar")
        if recusa_sem_levantar:
            # o formato REAL da recusa: `iniciar_conversa` devolve ok False, não levanta
            return {"ok": False, "motivo": "este número não tem WhatsApp"}
        return {"ok": True, "conversa_id": 1}   # o formato REAL do sucesso

    monkeypatch.setattr(fpsl_ponte, "gravar_situacao_da_os", gravar)
    monkeypatch.setattr(fpsl_ponte, "ficha_da_os", ficha)
    monkeypatch.setattr(conversas, "iniciar_conversa", iniciar)
    monkeypatch.setattr(evolution, "estado", lambda inst: "open")
    monkeypatch.setattr(evolution, "enviar_texto", lambda i, n, t: chamado["iago"].append(t))
    monkeypatch.setattr(disparo_etapa.time, "sleep", lambda s: None)
    monkeypatch.setattr(settings, "canal_aviso_numero", "+5599944440000")
    disparo_etapa._FALHAS_DE_ENVIO.clear()
    banco.executar("DELETE FROM config WHERE chave LIKE %s",
                   (disparo_etapa.PREFIXO_AVISO_IAGO + "%",))
    return chamado


def _cards(ns):
    return [{"numero_os": n, "situacao_esperada": 251} for n in ns]


# ── a variável nova ────────────────────────────────────────────────────────
def teste_a_variavel_do_grupo_e_ACEITA_ao_salvar():
    disparo_etapa.definir(ETAPA, "Suas OS:\n{{Grupo: OS e placas}}", True)
    assert "{{Grupo: OS e placas}}" in disparo_etapa.VARIAVEIS


def teste_num_card_SOZINHO_a_variavel_e_a_OS_dele():
    texto, falt = disparo_etapa._resolver(
        "OS: {{Grupo: OS e placas}}",
        {"numero_os": 17126, "descricao": DESC.format(placa="TJN 0B09", os=17126)})
    assert texto == "OS: OS 17126 – TJN 0B09" and falt == []


# ── a prévia ───────────────────────────────────────────────────────────────
def teste_previa_UMA_mensagem_por_cliente_com_as_OS_e_placas(monkeypatch):
    chamado = _borda(monkeypatch, telefone={OS[2]: TEL_B})
    _etapa()
    from movizap import mover_grupo
    p = mover_grupo.previa(OS[:3], ETAPA)
    assert len(p["grupos"]) == 2
    a = next(g for g in p["grupos"] if g["telefone"] == TEL_A)
    assert a["numeros"] == OS[:2] and a["pergunta"] is True
    assert f"OS {OS[0]} – TJN 0B09\nOS {OS[1]} – ABC 1D23" in a["texto"]
    assert chamado["erp"] == [] and chamado["envios"] == []   # prévia não escreve


def teste_previa_OS_sem_telefone_fica_FORA_com_o_motivo(monkeypatch):
    _borda(monkeypatch, telefone={OS[1]: ""})
    from movizap import conversas  # noqa: F401
    _etapa()
    from movizap import mover_grupo
    p = mover_grupo.previa(OS[:2], ETAPA)
    assert [f["numero_os"] for f in p["fora"]] == [OS[1]]
    assert p["fora"][0]["causa"] == "telefone"


def teste_TETO_de_cards():
    from movizap import mover_grupo
    with pytest.raises(DadoInvalido):
        mover_grupo.previa(list(range(1, mover_grupo.TETO_CARDS + 2)), ETAPA)


# ── o mover ────────────────────────────────────────────────────────────────
def teste_move_TODOS_e_envia_UMA_mensagem(monkeypatch):
    chamado = _borda(monkeypatch)
    _etapa()
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:3]), ETAPA, None, avisar=True)
    assert r["andaram"] == 3 and chamado["erp"] == OS[:3]
    assert len(chamado["envios"]) == 1
    for n in OS[:3]:
        assert f"OS {n}" in chamado["envios"][0]["texto"]
    # 🚨 cada passagem do grupo guarda a decisão (migração 111) com o texto enviado
    linhas = banco.varios("SELECT disparo_em, disparo_texto FROM os_passagem "
                          "WHERE numero_os = ANY(%s)", (OS[:3],))
    assert len(linhas) == 3
    assert all(l["disparo_em"] and l["disparo_texto"] == chamado["envios"][0]["texto"]
               for l in linhas)


def teste_DEPOIS_nenhum_card_do_grupo_avisa_sozinho(monkeypatch):
    _borda(monkeypatch)
    _etapa()
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=True)
    pid = r["resultados"][0]["passagem_id"]
    assert passagem.decidir_disparo(pid, enviado=True, texto=None, atendente_id=None) is False


def teste_NAO_AVISAR_registra_a_recusa_e_nao_envia(monkeypatch):
    chamado = _borda(monkeypatch)
    _etapa()
    from movizap import mover_grupo
    mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=False)
    assert chamado["envios"] == []
    linhas = banco.varios("SELECT disparo_recusado_em FROM os_passagem WHERE numero_os = ANY(%s)",
                          (OS[:2],))
    assert len(linhas) == 2 and all(l["disparo_recusado_em"] for l in linhas)


def teste_card_RECUSADO_fica_fora_da_mensagem_e_os_outros_seguem(monkeypatch):
    chamado = _borda(monkeypatch, recusar={OS[1]})
    _etapa()
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:3]), ETAPA, None, avisar=True)
    assert r["andaram"] == 2 and r["recusados"] == 1
    recusado = next(x for x in r["resultados"] if x["numero_os"] == OS[1])
    assert recusado["ok"] is False and recusado["motivo"]
    assert len(chamado["envios"]) == 1
    assert f"OS {OS[1]}" not in chamado["envios"][0]["texto"]


def teste_a_TRAVA_DE_60s_vale_no_grupo(monkeypatch):
    _borda(monkeypatch)
    _etapa(ativo=False)
    from movizap import mover_grupo
    mover_grupo.mover(_cards(OS[:1]), ETAPA, None, avisar=False)
    r = mover_grupo.mover(_cards(OS[:1]), 15747, None, avisar=False)
    assert r["andaram"] == 0 and r["resultados"][0]["espere_segundos"]


def teste_DESLIGADO_move_e_nao_envia(monkeypatch):
    chamado = _borda(monkeypatch)
    _etapa(ativo=False)
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=True)
    assert r["andaram"] == 2 and chamado["envios"] == [] and r["avisos"] == []


def teste_DADO_FALTANDO_numa_OS_barra_a_mensagem_e_diz_qual(monkeypatch):
    chamado = _borda(monkeypatch, sem_termo={OS[1]})
    _etapa("Termo {{Termo}}:\n{{Grupo: OS e placas}}")
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=True)
    assert chamado["envios"] == []
    aviso = r["avisos"][0]
    assert aviso["enviou"] is False and aviso["quem_resolve"] == "operador"
    assert str(OS[1]) in aviso["motivo"]


def teste_DADO_FALTANDO_no_grupo_DIZ_A_CAUSA_de_cada_OS(monkeypatch):
    """🆕 16/12 (dele: *"informar já na mensagem do erro"*): o aviso do grupo diz a
    causa como o do card sozinho, por OS, e só da OS que tem o dado vazio."""
    _borda(monkeypatch, sem_termo={OS[1]})
    _etapa("Termo {{Termo}}:\n{{Grupo: OS e placas}}")
    from movizap import mover_grupo
    for motivo in (mover_grupo.previa(OS[:2], ETAPA)["grupos"][0]["motivo"],
                   mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=True)["avisos"][0]["motivo"]):
        assert f"OS {OS[1]}: A descrição da OS não traz o termo" in motivo
        assert f"OS {OS[0]}:" not in motivo          # a que tem o termo não é citada
        assert motivo.rstrip().endswith("pela conversa.")


def teste_WHATSAPP_CAI_solta_a_reserva_e_PARA_os_envios_seguintes(monkeypatch):
    chamado = _borda(monkeypatch, whatsapp_cai=True, telefone={OS[2]: TEL_B})
    _etapa()
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:3]), ETAPA, None, avisar=True)
    # 1º cliente: tentativa + nova tentativa (preventivo 3); 2º cliente: nada
    assert len(chamado["envios"]) == 2
    assert {c["numero"] for c in chamado["envios"]} == {TEL_A}
    assert all(not a["enviou"] for a in r["avisos"])
    linhas = banco.varios("SELECT disparo_em FROM os_passagem WHERE numero_os = ANY(%s)", (OS[:3],))
    assert all(l["disparo_em"] is None for l in linhas)   # reservas soltas


def teste_RECUSA_SEM_LEVANTAR_nao_vira_enviado(monkeypatch):
    """🆕 10/12 (coordenador): `iniciar_conversa` recusa devolvendo `ok: False`.
    O grupo envia pelo `enviar_preparado`, que confere o `ok`: nada de "enviado"
    sem mensagem, e a reserva das passagens é solta."""
    chamado = _borda(monkeypatch, recusa_sem_levantar=True)
    _etapa()
    from movizap import mover_grupo
    r = mover_grupo.mover(_cards(OS[:2]), ETAPA, None, avisar=True)
    assert len(chamado["envios"]) == 1
    assert r["avisos"] and not r["avisos"][0]["enviou"]
    linhas = banco.varios("SELECT disparo_em, disparo_texto FROM os_passagem "
                          "WHERE numero_os = ANY(%s)", (OS[:2],))
    assert all(l["disparo_em"] is None and l["disparo_texto"] is None for l in linhas)


# ── a estrutura: mesma função, sem regra paralela ─────────────────────────
def teste_usa_o_MESMO_mover_e_o_MESMO_envio():
    import inspect
    from movizap import mover_grupo
    fonte = inspect.getsource(mover_grupo)
    assert "passagem.mover(" in fonte and "preparar=False" in fonte
    assert "disparo_etapa.enviar_preparado(" in fonte
    assert "iniciar_conversa" not in fonte and "gravar_situacao_da_os" not in fonte


# ── HTTP ───────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


def teste_rotas_antes_do_curinga_e_401_sem_login(cliente):
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    spa = caminhos.index("/{caminho:path}")
    for rota in ("/api/paineis/operacao/grupo/previa", "/api/paineis/operacao/grupo/mover"):
        assert rota in caminhos and caminhos.index(rota) < spa
    assert cliente.post("/api/paineis/operacao/grupo/previa",
                        json={"numeros": [1], "para_situacao": ETAPA}).status_code == 401
    assert cliente.post("/api/paineis/operacao/grupo/mover",
                        json={"cards": [{"numero_os": 1}], "para_situacao": ETAPA}).status_code == 401


def teste_HTTP_mover_em_grupo(cliente, monkeypatch):
    chamado = _borda(monkeypatch)
    _etapa()
    cab = {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}
    r = cliente.post("/api/paineis/operacao/grupo/mover", headers=cab,
                     json={"cards": _cards(OS[:2]), "para_situacao": ETAPA, "avisar": True})
    assert r.status_code == 200, r.text
    assert r.json()["andaram"] == 2 and len(chamado["envios"]) == 1
    r2 = cliente.post("/api/paineis/operacao/grupo/previa", headers=cab,
                      json={"numeros": [1], "para_situacao": 1})
    assert r2.status_code == 422
