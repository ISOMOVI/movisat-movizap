"""Preenche o telefone em mensagens de contato que a regex antiga perdeu.

🚨 USA O PARSER NOVO, NAO TEXTO DIGITADO. Le o payload cru do
`webhook_evento` e passa pelo `_texto_do_contato` que esta no ar -- o mesmo
caminho das mensagens novas. Texto digitado a mao aqui divergiria do que o
parser faz, e a correcao seria outra verdade.

🚨 SO REESCREVE QUEM NAO TEM NUMERO. Mensagem cujo `conteudo` ja traz o
separador passou pela regex e esta certa: nao se toca.

Modo relatorio por padrao. Para gravar: --aplicar

Rode na VPS, de /home/claude/movizap_painel:
  venv/bin/python preencher_contato.py                    # relatorio
  venv/bin/python preencher_contato.py --aplicar          # grava
  venv/bin/python preencher_contato.py --id 232993        # so uma
"""
import argparse
import json
import sys

from movizap import banco
from movizap.conversas import _texto_do_contato

CHAVES_CONTATO = ("contactMessage", "contactsArrayMessage")


def valor_do_contato(payload):
    """O dicionario do contato dentro do payload, seja qual for o formato."""
    if isinstance(payload, str):
        payload = json.loads(payload)
    mensagem = (payload or {}).get("data", {}).get("message") or {}
    for chave in CHAVES_CONTATO:
        valor = mensagem.get(chave)
        if isinstance(valor, dict):
            return valor
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--aplicar", action="store_true")
    p.add_argument("--id", type=int, help="so esta mensagem")
    args = p.parse_args()

    banco.abrir()  # o pool nao se abre sozinho fora do serviço

    filtro = "AND m.id = %s" if args.id else ""
    parametros = (args.id,) if args.id else ()

    linhas = banco.varios(f"""
        SELECT m.id, m.conteudo, w.payload
        FROM mensagem m
        JOIN webhook_evento w ON w.id_externo = m.id_externo
        WHERE m.tipo = 'contato'
          AND m.conteudo NOT LIKE '%%—%%'
          {filtro}
        ORDER BY m.criada_em DESC
    """, parametros)

    mudam, iguais, sem_payload = [], 0, 0
    for linha in linhas:
        valor = valor_do_contato(linha["payload"])
        if not valor:
            sem_payload += 1
            continue
        novo = _texto_do_contato(valor)
        if novo and novo != linha["conteudo"]:
            mudam.append((linha["id"], linha["conteudo"], novo))
        else:
            iguais += 1

    print(f"candidatas (contato sem numero, payload vivo): {len(linhas)}")
    print(f"  mudam:            {len(mudam)}")
    print(f"  ja iguais:        {iguais}")
    print(f"  payload sem vcard:{sem_payload}")
    print()
    for ident, antes, depois in mudam:
        print(f"  {ident}: {antes!r}")
        print(f"       -> {depois!r}")

    if not args.aplicar:
        print()
        print("RELATORIO. Para gravar: --aplicar")
        return 0

    if not mudam:
        print("nada a gravar")
        return 0

    print()
    for ident, _antes, depois in mudam:
        banco.executar(
            "UPDATE mensagem SET conteudo = %s WHERE id = %s",
            (depois, ident))
        print(f"  gravada {ident}")
    print(f"\n{len(mudam)} mensagem(ns) gravada(s)")
    banco.fechar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
