"""09/12 URGENTE: as conversas criadas pela importação do histórico com o `@lid` como telefone.

📏 24 conversas (11:45:03–11:45:07), 98 mensagens: `importar_historico.py` usou a
regra do webhook, que troca `@lid` pelo `remoteJidAlt` -- e mensagem de
HISTÓRICO não traz `remoteJidAlt`. O `@lid` (15 dígitos) passou no E.164.

O número real sai dos RECIBOS: `messages.update` traz o `@lid` e o `keyId` de
uma mensagem NOSSA, que está numa conversa com o telefone verdadeiro.

Para cada conversa falsa com número achado:
  · se o número já tem conversa ABERTA -> as mensagens vão para ela e a falsa é
    encerrada (o índice só aceita uma aberta por número);
  · senão -> a falsa ganha o telefone e o contato certos.
As sem número achado NÃO são tocadas (listadas no fim).

Uso: listar (padrão) · --um <conversa_id> · --todos
"""
import sys

from movizap import banco

MAPA = """
with falsas as (
  select id, substr(telefone_e164,2) as lidnum, canal_id
    from conversa where telefone_e164 !~ '^\\+55' and length(telefone_e164) >= 14
     and criada_em >= '2026-12-09 11:44' and criada_em < '2026-12-09 11:46'),
rec as (
  select f.id as falsa, w.payload::jsonb->'data'->>'keyId' as keyid
    from falsas f join webhook_evento w
      on w.evento = 'messages.update'
     and w.payload::jsonb->'data'->>'remoteJid' = f.lidnum || '@lid')
select f.id, f.lidnum, f.canal_id,
       (select array_agg(distinct c.telefone_e164) from rec r join mensagem m on m.id_externo = r.keyid
          join conversa c on c.id = m.conversa_id
         where r.falsa = f.id and c.telefone_e164 ~ '^\\+55') as reais
  from falsas f order by f.id
"""


def plano():
    linhas = []
    for f in banco.varios(MAPA):
        reais = f["reais"] or []
        if len(reais) != 1:
            linhas.append({**f, "real": None, "acao": "sem numero" if not reais else f"AMBIGUO {reais}"})
            continue
        real = reais[0]
        aberta = banco.um(
            "SELECT id FROM conversa WHERE canal_id = %s AND telefone_e164 = %s "
            "AND estado <> 'resolvida' AND id <> %s", (f["canal_id"], real, f["id"]))
        contato = banco.um(
            "SELECT contato_id FROM contato_telefone WHERE e164 = %s ORDER BY contato_id LIMIT 1", (real,))
        linhas.append({**f, "real": real, "contato": contato and contato["contato_id"],
                       "destino": aberta and aberta["id"],
                       "acao": "mover para " + str(aberta["id"]) if aberta else "corrigir numero"})
    return linhas


def aplicar(l):
    with banco.cursor() as cur:
        if l["destino"]:
            cur.execute("UPDATE mensagem SET conversa_id = %s WHERE conversa_id = %s", (l["destino"], l["id"]))
            movidas = cur.rowcount
            cur.execute("UPDATE conversa SET ultima_atividade_em = GREATEST(ultima_atividade_em, "
                        "(SELECT max(criada_em) FROM mensagem WHERE conversa_id = %s)) WHERE id = %s",
                        (l["destino"], l["destino"]))
            cur.execute("UPDATE conversa SET estado = 'resolvida', resolvida_em = now(), "
                        "classificacao_texto = %s WHERE id = %s",
                        (f"09/12: importação com @lid; mensagens movidas para a conversa {l['destino']}", l["id"]))
            return f"conversa {l['id']}: {movidas} mensagem(ns) movidas para {l['destino']}"
        cur.execute("UPDATE conversa SET telefone_e164 = %s, contato_id = COALESCE(%s, contato_id) "
                    "WHERE id = %s", (l["real"], l["contato"], l["id"]))
        return f"conversa {l['id']}: telefone corrigido para {l['real']} (contato {l['contato']})"


def main():
    banco.abrir()
    p = plano()
    args = sys.argv[1:]
    if not args:
        for l in p:
            print(l["id"], l["lidnum"], "->", l["real"], "|", l["acao"], "| contato", l.get("contato"))
        return
    alvo = [l for l in p if l["real"] and (args[0] == "--todos" or str(l["id"]) == args[1])]
    for l in alvo:
        print(aplicar(l))


if __name__ == "__main__":
    main()
