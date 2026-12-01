"""Comunica aos atendentes as mensagens que a surdez de 30/11 engoliu.

🔵 Decisão dele em 30/11: avisar pelo CHAT INTERNO e deixar um resumo em NOTA
INTERNA na conversa, em nome dele, dizendo que foi comunicado e quando.

🚨 Nada sai para o cliente. O chat interno é interno; e `conversas.anotar` não
chama o `evolution` em lugar nenhum, com o CHECK do banco amarrando
`tipo='nota'` a `direcao='interna'`.

⚠️ ACENTUAÇÃO: este arquivo sobe por `scp`, não por heredoc, justamente porque
as citações dos clientes têm de ser VERBATIM. Tirar acento de uma citação é
alterar a citação.

Uso:  python avisar_surdez.py <passo>
      passo = aline | resto | notas
"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

import logging  # noqa: E402
logging.disable(logging.CRITICAL)

from movizap import banco, chat, conversas  # noqa: E402

EU = 121  # Iago. Sem impersonação: aparece como ele mesmo.
br = ZoneInfo("America/Sao_Paulo")

RODAPE_CHAT = ("\n\nAs nossas mensagens marcadas \"enviada\" foram ENTREGUES ao "
               "cliente; apenas o recibo de entrega não voltou, e por isso elas "
               "aparecem assim na tela. Nada precisa de reenvio.")

TXT_ALINE = (
    "Aline, o MoviZap ficou surdo entre 08:24 e 08:55 de hoje (30/11) por um "
    "defeito no Evolution, já corrigido às 09:26. Mensagem que o cliente mandou "
    "nesse intervalo não apareceu no painel.\n\n"
    "IONE NUNES — conversa 158096\n"
    "Você perguntou às 08:26 \"Ele tem disponibilidade hoje as 14:00. Podemos "
    "agendar?\". Ela respondeu um minuto depois e a resposta não apareceu:\n"
    "• 08:27:34 — \"Vou verificar aqui mais acho que amanhã de manhã\"\n\n"
    "ATENÇÃO: a conversa foi encerrada às 09:25:54 sem que ninguém tivesse visto "
    "essa resposta." + RODAPE_CHAT)

TXT_CLAUDIA = (
    "Claudia, o MoviZap ficou surdo entre 08:24 e 08:55 de hoje (30/11) por um "
    "defeito no Evolution, já corrigido às 09:26. Nesse intervalo o WhatsApp "
    "recebeu mensagens que não apareceram no painel. Duas conversas suas estão "
    "paradas esperando resposta que já tinha chegado:\n\n"
    "MILENA ARMAZÉM TECIDOS — conversa 161728\n"
    "Você pediu às 08:34:10 o contato da Efleet. Ela respondeu às 08:42:\n"
    "• 08:42:22 — cartão de contato: Leandro - eFleet, +55 19 98848-0041\n"
    "• 08:42:26 — \"bom diaa\"\n\n"
    "BRUDER ENGENHARIA / JESSICA — conversa 161729\n"
    "Você escreveu às 08:32:33 \"Bom dia Jessica, tudo bem?\". Ela respondeu em "
    "41 segundos:\n"
    "• 08:33:14 — \"Oi bom dia, Claudia tudo bem e você?\"\n"
    "• 08:34:34 — \"ainda não consegui ver as cotações todas, estou no dia de "
    "pagamento de décimos então ta muito corrido. eu entro em contato com você "
    "assim que eu analisar certo.\"\n\n"
    "E um aviso: você saiu da conversa da Ione Nunes (158096) às 09:25:54. Ela "
    "havia respondido às 08:27:34 e aquela resposta também não apareceu. Avisei "
    "a Aline, que era quem estava perguntando.\n\n"
    "MAXI CONFORT — conversa 164144\n"
    "Também perdeu o cumprimento das 08:28:44 (\"Bom dia, Claudia! tudo bem?\"), "
    "mas essa conversa retomou sozinha às 09:27 e não precisa de ação."
    + RODAPE_CHAT)

TXT_THIAGO = (
    "Thiago, o MoviZap ficou surdo entre 08:24 e 08:55 de hoje (30/11) por um "
    "defeito no Evolution, já corrigido às 09:26. O CCO respondeu você nesse "
    "intervalo e não apareceu no painel.\n\n"
    "CCO — conversa 164143\n"
    "Você escreveu às 08:28:25, 08:28:34 e 08:28:46. Ele respondeu:\n"
    "• 08:29:46 — \"Bom dia Thiago! Tudo bem e você?\"\n"
    "• 08:29:54 — \"Excelente! obrigado.\"" + RODAPE_CHAT)

CHATS = {
    "aline": (8577, "Aline", TXT_ALINE),
    "claudia": (6786, "Claudia", TXT_CLAUDIA),
    "thiago": (9738, "Thiago", TXT_THIAGO),
}

RODAPE_NOTA = (" As nossas mensagens marcadas \"enviada\" foram ENTREGUES; "
               "apenas o recibo de entrega não voltou.")

NOTAS = {
    158096: ("Aline",
             "Faltou nesta conversa: 08:27:34 — \"Vou verificar aqui mais acho "
             "que amanhã de manhã\". A conversa foi encerrada às 09:25:54 sem "
             "que essa resposta estivesse visível."),
    161728: ("Claudia",
             "Faltaram nesta conversa: 08:42:22 — cartão de contato \"Leandro - "
             "eFleet, +55 19 98848-0041\"; 08:42:26 — \"bom diaa\"."),
    161729: ("Claudia",
             "Faltaram nesta conversa: 08:33:14 — \"Oi bom dia, Claudia tudo bem "
             "e você?\"; 08:34:34 — \"ainda não consegui ver as cotações todas, "
             "estou no dia de pagamento de décimos então ta muito corrido. eu "
             "entro em contato com você assim que eu analisar certo.\"."),
    164143: ("Thiago",
             "Faltaram nesta conversa: 08:29:46 — \"Bom dia Thiago! Tudo bem e "
             "você?\"; 08:29:54 — \"Excelente! obrigado.\"."),
    164144: ("Claudia",
             "Faltou nesta conversa: 08:28:44 — \"Bom dia, Claudia! tudo bem?\". "
             "A conversa retomou sozinha às 09:27:38 e não exige ação."),
}


def nota(quem: str, miolo: str, quando: str) -> str:
    return (f"Falha técnica do canal entre 08:24 e 08:55 de 30/11/2026: o "
            f"WhatsApp recebeu mensagem(ns) deste contato que não apareceram "
            f"aqui. Comunicado a {quem} pelo chat interno em 30/11/2026 às "
            f"{quando}. {miolo}{RODAPE_NOTA}")


def main() -> int:
    passo = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    if passo not in ("aline", "resto", "notas"):
        print("uso: avisar_surdez.py aline|resto|notas")
        return 2

    banco.abrir()
    quando = f"{datetime.now(br):%H:%M}"

    if passo in ("aline", "resto"):
        for nome in (["aline"] if passo == "aline" else ["claudia", "thiago"]):
            sala, rotulo, texto = CHATS[nome]
            # 🚨 Só sala que EXISTE, e só se eu sou membro dela.
            if not chat.e_membro(sala, EU):
                print(f"ABORTA {rotulo}: não sou membro da sala {sala}")
                return 1
            r = chat.escrever(sala, EU, texto)
            print(f"CHAT {rotulo} (sala {sala}) -> {r!r}"[:400])
            if isinstance(r, dict) and r.get("ok") is False:
                return 1
        return 0

    for conversa_id, (quem, miolo) in NOTAS.items():
        r = conversas.anotar(conversa_id, nota(quem, miolo, quando), EU)
        print(f"NOTA conversa {conversa_id} -> {r!r}"[:300])
        if isinstance(r, dict) and r.get("ok") is False:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
