"""Leva os pedidos ABERTOS do formulário `pagamento-tecnicos` para a coluna
"Pagamento técnicos" (resposta 3 dele: *"sim!"*). 10/12/2026.

Uso:  PYTHONPATH=. venv/bin/python scripts/pagamento_tecnicos_levar_1012.py            (simula)
      PYTHONPATH=. venv/bin/python scripts/pagamento_tecnicos_levar_1012.py --aplicar  (move)

· Só cards do formulário 336 que estão abertos (sem desfecho) em OUTRA coluna do
  Financeiro; o card anda pelo `pipeline.mover` (registra a passagem).
· Idempotente: o que já está na coluna é contado e não se move de novo.
· Exige a migração 146 (sem ela, para e diz).
"""
import sys

from movizap import banco, pagamento_tecnicos, pipeline

APLICAR = "--aplicar" in sys.argv
banco.abrir()
destino = pagamento_tecnicos.etapa_id()
if not destino:
    sys.exit("A coluna Pagamento técnicos não existe: aplique a migração 146 antes.")
cards = banco.varios(
    """SELECT c.id AS card_id, c.etapa_id, e.titulo, s.id AS pedido, to_char(s.criada_em, 'DD/MM') AS em
         FROM pipeline_card c
         JOIN formulario_solicitacao s ON s.id = c.solicitacao_id
         JOIN formulario f ON f.id = s.formulario_id
         JOIN pipeline_etapa e ON e.id = c.etapa_id
        WHERE f.slug = %s AND c.desfecho IS NULL
        ORDER BY s.id""", (pagamento_tecnicos.SLUG,))
ja = [c for c in cards if c["etapa_id"] == destino]
mover = [c for c in cards if c["etapa_id"] != destino]
print(f"pedidos abertos: {len(cards)} · já na coluna: {len(ja)} · a mover: {len(mover)}")
for c in mover:
    print(f"  pedido #{c['pedido']} ({c['em']}) · card {c['card_id']} · de '{c['titulo']}'")
if not APLICAR:
    print("SIMULAÇÃO: nada movido. Para mover: --aplicar")
    sys.exit(0)
movidos = 0
for c in mover:
    r = pipeline.mover(c["card_id"], destino, None)
    movidos += 1 if r.get("mudou") else 0
print(f"MOVIDOS: {movidos}")
banco.fechar()
