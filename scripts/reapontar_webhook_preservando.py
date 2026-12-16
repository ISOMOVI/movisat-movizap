"""Reaponta o webhook das instâncias para o segredo em vigor PRESERVANDO a configuração que está lá.

🚨 Existe porque o `configurar_webhook_evolution.py` regrava a lista de eventos escrita nele (de 17/09), e em
15/12 a instância `atendimento` já tinha dois eventos a mais (`MESSAGES_EDITED` e `MESSAGES_SET`): usar aquele
script numa rotação de segredo tiraria os dois em silêncio. Este lê o que está gravado (eventos, base64,
byEvents, headers), troca SÓ a URL e relê para provar.

🔐 O segredo sai do .env dentro do processo e nunca é impresso; a URL também não (ela leva o segredo).
Não reinicia nem reconecta instância: só `POST /webhook/set`.

Uso:  ./venv/bin/python scripts/reapontar_webhook_preservando.py            (só mostra o que faria)
      ./venv/bin/python scripts/reapontar_webhook_preservando.py --executar
"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap.config import settings, silenciar_clientes_http  # noqa: E402

silenciar_clientes_http()
INSTANCIAS = ["atendimento", "informativos"]
EXECUTAR = "--executar" in sys.argv

if not settings.webhook_segredo:
    raise SystemExit("MOVIZAP_WEBHOOK_SEGREDO não está no .env")
fim = "/api/webhook/evolution/" + settings.webhook_segredo
url = f"https://{settings.dominio}{fim}"
print(f"destino: https://{settings.dominio}/api/webhook/evolution/<segredo> ({len(settings.webhook_segredo)} caracteres, não impresso)")

with httpx.Client(base_url=settings.evolution_base_url, timeout=30) as c:
    cab = {"apikey": settings.evolution_api_key}
    for inst in INSTANCIAS:
        v = c.get(f"/webhook/find/{inst}", headers=cab)
        if v.status_code != 200:
            print(f"{inst}: não li a configuração atual (HTTP {v.status_code}); NÃO mexi"); continue
        d = v.json() or {}
        antes_eventos = sorted(d.get("events") or [])
        ja = (d.get("url") or "").endswith(fim)
        corpo = {"webhook": {
            "enabled": bool(d.get("enabled", True)), "url": url,
            "byEvents": bool(d.get("webhookByEvents", d.get("byEvents", False))),
            "base64": bool(d.get("webhookBase64", d.get("base64", True))),
            "events": d.get("events") or [],
        }}
        if d.get("headers"):
            corpo["webhook"]["headers"] = d["headers"]
        print(f"{inst}: {len(antes_eventos)} eventos | base64={corpo['webhook']['base64']} | byEvents={corpo['webhook']['byEvents']} | já está no segredo em vigor: {ja}")
        if ja or not EXECUTAR:
            continue
        r = c.post(f"/webhook/set/{inst}", json=corpo, headers=cab)
        if r.status_code >= 300:
            print(f"   🔴 HTTP {r.status_code}: não gravou"); continue
        n = (c.get(f"/webhook/find/{inst}", headers=cab).json() or {})
        print(f"   relido: url no segredo em vigor: {(n.get('url') or '').endswith(fim)} | eventos iguais aos de antes: {sorted(n.get('events') or []) == antes_eventos}"
              f" | base64 igual: {bool(n.get('webhookBase64', n.get('base64'))) == corpo['webhook']['base64']} | enabled: {n.get('enabled')}")
    try:
        print("conexão das instâncias:", [(i.get("name"), i.get("connectionStatus")) for i in c.get("/instance/fetchInstances", headers=cab).json()])
    except Exception as e:  # noqa: BLE001
        print("não listei as instâncias:", str(e)[:60])
if not EXECUTAR:
    print("(ensaio: nada gravado; rode com --executar)")
