"""09/12: as mídias que entraram pela IMPORTAÇÃO DO HISTÓRICO (08:47–11:24) vieram
sem o arquivo (o histórico não traz `base64`). Busca o arquivo na Evolution pela
consulta de mídia (`/chat/getBase64FromMediaMessage`, só leitura) e guarda pelo
mesmo caminho do webhook (`midia.guardar`). Uso: --listar | --um | --todas"""
import sys

sys.path.insert(0, "/home/claude/movizap_painel")
from movizap import banco, evolution, midia  # noqa: E402

SQL = """SELECT m.id, m.tipo, m.id_externo, m.conversa_id, c.canal_id, ca.instancia,
                to_char(m.criada_em, 'HH24:MI') hora
           FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
           JOIN canal ca ON ca.id = c.canal_id
          WHERE m.direcao = 'entrada' AND m.midia_id IS NULL
            AND m.tipo IN ('imagem','audio','video','documento','figurinha')
            AND m.criada_em::date = current_date AND m.id_externo IS NOT NULL
          ORDER BY m.id"""

CHAVE_TIPO = {"imagem": "imageMessage", "audio": "audioMessage", "video": "videoMessage",
              "documento": "documentMessage", "figurinha": "stickerMessage"}


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "--listar"
    banco.abrir()
    alvo = banco.varios(SQL)
    print("sem arquivo hoje:", len(alvo))
    if modo == "--listar":
        for a in alvo:
            print(" ", a["hora"], a["tipo"], a["id"], a["instancia"])
        return
    for a in (alvo[:1] if modo == "--um" else alvo):
        try:
            r = evolution._pedir("POST", f"/chat/getBase64FromMediaMessage/{a['instancia']}",
                                 {"message": {"key": {"id": a["id_externo"]}}, "convertToMp4": False})
        except Exception as e:  # noqa: BLE001
            print("  falhou", a["id"], type(e).__name__, str(e)[:120])
            continue
        b64 = (r or {}).get("base64")
        if not b64:
            print("  sem base64 na resposta", a["id"], list((r or {}).keys())[:6])
            continue
        falso = {"base64": b64, CHAVE_TIPO[a["tipo"]]: {"mimetype": r.get("mimetype") or "",
                                                         "fileName": r.get("fileName")}}
        achado = midia.extrair(falso)
        if not achado:
            print("  não deu para ler", a["id"])
            continue
        with banco.cursor() as cur:
            mid = midia.guardar(cur, achado, conversa_id=a["conversa_id"])
            if mid:
                cur.execute("UPDATE mensagem SET midia_id = %s WHERE id = %s AND midia_id IS NULL",
                            (mid, a["id"]))
        print("  ok", a["hora"], a["tipo"], "mensagem", a["id"], "-> midia", mid)


if __name__ == "__main__":
    main()
