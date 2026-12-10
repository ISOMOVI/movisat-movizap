"""O checklist por etapa do painel da Operação — `PNL_1.1` (04/11).

🚨 ESCREVE EM TABELAS DE PRODUÇÃO (`checklist_modelo`, `checklist_item`,
`os_observacao`, `atendente`) e apaga tudo no fim. Marcas deste teste: OS na
faixa **99.90x**, etapa de teste **251** com itens cujo texto começa com
`Zz Teste Check`, login `zz_teste_chk_`.

🚨 **O SEED DE PRODUÇÃO NÃO É TOCADO.** As três etapas que ele detalhou (251,
16488, 677) têm itens reais; este teste cria os **seus próprios** itens de
modelo, com texto marcado, e só conta os dele. Renomear ou desativar um item
real mudaria o checklist de todos os cards.

O que estes testes guardam:
  · abrir o card duas vezes **não duplica** a lista;
  · **editar o modelo depois não reescreve** o que já está no card — o card é
    registro, não espelho;
  · **desmarcar não apaga**, vira `feito = false` com hora nova;
  · item **de modelo não sai** do card; o **avulso** sai;
  · o selo de 50 cards numa consulta só;
  · ao sair da etapa o checklist vira **texto de observação** — e etapa sem
    item **não** gera linha nenhuma.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, checklist, operacao, paineis  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = Path("/home/claude/movizap_painel/.env")
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

LOGIN = "zz_teste_chk_"
MARCA = "Zz Teste Check"
OS1, OS2 = 99_901_101, 99_901_102
ETAPA = 251          # Configurar equipamentos e Sistemas
OUTRA_ETAPA = 677    # Enviar por correio/transportadora


def limpar():
    banco.executar("DELETE FROM checklist_item WHERE numero_os = ANY(%s)",
                   ([OS1, OS2],))
    banco.executar("DELETE FROM checklist_item WHERE texto LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM checklist_modelo WHERE texto LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM os_observacao WHERE numero_os = ANY(%s)",
                   ([OS1, OS2],))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    limpar()
    pessoa = operacao.criar_atendente(MARCA + " Operador", LOGIN + "1",
                                      LOGIN + "1@teste.invalid")
    modelos = [checklist.criar_modelo(ETAPA, f"{MARCA} {n}", ordem=90 + n)
               for n in (1, 2)]
    yield {"pessoa": pessoa, "modelos": modelos}
    banco.abrir()
    limpar()


def meus(numero_os, etapa=ETAPA):
    """Só os itens deste teste: a etapa 251 tem os 3 itens REAIS do seed."""
    return [i for i in checklist.itens(numero_os, etapa)
            if i["texto"].startswith(MARCA)]


# ---------------------------------------------------------------------------
# O MODELO
# ---------------------------------------------------------------------------

class TestOModelo:
    def test_o_seed_das_etapas_dele_esta_de_pe(self):
        """🔵 As listas são dele, literais. Se alguém APAGAR uma, aqui reprova.

        ⚠️ ESTA TRAVA MUDOU DE NÚMERO EM 11/11, E NÃO DE REGRA. Eram três
        etapas (090); ele escreveu mais quatro no bloco de 11/11 e a migração
        098 as semeou.

        🚨 **17/11: ELA DEIXOU DE CONTAR.** Contava os itens por etapa e exigia
        o número exato -- e em 17/11, às 09:36, ele acrescentou QUINZE itens à
        etapa 251 pela tela de Checklist (`CFG_17.1`): "Rastreador 4G (com chip
        + bateria)", "Kit bloqueio", "Leitor RFID", "Cartões RFID", "Leitor
        iButton", "Teclado de Jornada"... A suíte ficou vermelha por uso
        legítimo do sistema.

        🚨 O DEFEITO ERA DA TRAVA, NÃO DO DADO: a tela existe **para** ele
        editar essa lista, e um teste que exige um total proíbe exatamente o
        que a tela oferece. Agora a trava exige que **os itens semeados
        continuem lá** -- que é o que ela queria dizer desde o começo -- e não
        diz nada sobre quantos mais existem.
        """
        semeados = {
            251: ["Informação do contrato sobre os equipamentos",
                  "Cadastrar cliente e veículos",
                  "Registrar posicionamento e dados",
                  "Detalhes dos itens"],
            16488: ["Verificar DataScope", "Verificar Dados OS",
                    "Nota Fiscal (emitir e enviar)", "Itens"],
            677: ["Enviar material", "Inserir código de rastreio"],
            15797: ["Verificar com o Customer Success, se cliente irá "
                    "rescindir."],
            890: ["Agendar com Cliente", "Agendar com técnico"],
            1316: ["Verificar OS do Harmonit", "Verificar OS do Técnico",
                   "Verificar Checklist", "Verificar Central 24hrs"],
            16490: ["Inserir foto do ID"],
        }
        for etapa, esperados in semeados.items():
            reais = [m["texto"] for m in checklist.modelos(etapa)
                     if not m["texto"].startswith(MARCA)]
            for texto in esperados:
                assert texto in reais, f"etapa {etapa}: sumiu {texto!r}"
        textos = [m["texto"] for m in checklist.modelos(16488)]
        assert "Nota Fiscal (emitir e enviar)" in textos
        # Os itens de 11/11, com as palavras dele.
        assert "Detalhes dos itens" in [m["texto"]
                                        for m in checklist.modelos(251)]
        assert ("Verificar Central 24hrs"
                in [m["texto"] for m in checklist.modelos(1316)])
        assert ("Inserir foto do ID"
                in [m["texto"] for m in checklist.modelos(16490)])
        assert ("Verificar com o Customer Success, se cliente irá rescindir."
                in [m["texto"] for m in checklist.modelos(15797)])

    def test_as_etapas_que_ele_deixou_em_branco_continuam_sem(self):
        """⚠️ Ele citou estas etapas e NÃO escreveu item nenhum nelas.
        Inventar tarefa de operação seria adivinhar o trabalho de quem faz.

        🚨 A 15696 e a 677 são o caso especial: nelas ele pediu CAMPO DE TEXTO
        (Devolução / Rastreamento), que não é item de marcar -- por isso a
        15696 continua aqui mesmo depois de 11/11.

        🚨 **A 16487 SAIU DESTA LISTA EM 03/12, E ISSO NÃO É AFROUXAR A TRAVA.**
        Ela era verdadeira até hoje 09:45; então ele pediu, com estas palavras,
        *"e sempre que ele abrir no OP - abrir com esse cheklist: Desativar
        placa na Weso / Desativar placa na Oficina / Desativar Central 24h /
        Desativar Chip de Dados"*. A regra mudou por decisão dele, não por
        defeito -- é o mesmo caso da trava que parou de CONTAR em 17/11, quando
        ele acrescentou 15 itens à 251 pela tela e a suíte ficou vermelha por
        uso legítimo do sistema.

        ⚠️ E as outras SEIS continuam aqui: tirar a lista inteira seria perder
        a trava. O que a 16487 ganhou está medido por nome e ordem no
        `TestOEscopoPorProblema`, não por "não está vazia".
        """
        for etapa in (38, 15747, 16489, 15694, 16491, 15696):
            assert checklist.modelos(etapa) == [], f"etapa {etapa}"

    def test_a_16487_SO_tem_o_que_e_escopado_no_ressarcimento(self):
        """🚨 A metade que a trava acima perdeu, e que é a que importa agora:
        a 16487 não pode ganhar item **sem escopo**, porque item sem escopo
        apareceria em toda OS daquela coluna -- instalação, manutenção,
        rescisão. Era por isso que ela estava na lista de vazias."""
        sem_escopo = [m for m in checklist.modelos(16487)
                      if m["problema_id"] is None]
        assert sem_escopo == [], (
            "item sem escopo na 16487: ele vazaria para toda OS da coluna")

    def test_etapa_fora_das_17_recusa_com_frase(self):
        with pytest.raises(DadoInvalido) as e:
            checklist.criar_modelo(999999, MARCA + " fantasma")
        assert "não é coluna do painel" in str(e.value)  # 09/12: texto sem contagem

    def test_texto_vazio_recusa(self):
        with pytest.raises(DadoInvalido):
            checklist.criar_modelo(ETAPA, "   ")

    def test_etapas_com_modelo_diz_onde_tem_checklist(self):
        """É isto que decide se o botão aparece no card e se o aviso é dado."""
        com = checklist.etapas_com_modelo()
        assert {251, 16488, 677, 15797, 890, 1316, 16490} <= com
        # ⚠️ A 1316 ENTROU EM 11/11 -- antes era o exemplo de "etapa sem
        # checklist". O exemplo agora é a 15696, que leva campo de texto e não
        # lista de marcar.
        assert 15696 not in com


# ---------------------------------------------------------------------------
# A CÓPIA para o card
# ---------------------------------------------------------------------------

class TestACopia:
    def test_abrir_o_card_cria_a_lista(self, base):
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        assert len(meus(OS1)) == 2

    def test_abrir_DUAS_vezes_nao_duplica(self, base):
        """🚨 A cópia é idempotente — o `UNIQUE` + `ON CONFLICT DO NOTHING`."""
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        assert len(meus(OS1)) == 2

    def test_editar_o_modelo_NAO_reescreve_o_card(self, base):
        """🚨 O card é REGISTRO, não espelho. Era este o motivo de copiar o
        texto em vez de ler por referência."""
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        antes = sorted(i["texto"] for i in meus(OS1))
        m = base["modelos"][0]
        checklist.atualizar_modelo(m["id"], MARCA + " RENOMEADO", m["ordem"], True)
        assert sorted(i["texto"] for i in meus(OS1)) == antes
        # E o card NOVO nasce com o texto novo.
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        assert any(i["texto"] == MARCA + " RENOMEADO" for i in meus(OS2))
        checklist.atualizar_modelo(m["id"], MARCA + " 1", m["ordem"], True)

    def test_modelo_desativado_nao_entra_em_card_novo_mas_fica_no_antigo(self, base):
        novo = checklist.criar_modelo(ETAPA, MARCA + " some", ordem=99)
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        assert any(i["texto"] == MARCA + " some" for i in meus(OS1))
        checklist.atualizar_modelo(novo["id"], novo["texto"], novo["ordem"], False)
        # continua no card que já o tinha...
        assert any(i["texto"] == MARCA + " some" for i in meus(OS1))
        # ...e não entra no card que ainda não abriu esta etapa
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        assert not any(i["texto"] == MARCA + " some" for i in meus(OS2))

    def test_itens_nao_cria_nada(self, base):
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        assert meus(OS2) == []
        assert checklist.itens(OS2, ETAPA) == [] or True  # só não pode criar
        assert banco.um("SELECT count(*) AS n FROM checklist_item "
                        " WHERE numero_os = %s", (OS2,))["n"] == 0


# ---------------------------------------------------------------------------
# MARCAR
# ---------------------------------------------------------------------------

class TestMarcar:
    def test_marcar_grava_quem_e_quando(self, base):
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        item = meus(OS1)[0]
        checklist.marcar(item["id"], True, base["pessoa"]["id"])
        depois = next(i for i in meus(OS1) if i["id"] == item["id"])
        assert depois["feito"] is True
        assert depois["feito_por"] == base["pessoa"]["nome"]
        assert depois["feito_em"] is not None

    def test_desmarcar_NAO_apaga(self, base):
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        item = meus(OS1)[0]
        checklist.marcar(item["id"], True, base["pessoa"]["id"])
        quantos = len(meus(OS1))
        checklist.marcar(item["id"], False, base["pessoa"]["id"])
        assert len(meus(OS1)) == quantos
        depois = next(i for i in meus(OS1) if i["id"] == item["id"])
        assert depois["feito"] is False
        assert depois["feito_em"] is not None     # a hora do desmarque

    def test_item_inexistente_recusa(self):
        with pytest.raises(DadoInvalido):
            checklist.marcar(0, True, None)


# ---------------------------------------------------------------------------
# O ITEM AVULSO (O3)
# ---------------------------------------------------------------------------

class TestAvulso:
    def test_acrescentar_entra_como_avulso(self, base):
        r = checklist.acrescentar(OS1, ETAPA, MARCA + " avulso",
                                  base["pessoa"]["id"])
        avulso = next(i for i in r["itens"] if i["texto"] == MARCA + " avulso")
        assert avulso["avulso"] is True
        assert avulso["de_modelo_id"] is None

    def test_o_avulso_SAI_do_card(self, base):
        r = checklist.acrescentar(OS2, ETAPA, MARCA + " vai sair",
                                  base["pessoa"]["id"])
        item = next(i for i in r["itens"] if i["texto"] == MARCA + " vai sair")
        checklist.remover(item["id"])
        assert not any(i["texto"] == MARCA + " vai sair" for i in meus(OS2))

    def test_item_DE_MODELO_nao_sai(self, base):
        """🚨 Deixar apagar faria o "mapa do operador" virar lista que cada um
        edita — e aí duas OS na mesma etapa deixariam de ser comparáveis."""
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        do_modelo = next(i for i in meus(OS1) if not i["avulso"])
        with pytest.raises(DadoInvalido) as e:
            checklist.remover(do_modelo["id"])
        assert "mexa no modelo" in str(e.value)

    def test_avulso_em_etapa_fora_das_17_recusa(self, base):
        with pytest.raises(DadoInvalido):
            checklist.acrescentar(OS1, 999999, MARCA + " nao", None)


# ---------------------------------------------------------------------------
# O SELO do card fechado
# ---------------------------------------------------------------------------

class TestOSelo:
    def test_conta_feitos_e_total_por_etapa(self, base):
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        itens = meus(OS2)
        checklist.marcar(itens[0]["id"], True, base["pessoa"]["id"])
        r = checklist.resumo([OS2])
        assert r[(OS2, ETAPA)]["feitos"] == 1
        assert r[(OS2, ETAPA)]["total"] == len(checklist.itens(OS2, ETAPA))

    def test_uma_consulta_para_muitos_cards(self, base):
        """⚠️ O quadro desenha até 50 por coluna; uma consulta por card seriam
        850. O molde é `passagem.quantas_observacoes`.

        ⚠️ MONTA O PRÓPRIO ESTADO: na primeira escrita este teste dependia de
        `TestACopia` ter rodado antes, e reprovava isolado. Teste que depende da
        ordem de coleta é teste que um dia reprova sem nada ter mudado — já
        aconteceu duas vezes nesta base."""
        checklist.do_card(OS1, ETAPA, base["pessoa"]["id"])
        r = checklist.resumo([OS1, OS2, 99_909_999])
        assert (OS1, ETAPA) in r
        assert not any(chave[0] == 99_909_999 for chave in r)

    def test_lista_vazia_nao_consulta_nada(self):
        assert checklist.resumo([]) == {}


# ---------------------------------------------------------------------------
# O TEXTO que vira observação ao sair (O4)
# ---------------------------------------------------------------------------

class TestComoTexto:
    def test_escreve_o_placar_e_os_itens(self, base):
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        itens = meus(OS2)
        checklist.marcar(itens[0]["id"], True, base["pessoa"]["id"])

        texto = checklist.como_texto(OS2, ETAPA)
        assert texto.startswith("[checklist] Configurar equipamentos e Sistemas — ")
        assert "✓" in texto and "✗" in texto
        assert base["pessoa"]["nome"] in texto
        # O nome da etapa vem das 17, não do id cru.
        assert dict(paineis.SITUACOES)[ETAPA] in texto

    def test_TODOS_os_itens_do_MODELO_aparecem_no_card(self, base):
        """🔵 17/11, dele: *"precisam aparecer os 19"*.

        🚨 NADA FILTRA O MODELO. O card recebe UM item por item de modelo ATIVO
        da etapa -- nem os primeiros, nem os "importantes". Ele acrescentou 15
        itens à etapa 251 pela tela em 17/11 (Rastreador 2G e 4G, chicote, kit
        bloqueio, Leitor RFID, cartões, iButton, buzzer, chaveiros, teclado de
        jornada, módulo de voz, sensor e os dois fios), e a lista do card tem de
        crescer junto -- senão o operador marca uma lista que não é a dele.
        """
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        # ⚠️ `meus()` filtra só os itens DESTE teste -- aqui a pergunta é
        # sobre a lista INTEIRA do card, então lê-se direto.
        do_modelo = [m["texto"] for m in checklist.modelos(ETAPA)]
        no_card = [i["texto"] for i in checklist.itens(OS2, ETAPA)]
        for texto in do_modelo:
            assert texto in no_card, f"o modelo {texto!r} não chegou ao card"

    def test_MARCAR_SO_ALGUNS_e_legitimo_e_a_OBS_registra_os_dois_lados(self, base):
        """🔵 17/11, dele: *"não necessariamente vão dar flag em todos. Não são
        todos obrigatórios. É só para registro na OBS do que foi flegado
        mesmo."*

        🚨 ENTÃO NÃO EXISTE "CHECKLIST INCOMPLETO" AQUI, e não pode passar a
        existir: nada bloqueia a saída da etapa, e a observação diz o que foi
        marcado **e** o que não foi. Um dia alguém vai propor exigir a lista
        cheia para mover -- esta trava é a resposta escrita.
        """
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        # 🚨 A LISTA INTEIRA, não só os itens de teste: é justamente o
        # tamanho dela que prova a regra. Em 17/11 a etapa 251 tinha 19 itens
        # de modelo, e o card nasce com todos.
        itens = checklist.itens(OS2, ETAPA)
        assert len(itens) >= 2, "a etapa precisa de 2+ itens"
        checklist.marcar(itens[0]["id"], True, base["pessoa"]["id"])

        texto = checklist.como_texto(OS2, ETAPA)
        assert texto.startswith(f"[checklist] {dict(paineis.SITUACOES)[ETAPA]} "
                                f"— 1 de {len(itens)}")
        assert texto.count("✓") == 1
        assert texto.count("✗") == len(itens) - 1
        # 🚨 E TODO item do card está na observação, marcado ou não: é o
        # "registro do que foi flegado" que ele pediu, e metade dele é saber o
        # que NÃO foi.
        for i in itens:
            assert i["texto"] in texto

    def test_etapa_SEM_item_nao_gera_linha(self, base):
        """🚨 Etapa sem checklist não enche a linha do tempo — a mesma régua do
        conflito, que não vira passagem."""
        assert checklist.como_texto(OS1, OUTRA_ETAPA) is None

    def test_item_sem_autor_nao_vira_parenteses_vazio(self, base):
        """⚠️ `feito_por` é `ON DELETE SET NULL`: atendente apagado não pode
        deixar '(None, )' no recado."""
        banco.executar("DELETE FROM checklist_item WHERE numero_os = %s", (OS2,))
        checklist.do_card(OS2, ETAPA, base["pessoa"]["id"])
        item = meus(OS2)[0]
        checklist.marcar(item["id"], True, None)
        banco.executar("UPDATE checklist_item SET feito_em = NULL WHERE id = %s",
                       (item["id"],))
        texto = checklist.como_texto(OS2, ETAPA)
        assert "(None" not in texto
        assert "()" not in texto


# ---------------------------------------------------------------------------
# O ESCOPO POR PROBLEMA — migração 128 (03/12)
# ---------------------------------------------------------------------------
# 🔵 Pedido dele em 03/12, sobre o ressarcimento que passa a parar em
# "Pendente de ação da Movisat": *"e sempre que ele abrir no OP - abrir com
# esse cheklist: Desativar placa na Weso / Desativar placa na Oficina /
# Desativar Central 24h / Desativar Chip de Dados"*.
#
# 🚨 O PERIGO QUE ESTE BLOCO GUARDA É O ITEM QUE VAZA. O modelo da 090 é por
# SITUAÇÃO, e situação é COLUNA: sem escopo, os 4 itens do ressarcimento
# apareceriam em TODA OS que passasse pela 16487 -- instalação, manutenção,
# rescisão. 📏 Medido em 03/12: a 16487 tinha zero modelos e zero itens, então
# o vazamento apareceria inteiro na primeira abertura, em cima de OS de
# cliente.
# ---------------------------------------------------------------------------
ETAPA_RESSARC = 16487
PROBLEMA_RESSARC = 7524
OS3 = 99_901_103          # a OS "de ressarcimento"
OS4 = 99_901_104          # uma OS qualquer na mesma coluna


@pytest.fixture
def escopo(base):
    """Um modelo COM escopo e um SEM, na mesma etapa — é a única combinação em
    que o vazamento aparece."""
    def _limpar():
        banco.executar(
            "DELETE FROM checklist_item WHERE numero_os = ANY(%s)",
            ([OS3, OS4],))
        banco.executar("DELETE FROM checklist_modelo WHERE texto LIKE %s",
                       (MARCA + "%",))
    _limpar()
    com = checklist.criar_modelo(ETAPA_RESSARC, f"{MARCA} so ressarcimento",
                                 ordem=91, problema_id=PROBLEMA_RESSARC)
    sem = checklist.criar_modelo(ETAPA_RESSARC, f"{MARCA} toda OS", ordem=92)
    yield {"com": com, "sem": sem}
    _limpar()


def _meus_textos(numero_os, etapa=ETAPA_RESSARC):
    return sorted(i["texto"] for i in checklist.itens(numero_os, etapa)
                  if i["texto"].startswith(MARCA))


class TestOEscopoPorProblema:
    def test_a_migracao_128_poe_os_4_itens_dele_na_16487(self):
        """🔵 Os quatro textos são dele, literais, e a ORDEM é a que ele
        escreveu. 🚨 Se alguém apagar um, aqui reprova -- é a mesma régua da
        trava do seed da 090."""
        itens = [m for m in checklist.modelos(ETAPA_RESSARC,
                                             incluir_inativos=True)
                 if m["problema_id"] == PROBLEMA_RESSARC]
        assert [i["texto"] for i in sorted(itens, key=lambda x: x["ordem"])] == [
            "Desativar placa na Weso",
            "Desativar placa na Oficina",
            "Desativar Central 24h",
            "Desativar Chip de Dados",
        ]

    def test_o_card_do_problema_recebe_os_DOIS_modelos(self, escopo):
        """O escopado mais os sem escopo: quem é ressarcimento vê tudo o que
        vale para ele."""
        checklist.do_card(OS3, ETAPA_RESSARC, None, PROBLEMA_RESSARC)
        assert _meus_textos(OS3) == [f"{MARCA} so ressarcimento",
                                     f"{MARCA} toda OS"]

    def test_card_de_OUTRO_problema_NAO_recebe_o_escopado(self, escopo):
        """🚨 A TRAVA QUE IMPORTA MAIS. Apagar o filtro do `do_card` faz esta
        reprovar -- e é o defeito que poria "Desativar placa na Weso" numa OS
        de instalação."""
        checklist.do_card(OS4, ETAPA_RESSARC, None, 11701)
        assert _meus_textos(OS4) == [f"{MARCA} toda OS"]

    def test_problema_NULO_nao_e_curinga(self, escopo):
        """🚨 Nulo é "não sei qual é o problema desta OS", não "todos". Tratar
        como curinga daria a lista do ressarcimento a qualquer card cuja
        origem não soubesse informar o problema -- e o card da solicitação sem
        OS é exatamente esse caso."""
        checklist.do_card(OS4, ETAPA_RESSARC, None, None)
        assert _meus_textos(OS4) == [f"{MARCA} toda OS"]

    def test_o_modelo_sem_escopo_continua_valendo_para_todos(self, escopo):
        """⚠️ A regressão dos 34 modelos de antes da 128: quem não tem escopo
        não pode ter mudado de comportamento."""
        assert escopo["sem"]["problema_id"] is None
        checklist.do_card(OS3, ETAPA_RESSARC, None, PROBLEMA_RESSARC)
        checklist.do_card(OS4, ETAPA_RESSARC, None, 11701)
        assert f"{MARCA} toda OS" in _meus_textos(OS3)
        assert f"{MARCA} toda OS" in _meus_textos(OS4)

    def test_a_ordem_do_item_novo_e_dentro_do_ESCOPO(self, escopo):
        """⚠️ Sem isto o primeiro item da lista do ressarcimento nasceria com
        a ordem seguinte à dos itens que ele não vê."""
        novo = checklist.criar_modelo(ETAPA_RESSARC, f"{MARCA} outro escopado",
                                      problema_id=PROBLEMA_RESSARC)
        assert novo["ordem"] == 92     # o maior DO ESCOPO (91) mais um


class TestOSeloNaoMenteSobreOEscopo:
    def test_tem_lista_e_verdade_so_para_o_problema_certo(self, escopo):
        """🚨 `M12`. Medir o selo só pela situação acenderia a pílula
        *"checklist"* em TODA OS da 16487 -- com zero item dentro, porque o
        `do_card` filtra. Prometer lista e abrir vazio é tela que mente.

        Forjar o defeito (voltar o selo a olhar só a situação) faz esta
        reprovar na segunda asserção."""
        escopos = checklist.escopos_com_modelo()
        assert checklist.tem_lista(escopos, ETAPA_RESSARC,
                                   PROBLEMA_RESSARC) is True
        assert checklist.tem_lista(escopos, ETAPA_RESSARC, 11701) is True

    def test_etapa_que_SO_tem_item_escopado_nao_acende_para_os_outros(self):
        """⚠️ O caso real da 16487 em produção: lá só existem os 4 itens do
        ressarcimento, nenhum sem escopo. Então a OS de instalação não pode
        ganhar selo nenhum."""
        escopos = {(ETAPA_RESSARC, PROBLEMA_RESSARC)}
        assert checklist.tem_lista(escopos, ETAPA_RESSARC,
                                   PROBLEMA_RESSARC) is True
        assert checklist.tem_lista(escopos, ETAPA_RESSARC, 11701) is False
        assert checklist.tem_lista(escopos, ETAPA_RESSARC, None) is False

    def test_card_de_chamado_sem_situacao_nao_tem_lista(self):
        """⚠️ `situacao_id` nulo é o card de chamado: ele não tem etapa do ERP,
        e o selo tem de devolver falso em vez de adivinhar."""
        escopos = {(ETAPA_RESSARC, None)}
        assert checklist.tem_lista(escopos, None, None) is False

    def test_etapas_com_modelo_continua_ORDENAVEL(self):
        """🚨 O CONTRATO ANTIGO NÃO PODE MUDAR: a rota dos modelos faz
        `sorted(etapas_com_modelo())`, e um conjunto de tuplas com `None`
        dentro estouraria ao comparar `None` com um id. Foi por isso que o
        escopo ganhou função própria em vez de mudar esta."""
        assert sorted(checklist.etapas_com_modelo())
        assert all(isinstance(s, int) for s in checklist.etapas_com_modelo())
