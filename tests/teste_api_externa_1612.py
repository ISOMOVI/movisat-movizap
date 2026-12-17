# -*- coding: utf-8 -*-
"""API EXTERNA v1 (16/12) — a regra, SEM BANCO e SEM REDE: nada aqui lê nem escreve em produção.

O banco é dublado na borda (`banco.um/varios/executar`) com as linhas no formato real das
tabelas. O que depende do banco de verdade (migração 158, o chamado nascendo) só se prova
depois de ele autorizar ligar.
"""
import hashlib
import hmac
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from movizap import api_externa as api  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

CHAVE = "mvz_crm_0a1b2c3d_" + "A" * 43
SEGREDO = "segredo-de-assinatura-de-teste"
LINHA = {"id": 7, "consumidor": "crm", "hash_chave": hashlib.sha256(CHAVE.encode()).hexdigest(),
         "segredo_assinatura": SEGREDO}
PDF = b"%PDF-1.7\n" + b"x" * 200


def _termo(**troca):
    d = {"id_externo": "crm-000123", "tipo_operacao": "contrato", "numero_termo": "8990",
         "cliente": {"documento": "12.345.678/0001-95", "razao_social": "Pastelaria Velasco LTDA",
                     "fantasia": "Pastelaria Velasco",
                     "contato": {"nome": "Ana", "telefone": "+5518998116168", "email": "a@b.c"}},
         "assinatura": {"plataforma": "clicksign", "id_envelope": "env-1",
                        "assinado_em": "2026-12-16T10:00:00-03:00",
                        "signatarios": [{"nome": "Ana", "documento": "12345678909"}]},
         "condicoes": {"dia_vencimento": 10, "forma_pagamento": "boleto", "fidelidade_meses": 12},
         "itens": [{"codigo": "S-156", "quantidade": 2, "modalidade": "mensal",
                    "valor_unitario_centavos": 7990, "valor_final_centavos": 15980}],
         "veiculos": [{"placa": "abc1d23", "itens": ["S-156"]}, {"itens": ["S-156"]}]}
    d.update(troca)
    return d


@pytest.fixture
def banco(monkeypatch):
    """A borda: uma linha de chave no formato da `api_externa_chave`."""
    visto = {"sql": []}

    def um(sql, args=()):
        visto["sql"].append(sql)
        if "FROM api_externa_chave" in sql:
            return dict(LINHA) if args[0] == "0a1b2c3d" else None
        return None

    monkeypatch.setattr(api.banco, "um", um)
    monkeypatch.setattr(api.cifra, "decifrar", lambda v: v)
    return visto


# ── chave e permissão ───────────────────────────────────────────────────────
def teste_a_chave_certa_entra_e_a_errada_e_recusada_sem_dizer_por_que(banco):
    assert api.autenticar(CHAVE, "catalogo:ler")["id"] == 7
    for ruim in (None, "", "qualquer", CHAVE[:-1] + "B", CHAVE.replace("0a1b2c3d", "ffffffff"),
                 CHAVE.replace("mvz_crm", "mvz_adm")):
        with pytest.raises(api.NaoAutenticado) as e:
            api.autenticar(ruim, "catalogo:ler")
        assert str(e.value) == ""


def teste_o_PROSPECT_consulta_e_NAO_envia_termo(monkeypatch):
    chave = "mvz_prospect_0a1b2c3d_" + "A" * 43
    linha = {**LINHA, "consumidor": "prospect", "hash_chave": hashlib.sha256(chave.encode()).hexdigest()}
    monkeypatch.setattr(api.banco, "um", lambda s, a=(): dict(linha))
    assert api.autenticar(chave, "catalogo:ler")["consumidor"] == "prospect"
    with pytest.raises(api.SemPermissao):
        api.autenticar(chave, "termo:enviar")


def teste_chave_do_prospect_com_nome_de_crm_no_texto_nao_ganha_permissao(monkeypatch):
    """O consumidor vale o que está no BANCO, não o que a chave diz de si."""
    chave = "mvz_crm_0a1b2c3d_" + "A" * 43
    linha = {**LINHA, "consumidor": "prospect", "hash_chave": hashlib.sha256(chave.encode()).hexdigest()}
    monkeypatch.setattr(api.banco, "um", lambda s, a=(): dict(linha))
    with pytest.raises(api.SemPermissao):
        api.autenticar(chave, "termo:enviar")


# ── assinatura ──────────────────────────────────────────────────────────────
def _assinar(horario, corpo=b"corpo", caminho="/v1/termos-assinados", segredo=SEGREDO):
    return hmac.new(segredo.encode(), api.texto_a_assinar("POST", caminho, horario, corpo).encode(),
                    hashlib.sha256).hexdigest()


def teste_assinatura_certa_passa(banco):
    api.conferir_assinatura(LINHA, "POST", "/v1/termos-assinados", "1000", _assinar("1000"), b"corpo", agora=1000)


@pytest.mark.parametrize("caso", ["corpo_trocado", "caminho_trocado", "segredo_errado", "velha",
                                  "do_futuro", "sem_horario", "sem_assinatura", "horario_texto"])
def teste_assinatura_que_nao_confere_e_recusada(banco, caso):
    horario, corpo, caminho, agora = "1000", b"corpo", "/v1/termos-assinados", 1000
    ass = _assinar(horario)
    if caso == "corpo_trocado":
        corpo = b"outro corpo"
    elif caso == "caminho_trocado":
        caminho = "/v1/catalogo"
    elif caso == "segredo_errado":
        ass = _assinar(horario, segredo="outro")
    elif caso == "velha":
        agora = 1000 + api.JANELA_DA_ASSINATURA + 1
    elif caso == "do_futuro":
        agora = 1000 - api.JANELA_DA_ASSINATURA - 1
    elif caso == "sem_horario":
        horario = None
    elif caso == "sem_assinatura":
        ass = None
    elif caso == "horario_texto":
        horario = "agora"
    with pytest.raises(api.NaoAutenticado):
        api.conferir_assinatura(LINHA, "POST", caminho, horario, ass, corpo, agora=agora)


# ── catálogo sem valores ────────────────────────────────────────────────────
def teste_o_item_SAI_SEM_VALOR_e_sem_id_interno():
    linha = {"id": 9, "codigo": "S-156", "nome": "PLANO", "tipo": "servico", "cobranca": "mensal",
             "unidade": "un", "ativo": True, "atualizado_em": None, "preco_centavos": 7990,
             "valor_patrimonial_centavos": 100, "harmonit_id": 5, "criado_por": 1}
    saida = api.item_publico(linha)
    assert set(saida) == set(api.CAMPOS_DO_CATALOGO)
    assert not any(p in k for k in saida for p in ("preco", "valor", "harmonit", "criado"))
    assert "id" not in saida and 7990 not in saida.values()


def teste_a_consulta_do_catalogo_NAO_PEDE_preco_ao_banco(monkeypatch):
    pedidos = []
    monkeypatch.setattr(api.banco, "varios", lambda sql, a=(): pedidos.append(sql) or [])
    monkeypatch.setattr(api.banco, "um", lambda sql, a=(): pedidos.append(sql))
    api.catalogo("servico", True, "2026-12-01T00:00:00-03:00")
    api.item_do_catalogo("S-156")
    assert len(pedidos) == 2
    for sql in pedidos:
        assert "preco" not in sql and "patrimonial" not in sql and "*" not in sql


def teste_filtro_de_tipo_desconhecido_e_codigo_esquisito():
    with pytest.raises(DadoInvalido):
        api.catalogo("qualquer")
    assert api.item_do_catalogo("S-1'; DROP") is None


# ── o termo ─────────────────────────────────────────────────────────────────
def teste_termo_bom_passa_com_valores_em_centavos():
    limpo, pend = api.validar_termo(_termo(), {"S-156"})
    assert limpo["cliente"]["documento"] == "12345678000195"
    assert limpo["itens"][0]["valor_unitario_centavos"] == 7990
    assert limpo["veiculos"][0]["placa"] == "ABC1D23"
    assert pend == ["veículo 2: sem placa e sem chassi (a definir)"]


def teste_codigo_FORA_do_catalogo_vira_PENDENCIA_e_nao_recusa():
    limpo, pend = api.validar_termo(_termo(), set())
    assert limpo["itens"][0]["codigo"] == "S-156"
    assert any("S-156 não está no catálogo" in p for p in pend)


@pytest.mark.parametrize("troca", [
    {"id_externo": ""}, {"id_externo": "a b"}, {"tipo_operacao": "venda"}, {"numero_termo": "89A"},
    {"cliente": None}, {"cliente": {"documento": "00000000000000", "razao_social": "X"}},
    {"cliente": {"documento": "123", "razao_social": "X"}}, {"assinatura": {}}, {"itens": []},
    {"itens": [{"codigo": "S-156", "quantidade": 0, "modalidade": "mensal"}]},
    {"itens": [{"codigo": "S-156", "quantidade": 1, "modalidade": "aluguel"}]},
    {"itens": [{"codigo": "S-156", "quantidade": 1, "modalidade": "mensal", "valor_unitario_centavos": "79,90"}]},
    {"itens": [{"codigo": "S-156", "quantidade": 1, "modalidade": "mensal", "valor_unitario_centavos": 79.9}]},
    {"itens": [{"codigo": "S-156", "quantidade": 1, "modalidade": "mensal", "valor_final_centavos": -1}]},
    {"itens": [{"codigo": "S 156<script>", "quantidade": 1, "modalidade": "mensal"}]},
    {"observacoes": "x" * 4001},
])
def teste_termo_ruim_e_recusado(troca):
    with pytest.raises(DadoInvalido):
        api.validar_termo(_termo(**troca), {"S-156"})


def teste_corpo_que_nao_e_objeto_e_recusado():
    for ruim in (None, [], "texto", 3):
        with pytest.raises(DadoInvalido):
            api.validar_termo(ruim, set())


def teste_o_chamado_mostra_os_dados_como_TEXTO_e_o_teste_avisa():
    limpo, pend = api.validar_termo(_termo(teste=True), {"S-156"})
    v = api.valores_do_chamado(limpo, pend, "abc123")
    assert v["NUMERO_DO_TERMO"] == "8990" and "S-156 × 2 (mensal)" in v["ITENS"]
    assert "R$ 79,90" in v["ITENS"] and "R$ 159,80" in v["ITENS"]
    assert "placa a definir" in v["VEICULOS"] and v["PROTOCOLO"] == "abc123"
    assert "TESTE" in v and all(isinstance(x, str) for x in v.values())


# ── o arquivo ───────────────────────────────────────────────────────────────
def teste_so_PDF_pelo_conteudo_com_tamanho_e_hash():
    sha = hashlib.sha256(PDF).hexdigest()
    assert api.conferir_pdf(PDF, sha) == sha and api.conferir_pdf(PDF, sha.upper()) == sha
    for ruim, informado in ((b"", None), (b"MZ\x90executavel", None), (b"<html>", None),
                            (PDF, "0" * 64), (b"%PDF-" + b"x" * api.TETO_PDF, None)):
        with pytest.raises(DadoInvalido):
            api.conferir_pdf(ruim, informado)


def teste_o_protocolo_e_estavel_e_muda_com_o_arquivo():
    a = api.protocolo("crm", "crm-1", "a" * 64)
    assert a == api.protocolo("crm", "crm-1", "a" * 64) and len(a) == 20
    assert a != api.protocolo("crm", "crm-1", "b" * 64) != api.protocolo("crm", "crm-2", "b" * 64)


# ── recebimento (borda dublada) ─────────────────────────────────────────────
def _borda_do_recebimento(monkeypatch, reserva_ok=True, registrar_estoura=False):
    from movizap import formularios, pipeline
    visto = {"registrados": [], "cards": [], "executar": [], "arquivos": []}

    def um(sql, args=()):
        if "INSERT INTO api_externa_termo" in sql:
            return {"id": 55} if reserva_ok else None
        if "FROM api_externa_termo" in sql:
            import datetime
            return {"protocolo": "p" * 20, "recebido_em": datetime.datetime(2026, 12, 16, 10, 0),
                    "numero_termo": "8990", "solicitacao_id": 900, "card_id": 321, "teste": False,
                    "pendencias": []}
        return None

    def registrar(d, valores, arquivos=None, ip=None, **k):
        if registrar_estoura:
            raise RuntimeError("banco caiu")
        visto["registrados"].append((valores, arquivos))
        return {"id": 900}

    monkeypatch.setattr(api.banco, "um", um)
    monkeypatch.setattr(api.banco, "varios", lambda sql, a=(): [{"codigo": "S-156"}])
    monkeypatch.setattr(api.banco, "executar", lambda sql, a=(): visto["executar"].append(sql))
    monkeypatch.setattr(formularios, "definicao", lambda slug, so_ativo=True: {"id": 1, "slug": slug})
    monkeypatch.setattr(formularios, "guardar_arquivo",
                        lambda nome, dados: visto["arquivos"].append(nome) or
                        {"nome_original": nome, "caminho": "/x/" + nome, "bytes": len(dados)})
    monkeypatch.setattr(formularios, "registrar", registrar)
    monkeypatch.setattr(pipeline, "etapa_dos_chamados", lambda: {"id": 3, "aba_id": 1})
    monkeypatch.setattr(pipeline, "criar",
                        lambda aba, etapa, **k: visto["cards"].append(k) or {"id": 321})
    return visto


def teste_termo_recebido_vira_solicitacao_e_card_em_Chamados(monkeypatch):
    visto = _borda_do_recebimento(monkeypatch)
    r = api.receber_termo(LINHA, _termo(), PDF, None, [("anexo.pdf", PDF)])
    assert r["repetido"] is False and r["chamado"] == 321
    assert visto["arquivos"] == ["termo_8990.pdf", "anexo.pdf"]
    assert visto["cards"][0]["solicitacao_id"] == 900 and "Termo 8990" in visto["cards"][0]["titulo"]


def teste_REENVIO_do_mesmo_id_nao_cria_outro_chamado(monkeypatch):
    visto = _borda_do_recebimento(monkeypatch, reserva_ok=False)
    r = api.receber_termo(LINHA, _termo(), PDF, None)
    assert r["repetido"] is True and r["chamado"] == 321
    assert visto["registrados"] == [] and visto["cards"] == [] and visto["arquivos"] == []


def teste_se_a_gravacao_falha_a_RESERVA_SAI(monkeypatch):
    visto = _borda_do_recebimento(monkeypatch, registrar_estoura=True)
    with pytest.raises(RuntimeError):
        api.receber_termo(LINHA, _termo(), PDF, None)
    assert any("DELETE FROM api_externa_termo" in s for s in visto["executar"])


def teste_anexo_que_nao_e_PDF_recusa_ANTES_de_gravar_qualquer_coisa(monkeypatch):
    visto = _borda_do_recebimento(monkeypatch)
    with pytest.raises(DadoInvalido):
        api.receber_termo(LINHA, _termo(), PDF, None, [("x.exe", b"MZ")])
    assert visto["registrados"] == [] and visto["arquivos"] == []


def teste_o_modulo_NAO_ESTA_LIGADO_no_main():
    """Ligar é publicação (M16). Este teste SAI no dia em que ele autorizar."""
    fonte = (RAIZ / "movizap" / "main.py").read_text(encoding="utf-8")
    assert "api_externa" not in fonte
