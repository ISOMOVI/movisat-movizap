#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mede a taxa do painel por dia, para o laço novo aparecer como NÚMERO antes
de aparecer como `Erro 429` na tela de alguém.

Por que existe (07/12/2026): o teto do `/api/` passou a ser por PESSOA
(`$http_authorization`, 240 r/m, burst 120) com backstop de rede
(`$binary_remote_addr$request_method`, 1200 r/m, burst 300). O número de 240
foi dimensionado contra 56,1 r/min por aba medidos na semana de 30/11 a 07/12
(p50 33,8 · p90 40,6 · p99 47,1). Se um laço novo subir esse custo, o teto
aperta -- e quem avisa é esta medida, não o operador reclamando.

🚨 Lê só o journal do PRÓPRIO usuário: nada de root, nada de `/var/log/nginx`
(que é `www-data:adm`). Por isso o 429 de verdade NÃO aparece aqui: quem
responde 429 é o nginx. O que aparece é a demanda que PASSOU, e é piso.

⚠️ As abas são estimadas por `/api/eu/notificacoes` ÷ 7,5, porque esse laço
roda a cada 8 s em TODA aba aberta, visível ou oculta (decisão dele, 03/12).
Se o intervalo do `Notificador` mudar, este divisor muda com ele.
"""
import argparse
import collections
import datetime
import re
import subprocess
import sys

DIVISOR_ABAS = 7.5          # /api/eu/notificacoes a cada 8 s = 7,5 por minuto
TETO_POR_PESSOA = 240       # o que está no nginx hoje
AVISO_POR_ABA = 180         # 75% do teto: uma aba sozinha já consumindo demais
FUNDO = ("/api/eu/notificacoes", "/api/chat/nao-lidas", "/api/chat/mencoes")

LINHA = re.compile(
    r'^(\d{4}-\d\d-\d\dT\d\d:\d\d):\d\d\S*\s+\S+\s+uvicorn\[\d+\]: '
    r'INFO:\s+([\d.]+):\d+ - "(\w+) (\S+) HTTP[^"]*" (\d{3})'
)
LENTA = re.compile(r'\[movizap\] req=\S+ \w+ \S+ -> \d{3} em (\d+)ms')


def ler(desde: str):
    """🚨 Se o journalctl falhar, ISTO LEVANTA. Um erro de janela devolvia zero
    requisição, e "nenhuma requisição" é exatamente o que um dia quieto também
    diz -- tela que mente. Em 07/12 o `--since "today 00:00"` não foi aceito
    por este journalctl e o resumo saiu limpo, dizendo que não houve tráfego."""
    cmd = ["journalctl", "--user", "-u", "movizap", "--since", desde,
           "--no-pager", "-o", "short-iso"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, errors="replace")
    for linha in p.stdout:
        yield linha
    p.wait()
    if p.returncode:
        raise SystemExit(f"journalctl falhou ({p.returncode}): "
                         f"{p.stderr.read().strip()} -- nada foi medido")


def medir(desde: str) -> dict:
    porminuto = collections.Counter()
    notif = collections.Counter()
    fundo = collections.Counter()
    porip = collections.Counter()
    lentas = []
    total = 0
    for L in ler(desde):
        m = LINHA.match(L)
        if m:
            minuto, ip, met, caminho, _ = m.groups()
            caminho = caminho.split("?")[0]
            total += 1
            porip[ip] += 1
            porminuto[(ip, minuto)] += 1
            if caminho in FUNDO:
                fundo[(ip, minuto)] += 1
            if caminho == "/api/eu/notificacoes":
                notif[(ip, minuto)] += 1
            continue
        m2 = LENTA.search(L)
        if m2:
            lentas.append(int(m2.group(1)))

    poraba = []
    for (ip, minuto), quantas in porminuto.items():
        abas = notif.get((ip, minuto), 0) / DIVISOR_ABAS
        if abas >= 1:
            poraba.append((quantas / abas, ip, minuto, quantas, abas))
    poraba.sort()
    custos = [x[0] for x in poraba]

    def pct(vals, p):
        if not vals:
            return 0
        return vals[min(len(vals) - 1, int(len(vals) * p))]

    return {
        "total": total,
        "ips": porip.most_common(3),
        "minutos_medidos": len(custos),
        "p50": pct(custos, 0.50), "p90": pct(custos, 0.90),
        "p99": pct(custos, 0.99), "maximo": custos[-1] if custos else 0,
        "acima_aviso": sum(1 for c in custos if c > AVISO_POR_ABA),
        "acima_teto": sum(1 for c in custos if c > TETO_POR_PESSOA),
        "piores": poraba[-3:],
        "lentas": len(lentas),
        "lenta_p99": pct(sorted(lentas), 0.99),
        "abas_pico": max((notif[k] / DIVISOR_ABAS for k in notif), default=0),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    hoje = datetime.date.today().isoformat() + " 00:00"
    ap.add_argument("--desde", default=hoje,
                    help=f"janela do journal (padrão: {hoje}; este journalctl "
                         "não aceita 'today 00:00')")
    a = ap.parse_args()

    r = medir(a.desde)
    agora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if not r["total"]:
        print(f"[{agora}] taxa do painel: nenhuma requisição na janela ({a.desde}).")
        return 0

    estado = "OK"
    if r["acima_teto"]:
        estado = "ALERTA"
    elif r["acima_aviso"]:
        estado = "AVISO"

    print(f"[{agora}] taxa do painel ({a.desde}): {estado}")
    print(f"  {r['total']} requisições | pico de abas ~{r['abas_pico']:.1f} | "
          f"origens maiores: " + ", ".join(f"{ip} ({n})" for ip, n in r["ips"]))
    print(f"  custo por aba (r/min): p50 {r['p50']:.1f} · p90 {r['p90']:.1f} · "
          f"p99 {r['p99']:.1f} · máximo {r['maximo']:.1f}  [em {r['minutos_medidos']} minutos]")
    print(f"  minutos acima de {AVISO_POR_ABA} (aviso): {r['acima_aviso']} | "
          f"acima de {TETO_POR_PESSOA} (teto do nginx): {r['acima_teto']}")
    print(f"  requisições acima de 1 s: {r['lentas']} | p99 delas: {r['lenta_p99']} ms")
    for custo, ip, minuto, quantas, abas in reversed(r["piores"]):
        print(f"    pior: {minuto} {ip} {quantas} req / {abas:.1f} abas = {custo:.1f} r/min por aba")
    if estado != "OK":
        print("  🚨 O custo por aba subiu: ou nasceu laço novo, ou um laço existente "
              "encurtou o intervalo. Medir antes de mexer no teto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
