# -*- coding: utf-8 -*-
"""Importa para o painel o que o WhatsApp entregou como HISTÓRICO (08/12/2026).

🔵 Pedido dele, 08/12, sobre a volta do canal depois da restrição de 24 h: as
conversas de quem escreveu com o aparelho fora do ar **voltam abertas para a
fila e ganham o histórico** (*"ambos"*), e **sem resposta automática**.

🚨 POR QUE ISTO EXISTE. Quando o WhatsApp tira o aparelho (`device_removed`), o
que o cliente manda depois disso só chega ao celular. No pareamento novo o
WhatsApp entrega esse acumulado como HISTÓRICO (`messaging-history.set`), e o
Evolution NÃO o transforma em `messages.upsert`: até 08/12 ele não ia para o
painel nem ficava guardado em lugar nenhum. Em 08/12 duas coisas foram ligadas
para guardá-lo, e este script é quem o traz:

  1. `DATABASE_SAVE_DATA_HISTORIC=true` no compose do Evolution -- o histórico
     vai para a tabela `Message` do banco dele (a FONTE deste script);
  2. `MESSAGES_SET` no webhook da instância -- o mesmo lote chega cru em
     `webhook_evento` (a segunda via, para conferência à mão).

## O que ele faz

- Lê do Evolution as mensagens da instância `atendimento` numa janela de
  tempo, e separa as que o painel AINDA NÃO TEM (`mensagem.id_externo` é o
  mesmo `key.id` do Evolution -- comparação de CONJUNTO, nunca contagem).
- Grava cada uma pelo MESMO caminho do webhook (`conversas._gravar_mensagem`),
  com a mesma tradução de JID em telefone (`webhook._jid_do_cliente` +
  `telefone.normalizar`). Conversa resolvida dá lugar a uma nova, que entra na
  fila e é distribuída como qualquer outra.
- 🚨 **SEM AUTOMAÇÃO.** `_gravar_mensagem` só põe a conversa na fila da
  saudação quando recebe a lista `depois`; aqui ela nunca é passada. Mandar
  boas-vindas e "fora do expediente" para um dia inteiro de clientes de uma vez
  seria OUTRO disparo em massa, no dia seguinte a uma restrição.
- A data gravada é a da mensagem (`messageTimestamp`), não a da importação:
  é ela que diz à trava de disparo que o cliente escreveu nas últimas 24 h.

## Como rodar

    PYTHONPATH=. venv/bin/python scripts/importar_historico.py            # só lista
    PYTHONPATH=. venv/bin/python scripts/importar_historico.py --gravar   # grava

`--de` e `--ate` em ISO (padrão: da queda de 08/12, 11:15:03, até agora).
Rodar duas vezes é seguro: mensagem repetida é ignorada pelo `id_externo`.

⚠️ Mídia do histórico entra como TIPO, sem o arquivo: o histórico não traz o
`base64` que o webhook traz. O balão diz o que era; o arquivo fica no celular.
"""
import argparse
import json
import logging
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import banco, conversas, telefone, webhook  # noqa: E402

log = logging.getLogger("movizap.importar_historico")

INSTANCIA = "atendimento"
QUEDA_0812 = "2026-12-08T11:15:03-03:00"
# Não são mensagem: o painel já os trata à parte ou não os abre.
TIPOS_SEM_LINHA = ("reactionMessage", "secretEncryptedMessage",
                   "protocolMessage", "senderKeyDistributionMessage")


def ler_do_evolution(de: datetime, ate: datetime) -> list[dict]:
    """As mensagens da instância na janela, do banco do Evolution.

    ⚠️ Pelo mesmo acesso que o vigia (`canal_surdo.py`) já usa em produção:
    `docker exec` no Postgres, usuário `evolution`. Nada é escrito lá.
    """
    sql = (
        "SELECT coalesce(json_agg(json_build_object("
        "'key', m.\"key\", 'message', m.\"message\", "
        "'messageTimestamp', m.\"messageTimestamp\", 'pushName', m.\"pushName\", "
        "'status', m.\"status\", 'messageType', m.\"messageType\") "
        "ORDER BY m.\"messageTimestamp\"), '[]') "
        "FROM \"Message\" m JOIN \"Instance\" i ON i.id = m.\"instanceId\" "
        f"WHERE i.name = '{INSTANCIA}' "
        f"AND m.\"messageTimestamp\" BETWEEN {int(de.timestamp())} AND {int(ate.timestamp())} "
        f"AND m.\"messageType\" NOT IN {TIPOS_SEM_LINHA}")
    r = subprocess.run(
        ["docker", "exec", "movisat_postgres", "psql", "-U", "evolution",
         "-d", "evolution_db", "-t", "-A", "-c", sql],
        capture_output=True, text=True, timeout=120, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"não consegui ler o banco do Evolution: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout.strip() or "[]")


def faltando_no_painel(linhas: list[dict]) -> list[dict]:
    """As que o painel ainda não tem, por `id_externo` (conjunto, não contagem)."""
    ids = [(x.get("key") or {}).get("id") for x in linhas]
    ids = [i for i in ids if i]
    if not ids:
        return []
    tem = {r["id_externo"] for r in banco.varios(
        "SELECT id_externo FROM mensagem WHERE id_externo = ANY(%s)", (ids,))}
    return [x for x in linhas if (x.get("key") or {}).get("id")
            and x["key"]["id"] not in tem]


def montar_evento(linha: dict, canal_id: int) -> tuple[dict, dict]:
    """(evento, corpo) no formato que `_gravar_mensagem` lê do webhook.

    🚨 O TELEFONE SAI PELA MESMA REGRA DO WEBHOOK: `@lid` troca pelo
    `remoteJidAlt`. Regra própria aqui ligaria mensagem ao contato errado.
    """
    chave = linha.get("key") or {}
    jid = webhook._jid_do_cliente(chave)
    # 🆕 09/12, URGENTE: MENSAGEM DE HISTÓRICO NÃO TRAZ `remoteJidAlt`. O
    # `_jid_do_cliente` devolvia o próprio `@lid`, e o `normalizar` aceitou os
    # 15 dígitos como E.164: 24 conversas nasceram com "telefone" falso e o
    # atendente via um número que não existe. Agora o `@lid` sem par é
    # resolvido pelo que o painel já viu (recibos e eventos ao vivo); sem par,
    # NÃO há telefone -- a mensagem conta como descartada e aparece na lista.
    if jid and jid.endswith("@lid"):
        jid = _numero_do_lid(jid)
    # 🆕 09/12: nome de perfil que é só número (o histórico manda o jid antigo,
    # sem o nono dígito) não vira nome: a tela mostraria um número ERRADO.
    if str(linha.get("pushName") or "").replace("+", "").strip().isdigit():
        linha = {**linha, "pushName": None}
    evento = {"id": None, "canal_id": canal_id, "instancia": INSTANCIA,
              "id_externo": chave.get("id"),
              "telefone": telefone.normalizar(jid) if jid else None}
    return evento, {"data": linha}


def _numero_do_lid(lid: str) -> str | None:
    """O telefone de um `@lid`, pelo que o painel já viu; None se não há par.

    1. evento ao vivo com o par `remoteJid`/`remoteJidAlt` (qualquer ordem);
    2. recibo (`messages.update`) do `@lid` apontando para mensagem NOSSA, que
       está numa conversa com o telefone verdadeiro.
    """
    par = banco.um(
        """SELECT CASE WHEN payload::jsonb->'data'->'key'->>'remoteJid' = %(l)s
                       THEN payload::jsonb->'data'->'key'->>'remoteJidAlt'
                       ELSE payload::jsonb->'data'->'key'->>'remoteJid' END AS jid
             FROM webhook_evento
            WHERE evento = 'messages.upsert'
              AND (payload::jsonb->'data'->'key'->>'remoteJid' = %(l)s
                   OR payload::jsonb->'data'->'key'->>'remoteJidAlt' = %(l)s)
              AND coalesce(payload::jsonb->'data'->'key'->>'remoteJidAlt', '') <> ''
            ORDER BY id DESC LIMIT 1""", {"l": lid})
    if par and par["jid"] and not par["jid"].endswith("@lid"):
        return par["jid"]
    fones = banco.varios(
        """SELECT DISTINCT c.telefone_e164 AS t
             FROM webhook_evento w
             JOIN mensagem m ON m.id_externo = w.payload::jsonb->'data'->>'keyId'
             JOIN conversa c ON c.id = m.conversa_id
            WHERE w.evento = 'messages.update'
              AND w.payload::jsonb->'data'->>'remoteJid' = %s
              AND c.telefone_e164 ~ '^\\+55'""", (lid,))
    if len(fones) == 1:
        return fones[0]["t"].lstrip("+") + "@s.whatsapp.net"
    return None


def gravar(linhas: list[dict], canal_id: int) -> dict:
    contas = {"gravadas": 0, "repetidas": 0, "descartadas": 0, "erros": 0}
    for linha in linhas:
        evento, corpo = montar_evento(linha, canal_id)
        try:
            with banco.cursor() as cur:
                # 🚨 SEM `depois`: nenhuma conversa vai para a saudação.
                nota = conversas._gravar_mensagem(cur, evento, corpo)
        except Exception:  # noqa: BLE001 -- uma ruim não para as outras
            contas["erros"] += 1
            log.exception("importar: falhou %s", evento["id_externo"])
            continue
        if "gravada" in nota:
            contas["gravadas"] += 1
        elif "repetida" in nota:
            contas["repetidas"] += 1
        else:
            contas["descartadas"] += 1
    return contas


def resumo(linhas: list[dict]) -> dict:
    de_mim = sum(1 for x in linhas if (x.get("key") or {}).get("fromMe"))
    contatos = {webhook._jid_do_cliente(x.get("key") or {}) for x in linhas}
    tempos = [int(x["messageTimestamp"]) for x in linhas if x.get("messageTimestamp")]
    br = lambda t: datetime.fromtimestamp(t, tz=timezone.utc).astimezone().strftime("%d/%m %H:%M")  # noqa: E731
    return {"mensagens": len(linhas), "do_cliente": len(linhas) - de_mim,
            "nossas": de_mim, "contatos": len(contatos),
            "de": br(min(tempos)) if tempos else None,
            "ate": br(max(tempos)) if tempos else None}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--de", default=QUEDA_0812)
    p.add_argument("--ate", default=None)
    p.add_argument("--gravar", action="store_true")
    a = p.parse_args(argv)
    de = datetime.fromisoformat(a.de)
    ate = datetime.fromisoformat(a.ate) if a.ate else datetime.now(timezone.utc)

    banco.abrir()
    canal = banco.um("SELECT id FROM canal WHERE instancia = %s", (INSTANCIA,))
    if not canal:
        print(f"canal da instância {INSTANCIA} não encontrado")
        return 1
    no_evolution = ler_do_evolution(de, ate)
    faltam = faltando_no_painel(no_evolution)
    print(f"janela {de.isoformat()} -> {ate.isoformat()}")
    print(f"no Evolution: {len(no_evolution)} | faltam no painel: {resumo(faltam)}")
    for x in faltam[:15]:
        k = x.get("key") or {}
        print(f"   {'nossa  ' if k.get('fromMe') else 'cliente'} "
              f"{webhook._jid_do_cliente(k)} {x.get('messageType')} id={k.get('id')}")
    if not a.gravar:
        print("(só listei; nada foi gravado. Use --gravar.)")
        return 0
    print("gravado:", gravar(faltam, canal["id"]))
    # 🆕 09/12: o histórico vem SEM os arquivos das mídias (o `base64` só vem
    # no webhook ao vivo). O passo 5b do `docs/17` era manual; agora a própria
    # importação busca o arquivo de cada mídia DO CLIENTE que acabou de gravar.
    from movizap import rebaixar_midia
    ids = [(x.get("key") or {}).get("id") for x in faltam]
    print("arquivos das mídias:", rebaixar_midia.rebaixar(rebaixar_midia.sem_arquivo(ids)))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    sys.exit(main())
