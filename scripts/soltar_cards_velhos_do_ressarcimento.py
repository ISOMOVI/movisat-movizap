#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Os 5 cards de ressarcimento que moravam na coluna `Chamados` saem dela.

🚨 ISTO É OBRIGATÓRIO, NÃO COSMÉTICO. Enquanto esses cards existirem, a OS
**não aparece** na coluna 16487: o `paineis.quadro` lê `cards_por_os` antes de
tudo, acha o card na etapa nossa e põe a OS lá -- então ela sai da coluna da
situação e volta a depender da coluna `Chamados`. Mover a OS no Harmonit sem
tirar o card de lá troca um card invisível por outro.

🔵 Contexto: até 03/12 a rotina do ressarcimento CRIAVA card na `Chamados`, e
a tela nunca o desenhava (21 dias, 5 cards). Decisão dele no mesmo dia: a OS
anda de verdade, de 15746 para 16487. A `Chamados` volta a ser o que a própria
tela diz dela -- *"a coluna é de chamados que ainda não viraram OS"*.

🚨 FINALIZA, NÃO APAGA. `pipeline.soltar_os` grava `desfecho = 'resolvido'` e
preserva `pipeline_passagem` -- apagar a linha levaria o histórico junto
(`ON DELETE CASCADE`), e o histórico é o registro de que a auditoria
aconteceu. É a mesma régua do `soltar_os` usado pelo arrasto.

⚠️ SEM `--aplicar` NÃO MEXE EM NADA: lista o que faria, com os números.
"""
import argparse
import logging
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from movizap import banco, pipeline  # noqa: E402

log = logging.getLogger("soltar_ressarcimento")


def alvos() -> list[dict]:
    """Os cards COM OS que estão na coluna `Chamados` da Operação.

    🚨 MEDIDO, NÃO FIXO NO CÓDIGO. Eu sei que hoje são 17120, 17141, 17165,
    17170 e 17184 -- mas escrever a lista aqui faria o script mentir no dia em
    que o cron rodar mais uma vez antes de alguém executá-lo. A consulta é o
    critério: card com `numero_os` numa etapa nossa chamada `Chamados`.
    """
    return banco.varios(
        """SELECT c.id, c.numero_os, c.desfecho, c.criado_em::date AS nasceu
             FROM pipeline_card c
             JOIN pipeline_etapa e ON e.id = c.etapa_id
             JOIN painel_aba a ON a.id = c.aba_id
            WHERE a.codigo_tela = 'PNL_1.1'
              AND e.titulo = 'Chamados'
              AND c.numero_os IS NOT NULL
            ORDER BY c.numero_os""")


def rodar(aplicar: bool = False, exceto: set | None = None) -> dict:
    """⚠️ `exceto` existe por uma decisão dele que estava em aberto em 03/12:
    o card da OS **17120** é o órfão (OS já finalizada no Harmonit) e ele pode
    querer vê-lo na tela e fechá-lo à mão, em vez de fechado por script.

    🚨 Soltar o órfão e **desenhar** o órfão são coisas diferentes: solto, ele
    ganha `desfecho` e o filtro *"só as abertas"* o esconde -- o conserto do
    desenho não o traria de volta. Por isso a escolha é dele e não minha.
    """
    exceto = {int(n) for n in (exceto or set())}
    lista = alvos()
    conta = {"achados": len(lista), "soltos": 0, "ja_fechados": 0,
             "poupados": 0, "falhas": 0}
    aba = pipeline.aba_por_codigo(pipeline.ABA_DA_OPERACAO)
    if aba is None:
        return {"erro": "sem a aba da Operacao"}

    for c in lista:
        if c["numero_os"] in exceto:
            conta["poupados"] += 1
            log.info("card %s (OS %s) POUPADO por pedido: segue aberto e "
                     "aparece na tela como orfao",
                     c["id"], c["numero_os"])
            continue
        if c["desfecho"]:
            # ⚠️ Card já finalizado não precisa ser solto: ele não aparece no
            # `cards_por_os` (que filtra `desfecho IS NULL`) e por isso já não
            # captura a OS.
            conta["ja_fechados"] += 1
            log.info("card %s (OS %s) ja esta fechado como '%s'",
                     c["id"], c["numero_os"], c["desfecho"])
            continue
        if not aplicar:
            log.info("[ENSAIO] soltaria o card %s da OS %s (nasceu em %s)",
                     c["id"], c["numero_os"], c["nasceu"])
            conta["soltos"] += 1
            continue
        try:
            # ⚠️ `atendente_id = None`: autoria do sistema, como no resto desta
            # correção. Ninguém clicou nada.
            if pipeline.soltar_os(aba["id"], c["numero_os"], None):
                conta["soltos"] += 1
                log.info("card %s (OS %s) solto da coluna Chamados",
                         c["id"], c["numero_os"])
            else:
                conta["ja_fechados"] += 1
        except Exception:
            log.exception("card %s (OS %s): falhei ao soltar",
                          c["id"], c["numero_os"])
            conta["falhas"] += 1
    return conta


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--aplicar", action="store_true",
                   help="finaliza os cards de verdade; sem isto e so ensaio")
    p.add_argument("--exceto", type=int, nargs="*", default=[],
                   help="numeros de OS a POUPAR (ex.: --exceto 17120)")
    args = p.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
    banco.abrir()
    try:
        conta = rodar(aplicar=args.aplicar, exceto=set(args.exceto))
    finally:
        banco.fechar()
    log.info("fim: %s", conta)
    # 🚨 A CONFERÊNCIA DEPOIS, e ela é o que prova: nenhum card com OS pode
    # sobrar na coluna, senão a OS continua engolida.
    if args.aplicar:
        banco.abrir()
        try:
            resto = [c for c in alvos()
                     if not c["desfecho"]
                     and c["numero_os"] not in set(args.exceto)]
        finally:
            banco.fechar()
        if resto:
            log.error("SOBRARAM %s card(s) com OS na coluna Chamados: %s",
                      len(resto), [c["numero_os"] for c in resto])
            return 1
        log.info("conferido: nenhum card com OS aberto na coluna Chamados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
