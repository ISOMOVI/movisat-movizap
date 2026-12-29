"""Preferência de cada pessoa — hoje, os atalhos de teclado.

Pedido dele em 28/08: *"crie nas configurações tela de atalhos e interruptor
desligado para eles e permita edição por lá também"*.

🚨 O PEDIDO NASCEU DE UMA PERGUNTA DELE QUE DERRUBOU UM RECURSO MEU: *"quem
pediu esses atalhos? ou eles já são nativos do WhatsApp?"*. Ninguém pediu, e
não são: `j`/`k` vêm do Gmail (e antes, do `vi`). Eu os levei para a Caixa de
entrada -- a tela que ELE escolheu entre cinco mockups para parecer o WhatsApp.
Convenção de Gmail numa tela que existe para parecer WhatsApp.

⚠️ E um deles agia sem perguntar: `a` assumia a conversa direto, com 380
conversas sem dono e nove pessoas testando.

🚨 OS ATALHOS NASCEM DESLIGADOS, e para eles ausência de linha significa
desligado. Quem nunca abriu a tela não tem atalho -- que é o risco que este
módulo veio fechar.

⚠️ O `enviar_com_enter` É A EXCEÇÃO desde 22/09: mesma tabela, e para ele a
ausência significa LIGADO. Ver o comentário de `CHAVE_ENTER_ENVIA`.
"""
import json
import logging

from . import banco

log = logging.getLogger(__name__)

CHAVE_LIGADOS = "atalhos_ligados"
CHAVE_TECLAS = "atalhos_teclas"

# 🟢 Pedido da Erika (15/09): *"permitir enviar a mensagem pela tecla Enter e
# não apenas no botão azul"*, e a sugestão dela mesma de que isso fosse
# configurável por pessoa -- que é exatamente o desenho que a CFG_6.1 já usa.
#
# 🔵 NASCE LIGADA DESDE 22/09, por decisão dele: *"mudar o envio para todos
# pelo 'enter' conforme a opção no perfil"*.
#
# 🚨 ATÉ 22/09 NASCIA DESLIGADA, e o motivo continua VALENDO: na Caixa de
# entrada o Enter MANDA A MENSAGEM PARA O CLIENTE, e não volta. O que mudou
# não foi o risco, foi a porta -- `CFG_10.1` e `CFG_6.1` eram inalcançáveis
# (ver o comentário da `CFG_0.1` em `telas.py`), então "quem quiser, liga"
# nunca foi uma escolha real: 9 dos 10 atendentes não tinham como chegar lá.
# Ligar por padrão só é aceitável PORQUE a porta abriu no mesmo dia -- as duas
# mudanças sobem juntas, e separá-las tira de quem não quiser o direito de
# desligar.
CHAVE_ENTER_ENVIA = "enviar_com_enter"

# 🚨 O CATÁLOGO VIVE NO BACKEND, e a tela o consome. Duplicá-lo no navegador
# criaria duas verdades, e a que o operador vê seria a errada -- é a mesma
# família do defeito de 17/08, em que a sidebar lia um contrato de JSON que o
# servidor tinha deixado de cumprir.
#
# ⚠️ `perigo` marca o que MUDA ESTADO sem perguntar. A tela usa isso para
# avisar antes de a pessoa ligar, em vez de ela descobrir apertando.
ATALHOS = [
    {"acao": "proxima", "tela": "WhatsApp", "padrao": "j",
     "descricao": "Próxima conversa", "perigo": False},
    {"acao": "anterior", "tela": "WhatsApp", "padrao": "k",
     "descricao": "Conversa anterior", "perigo": False},
    {"acao": "buscar", "tela": "WhatsApp", "padrao": "/",
     "descricao": "Ir para o campo de busca", "perigo": False},
    {"acao": "assumir", "tela": "WhatsApp", "padrao": "a",
     "descricao": "Assumir a conversa aberta",
     "perigo": True,
     "aviso": "Assume na hora, sem perguntar. A conversa passa a ser sua."},
    {"acao": "concluir", "tela": "WhatsApp", "padrao": "c",
     "descricao": "Abrir o concluir atendimento",
     "perigo": False,
     "aviso": "Abre a janela de concluir; quem conclui é o botão dela."},
    {"acao": "email_proxima", "tela": "E-mail", "padrao": "j",
     "descricao": "Próxima mensagem", "perigo": False},
    {"acao": "email_anterior", "tela": "E-mail", "padrao": "k",
     "descricao": "Mensagem anterior", "perigo": False},
    {"acao": "email_responder", "tela": "E-mail", "padrao": "r",
     "descricao": "Responder", "perigo": False},
    {"acao": "email_arquivar", "tela": "E-mail", "padrao": "e",
     "descricao": "Arquivar a mensagem aberta",
     "perigo": True,
     "aviso": "Arquiva na hora, sem perguntar."},
    {"acao": "email_nao_lida", "tela": "E-mail", "padrao": "u",
     "descricao": "Marcar como não lida", "perigo": False},
    {"acao": "email_estrela", "tela": "E-mail", "padrao": "s",
     "descricao": "Ligar/desligar a estrela", "perigo": False},
]

_ACOES = {a["acao"] for a in ATALHOS}
_PADRAO = {a["acao"]: a["padrao"] for a in ATALHOS}

# ⚠️ Uma tecla, sem modificador. `Ctrl`/`Alt`/`Cmd` são do navegador e o
# manipulador já os recusa; aceitar aqui prometeria o que a tela não cumpre.
_PROIBIDAS = {" ", "Enter", "Escape", "Tab", "Backspace"}


def _ler(atendente_id: int, chave: str) -> str | None:
    linha = banco.um(
        "SELECT valor FROM preferencia_atendente WHERE atendente_id = %s "
        "AND chave = %s", (atendente_id, chave))
    return linha["valor"] if linha else None


def _gravar(atendente_id: int, chave: str, valor: str) -> None:
    banco.executar(
        """INSERT INTO preferencia_atendente (atendente_id, chave, valor)
           VALUES (%s, %s, %s)
           ON CONFLICT (atendente_id, chave)
           DO UPDATE SET valor = EXCLUDED.valor, atualizado_em = now()""",
        (atendente_id, chave, valor))


def dos_atalhos(atendente_id: int | None) -> dict:
    """O que a tela precisa: se estão ligados, e a tecla de cada ação.

    ⚠️ Sem atendente (conta sem vínculo de atendimento) devolve o catálogo
    desligado, em vez de estourar: a tela existe para todo mundo.
    """
    ligados = False
    teclas = dict(_PADRAO)
    if atendente_id:
        bruto = _ler(atendente_id, CHAVE_LIGADOS)
        ligados = bruto == "true"
        guardadas = _ler(atendente_id, CHAVE_TECLAS)
        if guardadas:
            try:
                # ⚠️ Só sobrescreve ação CONHECIDA. Chave estranha guardada por
                # versão antiga não vira atalho fantasma.
                for acao, tecla in (json.loads(guardadas) or {}).items():
                    if acao in _ACOES and tecla:
                        teclas[acao] = tecla
            except (ValueError, TypeError):
                log.warning("atalhos_teclas ilegível para atendente %s -- "
                            "usando o padrão", atendente_id)
    return {
        "ligados": ligados,
        "teclas": teclas,
        "catalogo": ATALHOS,
        # Viaja junto porque mora na mesma tela e é a mesma pergunta ("o que o
        # teclado faz pra mim"): uma chamada a menos por carregamento de tela.
        "enviar_com_enter": enviar_com_enter(atendente_id),
    }


def enviar_com_enter(atendente_id: int | None) -> bool:
    """Se Enter manda a mensagem para esta pessoa. Sem linha = LIGADO (22/09).

    🚨 O TESTE É `!= "false"`, NÃO `== "true"`. Ausência de linha passou a
    significar ligado, e é isso que entrega o pedido dele sem migrar dado
    nenhum: quem nunca mexeu (9 dos 10) ganha o comportamento, quem já tinha
    `"true"` continua igual, e quem desligar grava `"false"` e fica desligado.

    ⚠️ Sem `atendente_id` continua DESLIGADO. Não é a mesma pergunta: aqui não
    há pessoa, e uma tecla que manda para o cliente não se liga por omissão de
    identidade.
    """
    if not atendente_id:
        return False
    return _ler(atendente_id, CHAVE_ENTER_ENVIA) != "false"


def definir_enviar_com_enter(atendente_id: int, ligado: bool) -> dict:
    _gravar(atendente_id, CHAVE_ENTER_ENVIA, "true" if ligado else "false")
    log.info("enviar-com-enter %s para o atendente %s",
             "LIGADO" if ligado else "desligado", atendente_id)
    return dos_atalhos(atendente_id)


def ligar_atalhos(atendente_id: int, ligados: bool) -> dict:
    _gravar(atendente_id, CHAVE_LIGADOS, "true" if ligados else "false")
    log.info("atalhos %s para o atendente %s",
             "LIGADOS" if ligados else "desligados", atendente_id)
    return dos_atalhos(atendente_id)


def definir_teclas(atendente_id: int, teclas: dict) -> dict:
    """Troca as teclas. Valida antes de gravar, nunca depois.

    🚨 DUAS AÇÕES COM A MESMA TECLA NA MESMA TELA É RECUSA. Sem isto, `j` para
    "próxima" e para "assumir" faria a pessoa assumir conversa tentando andar
    na lista -- e ela não teria como saber por quê.
    """
    limpas = {}
    for acao, tecla in (teclas or {}).items():
        if acao not in _ACOES:
            return {"ok": False, "motivo": f"Ação desconhecida: {acao!r}."}
        tecla = str(tecla or "").strip()
        if len(tecla) != 1 or tecla in _PROIBIDAS:
            return {"ok": False,
                    "motivo": f"{tecla!r} não serve: use UMA tecla, e não "
                              f"espaço, Enter, Esc, Tab nem Backspace."}
        limpas[acao] = tecla

    final = dict(_PADRAO)
    final.update(limpas)
    por_tela: dict[str, dict] = {}
    for item in ATALHOS:
        tela = item["tela"]
        tecla = final[item["acao"]]
        if tecla in por_tela.setdefault(tela, {}):
            outra = por_tela[tela][tecla]
            return {"ok": False,
                    "motivo": f"A tecla {tecla!r} está em duas ações da tela "
                              f"{tela}: {outra} e {item['descricao']}."}
        por_tela[tela][tecla] = item["descricao"]

    _gravar(atendente_id, CHAVE_TECLAS, json.dumps(limpas, ensure_ascii=False))
    log.info("atalhos do atendente %s redefinidos: %s", atendente_id, limpas)
    return {"ok": True, **dos_atalhos(atendente_id)}


# ============================================================================
# NOTIFICAÇÕES — 24/09
# ============================================================================
# 🔵 *"cada um poderá ajustar o seu tom, volume - com minimo de 1 (1 até 5)"*.
# Gosto da pessoa: mora aqui. O liga/desliga é do owner e mora em
# `atendente.notificacao_ativa` (054).

CHAVE_NOTIF_TOM = "notificacao_tom"
CHAVE_NOTIF_VOLUME = "notificacao_volume"
# 🆕 09/12, dele: *"biblioteca com mais opções de som de notificação"*. Os 4
# de 24/09 ficam (quem já escolheu um não perde a escolha); os 7 novos são
# gerados no navegador como os antigos (`frontend/src/util/som.js`), sem
# arquivo de áudio e sem licença. A lista daqui e a de lá andam juntas.
TONS = ("classico", "suave", "sino", "alerta",
        "gota", "duplo", "campainha", "marimba", "pulso", "subida", "cristal")
TOM_PADRAO = "classico"
VOLUME_PADRAO = 3


def notificacao(atendente_id: int | None) -> dict:
    if not atendente_id:
        return {"tom": TOM_PADRAO, "volume": VOLUME_PADRAO}
    tom = _ler(atendente_id, CHAVE_NOTIF_TOM)
    try:
        volume = int(_ler(atendente_id, CHAVE_NOTIF_VOLUME) or VOLUME_PADRAO)
    except ValueError:
        volume = VOLUME_PADRAO
    return {"tom": tom if tom in TONS else TOM_PADRAO,
            "volume": min(5, max(1, volume))}


def definir_notificacao(atendente_id: int, tom: str, volume: int) -> dict:
    """⚠️ SEM MUDO: o volume vai de 1 a 5, e o 1 é o mínimo pedido por ele.
    Quem não deve ouvir é decisão do owner, não de um volume zero."""
    if tom not in TONS:
        return {"ok": False, "motivo": f"Tom inválido. Vale: {', '.join(TONS)}."}
    if not 1 <= int(volume) <= 5:
        return {"ok": False, "motivo": "O volume vai de 1 a 5."}
    _gravar(atendente_id, CHAVE_NOTIF_TOM, tom)
    _gravar(atendente_id, CHAVE_NOTIF_VOLUME, str(int(volume)))
    return {"ok": True, **notificacao(atendente_id)}

# ============================================================================
# ESCALA DA FONTE — 09/12
# ============================================================================
# 🔵 Dele: *"opção de aumentar o tamanho das fontes em +1, +2 e +3 e salvar e
# ficar, deve redimensionar certamente se o usuário assim quiser"*.
# 0 = normal. Guardada aqui (por pessoa, no servidor) para valer em qualquer
# máquina: a sessão devolve a escala e a tela a aplica no login
# (`frontend/src/util/fonte.js`). O tamanho de verdade mora nos tokens
# (`--escala` em `tokens.css`).
CHAVE_ESCALA_FONTE = "escala_fonte"
ESCALAS_FONTE = (0, 1, 2, 3)


def escala_fonte(atendente_id: int | None) -> int:
    if not atendente_id:
        return 0
    try:
        n = int(_ler(atendente_id, CHAVE_ESCALA_FONTE) or 0)
    except ValueError:
        return 0
    return n if n in ESCALAS_FONTE else 0


def definir_escala_fonte(atendente_id: int, escala: int) -> dict:
    try:
        n = int(escala)
    except (TypeError, ValueError):
        n = -1
    if n not in ESCALAS_FONTE:
        return {"ok": False, "motivo": "A fonte vai de Normal a +3."}
    _gravar(atendente_id, CHAVE_ESCALA_FONTE, str(n))
    return {"ok": True, "escala": n}


# ============================================================================
# 🆕 09/12 (noite) — A APARÊNCIA DA PESSOA: fundo do menu, letra e fonte
# ============================================================================
# 🔵 Dele: *"propor para cada usuario customizar o seu de acordo com o fundo,
# cor da fonte, fonte ja que ja temos o tamanho, porem com opções limitadas"* ·
# fontes *"a inter mesmo, mas funcionando, Arial, Roboto"* · fundo nas *"cores
# da logo da Movisat"* · *"a cor da letra que pode ser preto ou branco"* · e o
# topo do menu acompanha a cor, inteiro. Mockup aprovado em 09/12.
#
# 🚨 A COMBINAÇÃO É CONFERIDA AQUI, não só na tela: fundo e letra precisam de
# contraste de 4,5:1 (norma do texto). Com as cores da logo, cada fundo tem
# UMA letra que passa -- a tabela abaixo é o resultado medido, e a tela
# bloqueia a outra. Guardada como as outras preferências (por pessoa, no
# servidor), para valer em qualquer máquina: a sessão devolve e a tela aplica.
FUNDOS_MENU = {
    # chave: (hex, letra que passa 4,5:1)
    "navy": ("#04034D", "branco"),
    "preto": ("#141414", "branco"),
    "vermelho": ("#D52B2B", "branco"),
    "vinho": ("#B8235A", "branco"),
    "laranja": ("#E8792B", "preto"),
    "amarelo": ("#F2C318", "preto"),
    "verde": ("#8CC63F", "preto"),
    "azul": ("#3FA6DE", "preto"),
}
LETRAS_MENU = ("branco", "preto")
FONTES = ("inter", "arial", "roboto")
APARENCIA_PADRAO = {"fundo": "navy", "letra": "branco", "fonte": "inter"}
CHAVE_APARENCIA = "aparencia"


def aparencia(atendente_id: int | None) -> dict:
    """A aparência gravada, ou o padrão. Valor estranho no banco vira padrão.

    🆕 18/12: traz também o PERFIL DE CORES (`cores`, ou `None` = o painel de
    sempre). É por aqui que ele chega à sessão (`/api/eu` devolve esta função)
    e vale no login, em qualquer máquina.
    """
    if not atendente_id:
        return {**APARENCIA_PADRAO, "cores": None}
    bruto = _ler(atendente_id, CHAVE_APARENCIA) or ""
    partes = dict(p.split("=", 1) for p in bruto.split(";") if "=" in p)
    fundo = partes.get("fundo") if partes.get("fundo") in FUNDOS_MENU else "navy"
    letra = partes.get("letra") if partes.get("letra") in LETRAS_MENU else None
    if letra != FUNDOS_MENU[fundo][1]:
        letra = FUNDOS_MENU[fundo][1]
    fonte = partes.get("fonte") if partes.get("fonte") in FONTES else "inter"
    return {"fundo": fundo, "letra": letra, "fonte": fonte, "cores": cores_da_pessoa(atendente_id)}


def definir_aparencia(atendente_id: int, fundo: str, letra: str, fonte: str) -> dict:
    if fundo not in FUNDOS_MENU:
        return {"ok": False, "motivo": "Fundo fora das cores oferecidas."}
    if letra not in LETRAS_MENU:
        return {"ok": False, "motivo": "A letra do menu é preta ou branca."}
    if FUNDOS_MENU[fundo][1] != letra:
        return {"ok": False, "motivo": "Essa letra tem pouco contraste nesse fundo."}
    if fonte not in FONTES:
        return {"ok": False, "motivo": "A fonte é Inter, Arial ou Roboto."}
    _gravar(atendente_id, CHAVE_APARENCIA, f"fundo={fundo};letra={letra};fonte={fonte}")
    return {"ok": True, "aparencia": {"fundo": fundo, "letra": letra, "fonte": fonte,
                                      "cores": cores_da_pessoa(atendente_id)}}


# ============================================================================
# 🆕 18/12 — O PERFIL DE CORES (menu, destaque e acabamento)
# ============================================================================
# Mockup de 18/12; a conta mora em `movizap/cores.py` (a mesma da tela,
# `frontend/src/util/cores.js`). Guarda só o que a pessoa ESCOLHEU -- as duas
# cores e o acabamento --; letra, item ativo e tom do destaque são calculados.
# ⚠️ AUSÊNCIA DE LINHA = o painel de sempre (o perfil "Movisat"). Escolher o
# Movisat APAGA a linha, em vez de gravar as cores dele: assim o padrão é
# exatamente o de hoje, e não uma cópia calculada que poderia divergir.
CHAVE_CORES = "cores"


def cores_da_pessoa(atendente_id: int | None) -> dict | None:
    from . import cores as conta_de_cores
    if not atendente_id:
        return None
    bruto = _ler(atendente_id, CHAVE_CORES) or ""
    partes = dict(p.split("=", 1) for p in bruto.split(";") if "=" in p)
    return conta_de_cores.normalizar(partes) if partes else None


def definir_cores(atendente_id: int, escolha: dict | None, fonte: str) -> dict:
    """Grava o perfil (ou o apaga, com `None`) e a fonte.

    🚨 A conta do contraste é refeita AQUI (`cores.validar`), e o que não
    passa 4,5:1 é recusado sem gravar nada. ⚠️ A aparência antiga (fundo e
    letra de 09/12) volta ao azul de sempre: com perfil gravado quem pinta o
    menu é o perfil, e sem perfil o padrão tem de ser o de hoje.
    """
    from . import cores as conta_de_cores
    if fonte not in FONTES:
        return {"ok": False, "motivo": "A fonte é Inter, Arial ou Roboto."}
    if escolha is not None:
        r = conta_de_cores.validar(escolha)
        if not r["ok"]:
            return r
        c = r["cores"]
        _gravar(atendente_id, CHAVE_CORES,
                f"menu={c['menu']};destaque={c['destaque']};acabamento={c['acabamento']}")
    else:
        banco.executar("DELETE FROM preferencia_atendente WHERE atendente_id = %s AND chave = %s",
                       (atendente_id, CHAVE_CORES))
    _gravar(atendente_id, CHAVE_APARENCIA, f"fundo=navy;letra=branco;fonte={fonte}")
    return {"ok": True, "aparencia": aparencia(atendente_id)}


# ============================================================================
# AVISO DE SOLICITAÇÃO DE FORMULÁRIO — 22/10
# ============================================================================
# 🔵 Pedido dele: *"Item 1, porem controle de notificações no 'minha conta' de
# cada usuário, igual as demais"*.
#
# 🚨 NASCE LIGADO, e é a exceção consciente à regra de "recurso novo nasce
# desligado": o aviso É o pedido. Quem não quiser o desliga na CFG_11.1.
# Ausência de linha, aqui, significa LIGADO -- como no `enviar_com_enter`.
#
# ⚠️ ELE SÓ VALE PARA QUEM TEM A TELA. Quem não tem a FRM_1.1 recebe 0 de
# qualquer forma: o interruptor esconde um selo, nunca dá acesso.
CHAVE_AVISO_SOLICITACAO = "aviso_solicitacao"


def aviso_solicitacao(atendente_id: int | None) -> bool:
    if not atendente_id:
        return False
    return _ler(atendente_id, CHAVE_AVISO_SOLICITACAO) != "false"


def definir_aviso_solicitacao(atendente_id: int, ligado: bool) -> dict:
    _gravar(atendente_id, CHAVE_AVISO_SOLICITACAO, "true" if ligado else "false")
    return {"ok": True, "aviso_solicitacao": bool(ligado)}


# 🔵 28/10: o aviso de NOTA INTERNA. Mesmo molde do de solicitação, por decisão
# dele de 22/10 -- *"controle de notificações no 'minha conta' de cada usuário,
# igual as demais"*. Por pessoa, e não interruptor de sistema: quem não quer ser
# chamado para a nota do colega desliga para si.
#
# 🚨 NASCE LIGADO (`!= "false"`), e aqui isso é deliberado: ele PEDIU o aviso. É
# o oposto do atalho de teclado, que nasceu desligado porque ninguém pediu.
CHAVE_AVISO_NOTA = "aviso_nota"


def aviso_nota(atendente_id: int | None) -> bool:
    if not atendente_id:
        return False
    return _ler(atendente_id, CHAVE_AVISO_NOTA) != "false"


def definir_aviso_nota(atendente_id: int, ligado: bool) -> dict:
    _gravar(atendente_id, CHAVE_AVISO_NOTA, "true" if ligado else "false")
    return {"ok": True, "aviso_nota": bool(ligado)}


# ---- 🆕 15/12: MENU LATERAL COM UM GRUPO ABERTO POR VEZ ----
# 🔵 Dele, 15/12: *"somente 1 menu aberto na aba lateral do movizap, evitando deixar
# muito longa, então se tiver duas abertas e clicar em outro grupo, fecha os demais
# grupos abertos - mas coloque interruptor nas configurações"* · *"o interruptor entra
# em minha conta, cada um gere o seu"*.
#
# 🚨 NASCE LIGADO (`!= "false"`): ele PEDIU o comportamento. Quem prefere vários grupos
# abertos (a decisão de 19/10) desliga para si em Minha conta.
CHAVE_MENU_UM_GRUPO = "menu_um_grupo"


def menu_um_grupo(atendente_id: int | None) -> bool:
    if not atendente_id:
        return True
    return _ler(atendente_id, CHAVE_MENU_UM_GRUPO) != "false"


def definir_menu_um_grupo(atendente_id: int, ligado: bool) -> dict:
    _gravar(atendente_id, CHAVE_MENU_UM_GRUPO, "true" if ligado else "false")
    return {"ok": True, "um_grupo": bool(ligado)}


# 🔵 28/12, dele: *"No item início, só tem o item início, vamos permitir criar mais 3 itens de
# atalho ali, que poderão ser escolhidos com base na árvore do menu lateral, assim cada usuário
# coloca se quiser"*. Guarda só os CÓDIGOS de tela, na ordem dos 3 lugares; quem diz se a pessoa
# ainda alcança a tela é o registro de telas, na rota (`/api/eu/menu`), não este arquivo.
CHAVE_MENU_ATALHOS = "menu_atalhos"
MAX_ATALHOS = 3


def menu_atalhos(atendente_id: int | None) -> list:
    vazio = [None] * MAX_ATALHOS
    if not atendente_id:
        return vazio
    try:
        lido = json.loads(_ler(atendente_id, CHAVE_MENU_ATALHOS) or "[]")
    except ValueError:
        return vazio
    if not isinstance(lido, list):
        return vazio
    lido = [c if isinstance(c, str) and c else None for c in lido][:MAX_ATALHOS]
    return lido + [None] * (MAX_ATALHOS - len(lido))


def definir_menu_atalhos(atendente_id: int, codigos: list) -> dict:
    limpo = [c if isinstance(c, str) and c else None for c in codigos][:MAX_ATALHOS]
    limpo += [None] * (MAX_ATALHOS - len(limpo))
    _gravar(atendente_id, CHAVE_MENU_ATALHOS, json.dumps(limpo))
    return {"ok": True, "atalhos": limpo}
