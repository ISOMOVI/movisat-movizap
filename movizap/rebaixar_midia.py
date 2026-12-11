"""Buscar na Evolution o ARQUIVO das mídias que entraram sem ele.

🆕 09/12. A importação do histórico (`scripts/importar_historico.py`) grava as
mensagens de imagem, áudio, vídeo, documento e figurinha SEM o arquivo: o
histórico do Evolution não traz o `base64`, que só vem no webhook ao vivo. Em
09/12 foram 10 mídias das 08:47–11:24 ("imagens não aparecem", Claudia), e a
volta delas era um passo manual do roteiro do canal (`docs/17`, passo 5b,
`scripts/rebaixar_midia_0912.py`). Este módulo é aquele passo, chamado pela
própria importação no fim do `--gravar`.

⚠️ SÓ LEITURA NA EVOLUTION: `POST /chat/getBase64FromMediaMessage` devolve o
arquivo de uma mensagem que ela já tem; não envia nada a ninguém. O arquivo é
guardado pelo MESMO caminho do webhook (`midia.extrair` + `midia.guardar`).

⚠️ SÓ AS MENSAGENS PEDIDAS (por `id_externo`), nunca "tudo que está sem
arquivo": a lista sai da importação que acabou de rodar. E só as do CLIENTE
(`direcao = 'entrada'`), como o passo 5b provado em 09/12.
"""
from __future__ import annotations

import logging

from . import banco, evolution, midia

log = logging.getLogger("movizap.rebaixar_midia")

CHAVE_TIPO = {"imagem": "imageMessage", "audio": "audioMessage", "video": "videoMessage",
              "documento": "documentMessage", "figurinha": "stickerMessage"}

_SQL = """SELECT m.id, m.tipo, m.id_externo, m.conversa_id, ca.instancia
            FROM mensagem m JOIN conversa c ON c.id = m.conversa_id
            JOIN canal ca ON ca.id = c.canal_id
           WHERE m.direcao = 'entrada' AND m.midia_id IS NULL
             AND m.tipo IN ('imagem','audio','video','documento','figurinha')
             AND m.id_externo = ANY(%s)
           ORDER BY m.id"""


def sem_arquivo(ids_externos: list[str]) -> list[dict]:
    """As mensagens de mídia do cliente, entre as pedidas, que estão sem arquivo."""
    ids = [i for i in ids_externos if i]
    if not ids:
        return []
    return banco.varios(_SQL, (ids,))


def buscar_agora(ids_externos: list[str], pedir=None) -> dict | None:
    """🆕 10/12: chamado pelo processamento do webhook, DEPOIS do lote, com as
    mensagens do cliente que chegaram SEM `message.base64` (medido: um PDF de
    1,9 MB veio assim duas vezes, e o painel guardava a mensagem sem o arquivo,
    calado). Mesmo caminho do `rebaixar`; nada a buscar = `None`."""
    linhas = sem_arquivo(ids_externos)
    if not linhas:
        return None
    contas = rebaixar(linhas, pedir=pedir)
    if contas["recuperadas"] < contas["pedidas"]:
        log.warning("mídia sem arquivo no webhook: %s", contas)
    return contas


def rebaixar(linhas: list[dict], pedir=None) -> dict:
    """Busca e guarda o arquivo de cada linha. Uma que falha não para as outras.

    `pedir` é a chamada HTTP da Evolution (`evolution._pedir` por padrão) -- o
    teste troca só ela, na borda.
    """
    pedir = pedir or evolution._pedir
    contas = {"pedidas": len(linhas), "recuperadas": 0, "sem_arquivo_na_evolution": 0,
              "ilegiveis": 0, "erros": 0}
    for a in linhas:
        try:
            r = pedir("POST", f"/chat/getBase64FromMediaMessage/{a['instancia']}",
                      {"message": {"key": {"id": a["id_externo"]}}, "convertToMp4": False})
        except Exception:  # noqa: BLE001 -- uma ruim não para as outras
            contas["erros"] += 1
            log.exception("rebaixar: falhou a mensagem %s", a["id"])
            continue
        b64 = (r or {}).get("base64")
        if not b64:
            contas["sem_arquivo_na_evolution"] += 1
            continue
        falso = {"base64": b64, CHAVE_TIPO[a["tipo"]]: {
            "mimetype": (r or {}).get("mimetype") or "", "fileName": (r or {}).get("fileName")}}
        achado = midia.extrair(falso)
        if not achado:
            contas["ilegiveis"] += 1
            continue
        try:
            with banco.cursor() as cur:
                mid = midia.guardar(cur, achado, conversa_id=a["conversa_id"])
                if mid:
                    cur.execute("UPDATE mensagem SET midia_id = %s "
                                " WHERE id = %s AND midia_id IS NULL", (mid, a["id"]))
        except Exception:  # noqa: BLE001
            contas["erros"] += 1
            log.exception("rebaixar: não guardei a mídia da mensagem %s", a["id"])
            continue
        contas["recuperadas"] += 1
    return contas
