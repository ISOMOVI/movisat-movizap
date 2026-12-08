# -*- coding: utf-8 -*-
"""A TRAVA DE DISPARO: o painel não deixa uma atendente disparar (08/12/2026).

🔵 Pedido dele, 08/12: *"bloqueio de disparos como esse"*, *"quero evitar que a
meta encontre o mesmo cenário de banimento e perca credibilidade"* e *"regra
que impede disparos simultâneos é legal tbm, para estancar erros humanos no
futuro"*. Ao bater o limite: **bloqueia e avisa ele**.

🚨 O CASO QUE A FEZ NASCER, medido: 08/12, 10:50–11:09, **58** "Bom dia, tudo
bem?" idênticos numa só sessão, para conversas **sem nenhuma mensagem havia 7
a 30+ dias** (12 delas o cliente nunca tinha escrito). Às 11:15:03 o WhatsApp
tirou o aparelho (`401 device_removed`) e restringiu o número por 24 h.

⚠️ ISTO REVERTE, A PEDIDO DELE, A QUEDA DE 25/08 da regra *"não é caixa de
disparo"* (ver o docstring de `responder_conversa` no `main.py`). Não proíbe
falar com quem não escreveu: limita o RITMO e a REPETIÇÃO.

## As duas regras (por atendente, janela de `JANELA_PADRAO_MIN` minutos)

1. **MESMA MENSAGEM** -- o mesmo texto (10+ caracteres, comparado sem
   pontuação nem maiúsculas) para mais de `LIMITE_MESMO_TEXTO` conversas.
   📏 Uso normal em 30 dias: no máximo **2**. Claudia: **53**. O limite 5 é o
   mesmo teto que o próprio WhatsApp põe no encaminhar (5 conversas por vez),
   o único número que a Meta publica.
   ⚠️ **Resposta a quem escreveu nas últimas 24 h não conta.** Sem isso, o
   recado de fim de expediente da Ludmila (16/11, o mesmo texto para 5
   clientes ATIVOS) seria contado como disparo.
2. **RETOMAR CONVERSA PARADA** -- mais de `LIMITE_REATIVACAO` conversas sem
   NENHUMA mensagem (de nenhum lado) há `REATIVACAO_DIAS` dias.
   📏 Uso normal em 30 dias: no máximo **8** (Aline, 03/12). Claudia: **53**.

🔵 **Por que não "o cliente não escreveu em 24 h"** (a primeira versão, de
08/12): ele apontou *"nem sempre ausência significa queda, pode ser demora"*,
e a medição confirmou -- **311 de 626** envios que essa regra chamaria de
"frios" eram SEGUIMENTO NOSSO, com mensagem nossa havia menos de 24 h e o
cliente só demorando. A regra 2 olha a última mensagem de QUALQUER lado: quem
está esperando o cliente responder não está retomando nada.

📏 Com as duas, o disparo de 08/12 pararia às **10:58:58**, cerca de 50
mensagens antes do fim.

## O que nunca conta

- **Grupo.** O risco medido é contato individual.
- **Envio automático** (`atendente_id` nulo): boas-vindas, fora do expediente,
  avisos ao dono.
- **Repetir na MESMA conversa** dentro da janela não é alvo novo.

## Os números

São decisão dele e vivem no `config` (`trava_disparo_mesmo_texto`,
`trava_disparo_reativacao`, `trava_disparo_janela_min`): mudar não pede
deploy. Valor inválido cai no padrão, com aviso no log.

## Se a trava falhar

⚠️ **Falha ao CONSULTAR libera o envio**, com `log.exception`. Trava que
derruba o atendimento quando o banco engasga troca um risco por um prejuízo
certo. A falha fica no log do serviço, que é onde se procura.
"""
import logging
import math
from datetime import datetime, timedelta, timezone

from . import banco

log = logging.getLogger("movizap.trava_disparo")

LIMITE_MESMO_TEXTO = 5
LIMITE_REATIVACAO = 10
JANELA_PADRAO_MIN = 10
REATIVACAO_DIAS = 7
RESPOSTA_HORAS = 24
MINIMO_CARACTERES = 10
SILENCIO_AVISO_MIN = 60

CHAVE_MESMO_TEXTO = "trava_disparo_mesmo_texto"
CHAVE_REATIVACAO = "trava_disparo_reativacao"
CHAVE_JANELA = "trava_disparo_janela_min"
_PREFIXO_AVISO = "trava_disparo_aviso_"

# 🚨 A NORMALIZAÇÃO É FEITA NO POSTGRES, para o texto novo e para os antigos,
# pela MESMA expressão. Fazer uma metade em Python e outra em SQL deixaria
# emoji e acento comparando diferente dos dois lados, em silêncio.
_NORM = "trim(lower(regexp_replace(coalesce({}, ''), '[[:punct:][:space:]]+', ' ', 'g')))"


def _inteiro_do_config(chave: str, padrao: int) -> int:
    """Lê um inteiro positivo do `config`; ausente ou inválido = padrão."""
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (chave,))
    bruto = ((linha or {}).get("valor") or "").strip()
    if not bruto:
        return padrao
    try:
        valor = int(bruto)
    except ValueError:
        log.warning("config %s = %r nao e inteiro; usando %s", chave, bruto, padrao)
        return padrao
    if valor < 1:
        log.warning("config %s = %s abaixo de 1; usando %s", chave, valor, padrao)
        return padrao
    return valor


def parametros() -> dict:
    """Lidos a cada envio -- mudar no `config` vale na hora."""
    return {"mesmo_texto": _inteiro_do_config(CHAVE_MESMO_TEXTO, LIMITE_MESMO_TEXTO),
            "reativacao": _inteiro_do_config(CHAVE_REATIVACAO, LIMITE_REATIVACAO),
            "janela_min": _inteiro_do_config(CHAVE_JANELA, JANELA_PADRAO_MIN)}


def barra(novo_alvo: bool, ja_tocadas: int, limite: int) -> bool:
    """A regra, sem banco: só alvo NOVO na janela, e só no limite.

    Com limite 5, as 5 primeiras conversas passam e a 6ª é barrada.
    """
    return novo_alvo and ja_tocadas >= limite


def eh_grupo(conversa_id: int) -> bool:
    linha = banco.um("SELECT grupo_jid FROM conversa WHERE id = %s",
                     (conversa_id,))
    return bool(linha and linha["grupo_jid"])


def esta_parada(conversa_id: int | None, agora: datetime) -> bool:
    """Nenhuma mensagem, de nenhum lado, nos `REATIVACAO_DIAS` antes de agora.

    Conversa que ainda vai nascer (`None`) está parada por definição.
    """
    if conversa_id is None:
        return True
    linha = banco.um(
        """SELECT NOT EXISTS (
                SELECT 1 FROM mensagem
                 WHERE conversa_id = %s AND direcao IN ('entrada', 'saida')
                   AND criada_em <= %s
                   AND criada_em > %s - make_interval(days => %s)
               ) AS parada""",
        (conversa_id, agora, agora, REATIVACAO_DIAS))
    return bool(linha and linha["parada"])


def e_resposta(conversa_id: int | None, agora: datetime) -> bool:
    """O cliente escreveu nesta conversa nas `RESPOSTA_HORAS` antes de agora."""
    if conversa_id is None:
        return False
    linha = banco.um(
        """SELECT EXISTS (
                SELECT 1 FROM mensagem
                 WHERE conversa_id = %s AND direcao = 'entrada'
                   AND criada_em <= %s
                   AND criada_em > %s - make_interval(hours => %s)
               ) AS resposta""",
        (conversa_id, agora, agora, RESPOSTA_HORAS))
    return bool(linha and linha["resposta"])


def retomadas(atendente_id: int, janela_min: int,
              agora: datetime) -> dict[int, datetime]:
    """`{conversa_id: primeiro envio}` das conversas PARADAS que a atendente
    retomou na janela. "Parada" é medida no momento de cada envio."""
    linhas = banco.varios(
        """SELECT m.conversa_id, min(m.criada_em) AS primeiro
             FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
            WHERE m.direcao = 'saida' AND m.atendente_id = %s
              AND c.grupo_jid IS NULL
              AND m.criada_em <= %s
              AND m.criada_em > %s - make_interval(mins => %s)
              AND NOT EXISTS (
                    SELECT 1 FROM mensagem x
                     WHERE x.conversa_id = m.conversa_id
                       AND x.direcao IN ('entrada', 'saida')
                       AND x.criada_em < m.criada_em
                       AND x.criada_em > m.criada_em - make_interval(days => %s))
            GROUP BY m.conversa_id""",
        (atendente_id, agora, agora, janela_min, REATIVACAO_DIAS))
    return {linha["conversa_id"]: linha["primeiro"] for linha in linhas}


def mesmo_texto(atendente_id: int, texto: str, janela_min: int,
                agora: datetime) -> dict[int, datetime]:
    """`{conversa_id: primeiro envio}` das conversas que receberam ESTE texto da
    atendente na janela -- sem contar as que eram resposta a quem escreveu nas
    `RESPOSTA_HORAS` antes daquele envio."""
    linhas = banco.varios(
        f"""SELECT m.conversa_id, min(m.criada_em) AS primeiro
              FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
             WHERE m.direcao = 'saida' AND m.atendente_id = %s
               AND c.grupo_jid IS NULL
               AND m.criada_em <= %s
               AND m.criada_em > %s - make_interval(mins => %s)
               AND {_NORM.format('m.conteudo')} = {_NORM.format('%s')}
               AND NOT EXISTS (
                     SELECT 1 FROM mensagem e
                      WHERE e.conversa_id = m.conversa_id
                        AND e.direcao = 'entrada'
                        AND e.criada_em < m.criada_em
                        AND e.criada_em > m.criada_em - make_interval(hours => %s))
             GROUP BY m.conversa_id""",
        (atendente_id, agora, agora, janela_min, texto, RESPOSTA_HORAS))
    return {linha["conversa_id"]: linha["primeiro"] for linha in linhas}


def _texto_conta(texto: str | None) -> bool:
    linha = banco.um(f"SELECT length({_NORM.format('%s')}) AS n", (texto or "",))
    return bool(linha and (linha["n"] or 0) >= MINIMO_CARACTERES)


def _libera_em(tocadas: dict[int, datetime], janela_min: int,
               agora: datetime) -> int:
    """Minutos até o envio mais antigo da janela sair dela; nunca zero."""
    falta = (min(tocadas.values()) + timedelta(minutes=janela_min)
             - agora).total_seconds()
    return max(1, math.ceil(falta / 60))


def conferir(conversa_id: int | None, atendente_id: int | None,
             texto: str | None = None, agora: datetime | None = None,
             avisar: bool = True) -> str | None:
    """`None` libera; uma frase recusa. A frase é o que a atendente lê.

    `texto` é o que vai sair (vazio no áudio). `conversa_id=None` é conversa que
    ainda vai nascer (o botão `+`).
    """
    if not atendente_id:
        return None
    agora = agora or datetime.now(timezone.utc)
    try:
        if conversa_id is not None and eh_grupo(conversa_id):
            return None
        p = parametros()
        janela = p["janela_min"]

        # ---- 1. a mesma mensagem para muitas conversas ------------------------
        if not e_resposta(conversa_id, agora) and _texto_conta(texto):
            iguais = mesmo_texto(atendente_id, texto, janela, agora)
            if barra(conversa_id not in iguais, len(iguais), p["mesmo_texto"]):
                return _recusar("mesmo_texto", atendente_id, conversa_id,
                                len(iguais), janela, p["mesmo_texto"],
                                _libera_em(iguais, janela, agora), agora, avisar)

        # ---- 2. retomar muitas conversas paradas --------------------------
        if esta_parada(conversa_id, agora):
            paradas = retomadas(atendente_id, janela, agora)
            if barra(conversa_id not in paradas, len(paradas), p["reativacao"]):
                return _recusar("reativacao", atendente_id, conversa_id,
                                len(paradas), janela, p["reativacao"],
                                _libera_em(paradas, janela, agora), agora, avisar)
    except Exception:  # noqa: BLE001 -- ver "Se a trava falhar" no topo
        log.exception("trava de disparo: nao consegui conferir (atendente %s, "
                      "conversa %s); envio liberado", atendente_id, conversa_id)
    return None


def _frase(regra: str, n: int, janela_min: int, libera_em_min: int) -> str:
    if regra == "mesmo_texto":
        return (f"Envio pausado para proteger o número: esta mesma mensagem já "
                f"foi para {n} conversas nos últimos {janela_min} min. Para "
                f"mandar o mesmo texto a mais clientes, tente de novo em "
                f"{libera_em_min} min. Respostas a quem escreveu nas últimas "
                f"{RESPOSTA_HORAS} h continuam liberadas.")
    return (f"Envio pausado para proteger o número: nos últimos {janela_min} min "
            f"você retomou {n} conversas que estavam paradas há mais de "
            f"{REATIVACAO_DIAS} dias. Conversas em andamento continuam "
            f"liberadas; para retomar outras paradas, tente de novo em "
            f"{libera_em_min} min.")


def _recusar(regra: str, atendente_id: int, conversa_id: int | None, n: int,
             janela_min: int, limite: int, libera_em_min: int,
             agora: datetime, avisar: bool) -> str:
    log.warning("trava de disparo (%s): atendente %s barrada na conversa %s "
                "(%s em %s min, limite %s)", regra, atendente_id, conversa_id,
                n, janela_min, limite)
    if avisar:
        _avisar_dono(regra, atendente_id, n, janela_min, agora)
    return _frase(regra, n, janela_min, libera_em_min)


def _avisar_dono(regra: str, atendente_id: int, n: int, janela_min: int,
                 agora: datetime) -> None:
    """Uma mensagem ao número de aviso, no máximo uma por atendente por hora.

    🚨 NUNCA DERRUBA A RECUSA: qualquer falha aqui vai para o log e a frase
    continua chegando na tela. E só marca o silêncio de 60 min se o aviso SAIU.
    """
    from . import evolution  # tardio: evolution não conhece a trava
    from .config import settings

    try:
        numero = (settings.canal_aviso_numero or "").strip()
        if not numero:
            log.warning("trava de disparo: MOVIZAP_CANAL_AVISO_NUMERO vazio; "
                        "sem aviso")
            return
        chave = f"{_PREFIXO_AVISO}{atendente_id}"
        ultimo = banco.um("SELECT valor FROM config WHERE chave = %s", (chave,))
        if ultimo and ultimo.get("valor"):
            antes = datetime.fromisoformat(ultimo["valor"])
            if (agora - antes) < timedelta(minutes=SILENCIO_AVISO_MIN):
                return
        quem = banco.um("SELECT nome FROM atendente WHERE id = %s",
                        (atendente_id,))
        nome = (quem or {}).get("nome") or f"atendente {atendente_id}"
        o_que = (f"mandou a mesma mensagem para {n} conversas"
                 if regra == "mesmo_texto" else
                 f"retomou {n} conversas paradas há mais de {REATIVACAO_DIAS} dias")
        texto = (f"MoviZap - trava de disparo\n\n{nome} {o_que} em {janela_min} "
                 f"min. Os próximos envios desse tipo foram pausados; o "
                 f"atendimento de quem está conversando segue normal.")
        evolution.enviar_texto(settings.evolution_instancia, numero, texto)
        banco.executar(
            """INSERT INTO config (chave, valor, descricao, atualizado_em)
               VALUES (%s, %s, 'trava de disparo: ultimo aviso ao dono', now())
               ON CONFLICT (chave) DO UPDATE
                  SET valor = EXCLUDED.valor, atualizado_em = now()""",
            (chave, agora.isoformat()))
    except Exception:  # noqa: BLE001
        log.exception("trava de disparo: nao consegui avisar o dono "
                      "(atendente %s)", atendente_id)
