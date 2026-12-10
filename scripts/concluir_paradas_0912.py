"""Conclui conversas paradas (09/12). 🔵 Dele: *"se a ultima mensagem for do
nosso lado, mesmo que não enviada pelo movizap, mas nossa - pode concluir
conversas com mais de 20 dias sem interação de ambos lados"*.

Usa `conversas.encerrar` -- o MESMO caminho do botão "Concluir atendimento":
não envia nada ao cliente. A lista de ids vai para um arquivo antes, para
reabrir se preciso. Data da última mensagem = `recebida_em` (WhatsApp), com
`criada_em` de reserva.

Uso: --listar | --um | --lote
"""
import datetime
import json
import sys

sys.path.insert(0, "/home/claude/movizap_painel")
from movizap import banco, conversas  # noqa: E402

MOTIVO = ("Concluída por inatividade: mais de 20 dias sem interação e a última "
          "mensagem era nossa (regra dele, 09/12).")
ARQ = "/home/claude/backups/conversas_concluidas_inatividade_2026-12-09.json"

SQL = """
WITH ult AS (
  SELECT DISTINCT ON (m.conversa_id) m.conversa_id, m.direcao,
         COALESCE(m.recebida_em, m.criada_em) AS quando
    FROM mensagem m
   WHERE m.evento IS NULL
   ORDER BY m.conversa_id, COALESCE(m.recebida_em, m.criada_em) DESC, m.id DESC
)
SELECT c.id, c.estado, c.tipo, c.atendente_id, u.quando
  FROM conversa c JOIN ult u ON u.conversa_id = c.id
 WHERE c.estado <> 'resolvida'
   AND u.direcao = 'saida'
   AND u.quando < now() - interval '20 days'
   AND (c.ultima_atividade_em IS NULL OR c.ultima_atividade_em < now() - interval '20 days')
 ORDER BY u.quando
"""


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "--listar"
    banco.abrir()
    cand = banco.varios(SQL)
    print("candidatas:", len(cand))
    if modo == "--listar":
        for r in cand[:3]:
            print("  ", r)
        return
    lote = cand[:1] if modo == "--um" else cand
    try:
        antes = json.load(open(ARQ, encoding="utf-8"))
    except FileNotFoundError:
        antes = []
    antes += [{"id": r["id"], "estado": r["estado"], "atendente_id": r["atendente_id"],
               "ultima": r["quando"].isoformat()} for r in lote]
    json.dump(antes, open(ARQ, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    ok = falha = 0
    for r in lote:
        res = conversas.encerrar(r["id"], comentario=MOTIVO, atendente_id=None)
        if res.get("ok"):
            ok += 1
        else:
            falha += 1
            print("  falhou", r["id"], res)
    print("concluídas:", ok, "falhas:", falha)
    if lote:
        print("relida:", banco.um("SELECT id, estado, resolvida_em IS NOT NULL AS tem_data, "
                                  "classificacao_texto FROM conversa WHERE id = %s", (lote[0]["id"],)))
        print("mensagens novas para o cliente desde agora:", banco.um(
            "SELECT count(*) n FROM mensagem WHERE conversa_id = %s AND direcao = 'saida' "
            "AND criada_em > now() - interval '2 minutes'", (lote[0]["id"],))["n"])


if __name__ == "__main__":
    main()
