"""Testes do registro de telas -- a fonte única de navegação, permissão e auditoria.

O que se protege aqui:
  - código duplicado ou reaproveitado (faria log antigo mentir);
  - permissão vazando para quem não tem;
  - tela de fase futura subindo antes da hora.
"""
import pathlib

import pytest

from movizap import telas

DOC = pathlib.Path(__file__).parent.parent / "docs" / "03_Registro_Telas.md"


def _doc_registro() -> str:
    return DOC.read_text(encoding="utf-8")


def _linha_da_tabela(doc: str, codigo: str) -> dict | None:
    """A linha da tabela de telas para um código, em colunas.

    ⚠️ Casa pelo início da linha (`| \\`CODIGO\\` |`) e não por "contém": o
    código aparece em vários parágrafos do doc, e um deles casaria antes da
    tabela -- o teste passaria lendo prosa.
    """
    alvo = f"| `{codigo}` |"
    for linha in doc.splitlines():
        if not linha.startswith(alvo):
            continue
        colunas = [c.strip().strip("`") for c in linha.strip().strip("|").split("|")]
        if len(colunas) < 5:
            return None
        return {"codigo": colunas[0], "titulo": colunas[1], "rota": colunas[2],
                "permissao": colunas[3], "fase": colunas[4]}
    return None


class TestIntegridadeDoRegistro:
    def test_codigos_sao_unicos(self):
        codigos = [t["codigo"] for t in telas.TELAS]
        assert len(codigos) == len(set(codigos)), "código repetido no registro"

    def test_doc_conhece_todas_as_telas(self):
        """🚨 O DOC É O TERCEIRO LUGAR, e era o único sem teste.

        `telas.py` e `router/index.js` já se comparavam; o doc ficou para trás
        e não acusou `INI_1.1` nem `EML_1.1` até 10/08. Escrever as linhas que
        faltavam não conserta -- este teste é que conserta.
        """
        doc = _doc_registro()
        faltando = [t["codigo"] for t in telas.TELAS if t["codigo"] not in doc]
        assert not faltando, f"telas fora do doc: {faltando}"

    def test_doc_traz_a_PERMISSAO_e_a_FASE_certas(self):
        """🚨 "O CÓDIGO APARECE NO DOC" NÃO É VERIFICAÇÃO SUFICIENTE.

        Foi este buraco que deixou o `03_Registro_Telas` afirmar, por semanas,
        que Canais, Sincronização, Classificações, Atendentes, Times e
        IA-prompt eram `admin` -- quando as seis sempre foram `owner` no
        código. O teste antigo passava, porque o código da tela ESTAVA lá; a
        coluna ao lado é que mentia. Quem lesse a doc criaria um perfil admin
        e levaria 403 sem entender.

        Agora a linha inteira é conferida. Encontrado em 12/08.
        """
        doc = _doc_registro()
        erros = []
        for tela in telas.TELAS:
            linha = _linha_da_tabela(doc, tela["codigo"])
            if linha is None:
                erros.append(f"{tela['codigo']}: sem linha na tabela do doc")
                continue
            if linha["permissao"] != tela["permissao"]:
                erros.append(
                    f"{tela['codigo']}: doc diz permissão {linha['permissao']!r}, "
                    f"código diz {tela['permissao']!r}")
            if linha["fase"] != str(tela["fase"]):
                erros.append(
                    f"{tela['codigo']}: doc diz fase {linha['fase']}, "
                    f"código diz {tela['fase']}")
        assert not erros, "doc e código discordam:\n  " + "\n  ".join(erros)

    def test_o_doc_nao_tem_DUAS_tabelas_de_telas(self):
        """🚨 Duas tabelas do mesmo fato: uma vai mentir, e mentiu.

        Até 12/08 o arquivo tinha "Registro — Fase 1" e "Telas de hoje". Só a
        segunda era espelho real. Corrigir células não resolveria -- a causa
        era a cópia existir. Este teste impede que ela volte.
        """
        doc = _doc_registro()
        # ⚠️ Conta só a tabela de TELA, que é a que tem coluna Permissão. A de
        # abas e componentes também começa com "| Código |" e é legítima --
        # abas não têm permissão própria, herdam da tela mãe. A primeira
        # versão deste teste contou as duas e reprovou sozinha.
        cabecalhos = [l for l in doc.splitlines()
                      if l.strip().startswith("| Código |") and "Permissão" in l]
        assert len(cabecalhos) == 1, (
            f"o doc voltou a ter {len(cabecalhos)} tabelas de tela com coluna "
            f"Permissão; tabela de tela é UMA, espelho do telas.py")

    def test_codigo_aposentado_nunca_volta(self):
        """🚨 Reaproveitar código faria o log antigo mentir.

        ATD_4.1 era do e-mail na fase 2; virou EML_1.1 em 10/08, quando o
        usuário decidiu que e-mail não se mistura com WhatsApp.
        """
        vivos = {t["codigo"] for t in telas.TELAS}
        assert not (vivos & telas.CODIGOS_APOSENTADOS), (
            f"código aposentado voltou: {vivos & telas.CODIGOS_APOSENTADOS}")

    def test_rotas_sao_unicas(self):
        rotas = [t["rota"] for t in telas.TELAS]
        assert len(rotas) == len(set(rotas)), "duas telas na mesma rota"

    def test_todo_codigo_segue_o_formato(self):
        for t in telas.TELAS:
            modulo, _, numero = t["codigo"].partition("_")
            # OPE entrou em 14/12 com o FPSL interno: veículo do cliente, termo,
            # inventário e checklist do técnico não são painel de etapa (PNL) nem
            # cadastro -- têm serviço e banco próprios, atrás de outra passagem.
            # INI entrou em 10/08 com a tela inicial: é a porta de entrada,
            # não atendimento nem cadastro. Prefixo novo se registra AQUI --
            # é este teste que impede código inventado passar despercebido.
            #
            # LIG entrou em 15/10: ligação do MicroSIP não é conversa de
            # WhatsApp nem cadastro, e a aba é de auditoria -- pendurá-la em
            # ATD faria o log misturar "falou com cliente" e "ligou".
            #
            # FRM entrou em 22/10 com os formulários próprios: formulário não
            # é conversa de WhatsApp nem cadastro -- tem definição, campo
            # obrigatório e anexo, e nenhuma das três existe numa mensagem.
            # Pendurá-lo em ATD misturaria "cliente escreveu" e "cliente
            # preencheu".
            #
            # PNL entrou em 22/10 com o primeiro painel: painel nao e
            # atendimento (nao se responde ninguem por ele) nem relatorio (nao
            # se le e fecha) -- e uma fila que se movimenta, e mover o card vai
            # escrever no Harmonit.
            #
            # ORC entrou em 26/10 com a aba de consulta dos orçamentos:
            # orçamento não é conversa (ATD) nem configuração (a CFG_13.1 é só
            # a numeração dele) -- é DOCUMENTO EMITIDO, com número único que
            # se gasta, valor e PDF, e que por regra não muda de conteúdo
            # depois de sair. Pendurá-lo em ATD misturaria "falou com o
            # técnico" e "emitiu documento para o técnico".
            # TEC entrou em 04/11 com a ficha do técnico: técnico não é
            # conversa (ATD), não é o cadastro de clientes e contatos (CAD) e
            # não é documento emitido (ORC) -- é cadastro de PRESTADOR, com
            # credenciamento, tabela de preço e um endereço fixo que a
            # calculadora de KM consome. Pendurá-lo em CAD misturaria "quem
            # compra" e "quem executa".
            # 09/12: REC, CAR, COB, FIN e CTR vieram do FPSL com o código de lá
            # (telas migradas do Financeiro e do Contratual; docs/03).
            assert modulo in {"INI", "EML", "OPE", "ATD", "CAD", "CFG", "LIG", "REL",
                              "FRM", "PNL", "ORC", "TEC",
                              "REC", "CAR", "COB", "FIN", "CTR",
                              # 09/12 (tarde): EST, o grupo Estoque.
                              "EST"}, t["codigo"]
            assert numero, t["codigo"]
            for parte in numero.split("."):
                assert parte.isdigit(), f"{t['codigo']}: parte não numérica"

    def test_toda_tela_tem_os_campos_obrigatorios(self):
        for t in telas.TELAS:
            for campo in ("codigo", "titulo", "rota", "icone", "descricao", "permissao", "fase"):
                assert t.get(campo), f"{t.get('codigo')}: falta {campo}"

    def test_toda_permissao_usada_existe_em_algum_perfil(self):
        # permissão que nenhum perfil concede é tela que ninguém alcança
        concedidas = set()
        for perfil in telas.PERFIS:
            concedidas |= telas.permissoes_do_perfil(perfil)
        orfas = telas.PERMISSOES_VALIDAS - concedidas
        assert not orfas, f"permissões que nenhum perfil concede: {orfas}"


class TestBusca:
    def test_por_codigo_encontra(self):
        assert telas.por_codigo("ATD_1.1")["titulo"] == "WhatsApp"

    def test_por_codigo_estoura_em_codigo_inexistente(self):
        # estourar é de propósito: é erro de programação, não de uso
        with pytest.raises(telas.CodigoDeTelaInvalido):
            telas.por_codigo("XXX_9.9")

    def test_ativas_nao_traz_fase_futura(self):
        for t in telas.ativas():
            assert t["fase"] <= telas.FASE_ATUAL

    def test_telas_reservadas_existem_mas_nao_sobem(self):
        """⚠️ A `ATD_3.1` SAIU desta lista em 07/08: o usuário decidiu que o
        informativo entra na Fase 1 ("é o que vai enviar, sem resposta de
        cliente"), o canal foi pareado no mesmo dia e a tela subiu.

        A guarda continua valendo para as que seguem reservadas -- e foi ela
        que acusou a mudança, que é exatamente o trabalho dela."""
        codigos_ativos = {t["codigo"] for t in telas.ativas()}
        # ⚠️ A `ATD_4.1` SAIU desta lista em 10/08 -- e não porque subiu, como
        # a ATD_3.1: ela foi APOSENTADA. Era o e-mail dentro do módulo de
        # atendimento; o usuário decidiu que e-mail JAMAIS se mistura com
        # WhatsApp, e o e-mail virou EML_1.1, módulo próprio. O código não
        # volta -- está em CODIGOS_APOSENTADOS, com teste próprio.
        for reservada in ("CFG_2.2", "REL_1.1"):
            assert reservada in telas.CODIGOS_VALIDOS, \
                f"{reservada}: o código precisa continuar reservado"
            assert reservada not in codigos_ativos, \
                f"{reservada}: tela de fase futura não pode subir na fase 1"

    def test_informativo_subiu_para_fase_1(self):
        """🚨 É a única tela que alcança cliente de verdade EM LOTE, e o canal
        é irreversível. Se ela sumir das ativas sem decisão, alguém mexeu na
        fase sem querer."""
        assert "ATD_3.1" in {t["codigo"] for t in telas.ativas()}


class TestPermissao:
    def test_owner_ve_tudo(self):
        owner = {"owner": True, "permissoes": []}
        for t in telas.ativas():
            assert telas.pode_acessar(owner, t["codigo"])

    def test_conta_nova_nao_ve_nada(self):
        # falha fechado: conta sem permissão não alcança nenhuma tela
        novo = {"owner": False, "permissoes": []}
        for t in telas.ativas():
            assert not telas.pode_acessar(novo, t["codigo"])

    def test_permissao_nao_vaza_entre_modulos(self):
        so_atendimento = {"owner": False, "permissoes": ["atendimento"]}
        assert telas.pode_acessar(so_atendimento, "ATD_1.1")
        assert not telas.pode_acessar(so_atendimento, "CAD_1.1")
        assert not telas.pode_acessar(so_atendimento, "CFG_1.1")

    def test_tela_de_owner_nunca_e_concedida(self):
        # CFG_9.1 é do owner: nem admin com todas as permissões alcança
        admin = {"owner": False, "permissoes": sorted(telas.PERMISSOES_VALIDAS)}
        assert not telas.pode_acessar(admin, "CFG_9.1")

    def test_do_usuario_respeita_a_permissao(self):
        so_cadastro = {"owner": False, "permissoes": ["cadastro"]}
        codigos = {t["codigo"] for t in telas.do_usuario(so_cadastro)}
        assert codigos == {"CAD_1.1", "CAD_1.2"}

    def test_do_usuario_preserva_a_ordem_do_registro(self):
        owner = {"owner": True, "permissoes": []}
        vistas = [t["codigo"] for t in telas.do_usuario(owner)]
        # 🆕 09/12 (Fase 0 do menu): a sequência é a do registro ORDENADA
        # pelos `GRUPOS` (sort estável). Continua determinística, que é o que
        # esta trava sempre quis dizer.
        ordem = {g: i for i, g in enumerate(telas.GRUPOS)}
        esperada = [t["codigo"] for t in sorted(
            telas.ativas(), key=lambda t: ordem.get(telas.grupo_da(t), len(ordem)))]
        assert vistas == esperada, "o menu tem que sair sempre na mesma sequência"


class TestPerfis:
    def test_owner_tem_todas_as_permissoes(self):
        assert telas.permissoes_do_perfil("owner") == telas.PERMISSOES_VALIDAS

    def test_perfil_inexistente_nao_concede_nada(self):
        assert telas.permissoes_do_perfil("inventado") == set()

    def test_atendimento_nao_alcanca_configuracao(self):
        assert "admin" not in telas.permissoes_do_perfil("atendimento")


class TestPortaDoConfig:
    """🚨 A PORTA TRANCADA DE 22/09. `Minha conta` (CFG_10.1) e `Atalhos`
    (CFG_6.1) eram `atendimento`, mas viviam dentro de um `/config` (CFG_0.1)
    que era `owner` -- e o `MenuLateral` não desenha item para tela com
    `aba_de`. Resultado medido no banco: 9 dos 10 atendentes sem nenhuma
    entrada para as duas telas desde que elas nasceram, com a suíte verde.

    Nenhum teste prendia isto até 23/09. O terceiro caso é a REGRA, e vale
    para qualquer perfil: pega a próxima aba que nascer com a mãe mais
    apertada que ela.
    """

    @staticmethod
    def _do_perfil(perfil):
        u = {"owner": perfil == "owner",
             "permissoes": sorted(telas.permissoes_do_perfil(perfil))}
        return telas.do_usuario(u)

    def test_atendente_alcanca_o_config(self):
        codigos = {t["codigo"] for t in self._do_perfil("atendimento")}
        assert "CFG_0.1" in codigos

    def test_atendente_ve_so_as_abas_pessoais(self):
        """🔵 24/09: Atalhos (CFG_6.1) passou a `owner`; Notificações
        (CFG_11.1) nasceu `atendimento` -- cada um ajusta o próprio som."""
        abas = {t["codigo"] for t in self._do_perfil("atendimento")
                if t["aba_de"] == "CFG_0.1"}
        # 🔵 25/09: Mensagens rápidas (CFG_12.1) -- *"'Minhas Notas' onde ela
        # pode criar as notas dela"*.
        assert abas == {"CFG_10.1", "CFG_11.1", "CFG_12.1"}

    def test_enter_nao_depende_da_tela_de_atalhos(self):
        """🚨 A Caixa de entrada, o Chat interno e o E-mail leem o
        `enviar_com_enter` de `/api/eu/atalhos`, e a Minha conta grava em
        `/api/eu/enviar-com-enter`. Com a CFG_6.1 em `owner`, qualquer uma das
        duas presa a ela devolveria 403 ao atendente -- e as telas cairiam no
        Enter desligado sem erro nenhum. Gravar atalhos continua preso.
        """
        from fastapi.routing import APIRoute
        from movizap import auth
        from movizap.main import app

        def presa_a_tela(metodo, caminho):
            for r in app.routes:
                if (isinstance(r, APIRoute) and r.path == caminho
                        and metodo in r.methods):
                    deps = [d.call for d in r.dependant.dependencies]
                    return auth.get_usuario not in deps
            raise AssertionError(f"rota {metodo} {caminho} não existe")

        assert not presa_a_tela("GET", "/api/eu/atalhos")
        assert not presa_a_tela("PUT", "/api/eu/enviar-com-enter")
        assert presa_a_tela("PUT", "/api/eu/atalhos/ligados")
        assert presa_a_tela("PUT", "/api/eu/atalhos/teclas")

    def test_admin_ve_exatamente_o_que_ele_decidiu(self):
        """🔵 24/09: *"o perfil admin deve possuir exibição de telas de
        atendimento + Times + Atendentes + Configurações > Minha conta,
        apenas"*. Conjunto FECHADO: tela nova de atendimento entra sozinha
        (é a permissão), e qualquer outra que vazar reprova aqui."""
        vistas = {t["codigo"] for t in self._do_perfil("admin")}
        de_atendimento = {t["codigo"] for t in telas.ativas()
                          if t["permissao"] == "atendimento"
                          and t.get("aba_de") != "CFG_0.1"}
        # 🔵 25/09: e a CFG_12.1 -- *"Owner e admin criam as do tipo
        # 'Padrões'"* (e os Formulários), o que exige ver a aba.
        # 🔵 22/10: a Fila e o Histórico passaram de `atendimento` para
        # `equipe` (*"Itens Fila, Histórico não só aparecem para Admin e
        # Owner"*). O admin continua vendo as duas, porque tem `equipe` -- mas
        # elas deixaram de entrar por `de_atendimento`, e por isso vêm
        # nomeadas aqui. O conjunto segue FECHADO: é esta linha que tem de
        # mudar quando a decisão dele mudar, não o assert.
        # 🔵 22/10: a FRM_1.1 (Solicitações) nasceu `equipe`...
        # 🔵 ...e em 11/11 ELE A APERTOU PARA `owner`: *"deixe exclusiva ao
        # owner mesmo assim"*. Então ela SAIU deste conjunto -- e é exatamente
        # o que o comentário acima prometia: *"é esta linha que tem de mudar
        # quando a decisão dele mudar, não o assert"*. Mudou a linha.
        # 🔵 04/11: a TEC_1.2 nasceu `equipe` por decisão dele sobre a tela
        # de técnicos -- *"Ler todo atendente, escrever owner e admin"*. Ela
        # não é tela: é a CHAVE que as rotas de gravar ficha, preço e
        # credenciamento exigem, e está aqui porque `equipe` é o que a torna
        # de owner + admin. A TEC_1.1, que é a tela de verdade, entra sozinha
        # por `de_atendimento`.
        #
        # ⚠️ EFEITO COLATERAL, ANOTADO ONDE SE VÊ: `equipe` agora significa
        # três coisas (Times/Atendentes, Fila/Histórico/Solicitações e preço de
        # técnico). Hoje é o mesmo conjunto de pessoas; separar é decisão dele,
        # e aí nasce permissão própria.
        esperado = de_atendimento | {"ATD_1.3", "ATD_5.1", "TEC_1.2",
                                     "CAD_2.1", "CAD_2.2", "CFG_10.1", "CFG_11.1",
                                     "CFG_12.1"}
        assert vistas == esperado
        assert not vistas & {"CAD_1.1", "CAD_1.2", "ATD_3.1", "CFG_6.1"}

    def test_atendente_nao_ve_times_nem_atendentes(self):
        codigos = {t["codigo"] for t in self._do_perfil("atendimento")}
        assert not codigos & {"CAD_2.1", "CAD_2.2"}

    @pytest.mark.parametrize("perfil", sorted(telas.PERFIS))
    def test_nenhuma_aba_visivel_tem_a_mae_invisivel(self, perfil):
        vistas = self._do_perfil(perfil)
        codigos = {t["codigo"] for t in vistas}
        orfas = sorted(t["codigo"] for t in vistas
                       if t["aba_de"] and t["aba_de"] not in codigos)
        assert not orfas, (
            f"perfil {perfil!r} alcança {orfas} mas não a tela-mãe: "
            "a aba existe e não tem porta")
