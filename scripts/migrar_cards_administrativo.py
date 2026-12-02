"""Leva os cards do formulário ADMINISTRATIVO para Contratual > Elaborar contrato.

🔵 Dele, 01/12: *"os cards migrados do financeiro para o contratual"* e *"todos
desse formulario administrativo, nascerão no contratual, ponto"*.

🚨 ISTO É DE UMA VEZ SÓ, e tem de existir separado da carga: o
`carregar_formularios.py` muda onde o card NASCE (`etapa_destino_id`, derivado
do `painel`). Card que já nasceu ele não toca -- e é de propósito, porque
reescrever card existente a cada carga seria arrastar trabalho de gente.

⚠️ MOVER CARD SÃO TRÊS ESCRITAS, não uma. `etapa_id` sem `aba_id` deixa o card
numa etapa da aba Contratual com a aba Financeiro gravada -- e aí ele não
aparece em quadro nenhum, porque os dois filtros discordam. A terceira é a
passagem: quadro sem histórico não diz quem mexeu nem quando.

⚠️ `quem = NULL` de propósito: não foi pessoa, foi migração. Mentir aqui
colocaria o nome de alguém num movimento que ninguém fez.

🚨 IDEMPOTENTE: card já em 885 é contado como `ja_la` e não gera passagem
nova. Rodar duas vezes não polui o histórico.

Uso:
    venv/bin/python scripts/migrar_cards_administrativo.py --ver
    venv/bin/python scripts/migrar_cards_administrativo.py --aplicar
    venv/bin/python scripts/migrar_cards_administrativo.py --aplicar --cards 5094,5600,5602
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logging  # noqa: E402
logging.disable(logging.CRITICAL)

from movizap import banco  # noqa: E402

FORMULARIO = 333          # ADMINISTRATIVO
ETAPA_ALVO = 885          # PNL_1.5 Contratual > Elaborar contrato
ABA_ALVO = 302            # PNL_1.5 Contratual

APLICAR = "--aplicar" in sys.argv
escolhidos: set[int] | None = None
if "--cards" in sys.argv:
    bruto = sys.argv[sys.argv.index("--cards") + 1]
    escolhidos = {int(x) for x in bruto.replace(" ", "").split(",") if x}


def main() -> int:
    banco.abrir()

    alvo = banco.um(
        """SELECT e.id, e.titulo, e.aba_id, a.titulo AS aba, a.codigo_tela
             FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id
            WHERE e.id = %s AND e.ativo AND a.ativo""", (ETAPA_ALVO,))
    # ⚠️ A conferência do destino vem ANTES de qualquer escrita: etapa
    # desligada põe o card em `fora_do_quadro`, e nascer invisível é pior que
    # não nascer (a lição do `etapa_de_destino`).
    if not alvo:
        print(f"PARADO: etapa {ETAPA_ALVO} não existe, está desligada, "
              f"ou a aba dela está desligada.")
        return 1
    if alvo["aba_id"] != ABA_ALVO:
        print(f"PARADO: a etapa {ETAPA_ALVO} pertence à aba {alvo['aba_id']}, "
              f"e o script ia gravar {ABA_ALVO}.")
        return 1
    print(f"destino: {alvo['codigo_tela']} {alvo['aba']} > {alvo['titulo']} "
          f"(etapa {alvo['id']}, aba {alvo['aba_id']})")

    cards = banco.varios(
        """SELECT c.id, c.aba_id, c.etapa_id, c.solicitacao_id, c.criado_em,
                  c.desfecho, e.titulo AS etapa, a.titulo AS aba
             FROM pipeline_card c
             JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
             LEFT JOIN pipeline_etapa e ON e.id = c.etapa_id
             LEFT JOIN painel_aba a ON a.id = c.aba_id
            WHERE s.formulario_id = %s
            ORDER BY c.id""", (FORMULARIO,))
    if not cards:
        print("nenhum card deste formulário.")
        return 0

    mover, ja_la, fora = [], [], []
    for c in cards:
        if c["etapa_id"] == ETAPA_ALVO and c["aba_id"] == ABA_ALVO:
            ja_la.append(c)
        elif escolhidos is not None and c["id"] not in escolhidos:
            fora.append(c)
        else:
            mover.append(c)

    print()
    for c in cards:
        onde = "JA LA" if c in ja_la else ("fora da lista" if c in fora else "MOVE")
        aviso = ""
        # ⚠️ Card que já saiu da primeira coluna é trabalho em andamento. O
        # script não decide por ele: imprime e deixa à vista.
        if c in mover and c["etapa_id"] not in (875, ETAPA_ALVO):
            aviso = "  <-- NAO estava na primeira coluna, confira"
        if c["desfecho"]:
            aviso += f"  <-- desfecho={c['desfecho']}"
        print(f"  card {c['id']} | sol {c['solicitacao_id']} | "
              f"{c['criado_em'].strftime('%d/%m %H:%M')} | "
              f"{c['aba']} > {c['etapa']} | {onde}{aviso}")

    print()
    print(f"move {len(mover)} · já no destino {len(ja_la)} · "
          f"fora da lista {len(fora)}")

    if not APLICAR:
        print()
        print("NADA FOI ESCRITO (faltou --aplicar).")
        return 0
    if not mover:
        print("nada a mover.")
        return 0

    for c in mover:
        banco.executar(
            "UPDATE pipeline_card SET etapa_id = %s, aba_id = %s WHERE id = %s",
            (ETAPA_ALVO, ABA_ALVO, c["id"]))
        banco.executar(
            """INSERT INTO pipeline_passagem
                   (card_id, de_etapa, para_etapa, quem, em,
                    de_titulo, para_titulo)
               VALUES (%s, %s, %s, NULL, now(), %s, %s)""",
            (c["id"], c["etapa_id"], ETAPA_ALVO, c["etapa"], alvo["titulo"]))
        print(f"  movido card {c['id']}: {c['etapa']} -> {alvo['titulo']}")

    print()
    print("== releitura do banco (não o retorno do UPDATE)")
    for r in banco.varios(
            """SELECT c.id, c.aba_id, c.etapa_id, e.titulo AS etapa,
                      a.titulo AS aba
                 FROM pipeline_card c
                 JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
                 LEFT JOIN pipeline_etapa e ON e.id = c.etapa_id
                 LEFT JOIN painel_aba a ON a.id = c.aba_id
                WHERE s.formulario_id = %s ORDER BY c.id""", (FORMULARIO,)):
        print(f"  card {r['id']} | {r['aba']} > {r['etapa']} "
              f"(aba {r['aba_id']}, etapa {r['etapa_id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
