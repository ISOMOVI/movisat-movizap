"""MOVER EM GRUPO — vários cards do Painel OP para a mesma etapa, UM aviso (10/12).

🔵 Dele: *"nos painéis, tenhamos um botão acima de mover em grupo, daí mover
tickets em grupo a partir do filtro de número de termo ou cliente e a mensagem
enviada ser somente referente ao grupo, mas informando as placas e OS
envolvidas, se for o caso da mensagem, pois a transf de titularidade por
exemplo, é a mesma ação coletiva na WESO, mas aqui Erika precisaria mover uma a
uma"*.

🚨 AS MESMAS REGRAS DO CARD SOZINHO, PELA MESMA FUNÇÃO. Cada card passa pelo
`passagem.mover` (trava de 60 s por OS, coluna que existe, conflito com o ERP,
fila da leitura atrasada, log SEMPRE) e pela saída da etapa nossa, como a rota
`/api/paineis/operacao/mover`. Card que a regra recusa fica fora, com o motivo;
os outros seguem. Nada aqui é regra paralela.

🚨 O AVISO É UM SÓ POR CLIENTE (telefone de destino), e só depois de os cards
andarem: montado para as OS que DE FATO andaram (`disparo_etapa.preparar_do_grupo`),
enviado pelo MESMO `enviar_preparado` do card sozinho (canal, interruptor
conferido de novo, nova tentativa só com o canal conectado, trava coletiva).
Cada passagem do grupo guarda a decisão (migração 111): reservada ANTES do
envio, com o texto enviado depois -- nenhum card do grupo avisa sozinho depois.
Falhou o WhatsApp num cliente, os envios seguintes do mesmo movimento param
(erro coletivo não vira envio em massa).
"""
import logging

from . import disparo_etapa, paineis, passagem, pipeline
from .operacao import DadoInvalido

log = logging.getLogger("movizap.mover_grupo")

# Proposta minha (10/12): cada card é uma escrita no Harmonit, em série; 30
# cabe numa espera razoável (~1 min) e cobre a transferência de um termo médio.
TETO_CARDS = 30


def _validar(numeros: list[int], para_situacao: int) -> list[int]:
    limpos = list(dict.fromkeys(int(n) for n in numeros if n))
    if not limpos:
        raise DadoInvalido("Escolha pelo menos um card.")
    if len(limpos) > TETO_CARDS:
        raise DadoInvalido(f"Mover em grupo vai até {TETO_CARDS} cards por vez; "
                           f"vieram {len(limpos)}.")
    if int(para_situacao) not in {sid for sid, _ in paineis.SITUACOES}:
        raise DadoInvalido(f"A situação {para_situacao} não é coluna do painel da Operação.")
    return limpos


def previa(numeros: list[int], para_situacao: int) -> dict:
    """O que vai acontecer, ANTES do clique: as mensagens (uma por cliente) e
    as OS que ficariam sem aviso. Não escreve nada e não envia nada."""
    limpos = _validar(numeros, para_situacao)
    prep = disparo_etapa.preparar_do_grupo(limpos, int(para_situacao))
    return {"para": int(para_situacao), "numeros": limpos, "teto": TETO_CARDS, **prep}


def _mover_um(numero: int, para: int, esperada, quem) -> dict:
    """O mesmo caminho da rota `/mover`, sem preparar o aviso do card."""
    aba = pipeline.aba_por_codigo(pipeline.ABA_DA_OPERACAO)
    estava = bool(aba and pipeline.por_os(aba["id"], numero))
    try:
        r = passagem.mover(numero, para, atendente_id=quem,
                           situacao_esperada=esperada, preparar=False)
    except DadoInvalido as e:
        r = {"ok": False, "motivo": str(e)}
    if estava and r.get("ok"):
        pipeline.soltar_os(aba["id"], numero, quem)
    return {"numero_os": numero, "ok": bool(r.get("ok")),
            "pendente": bool(r.get("pendente")),
            "passagem_id": r.get("passagem_id"),
            "motivo": None if r.get("ok") else (r.get("motivo") or "o Harmonit recusou"),
            "espere_segundos": r.get("espere_segundos")}


def _observar_todos(numeros, texto, quem):
    for n in numeros:
        try:
            passagem.observar(n, texto, quem)
        except Exception:  # noqa: BLE001 -- recado não derruba o movimento
            log.exception("OS %s: não guardei a observação do grupo", n)


def mover(cards: list[dict], para_situacao: int, atendente_id: int | None,
          avisar: bool) -> dict:
    """Move os cards e decide o aviso do grupo de uma vez (`avisar`)."""
    para = int(para_situacao)
    numeros = _validar([c.get("numero_os") for c in cards], para)
    esperadas = {int(c["numero_os"]): c.get("situacao_esperada") for c in cards
                 if c.get("numero_os")}
    resultados = [_mover_um(n, para, esperadas.get(n), atendente_id) for n in numeros]
    andaram = {r["numero_os"]: r["passagem_id"] for r in resultados
               if r["ok"] and r["passagem_id"]}

    avisos: list[dict] = []
    if andaram:
        prep = disparo_etapa.preparar_do_grupo(list(andaram), para)
        for f in prep.get("fora", []):
            _observar_todos([f["numero_os"]],
                            f"[sistema] não deu para preparar o aviso desta etapa "
                            f"(mover em grupo), e ninguém foi avisado: {f['motivo']}",
                            atendente_id)
            avisos.append({**f, "numeros": [f["numero_os"]], "enviou": False})
        parar = None
        for g in prep.get("grupos", []):
            ids = [andaram[n] for n in g["numeros"] if n in andaram]
            outras = ", ".join(map(str, g["numeros"]))
            if not g.get("pergunta"):
                _observar_todos(g["numeros"],
                                f"[sistema] não deu para preparar o aviso do grupo "
                                f"(OS {outras}), e ninguém foi avisado: {g['motivo']}",
                                atendente_id)
                if g.get("quem_resolve") == "iago":
                    g["iago_avisado"] = disparo_etapa.avisar_iago(
                        g.get("causa") or "?", g["motivo"], g["numeros"][0], para)
                avisos.append({**g, "enviou": False})
                continue
            if not avisar:
                for pid in ids:
                    passagem.decidir_disparo(pid, enviado=False, texto=None,
                                             atendente_id=atendente_id)
                _observar_todos(g["numeros"], "[sistema] o operador escolheu NÃO avisar "
                                f"o cliente nesta etapa (mover em grupo: OS {outras}).",
                                atendente_id)
                avisos.append({**g, "enviou": False, "recusado": True})
                continue
            # 🚨 RESERVA ANTES DE ENVIAR, passagem por passagem (atômico).
            reservadas = [pid for pid in ids if passagem.decidir_disparo(
                pid, enviado=True, texto=None, atendente_id=atendente_id)]
            if not reservadas:
                avisos.append({**g, "enviou": False,
                               "motivo": "o aviso destes movimentos já foi decidido"})
                continue
            if parar:
                for pid in reservadas:
                    passagem.soltar_disparo(pid)
                avisos.append({**g, "enviou": False, "causa": "envio",
                               "quem_resolve": "iago", "motivo": parar,
                               "como": "Parei os envios deste movimento para não "
                                       "disparar em massa. Chame o Iago."})
                continue
            envio = disparo_etapa.enviar_preparado(g["numeros"][0], para, g["texto"],
                                                   atendente_id)
            if not envio.get("enviou"):
                for pid in reservadas:
                    passagem.soltar_disparo(pid)
                _observar_todos(g["numeros"], "[sistema] a mensagem do grupo "
                                f"(OS {outras}) NÃO foi enviada: {envio.get('motivo')}",
                                atendente_id)
                if envio.get("quem_resolve") == "iago":
                    envio["iago_avisado"] = disparo_etapa.avisar_iago(
                        envio.get("causa") or "?", envio.get("motivo") or "",
                        g["numeros"][0], para)
                if envio.get("causa") == "envio":
                    parar = f"o WhatsApp recusou o envio anterior: {envio.get('motivo')}"
                avisos.append({**g, **envio, "enviou": False})
                continue
            for pid in reservadas:
                passagem.gravar_texto_do_disparo(pid, envio["texto"])
            _observar_todos(g["numeros"], "[sistema] mensagem do grupo enviada ao "
                            f"cliente ({envio.get('telefone')}), junto com as OS "
                            f"{outras}: {envio.get('texto')}", atendente_id)
            avisos.append({**g, "enviou": True, "telefone": envio.get("telefone"),
                           "conversa_id": envio.get("conversa_id")})

    log.info("mover em grupo para %s por %s: %s de %s andaram, %s aviso(s)",
             para, atendente_id, len(andaram), len(numeros), len(avisos))
    return {"para": para, "resultados": resultados, "andaram": len(andaram),
            "recusados": len(numeros) - len(andaram), "avisos": avisos}
