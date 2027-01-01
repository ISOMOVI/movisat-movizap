"""A ponte para o FPSL — as OS que o agendamento cita. SOMENTE LEITURA.

🔵 Decisão 8 dele (19/10): *"o FPSL expõe endpoint de OS e o MoviZap consome
pelo `FPSL_BASE_URL`"*. Do outro lado está `fpsl_weso/routers/os_ponte.py`.

🚨 LISTA VAZIA E FPSL FORA DO AR SÃO COISAS DIFERENTES, e é esta a razão de
este arquivo existir em vez de um `httpx.get` solto na rota: devolver `[]`
quando a ponte cai faria a tela dizer "este cliente não tem OS" -- e o
operador agendaria por cima de serviço existente. Toda falha aqui sobe como
`FpslIndisponivel`, e a tela diz que não deu para consultar.

⚠️ O `FPSL_BASE_URL` do `.env` aponta para `127.0.0.1:8005`, que é um **nginx**
(`fpsl.conf:116`, escutando em `0.0.0.0`) repassando para a aplicação em
`127.0.0.1:8004` -- medido em 21/10. Por isso o padrão aqui é **8004, direto**:
chamada entre dois serviços da mesma máquina não precisa atravessar um
servidor web que escuta em todas as interfaces. O `.env` continua ganhando,
para o valor seguir configurável sem mexer em código.

🚨 A CHAVE DO CRUZAMENTO É O `harmonit_id`, e ele é **text** no MoviZap
(`cliente.harmonit_id`, 959 de 959 preenchidos, todos numéricos) e **int** no
FPSL (`os_historico.cliente_id`). A conversão mora aqui, num lugar só.
"""
import logging
import os
import subprocess
import time

import httpx

# ⚠️ `banco` entrou em 18/11 com a frente de Serviço dos Técnicos: o
# ORÇAMENTO é o único dado desta ponte que nasce deste lado (🔵 decisão
# dele), e ele mora na tabela `orcamento`. 🚨 Sem ciclo: `banco` não
# importa este módulo.
from . import banco
from .config import settings

log = logging.getLogger(__name__)

# 🔵 11/11, DECISÃO DELE: *"sim, pode fazer"* -- subir o teto da leitura.
#
# 🚨 ERAM 4 s, E O NÚMERO ESTAVA ERRADO PARA O CASO QUE ACONTECE. A régua
# original ("melhor dizer 'não deu' em 4 s do que pendurar a tela") vale quando
# a demora é anômala. Medido em 09/11: sob exaustão do pool de conexões do
# Harmonit (`all pooled connections were in use and max pool size was
# reached`), cada leitura leva **~15,5 s** e aí volta erro -- 164 ocorrências em
# 07/11, 73 em 09/11. Com 4 s, abrir o card NUNCA conseguia nem chegar à
# mensagem de erro do ERP: estourava antes e dizia *"o FPSL não respondeu no
# tempo"*, culpando a peça errada.
#
# ⚠️ 20 s é acima do perfil medido e ainda abaixo do teto da ESCRITA (25 s),
# que é o que de fato não pode ser ultrapassado: a leitura é o primeiro passo
# dela.
TEMPO_LIMITE = 20.0

# A aplicação do FPSL, direto -- ver a advertência do topo sobre o 8005.
BASE_PADRAO = "http://127.0.0.1:8004"


class FpslIndisponivel(RuntimeError):
    """O FPSL não respondeu, ou respondeu erro. **Não é "não achou"**."""


def configurada() -> bool:
    """Sem segredo, a ponte está desligada -- e quem desenha a tela precisa
    saber disso para não mostrar uma lista vazia como se fosse resposta."""
    return bool(settings.ponte_fpsl_segredo)


def _base() -> str:
    return (settings.fpsl_base_url or "").rstrip("/") or BASE_PADRAO


def _pedir(caminho: str, params: dict) -> dict:
    if not configurada():
        raise FpslIndisponivel(
            "a ponte com o FPSL não está configurada neste servidor"
        )
    try:
        r = httpx.get(
            _base() + caminho,
            params=params,
            headers={"X-Ponte-Key": settings.ponte_fpsl_segredo},
            timeout=TEMPO_LIMITE,
        )
    except httpx.TimeoutException:
        log.warning("timeout consultando o FPSL em %s (teto de %ss)",
                    caminho, TEMPO_LIMITE)
        # 🚨 A FRASE NÃO ACUSA QUEM NÃO FOI. O que medimos é só isto: não veio
        # resposta no teto. A causa conhecida e recorrente é o Harmonit sem
        # conexão livre, e dizer "o FPSL não respondeu" mandava quem lê olhar
        # o serviço errado. ⚠️ Mas não afirmamos a causa -- "costuma ser".
        # ⚠️ Não digo "nada foi escrito" aqui: este caminho é só de LEITURA
        # (`_pedir` faz GET), e a frase pertence ao caminho da escrita.
        raise FpslIndisponivel(
            f"não veio resposta no tempo ({int(TEMPO_LIMITE)}s). Quando isso "
            "acontece, costuma ser o Harmonit sem conexão livre -- pode "
            "tentar de novo") from None
    except httpx.HTTPError as e:
        log.warning("falha de rede consultando o FPSL em %s: %s", caminho, e)
        raise FpslIndisponivel("não foi possível falar com o FPSL") from None

    if r.status_code == 401:
        # Segredo trocado de um lado só. Dizer isto por extenso economiza a
        # investigação inteira -- o sintoma seria "a lista não carrega".
        raise FpslIndisponivel(
            "o FPSL recusou a chave da ponte (os dois .env estão iguais?)"
        )
    if r.status_code >= 400:
        raise FpslIndisponivel(f"o FPSL respondeu {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise FpslIndisponivel("o FPSL respondeu algo que não é JSON") from None


def os_do_cliente(harmonit_id: str, meses: int = 6, abertas: bool = True) -> list[dict]:
    """As OS daquele cliente, no recorte. 🚨 Estoura se a ponte falhar."""
    try:
        cliente_id = int(str(harmonit_id).strip())
    except (TypeError, ValueError):
        # Cliente sem harmonit_id não tem OS do lado de lá: é ausência de
        # vínculo, não falha de ponte.
        return []
    params = {"cliente_id": cliente_id, "meses": meses, "abertas": 1 if abertas else 0}
    dados = _da_interna_ou_nada("/api/os/por-cliente", params, "os")
    if dados is None:
        dados = _pedir("/api/os/por-cliente", params)
    return dados.get("os") or []


def placas_ativas(harmonit_id: str) -> list[dict]:
    """As placas ativas do cliente, pelo cruzamento Harmonit x WESO do FPSL.

    🚨 Erro NÃO vira lista vazia: sobe `FpslIndisponivel`, e quem chama diz
    "não deu para consultar" em vez de "você não tem veículo" -- a mesma razão
    de `os_do_cliente` existir aqui em vez de um `httpx.get` solto.
    """
    corpo = _pedir("/api/os/placas-ativas", {"cliente_id": int(harmonit_id)})
    return corpo.get("placas") or []


def conferir_placas(placas: list[str]) -> dict:
    """`{placa escrita: {ativa, apelido}}`. 🔵 Regra dele: chamado só para placa
    ativa na WESO.

    🚨 Erro NÃO vira "nenhuma ativa": sobe `FpslIndisponivel`, e quem chama
    decide -- e a decisão tomada na rota é **deixar passar marcado**, porque
    indisponibilidade nossa não pode barrar o chamado do cliente.
    """
    corpo = _postar("/api/os/placas-ativas/conferir", {"placas": placas})
    return corpo.get("placas") or {}


def _postar(caminho: str, corpo: dict) -> dict:
    """Igual ao `_pedir`, do outro verbo. 🚨 Falha NUNCA vira sucesso mudo."""
    if not configurada():
        raise FpslIndisponivel(
            "a ponte com o FPSL não está configurada neste servidor")
    try:
        r = httpx.post(
            _base() + caminho,
            json=corpo,
            headers={"X-Ponte-Key": settings.ponte_fpsl_segredo},
            # Mais folgado que a leitura: esta chamada fala com o Harmonit por
            # dentro, e o Harmonit é lento. Ainda assim tem teto: o operador
            # está esperando um clique.
            #
            # 🚨 60s DESDE 18/11, E O PORQUÊ IMPORTA MAIS QUE O NÚMERO. Eram
            # 25s, e o cliente do Harmonit do outro lado esperava 30s **por
            # chamada**: o teto de dentro era maior que o de fora. A rota de
            # situação faz até 4 chamadas ao ERP, então o orçamento estourava
            # aqui e a resposta virava `incerto: True` — "pode ter gravado e
            # ninguém sabe", o único estado que não se audita.
            #
            # 🔵 Decidido por ele em 18/11, com a conta fechada: 18s por
            # chamada lá dentro, 2 leituras + 22s de reserva para gravar e
            # reler = 58s, dentro destes 60.
            #
            # ⚠️ O QUE ISTO CUSTA, e é sabido: no pior caso o operador espera
            # ~1 min no clique. É o preço até o mover otimista entrar — e aí
            # ninguém espera, porque o card anda na hora e a escrita corre
            # atrás.
            timeout=60.0,
        )
    except httpx.TimeoutException:
        # 🚨 TIMEOUT NÃO QUER DIZER "NÃO GRAVOU": a escrita pode ter chegado ao
        # Harmonit e a resposta ter se perdido na volta. O `incerto` é o que
        # impede a retentativa cega de quem chama -- numa criação de OS, ela
        # abriria a segunda. Quem só lê pode ignorar a marca.
        erro = FpslIndisponivel("o FPSL não respondeu no tempo")
        erro.incerto = True
        raise erro from None
    except httpx.HTTPError as e:
        log.warning("falha de rede no POST %s: %s", caminho, e)
        raise FpslIndisponivel("não foi possível falar com o FPSL") from None
    if r.status_code == 401:
        raise FpslIndisponivel(
            "o FPSL recusou a chave da ponte (os dois .env estão iguais?)")
    if r.status_code >= 400:
        raise FpslIndisponivel(f"o FPSL respondeu {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise FpslIndisponivel("o FPSL respondeu algo que não é JSON") from None


# ============================================================================
# A FRASE DE CADA CAUSA — 🔵 pendência dele, 18/11
# ============================================================================
# 🔵 *"os motivos de recusa deve aparecer descritos ao inves de erro generico,
# para que me tragam o problema ja cientes"*.
#
# 🚨 O QUE CHEGAVA ANTES, e é o que motivou o pedido: `(HTTPException)`, ou um
# `dict` do Python dentro da frase, ou o nome de uma exceção. Diagnóstico de
# quem escreveu o código, não de quem atende — e **nenhum deles dizia o que
# fazer**. Quem lia não chegava já ciente: chegava com uma pergunta.
#
# 🚨 A DIVISÃO DE TRABALHO: a ponte do FPSL **nomeia a causa** (ela é quem vê a
# recusa crua do ERP); aqui se **escreve a frase**, porque frase é tela. Dois
# lugares, uma verdade.
#
# ⚠️ E A REGRA QUE VALE MAIS QUE A TABELA: causa que ninguém traduziu aparece
# **por extenso**, nunca encurtada e nunca como um genérico. Erro feio pelo
# menos pode ser lido.
FRASE_DA_CAUSA = {
    "leitura_falhou":
        "O Harmonit está sobrecarregado e não respondeu. Nada foi escrito — "
        "dá para tentar de novo em alguns instantes.",
    # 🚨 ESTA SEPARAÇÃO NASCEU DE UM DEFEITO MEU, no ar por uma hora em 18/11:
    # a retentativa da leitura trouxe um texto único e passou a chamar de
    # "Harmonit sobrecarregado" também a OS que simplesmente **não existe**.
    # ⚠️ Motivo descrito e errado é pior que genérico: manda consertar a coisa
    # errada. É `M12` dentro da própria correção que o pedido dele gerou.
    "os_nao_encontrada":
        "O Harmonit não tem nenhuma OS com este número — confira o número. "
        "Nada foi escrito.",
    "corpo_furado":
        "A leitura da OS no Harmonit veio incompleta, então não gravei: "
        "gravar assim apagaria dado da OS. Nada foi escrito.",
    "sem_cliente_no_cache":
        "Esta OS ainda não entrou no cache de OS, e sem o cliente a escrita a "
        "desvincularia do cadastro. Nada foi escrito.",
    "conflito_de_situacao":
        None,   # ⚠️ a frase do FPSL já é boa e diz as duas situações por nome
    "recusa_do_erp":
        None,   # 🚨 o texto do Harmonit vai POR EXTENSO, sem tradução
    "escrita_sem_resposta":
        "A escrita saiu e o Harmonit não respondeu, então não sei se gravou. "
        "A auditoria da madrugada confere e avisa.",
    "tecnico_ja_agendado":
        "Esta linha do técnico na OS já carrega um compromisso.",
    "vinculo_nao_e_nosso":
        "Este compromisso está numa linha de técnico que não criamos. Removê-la "
        "levaria o vínculo e o compromisso de outra pessoa, então não mexi.",
    # ⚠️ A linha é nossa, mas o compromisso que está nela hoje não é o que
    # íamos apagar. Alguém mexeu no meio, e apagar levaria o compromisso errado.
    "compromisso_mudou":
        None,   # a frase do FPSL já diz os dois ids, e os ids é que ajudam aqui
    # 🚨 Medido na Velasco: o DELETE leva o compromisso E a linha. Se o novo
    # nasceu na mesma linha do antigo, apagar levaria o novo junto.
    "mesma_linha_do_novo":
        None,   # idem: a frase do FPSL explica a mecânica, e traduzir perderia
}

# 🚨 AS CAUSAS QUE NÃO SE RETENTA, e o porquê de ser uma lista curta e explícita
# em vez de "tudo menos X": 🔵 *"esse botão não serve sem sabermos o problema
# mesmo, só cansa a req"*. Repetir uma recusa de negócio colhe a mesma recusa e
# gasta o pool do Harmonit, que é o recurso escasso.
#
# 🔵 E a régua dele, 18/11: *"por regra, somente o cache ou timeout daria erro,
# pois as informações de preenchimento estão corretas"* — medido: **0 das 643**
# OS da base carece dos campos obrigatórios.
#
# ⚠️ `escrita_sem_resposta` não se retenta por outro motivo: não se sabe se
# gravou. Quem resolve é a auditoria, relendo.
#
# ⚠️ E `os_nao_encontrada` não se retenta porque o Harmonit RESPONDEU, e
# respondeu claro: o número não existe. Repetir não faz a OS passar a existir.
CAUSAS_QUE_NAO_SE_RETENTA = frozenset({
    "recusa_do_erp", "conflito_de_situacao", "vinculo_nao_e_nosso",
    "escrita_sem_resposta", "os_nao_encontrada",
    # 31/12: as da escrita feita na OS interna (`_postar_na_interna`). `interna_fora_do_ar` fica de fora: nada saiu, pode repetir.
    "interna_sem_resposta", "os_fora_da_interna", "interna_recusou",
})


def frase_da_recusa(resposta: dict) -> str:
    """O que a tela diz sobre esta recusa. Nunca vazio, nunca genérico."""
    cru = (resposta.get("motivo") or "").strip()
    frase = FRASE_DA_CAUSA.get(resposta.get("causa"))
    if frase:
        return frase
    # 🚨 Sem tradução: o texto cru, por extenso. É o pior caso e ainda assim é
    # legível — ao contrário de "erro ao mover".
    return cru or "O Harmonit recusou e não disse o motivo."


def pode_retentar(resposta: dict) -> bool:
    """Se vale chamar de novo. ⚠️ Causa desconhecida NÃO se retenta.

    🚨 O padrão é não repetir: uma causa que ninguém classificou pode ser
    recusa de negócio, e insistir nela gasta o pool para colher o mesmo "não".
    """
    causa = resposta.get("causa")
    return bool(causa) and causa not in CAUSAS_QUE_NAO_SE_RETENTA


def tecnico_do_harmonit(telefone: str) -> dict:
    """O cadastro do técnico no Harmonit, pelo telefone do contato.

    🔵 Decisão dele, 21/10: o orçamento leva **o nome do cadastro do
    Harmonit**. 🚨 Não achar NÃO é erro: devolve `{"achado": False}` e quem
    chama usa o nome do contato, dizendo isso na tela.
    """
    try:
        return _pedir("/api/os/tecnico-por-telefone", {"telefone": telefone})
    except FpslIndisponivel as e:
        return {"achado": False, "motivo": str(e)}


def tecnicos_do_harmonit(ativos: bool = True) -> dict:
    """O cadastro de técnicos, para a varredura de vínculo.

    🚨 ESTOURA quando a ponte cai, em vez de devolver lista vazia: vazio aqui
    faria a varredura relatar "nenhum casou" como se fosse fato.
    """
    return _pedir("/api/os/tecnicos", {"ativos": 1 if ativos else 0})


def agendar_tecnico(*, numero_os: int, inicio, fim=None,
                    tecnico_telefone: str | None = None,
                    tecnico_id: int | None = None,
                    tecnico_nome: str | None = None) -> dict:
    """Cria o compromisso na OS do Harmonit, pela ponte.

    🔵 Decisão 7 dele: a escrita no Harmonit é o **2º passo**, e ele mandou
    ligá-la em 21/10, depois do relatório do teste na OS 16991.

    🚨 DEVOLVE `{"ok": False, "motivo": ...}` EM VEZ DE ESTOURAR quando o
    Harmonit recusa — recusa é resposta, não falha de ponte. Quem chama grava
    o motivo ao lado do compromisso, e o agendamento do MoviZap continua
    valendo: o dono é este lado.
    """
    corpo = {
        "numero_os": int(numero_os),
        "inicio": inicio.isoformat() if hasattr(inicio, "isoformat") else inicio,
        "tecnico_telefone": tecnico_telefone or None,
        "tecnico_id": tecnico_id or None,
        "tecnico_nome": tecnico_nome or None,
    }
    if fim is not None:
        corpo["fim"] = fim.isoformat() if hasattr(fim, "isoformat") else fim
    try:
        if _escrita_na_interna("agendar"):
            return _postar_na_interna("agendar", corpo)
        return _depois_de_gravar(_postar("/api/os/agendar-tecnico", corpo), numero_os)
    except FpslIndisponivel as e:
        return {"ok": False, "numero_os": int(numero_os), "motivo": str(e)}


def cancelar_agendamento(*, numero_os: int, agendamento_id: int,
                         vinculo_id: int, vinculo_criado: bool) -> dict:
    """Apaga o compromisso daquela OS no Harmonit.

    🚨 APAGA A LINHA DO TÉCNICO JUNTO, e não é escolha nossa: medido na
    Velasco em 18/11, o `DELETE` do ERP leva o compromisso **e** a linha. Não
    existe cancelar deixando a linha.

    ⚠️ `vinculo_criado` NÃO é opcional aqui de propósito: quem chama tem de
    dizer se a linha é nossa. Omitir viraria `False` do outro lado, que é
    recusa -- e é a recusa certa, porque quem não sabe não apaga.
    """
    corpo = {"numero_os": int(numero_os), "agendamento_id": int(agendamento_id),
             "vinculo_id": int(vinculo_id), "vinculo_criado": bool(vinculo_criado)}
    try:
        if _escrita_na_interna("cancelar"):
            return _postar_na_interna("cancelar", corpo)
        return _depois_de_gravar(_postar("/api/os/cancelar-agendamento", corpo), numero_os)
    except FpslIndisponivel as e:
        return {"ok": False, "apagou": False, "numero_os": int(numero_os),
                "motivo": str(e)}


def reagendar_tecnico(*, numero_os: int, inicio, fim=None,
                      agendamento_id_antigo: int, vinculo_id_antigo: int,
                      vinculo_criado: bool,
                      tecnico_telefone: str | None = None,
                      tecnico_id: int | None = None,
                      tecnico_nome: str | None = None) -> dict:
    """Cria o compromisso novo e **só então** apaga o antigo.

    🚨 A ORDEM É A REGRA, e vem da única assimetria deste caminho: se
    apagássemos primeiro e a criação falhasse, a OS ficaria com **zero**
    compromisso -- o técnico perde a visita da agenda e ninguém percebe. Na
    ordem daqui, a falha deixa **dois**: visível, corrigível, e a resposta diz
    qual não saiu.

    ⚠️ O compromisso ganha `id` novo no Harmonit; o antigo deixa de existir.
    🔵 Consequência aceita por ele em 18/11, porque o ERP não dá outro caminho.
    """
    corpo = {
        "numero_os": int(numero_os),
        "inicio": inicio.isoformat() if hasattr(inicio, "isoformat") else inicio,
        "agendamento_id_antigo": int(agendamento_id_antigo),
        "vinculo_id_antigo": int(vinculo_id_antigo),
        "vinculo_criado": bool(vinculo_criado),
        "tecnico_telefone": tecnico_telefone or None,
        "tecnico_id": tecnico_id or None,
        "tecnico_nome": tecnico_nome or None,
    }
    if fim is not None:
        corpo["fim"] = fim.isoformat() if hasattr(fim, "isoformat") else fim
    try:
        if _escrita_na_interna("reagendar"):
            return _postar_na_interna("reagendar", corpo)
        return _depois_de_gravar(_postar("/api/os/reagendar-tecnico", corpo), numero_os)
    except FpslIndisponivel as e:
        return {"ok": False, "reagendou": False, "apagou_o_antigo": False,
                "numero_os": int(numero_os), "motivo": str(e)}


# Os sete campos de endereço, com os nomes do Harmonit. 🚨 `endereco` aqui é a
# RUA, como lá -- e não a linha montada que a mensagem usa. A tradução para
# `logradouro` acontece uma única vez, no `agendamento`.
CAMPOS_DE_ENDERECO = ("cep", "endereco", "numero", "bairro", "cidade", "uf",
                      "complemento")


def endereco_da_os(numero_os: int) -> dict:
    """O endereço estruturado da OS, para pré-preencher o modal.

    🚨 Estoura `FpslIndisponivel` quando a ponte cai: endereço vazio por falha
    de rede faria o operador digitar por cima de um cadastro que existe.
    """
    dados = _da_interna_ou_nada("/api/os/endereco", {"numero_os": int(numero_os)}, "endereco")
    if dados is not None:
        return dados
    return _pedir("/api/os/endereco", {"numero_os": int(numero_os)})


def gravar_endereco_da_os(numero_os: int, endereco: dict,
                          conferir: bool = False) -> dict:
    """Grava o endereço na OS do Harmonit, pela ponte.

    🔵 Pedido dele, 21/10: *"vai enviar para o endereço da OS e salvar ela lá
    no harmonit corretamente"*.

    🚨 DEVOLVE `{"ok": False, "motivo": ...}` EM VEZ DE ESTOURAR, como o
    `agendar_tecnico`: o dono do compromisso é este lado, e a OS não gravada
    não derruba o agendamento -- fica dita.

    ⚠️ Do outro lado isto é uma escrita de OS INTEIRA (o Harmonit não tem
    "atualizar só o endereço"), e lá a rota relê e compara os 39 campos. O
    `fora_do_endereco` da resposta é o que importa quando vem preenchido.
    """
    corpo = {"numero_os": int(numero_os), "conferir": bool(conferir)}
    corpo.update({c: endereco.get(c) for c in CAMPOS_DE_ENDERECO})
    try:
        if _escrita_na_interna("endereco"):
            return _postar_na_interna("endereco", corpo)
        resposta = _postar("/api/os/endereco", corpo)
        return resposta if conferir else _depois_de_gravar(resposta, numero_os)
    except FpslIndisponivel as e:
        return {"ok": False, "numero_os": int(numero_os), "motivo": str(e)}


def clientes_com_os(meses: int = 6, abertas: bool = True) -> dict[str, int]:
    """`harmonit_id` -> quantas OS, para a etapa 2 da aba Agendar.

    🔵 Decisão 5 dele: a etapa do cliente lista **só clientes com OS em aberto**
    nos últimos 6 meses. A chave volta como **texto**, que é o tipo do
    `cliente.harmonit_id` deste lado -- converter aqui evita cast em toda
    junção lá na frente.
    """
    params = {"meses": meses, "abertas": 1 if abertas else 0}
    dados = _da_interna_ou_nada("/api/os/clientes-com-os", params, "clientes")
    if dados is None:
        dados = _pedir("/api/os/clientes-com-os", params)
    return {
        str(c["cliente_id"]): int(c.get("quantas") or 0)
        for c in (dados.get("clientes") or [])
        if c.get("cliente_id") is not None
    }


def criar_os(*, cliente_id: int, tipo_id: int, problema_id: int,
             situacao_id: int, prioridade_id: int, descricao: str,
             produto_servico_id: int | None = None,
             conferir: bool = False) -> dict:
    """Cria a OS de análise do chamado no Harmonit, pela ponte.

    🔵 Decisão D4 dele (29/10): *"todo chamado de suporte abrirá uma OS"*.

    🚨 DEVOLVE `{"ok": False, "motivo": ...}` EM VEZ DE ESTOURAR, como o
    `agendar_tecnico` e o `gravar_endereco_da_os`: o dono do chamado é este
    lado. O cliente já leu *"recebemos"*; derrubar o envio porque o ERP está
    fora do ar transformaria um problema nosso em chamado perdido.

    🚨 `criada` NA RESPOSTA TEM TRÊS VALORES, e o terceiro é o que importa:
    `True` nasceu · `False` não nasceu · **`None` = NÃO SE SABE**. Quem chama
    **não pode tentar de novo** no caso `None`, ou nascem duas OS.

    🚨 TIMEOUT É `None`, NÃO `False`, e foi o erro que eu quase deixei aqui:
    *"não respondeu no tempo"* não quer dizer *"não gravou"* -- a escrita pode
    ter chegado ao Harmonit e a resposta ter se perdido na volta. Dizer `False`
    ali convidaria a retentativa que abre a segunda OS. É o que o `incerto` do
    `_postar` carrega.

    ⚠️ `conferir: true` é ensaio a seco: a ponte monta o corpo, devolve e NÃO
    escreve. Foi assim que o corpo inteiro foi provado antes de a primeira OS
    de verdade existir no ERP.
    """
    corpo = {
        "cliente_id": int(cliente_id),
        "tipo_id": int(tipo_id),
        "problema_id": int(problema_id),
        "situacao_id": int(situacao_id),
        "prioridade_id": int(prioridade_id),
        "descricao": descricao,
        "produto_servico_id": produto_servico_id,
        "conferir": bool(conferir),
    }
    try:
        resposta = _postar("/api/os/criar", corpo)
        return resposta if conferir else _depois_de_gravar(resposta)
    except FpslIndisponivel as e:
        # Ver a advertência do docstring: `None` quando a escrita pode ter
        # chegado, `False` só quando é certo que não chegou.
        return {"ok": False,
                "criada": None if getattr(e, "incerto", False) else False,
                "motivo": str(e)}


def os_por_situacao(desde: str, so_abertas: bool = True,
                    teto: int = 600) -> dict:
    """As OS do ERP por situação, desde a data matriz — o Bloco B.

    🔵 D8 dele: o card do painel é a OS, de qualquer origem. 🔵 D9: a data
    matriz é 24/10/2026 e só o owner a muda.

    🚨 ESTOURA `FpslIndisponivel` quando a ponte cai, e NÃO devolve lista
    vazia: quem chama é o painel, e quadro vazio por falha de rede faria o
    operador concluir que não há trabalho — justo na hora em que há. O painel
    pega a exceção e DIZ que está vendo menos.
    """
    # 🆕 29/12/2026 (passo 3 da saída do Harmonit; dele: "siga para o passo 3, o
    # quadro da Operação"): com `config.os_quadro_fonte` = 'interna', a lista
    # vem da OS INTERNA (FPSL interno), na MESMA forma. Se a interna falhar,
    # cai para o FPSL atual e avisa no log -- o quadro nunca fica sem fonte.
    if _quadro_da_interna():
        try:
            return _por_situacao_da_interna(desde, so_abertas, teto)
        except Exception as e:  # noqa: BLE001
            log.warning("quadro: a OS interna nao respondeu (%s); lendo do FPSL atual", e)
    return _pedir("/api/os/por-situacao",
                  {"desde": desde, "so_abertas": 1 if so_abertas else 0,
                   "teto": teto})


CHAVE_QUADRO_FONTE = "os_quadro_fonte"   # 'interna' = OS interna; outra coisa ou ausente = FPSL atual


def _quadro_da_interna() -> bool:
    # 🚨 Dentro de teste NUNCA: os testes trocam `_pedir` por um duplo, e ir ao
    # serviço de verdade leria produção.
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_QUADRO_FONTE,))
    except Exception:  # noqa: BLE001 -- o interruptor nunca derruba o quadro
        return False
    return bool(linha) and str(linha["valor"]).strip().lower() == "interna"


def _por_situacao_da_interna(desde: str, so_abertas: bool, teto: int) -> dict:
    from . import ponte_fpsl_interno
    r = httpx.get(ponte_fpsl_interno.BASE + "/api/os/por-situacao",
                  params={"desde": desde, "so_abertas": 1 if so_abertas else 0, "teto": teto},
                  headers={"X-Interno-Key": ponte_fpsl_interno._chave()}, timeout=20.0)
    r.raise_for_status()
    corpo = r.json()
    if not isinstance(corpo, dict) or not isinstance(corpo.get("os"), list):
        raise ValueError("resposta da OS interna sem a lista de OS")
    return corpo


# ── 29/12/2026: as outras leituras da OS também vêm da OS interna ────────────
# 🔵 Dele, 29/12: "siga pelos que faltam". Com `config.os_leituras_fonte` =
# 'interna', as OS do cliente, os clientes com OS, o endereço e a ficha DA TELA
# vêm do FPSL interno, na mesma forma. Qualquer falha (fora do ar, OS que ainda
# não chegou lá) cai para o FPSL atual, como sempre foi.
# ⚠️ `ficha_da_os` NÃO muda: quem a chama é o disparo de mensagem ao cliente e
# a auditoria, que precisam do Harmonit ao vivo enquanto ele for a fonte. Muda
# no corte das escritas (passo 4).
CHAVE_LEITURAS_FONTE = "os_leituras_fonte"

# Depois de gravar pela ponte, a OS interna leva alguns segundos para reler
# aquela OS. Nesse intervalo a ficha da tela lê ao vivo, para não mostrar o
# valor de antes logo depois de salvar.
JANELA_AO_VIVO_S = 90.0
_gravadas_agora: dict = {}


def _leituras_da_interna() -> bool:
    # 🚨 Dentro de teste NUNCA: os testes trocam `_pedir` por um duplo.
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_LEITURAS_FONTE,))
    except Exception:  # noqa: BLE001 -- o interruptor nunca derruba a leitura
        return False
    return bool(linha) and str(linha["valor"]).strip().lower() == "interna"


def _ler_da_interna(caminho: str, params: dict, chave: str) -> dict:
    from . import ponte_fpsl_interno
    r = httpx.get(ponte_fpsl_interno.BASE + caminho, params=params,
                  headers={"X-Interno-Key": ponte_fpsl_interno._chave()}, timeout=10.0)
    r.raise_for_status()
    corpo = r.json()
    if not isinstance(corpo, dict) or chave not in corpo:
        raise ValueError(f"resposta da OS interna sem '{chave}'")
    return corpo


def _da_interna_ou_nada(caminho: str, params: dict, chave: str):
    """A resposta da OS interna, ou None para quem chama seguir pelo FPSL atual."""
    if not _leituras_da_interna():
        return None
    try:
        return _ler_da_interna(caminho, params, chave)
    except Exception as e:  # noqa: BLE001
        log.warning("%s: a OS interna nao respondeu (%s); lendo do FPSL atual", caminho, e)
        return None


def _gravada_agora(numero_os) -> bool:
    quando = _gravadas_agora.get(int(numero_os))
    return quando is not None and (time.monotonic() - quando) < JANELA_AO_VIVO_S


def ficha_da_os_da_tela(numero_os: int) -> dict:
    """A ficha do card aberto. Vem da OS interna; cai para a leitura ao vivo
    (`ficha_da_os`) se a interna falhar ou se a OS acabou de ser gravada."""
    if not _gravada_agora(numero_os):
        dados = _da_interna_ou_nada("/api/os/ficha", {"numero_os": int(numero_os)}, "numero_os")
        if dados is not None:
            return dados
    return ficha_da_os(numero_os)


# ── 29/12/2026: a OS interna fica em dia NA HORA ─────────────────────────────
# 🔵 Dele, 29/12: "sim, siga" à saída do Harmonit começando pela situação da OS.
# O quadro lê E grava a situação: para a leitura poder ir para a OS interna, ela
# não pode esperar o espelho de 30 min. Depois de cada escrita que DEU CERTO, o
# espelho do FPSL interno relê só aquela OS no Harmonit (2 leituras) e atualiza
# a OS interna. O Harmonit segue sendo a fonte até o corte: nada é gravado em
# dobro, e por isso não há duas verdades para divergir.
# ⚠️ Interruptor próprio: `config.os_espelho_na_hora` = 'true' liga. Sem a
# linha, fica desligado.
CHAVE_ESPELHO_NA_HORA = "os_espelho_na_hora"
_ESPELHO_PY = os.path.expanduser("~/fpsl_weso/venv/bin/python")
_ESPELHO_RAIZ = os.path.expanduser("~/fpsl_interno")
_ESPELHO_LOG = os.path.expanduser("~/logs/os_espelho.log")


def _espelho_na_hora_ligado() -> bool:
    # 🚨 Teste NUNCA dispara o espelho de verdade (ele lê o Harmonit): os testes
    # da ponte devolvem `ok` com número de OS inventado.
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s",
                         (CHAVE_ESPELHO_NA_HORA,))
    except Exception:  # noqa: BLE001 -- o interruptor nunca derruba a escrita
        return False
    return bool(linha) and str(linha["valor"]).strip().lower() == "true"


def espelhar_na_hora(numero_os) -> bool:
    """Pede ao FPSL interno para reler UMA OS agora. Não espera e NUNCA estoura:
    a escrita no Harmonit já aconteceu, e a rodada de 30 min cobre a falha."""
    if numero_os is None:
        return False
    try:
        numero = int(numero_os)
        if numero > 0:
            _gravadas_agora[numero] = time.monotonic()
        if numero <= 0 or not _espelho_na_hora_ligado():
            return False
        with open(_ESPELHO_LOG, "ab") as saida:
            subprocess.Popen(
                [_ESPELHO_PY, "deploy/espelhar_os_harmonit.py", "uma", str(numero)],
                cwd=_ESPELHO_RAIZ, stdin=subprocess.DEVNULL, stdout=saida,
                stderr=subprocess.STDOUT, start_new_session=True)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("espelho na hora da OS %s não saiu: %s", numero_os, e)
        return False


def _depois_de_gravar(resposta, numero_os=None):
    """As outras 7 escritas da ponte: gravou (`ok`), a OS interna relê aquela OS.
    `numero_os` None = não espelhar (ensaio com `conferir`); na criação o número
    vem na resposta."""
    if isinstance(resposta, dict) and resposta.get("ok"):
        espelhar_na_hora(numero_os if numero_os is not None else resposta.get("numero_os"))
    return resposta


# 🆕 31/12/2026 — AS ESCRITAS DA OS TAMBÉM EXISTEM NA OS INTERNA, CONSTRUÍDAS E DESLIGADAS (dele: "pode começar pelas 8
# escritas"; "deixe-os demais desligados pois quando precisarmos ja temos pronto para migrar"). Um interruptor POR
# ESCRITA: `config.os_escrita_<nome>` = 'interna' manda aquela escrita para o FPSL interno (`/api/ponte-os/<nome>`), com
# o MESMO corpo; a resposta volta com as mesmas chaves. Ausente ou outro valor: Harmonit, pelo FPSL atual, como sempre.
# 🚨 SEM VOLTA AUTOMÁTICA: escrita que falha na interna NÃO é refeita no Harmonit -- gravaria em dois lugares.
# 🚨 Escrita feita na interna NÃO pede "espelho na hora": não há o que trazer do Harmonit, e o espelho de 30 min não
# desfaz o campo (o FPSL interno marca o campo como "daqui" naquela OS).
# Prontas: situação, prioridade, endereço, valores de serviço e a agenda do técnico (agendar, cancelar, reagendar).
# Falta só criar OS, que entra aqui quando a rota dela existir do outro lado.
# 🚨 AS TRÊS DA AGENDA LIGAM JUNTAS: o número do compromisso que o `agendar` devolve é o que o `cancelar` e o `reagendar`
# recebem depois. Compromisso criado na interna não existe no Harmonit, e o de lá a interna acha pelo número de lá.
# 🚨 `os_escrita_valores` só depois de `pagamento_fonte` = 'interna': a trava "OS em lote não muda de valor" olha o
# pagamento do banco de quem grava, e antes disso o lote mora no FPSL atual.
ROTAS_DE_ESCRITA_NA_INTERNA = {"situacao": "/api/ponte-os/situacao", "prioridade": "/api/ponte-os/prioridade",
                               "endereco": "/api/ponte-os/endereco", "valores": "/api/ponte-os/valores-de-servico",
                               "agendar": "/api/ponte-os/agendar-tecnico", "cancelar": "/api/ponte-os/cancelar-agendamento",
                               "reagendar": "/api/ponte-os/reagendar-tecnico"}
ESCRITAS_DA_AGENDA = ("agendar", "cancelar", "reagendar")
CHAVE_DE_ESCRITA = "os_escrita_"          # + o nome da escrita


def _escrita_na_interna(nome: str) -> bool:
    # 🚨 Dentro de teste NUNCA: os testes trocam `_postar` por um duplo.
    if nome not in ROTAS_DE_ESCRITA_NA_INTERNA or "PYTEST_CURRENT_TEST" in os.environ:
        return False
    # as três da agenda têm UM interruptor só (`os_escrita_agenda`): ligar uma sem as outras deixaria compromisso órfão
    chave = "agenda" if nome in ESCRITAS_DA_AGENDA else nome
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_DE_ESCRITA + chave,))
    except Exception:  # noqa: BLE001 -- o interruptor nunca derruba a escrita
        return False
    return bool(linha) and str(linha["valor"]).strip().lower() == "interna"


def _recusa_da_interna(texto: str, causa: str, incerto: bool = False) -> FpslIndisponivel:
    erro = FpslIndisponivel(texto)
    erro.causa = causa
    erro.incerto = incerto
    return erro


def _postar_na_interna(nome: str, corpo: dict) -> dict:
    """A escrita `nome` na OS interna. Estoura `FpslIndisponivel` com `causa` própria: a frase da tela não pode dizer
    "o Harmonit não respondeu" de uma escrita que nem foi ao Harmonit (`M12`)."""
    from . import ponte_fpsl_interno
    try:
        r = httpx.post(ponte_fpsl_interno.BASE + ROTAS_DE_ESCRITA_NA_INTERNA[nome], json=corpo,
                       headers={"X-Interno-Key": ponte_fpsl_interno._chave(), "X-Ponte-Os": "1"}, timeout=20.0)
    except httpx.TimeoutException:
        raise _recusa_da_interna("a OS interna não respondeu no tempo: não se sabe se gravou. Recarregue antes de tentar de novo",
                                 "interna_sem_resposta", incerto=True) from None
    except (httpx.HTTPError, OSError):
        raise _recusa_da_interna("não foi possível falar com a OS interna. Nada foi escrito", "interna_fora_do_ar") from None
    if r.status_code == 404:
        raise _recusa_da_interna(f"a OS {corpo.get('numero_os')} não está na OS interna. Nada foi escrito", "os_fora_da_interna")
    if r.status_code >= 400:
        try:
            detalhe = str(r.json().get("detail") or "")[:300]
        except Exception:  # noqa: BLE001
            detalhe = ""
        raise _recusa_da_interna(f"a OS interna recusou ({r.status_code}){': ' + detalhe if detalhe else ''}. Nada foi escrito", "interna_recusou")
    try:
        return r.json()
    except ValueError:
        raise _recusa_da_interna("a OS interna respondeu algo que não é JSON: não se sabe se gravou", "interna_sem_resposta", incerto=True) from None


def gravar_situacao_da_os(numero_os: int, situacao_id: int,
                          situacao_esperada: int | None = None,
                          conferir_antes: bool = True) -> dict:
    """Escreve a situação da OS no Harmonit, pela ponte — o Bloco D.

    🔵 É o motivo que ele deu para o painel existir: *"hoje ainda não usamos a
    situação da OS, por isso o painel e consulta para atualizar a situação no
    painel"*.

    🚨 DEVOLVE `{"ok": False, "motivo": ...}` EM VEZ DE ESTOURAR, como as outras
    escritas: quem chama registra a passagem com o motivo, e **o registro é o
    ponto** — *"deve ter o log de quem faz o que SEMPRE"*.

    🚨 TIMEOUT VIRA `incerto`, e quem chama NÃO pode tentar de novo às cegas: a
    escrita pode ter chegado ao Harmonit e a resposta ter se perdido na volta.
    Aqui isso sai como `ok: False` com `incerto: True`, e a passagem fica
    gravada dizendo exatamente isso.
    """
    corpo = {
        "numero_os": int(numero_os),
        "situacao_id": int(situacao_id),
        "situacao_esperada": situacao_esperada,
        "conferir_antes": bool(conferir_antes),
    }
    na_interna = _escrita_na_interna("situacao")
    try:
        resposta = _postar_na_interna("situacao", corpo) if na_interna else _postar("/api/os/situacao", corpo)
        if resposta.get("ok") and not na_interna:
            espelhar_na_hora(numero_os)
        # 🔵 Pendência dele, 18/11: a tela recebe a FRASE, não o diagnóstico.
        # ⚠️ O cru fica em `motivo`, intocado: a frase é um acréscimo, nunca
        # uma substituição — quem for depurar precisa do texto do ERP.
        if not resposta.get("ok"):
            resposta["frase"] = frase_da_recusa(resposta)
            resposta["pode_retentar"] = pode_retentar(resposta)
        return resposta
    except FpslIndisponivel as e:
        incerto = bool(getattr(e, "incerto", False))
        # 🚨 Timeout da PONTE (não do Harmonit) é o `incerto`: a escrita pode
        # ter chegado e a resposta ter se perdido. Depois de 18/11 ele passou a
        # ser raro -- o orçamento de 18s/60s existe para a rota desistir antes
        # de nós --, mas raro não é nunca, e quem resolve é a auditoria.
        causa = getattr(e, "causa", None) or ("escrita_sem_resposta" if incerto else "leitura_falhou")
        resposta = {"ok": False, "gravou": None if incerto else False,
                    "incerto": incerto, "numero_os": int(numero_os),
                    "para": int(situacao_id), "causa": causa,
                    "motivo": ("🚨 " if incerto else "") + str(e)}
        resposta["frase"] = frase_da_recusa(resposta)
        resposta["pode_retentar"] = pode_retentar(resposta)
        return resposta


def ficha_da_os(numero_os: int) -> dict:
    """A OS ao vivo, para o card aberto — o Bloco E.

    🔵 Ele: *"onde estão os temas do card, após clicar?"*.

    🚨 ESTOURA `FpslIndisponivel` quando a ponte cai, e NÃO devolve ficha
    vazia: ficha vazia é indistinguível de OS sem dados, e o operador
    concluiria que não há o que ver. Quem chama mostra *"não deu para ler a OS
    agora"*.
    """
    return _pedir("/api/os/ficha", {"numero_os": int(numero_os)})


def gravar_prioridade_da_os(numero_os: int, prioridade_id: int,
                            prioridade_esperada: int | None = None) -> dict:
    """Escreve a prioridade da OS no Harmonit — Bloco F, fase 1.

    ⚠️ Escreve a OS INTEIRA do outro lado; o plano dele já avisava disso.
    🚨 `gravou: None` no timeout, pelo mesmo motivo da situação.
    """
    corpo = {"numero_os": int(numero_os),
             "prioridade_id": int(prioridade_id),
             "prioridade_esperada": prioridade_esperada,
             "conferir_antes": True}
    try:
        if _escrita_na_interna("prioridade"):
            return _postar_na_interna("prioridade", corpo)
        return _depois_de_gravar(_postar("/api/os/prioridade", corpo), numero_os)
    except FpslIndisponivel as e:
        incerto = bool(getattr(e, "incerto", False))
        return {"ok": False, "gravou": None if incerto else False,
                "incerto": incerto, "numero_os": int(numero_os),
                "motivo": ("🚨 " if incerto else "") + str(e)}


# ============================================================================
# SERVIÇO DOS TÉCNICOS — 🔵 a aba 2 do Financeiro, 18/11
# ============================================================================
# 🔵 *"É possível fazer tudo no FPSL com as rotas e etc, mas o painel é aqui."*
# Os dados e os gestos moram no FPSL; daqui saem as chamadas e a tela.
#
# 🚨 **O ORÇAMENTO É O ÚNICO DADO QUE NASCE DESTE LADO**, e é por isso que estas
# funções existem em vez de a tela falar com a ponte direto: 🔵 decisão dele de
# 18/11, o orçamento é o do MoviZap -- a tabela `orcamento`, com numeração
# nossa (hoje nos nº 1 a 4), que liga técnico + lista de OS + total + PDF.
# O FPSL não tem como sabê-lo, e adivinhar seria inventar dado.
#
# ⚠️ E A ETAPA 2322 TAMBÉM É NOSSA: *"Serviço Realizado"* é `pipeline_etapa`,
# não situação do Harmonit. A porta dupla da coluna 2 só fecha se este lado
# disser quais OS estão lá -- é o conserto do funil de 11/11 (70 → 16 → 8 OS).


# 🆕 31/12/2026 — o Serviço dos Técnicos também existe no FPSL INTERNO (o mesmo código, lendo a OS interna), construído
# e DESLIGADO (dele: "deixe-os demais desligados pois quando precisarmos ja temos pronto para migrar"). Com
# `config.pagamento_fonte` = 'interna', TODAS as chamadas do pagamento vão para lá; ausente ou outro valor, FPSL atual.
# 🚨 SEM VOLTA AUTOMÁTICA, ao contrário das leituras da OS: o pagamento tem ESTADO (artefatos, lotes, eventos). Se a
# interna falhar e a chamada caísse no FPSL atual, um "preparar" gravaria num lado e o quadro leria do outro. Falha da
# interna é falha: a tela diz que não conseguiu.
# 🚨 Virar a chave NÃO é só o UPDATE: antes, levar o estado (`~/fpsl_interno/deploy/levar_pagamento_para_o_interno.py`).
CHAVE_PAGAMENTO_FONTE = "pagamento_fonte"


def _pagamento_da_interna() -> bool:
    # 🚨 Dentro de teste NUNCA: os testes trocam `_pedir` e `_postar` por duplos.
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    try:
        linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_PAGAMENTO_FONTE,))
    except Exception:  # noqa: BLE001 -- o interruptor nunca derruba a tela
        return False
    return bool(linha) and str(linha["valor"]).strip().lower() == "interna"


def _pagamento_na_interna(metodo: str, caminho: str, dados: dict | None) -> dict:
    """Uma chamada ao pagamento do FPSL interno. Estoura `FpslIndisponivel`, com as mesmas frases da ponte."""
    from . import ponte_fpsl_interno
    try:
        r = httpx.request(
            metodo, ponte_fpsl_interno.BASE + "/api/pagamento" + caminho,
            params=(dados or None) if metodo == "GET" else None,
            json=(dados or {}) if metodo != "GET" else None,
            # 🚨 `X-Ponte-Pagamento`: sem ele o FPSL interno responde 404. A passagem genérica
            # (`/api/fpsl-interno/...`) não o manda, e por isso quem tem tela do Operacional não alcança o pagamento.
            headers={"X-Interno-Key": ponte_fpsl_interno._chave(), "X-Ponte-Pagamento": "1"},
            timeout=60.0)
    except (httpx.HTTPError, OSError):
        raise FpslIndisponivel("não foi possível falar com o FPSL interno (pagamento)") from None
    if r.status_code >= 400:
        raise FpslIndisponivel(f"o FPSL interno respondeu {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise FpslIndisponivel("o FPSL interno respondeu algo que não é JSON") from None


def _pagamento(caminho: str, corpo: dict) -> dict:
    """Uma chamada à ponte de pagamento. 🚨 Recusa é resposta, não exceção."""
    try:
        if _pagamento_da_interna():
            return _pagamento_na_interna("POST", caminho, corpo)
        return _postar("/api/pagamento" + caminho, corpo)
    except FpslIndisponivel as e:
        return {"ok": False, "motivo": str(e)}


def _orcamento_por_os() -> dict:
    """`numero_os` -> número do orçamento, a partir de `orcamento.ordens_os`.

    🚨 UMA CONSULTA PARA TODOS, e não uma por artefato: a coluna 1 tem 58
    artefatos hoje, e uma ida ao banco por card seria N+1 numa tela que abre
    com o quadro inteiro -- o mesmo motivo do `quantas_observacoes`.

    ⚠️ `ordens_os` é uma LISTA: um orçamento pode cobrir várias OS (o nº 3
    cobre a 17015 e a 17016). Então a chave é a OS, e o valor é o orçamento --
    nunca o contrário.
    """
    mapa: dict[int, dict] = {}
    # 🆕 09/12 (M9): orçamento CANCELADO não vale como vínculo -- o anterior
    # válido da mesma OS volta a ser o que o card mostra (o mapa guarda o
    # último por `numero`, então basta não ler o cancelado).
    from movizap import orcamento as _orc
    valido = " AND cancelado_em IS NULL" if _orc.tem_cancelamento() else ""
    for linha in banco.varios(
            "SELECT numero, ordens_os, total_centavos FROM orcamento "
            " WHERE ordens_os IS NOT NULL" + valido + " ORDER BY numero"):
        for numero_os in (linha["ordens_os"] or []):
            try:
                mapa[int(numero_os)] = {
                    "numero": int(linha["numero"]),
                    # 🔵 25/11: O TOTAL VEM JUNTO. Ele: *"orcamento nao e
                    # impedimento e apenas vinculo demonstrado para operador
                    # auditar em tela"*. Auditar e COMPARAR, e sem o total o
                    # operador teria de abrir outra tela para saber quanto era.
                    # ⚠️ O orcamento guarda CENTAVOS; a divisao fica aqui para
                    # a tela nao precisar saber disso.
                    "total": float(linha["total_centavos"] or 0) / 100.0,
                }
            except (TypeError, ValueError):
                continue
    return mapa


def _os_na_etapa_nossa() -> list[int]:
    """As OS que estão na etapa NOSSA 2322 (*"Serviço Realizado"*).

    🚨 É A PORTA DUPLA DA COLUNA 2, e é o conserto do funil que ele mandou
    medir em 11/11: o Fechamento antigo exigia **só** a situação 15694 do
    Harmonit, e foi isso que derrubou 70 OS para 16, e 16 para 8.
    """
    return [l["numero_os"] for l in banco.varios(
        "SELECT numero_os FROM pipeline_card "
        " WHERE etapa_id = %s AND numero_os IS NOT NULL AND desfecho IS NULL",
        (ETAPA_SERVICO_REALIZADO,))]


# 🚨 A etapa NOSSA *"Serviço Realizado"*, na aba da Operação. ⚠️ O número é
# dado, não escolha: ela nasceu na migração 105 e o `paineis` já a conhece.
ETAPA_SERVICO_REALIZADO = 2322


def quadro_do_pagamento() -> dict:
    """As cinco colunas, com o orçamento preenchido deste lado.

    🔵 A ordem que ele pediu no card é **Orçamento — OS — TERMO**, e o primeiro
    só existe aqui.
    """
    quadro = _pagamento_get("/quadro")
    orcamentos = _orcamento_por_os()
    for coluna in quadro.get("colunas") or []:
        for card in coluna.get("cards") or []:
            for a in card.get("artefatos") or []:
                # ⚠️ O que já veio persistido do FPSL (gravado no `preparar`)
                # MANDA: a partir da coluna 2 o número é o que foi usado, e
                # não o que o cruzamento diria hoje. Orçamento emitido depois
                # não pode reescrever o que já foi para o arquivo.
                achado = orcamentos.get(a.get("numero_os")) or {}
                if a.get("orcamento_numero") is None:
                    a["orcamento_numero"] = achado.get("numero")
                # ⚠️ O total so acompanha o NUMERO que a tela mostra: se o
                # numero veio persistido do FPSL e o cruzamento de hoje aponta
                # para outro orcamento, mostrar o total do outro seria a tela
                # comparando com o valor errado (`M12`).
                if (a.get("orcamento_numero")
                        and a.get("orcamento_numero") == achado.get("numero")):
                    a["orcamento_total"] = achado.get("total")
                # 🔵 *"Entra, e o card diz que falta"* -- a ausência fica à
                # vista em amarelo, e não vira artefato inexistente.
                a["sem_orcamento"] = a.get("orcamento_numero") is None
    return quadro


def trazer_os_do_pedido(numeros: list[int], *, pedido: str | None = None,
                        por: str | None = None) -> dict:
    """🆕 11/12, dele: *"se houver pedido de técnico de OS antes da data corte,
    consulte apenas ela"*. Pede ao FPSL que traga para o quadro SÓ estas OS,
    sem olhar a data de corte; as anteriores a ele ficam marcadas e a tela
    informa. Devolve `{"ok", "os": {numero: no_quadro|sem_valor|fora_do_cache}}`.
    🚨 Recusa é resposta: FPSL fora do ar devolve `ok: False`, nunca exceção."""
    return _pagamento("/varrer", {"horas": None,
                                  "os_do_pedido": [int(n) for n in numeros],
                                  "pedido": pedido, "por": por})


def gravar_valores_de_servico(numero_os: int, pagamento: float, km: float, *,
                              por: str | None = None, detalhe: str | None = None,
                              conferir: bool = False) -> dict:
    """🆕 11/12, dele: *"no ato de salvá-lo já dispara alteração do valor para a
    OS"*. Pede ao FPSL que ponha na OS do Harmonit o PAGAMENTO DE TECNICO e o KM
    que o orçamento diz (em REAIS). Lá a rota altera só linha `cobrar: false`,
    nunca remove, é tudo ou nada, relê para provar, e recusa OS que já entrou
    em lote. 🚨 Devolve `{"ok": False, "motivo"}` em vez de estourar."""
    corpo = {"numero_os": int(numero_os), "pagamento": round(float(pagamento), 2),
             "km": round(float(km), 2), "por": por, "detalhe": detalhe,
             "conferir": bool(conferir)}
    try:
        if _escrita_na_interna("valores"):
            return _postar_na_interna("valores", corpo)
        resposta = _postar("/api/os/valores-de-servico", corpo)
        return resposta if conferir else _depois_de_gravar(resposta, numero_os)
    except FpslIndisponivel as e:
        return {"ok": False, "gravou": False, "numero_os": int(numero_os),
                "causa": "fpsl", "motivo": str(e)}


def _pagamento_get(caminho: str, params: dict | None = None) -> dict:
    try:
        if _pagamento_da_interna():
            return _pagamento_na_interna("GET", caminho, params or {})
        return _pedir("/api/pagamento" + caminho, params or {})
    except FpslIndisponivel:
        # 🚨 QUADRO VAZIO NUNCA: a tela diz que não conseguiu ler, como o
        # painel da Operação faz. Vazio silencioso faria o operador concluir
        # que não há pagamento a preparar -- justo quando há.
        raise


def preparar_pagamentos(artefatos: list[int], *, por: str | None = None) -> dict:
    """🔵 *"Os itens flegados e clicados em preparar"*.

    🚨 **O ORÇAMENTO VAI JUNTO, e é aqui que ele se torna persistente**: do
    `preparar` em diante o número é o que vai ao arquivo do Procfy como *"Nº de
    Documento"*, e o cruzamento não é refeito -- orçamento emitido depois não
    reescreve o que já foi.
    """
    orcamentos = _orcamento_por_os()
    quadro = _pagamento_get("/quadro")
    por_id = {a["id"]: a for coluna in (quadro.get("colunas") or [])
              for card in (coluna.get("cards") or [])
              for a in (card.get("artefatos") or [])}
    # ⚠️ O mapa passou a devolver DICIONARIO (o total veio junto), e o FPSL
    # espera um NUMERO aqui: mandar o dicionario gravaria `{...}` como numero do
    # orcamento no artefato. Quem devolve -> quem grava -> quem le, os tres no
    # mesmo patch.
    corpo = [{"id": i,
              "orcamento_numero": (orcamentos.get(
                  (por_id.get(i) or {}).get("numero_os")) or {}).get("numero")}
             for i in artefatos]
    return _pagamento("/preparar", {"artefatos": corpo, "por": por})


def conferir_situacao(artefato_id: int) -> dict:
    """🔵 *"A preparação vai trazer essas situações a tela"*, com a porta dupla."""
    return _pagamento("/conferir-situacao",
                      {"artefato_id": artefato_id,
                       "etapas_nossas": _os_na_etapa_nossa()})


def dar_ciente(artefato_id: int, *, por: str | None = None) -> dict:
    return _pagamento("/ciente", {"artefato_id": artefato_id, "por": por})


def devolver_artefato(artefato_id: int, justificativa: str, *,
                      por: str | None = None) -> dict:
    """🔵 *"devolvido ao card na coluna de Movimentação abrindo um campo de
    justificativa"*. 🚨 Sempre para a coluna 1, de qualquer etapa."""
    return _pagamento("/devolver", {"artefato_id": artefato_id,
                                    "justificativa": justificativa,
                                    "por": por})


def devolver_lote(lote_id: int, justificativa: str, *,
                  por: str | None = None) -> dict:
    """🔵 *"Excluir o card inteiro devolvendo tudo à coluna 1, com
    justificativa única"* -- tarefa 2.4.

    🚨 A MESMA justificativa vai em TODOS os itens, e é o lado do FPSL que
    aplica artefato por artefato, pela regra que já existia. Aqui só se
    transporta -- repartir a decisão em dois lugares faria as duas divergirem.
    """
    return _pagamento("/devolver-lote", {"lote_id": lote_id,
                                         "justificativa": justificativa,
                                         "por": por})


def reabrir_lote(lote_id: int, *, por: str | None = None) -> dict:
    """🔵 *"Reabrir na coluna 5 e gerar o arquivo de novo"* -- tarefa 2.5."""
    return _pagamento("/reabrir", {"lote_id": lote_id, "por": por})


def auditar_lote(lote_id: int, *, por: str | None = None) -> dict:
    return _pagamento("/auditar", {"lote_id": lote_id, "por": por})


def datascope_do_artefato(artefato_id: int) -> dict:
    return _pagamento("/datascope", {"artefato_id": artefato_id})


def escrita_no_datascope() -> dict:
    """O interruptor da escrita no DataScope, lido do FPSL."""
    return _pagamento_get("/datascope-escrita")


def definir_escrita_no_datascope(ligada: bool) -> dict:
    """🚨 Ligar autoriza escrita em sistema de TERCEIRO (webhook deles + push
    para o tecnico). Quem liga e quem usa a tela, e a tela avisa antes."""
    return _pagamento("/datascope-escrita", {"ligada": bool(ligada)})


def aprovar_no_datascope(artefato_id: int, *, por: str | None = None) -> dict:
    """"Aprovado analise tecnica" na resposta do DataScope desta OS."""
    return _pagamento("/datascope-aprovar",
                      {"artefato_id": artefato_id, "por": por})


def guardar_comprovante(artefato_id: int, *, arquivo=None, valor=None,
                        dispensa=None, por: str | None = None) -> dict:
    return _pagamento("/comprovante", {
        "artefato_id": artefato_id, "arquivo": arquivo, "valor": valor,
        "dispensa": dispensa, "por": por})


def revalidar_lote(lote_id: int, *, por: str | None = None) -> dict:
    """🔵 O botão **[ atualizar ]** de todo card. 🚨 Não move nada."""
    return _pagamento("/revalidar", {"lote_id": lote_id, "por": por,
                                     "etapas_nossas": _os_na_etapa_nossa()})


# 🔴 OS QUATRO DO CADASTRO DO PROCFY, que vivem no `/config` (a casa de todo
# interruptor, `CFG_7.1`) e nascem VAZIOS.
# 🔵 Decisão dele, 18/11: *"pode gerar com elas em branco nesse momento, pois
# podem preencher a mão por informação confidencial ou depois nos passar"*.
# ⚠️ O arquivo SAI com elas vazias, e a resposta diz quais saíram assim.
CHAVES_DO_PROCFY = ("procfy_categoria", "procfy_conta_bancaria",
                    "procfy_modo_pagamento", "procfy_centro_de_custo",
                    "procfy_tags")


def procfy_da_ficha(tecnico_id) -> dict:
    """O que a FICHA DO TÉCNICO sabe das colunas do Procfy.

    🔵 Ele, 25/11: *"do procfy da para pegar esses dados da ficha do tecnico se
    tiver, se não sai em branco mesmo"*.

    📏 O elo foi medido: `contato.harmonit_tecnico_id` liga o `tecnico_id` do
    artefato (que é o `usuarioId` do Harmonit) ao contato do MoviZap, e a ficha
    é por `contato_id`.

    | coluna do Procfy | de onde vem |
    |---|---|
    | Modo de pagamento | `tecnico_ficha.pagamento_forma` |
    | Contas bancárias | `tecnico_ficha.pagamento_dados` |
    | Categoria · Centro de Custo | **não existem na ficha** -- saem em branco |

    ⚠️ **Devolve só o que está PREENCHIDO.** Campo vazio não entra no
    dicionário: se entrasse como `""`, apagaria um valor do `/config` -- e
    "não sei" não pode sobrescrever "sei".
    """
    if not tecnico_id:
        return {}
    try:
        alvo = int(tecnico_id)
    except (TypeError, ValueError):
        return {}
    linha = banco.um(
        """SELECT f.pagamento_forma, f.pagamento_dados
             FROM contato c
             JOIN tecnico_ficha f ON f.contato_id = c.id
            WHERE c.harmonit_tecnico_id = %s
            ORDER BY c.id LIMIT 1""", (alvo,))
    if not linha:
        return {}
    achado = {}
    for chave, campo in (("procfy_modo_pagamento", "pagamento_forma"),
                         ("procfy_conta_bancaria", "pagamento_dados")):
        valor = (linha[campo] or "").strip()
        if valor:
            achado[chave] = valor
    return achado


def _config_do_procfy(cfg: dict | None = None, tecnico_id=None) -> dict:
    """⚠️ A config chega por PARÂMETRO quando o teste a fornece: a régua de
    19/10 é que teste não lê nem escreve a `config` real.

    🚨 **A FICHA DO TÉCNICO GANHA DO `/config` GLOBAL**, e é declarado: ela é
    por técnico, e dado por técnico é mais específico que um valor único para
    todos. O `/config` segue valendo para quem não tem ficha preenchida.
    """
    if cfg is not None:
        base = {c: (cfg.get(c) or "") for c in CHAVES_DO_PROCFY}
    else:
        linhas = banco.varios(
            "SELECT chave, valor FROM config WHERE chave = ANY(%s)",
            (list(CHAVES_DO_PROCFY),))
        achado = {l["chave"]: (l["valor"] or "") for l in linhas}
        base = {c: achado.get(c, "") for c in CHAVES_DO_PROCFY}
    for chave, valor in procfy_da_ficha(tecnico_id).items():
        if chave in base:
            base[chave] = valor
    return base


def previa_do_arquivo(lote_id: int, *, cfg: dict | None = None,
                     tecnico_id=None) -> dict:
    """🔵 *"dentro deles um resumo dos artefatos que vão para pagamento"*.

    ⚠️ NÃO move card: ver o resumo é leitura.
    ⚠️ `tecnico_id` entra para a prévia dizer a MESMA coisa que o arquivo vai
    dizer: prévia que mostra coluna vazia e arquivo que sai preenchido (ou o
    contrário) é a tela mentindo sobre o que vai acontecer.
    """
    return _pagamento("/previa-do-arquivo",
                      {"lote_id": lote_id,
                       "config": _config_do_procfy(cfg, tecnico_id)})


def montar_arquivo(lote_id: int, *, por: str | None = None,
                   cfg: dict | None = None, tecnico_id=None) -> dict:
    """🔵 *"o botão de ação da vez é 'Montar Arquivo'"*."""
    return _pagamento("/montar-arquivo",
                      {"lote_id": lote_id, "por": por,
                       "config": _config_do_procfy(cfg, tecnico_id)})


def enviar_pagamento(lote_id: int, *, por: str | None = None) -> dict:
    return _pagamento("/enviar", {"lote_id": lote_id, "por": por})
