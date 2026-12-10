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

## As regras (09/12/2026, decisão dele)

🔵 Dele, 09/12: *"essa regra não deve ser sobre caracteres, devem ser sobre o
tempo entre 1 envio e outro, seja encaminhando ou respondendo"*, *"mantendo o
max de 4 simultâneos para envio"* e *"o problema não é o agente ter conversas,
é disparar mensagens mais do 4 no mesmo instante"*. A regra "MESMA MENSAGEM"
(texto igual para mais de 5 conversas, por caracteres) SAIU nesse dia.

1. **RITMO (T1, nova)** -- no máximo `RITMO_ATENDENTE` envios por atendente em
   `RITMO_ATENDENTE_S` segundos, e `RITMO_CONTA` envios no número inteiro em
   `RITMO_CONTA_S` segundos. **O excedente ESPERA e sai sozinho** (no máximo
   `ESPERA_MAXIMA_S`): não barra, não perde, a tela não muda. 📏 30 dias de
   uso: o pico normal foi 4 envios em 5 s por atendente (sempre na MESMA
   conversa: mensagem em partes) e 6 em 10 s na conta -- ninguém teria
   esperado. ⚠️ Ela NÃO teria pego 08/12: a Claudia mandava ~1 a cada 20 s.
2. **RETOMAR CONVERSA PARADA** (janela de `JANELA_PADRAO_MIN` min) -- mais de `LIMITE_REATIVACAO` conversas sem
   NENHUMA mensagem (de nenhum lado) há `REATIVACAO_DIAS` dias.
   📏 Uso normal em 30 dias: no máximo **8** (Aline, 03/12). Claudia: **53**.

🔵 **Por que não "o cliente não escreveu em 24 h"** (a primeira versão, de
08/12): ele apontou *"nem sempre ausência significa queda, pode ser demora"*,
e a medição confirmou -- **311 de 626** envios que essa regra chamaria de
"frios" eram SEGUIMENTO NOSSO, com mensagem nossa havia menos de 24 h e o
cliente só demorando. A regra 2 olha a última mensagem de QUALQUER lado: quem
está esperando o cliente responder não está retomando nada.

📏 A regra 2 é a que pega o padrão de 08/12 (conversas frias), e não olha
caractere nenhum. ⚠️ O "10:58:58" que este texto citava era da regra MESMA
MENSAGEM, que saiu; o horário da regra 2 está no teste de replay.

## O que nunca conta

- **Grupo.** O risco medido é contato individual.
- **Envio automático** (`atendente_id` nulo): boas-vindas, fora do expediente,
  avisos ao dono.
- **Repetir na MESMA conversa** dentro da janela não é alvo novo.

## Os números

São decisão dele e vivem no `config` (`trava_disparo_reativacao`,
`trava_disparo_janela_min`): mudar não pede deploy. Os do ritmo (T1) ficam no
código, com a medição ao lado. Valor inválido cai no padrão, com aviso no log.

## Se a trava falhar

⚠️ **Falha ao CONSULTAR libera o envio**, com `log.exception`. Trava que
derruba o atendimento quando o banco engasga troca um risco por um prejuízo
certo. A falha fica no log do serviço, que é onde se procura.
"""
import collections
import logging
import math
import threading
import time
from datetime import datetime, timedelta, timezone

from . import banco

log = logging.getLogger("movizap.trava_disparo")

LIMITE_REATIVACAO = 10
JANELA_PADRAO_MIN = 10
REATIVACAO_DIAS = 7
RESPOSTA_HORAS = 24
SILENCIO_AVISO_MIN = 60

# 🆕 09/12, T1 -- o ritmo (ver o topo). 📏 Pico normal em 30 dias: 4 em 5 s por
# atendente e 6 em 10 s na conta.
RITMO_ATENDENTE, RITMO_ATENDENTE_S = 4, 5
RITMO_CONTA, RITMO_CONTA_S = 6, 10
ESPERA_MAXIMA_S = 12

CHAVE_REATIVACAO = "trava_disparo_reativacao"
CHAVE_JANELA = "trava_disparo_janela_min"
_PREFIXO_AVISO = "trava_disparo_aviso_"

# ⚠️ EM MEMÓRIA, de propósito: o serviço roda com `--workers 1`, e o envio só
# vira linha em `mensagem` DEPOIS de sair -- contar no banco deixaria 5
# cliques simultâneos passarem juntos. Reiniciar perde no máximo 10 s de
# histórico, que é a própria janela.
_ritmo_lock = threading.Lock()
_ritmo_atendente: dict[int, collections.deque] = collections.defaultdict(collections.deque)
_ritmo_conta: collections.deque = collections.deque()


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
    return {"reativacao": _inteiro_do_config(CHAVE_REATIVACAO, LIMITE_REATIVACAO),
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


def espera_do_ritmo(atendente_id: int, agora_s: float | None = None) -> float:
    """Segundos até o próximo envio caber no ritmo (T1); 0 = cabe agora. Sem banco."""
    agora_s = time.monotonic() if agora_s is None else agora_s
    espera = 0.0
    for fila, limite, janela in ((_ritmo_atendente[atendente_id], RITMO_ATENDENTE, RITMO_ATENDENTE_S),
                                 (_ritmo_conta, RITMO_CONTA, RITMO_CONTA_S)):
        while fila and agora_s - fila[0] >= janela:
            fila.popleft()
        if len(fila) >= limite:
            espera = max(espera, fila[0] + janela - agora_s)
    return espera


def esperar_vez(atendente_id: int) -> float:
    """O 5º envio do mesmo instante ESPERA a vaga e sai sozinho (T1, 09/12).

    Devolve quantos segundos esperou. 🚨 Nunca recusa: passado
    `ESPERA_MAXIMA_S`, libera e deixa no log -- não perder mensagem é regra.
    """
    inicio = time.monotonic()
    while True:
        with _ritmo_lock:
            agora_s = time.monotonic()
            espera = espera_do_ritmo(atendente_id, agora_s)
            if espera <= 0 or agora_s - inicio >= ESPERA_MAXIMA_S:
                _ritmo_atendente[atendente_id].append(agora_s)
                _ritmo_conta.append(agora_s)
                esperou = agora_s - inicio
                if espera > 0:
                    log.warning("trava de disparo (ritmo): atendente %s passou do "
                                "teto de espera (%.1f s); envio liberado",
                                atendente_id, esperou)
                elif esperou >= 0.05:
                    log.info("trava de disparo (ritmo): atendente %s esperou %.1f s",
                             atendente_id, esperou)
                return esperou
        time.sleep(min(max(espera, 0.05), 1.0))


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
    agora_real = agora is None
    agora = agora or datetime.now(timezone.utc)
    try:
        if conversa_id is not None and eh_grupo(conversa_id):
            return None
        p = parametros()
        janela = p["janela_min"]

        # ---- retomar muitas conversas paradas (a regra que pega 08/12) -----
        # ⚠️ 09/12: a regra "mesma mensagem" (por caracteres) saiu -- ver o topo.
        if esta_parada(conversa_id, agora):
            paradas = retomadas(atendente_id, janela, agora)
            if barra(conversa_id not in paradas, len(paradas), p["reativacao"]):
                return _recusar("reativacao", atendente_id, conversa_id,
                                len(paradas), janela, p["reativacao"],
                                _libera_em(paradas, janela, agora), agora, avisar)
    except Exception:  # noqa: BLE001 -- ver "Se a trava falhar" no topo
        log.exception("trava de disparo: nao consegui conferir (atendente %s, "
                      "conversa %s); envio liberado", atendente_id, conversa_id)
    # ---- T1, o ritmo: o que passou ESPERA a vaga (nunca recusa) -----------
    # 🚨 Só no envio de verdade: o replay e os testes chamam com `agora` fixo.
    if agora_real:
        try:
            esperar_vez(atendente_id)
        except Exception:  # noqa: BLE001 -- falhar aqui libera, como o resto
            log.exception("trava de disparo (ritmo): falhou; envio liberado")
    return None


def _frase(regra: str, n: int, janela_min: int, libera_em_min: int) -> str:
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
        o_que = f"retomou {n} conversas paradas há mais de {REATIVACAO_DIAS} dias"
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
