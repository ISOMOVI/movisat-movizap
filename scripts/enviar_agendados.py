"""Cron (a cada minuto): manda os e-mails agendados vencidos (09/12/2026, E5).

Também pega o "desfazer" que um restart tenha interrompido no meio dos 10 s
(o timer do serviço morre com ele; a linha continua pendente).
🚨 Nada sai em dobro: `email_agendado._tomar` disputa a linha num UPDATE só.
"""
import sys

sys.path.insert(0, "/home/claude/movizap_painel")
from movizap import banco, email_agendado  # noqa: E402

banco.abrir()
r = email_agendado.despachar_vencidos()
if r["vencidos"]:
    print(f"agendados: {r['vencidos']} vencidos, {r['enviados']} enviados")
