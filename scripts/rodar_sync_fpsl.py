"""Roda a mescla do Cadastro: o `cliente` do MoviZap como espelho do FPSL.

Uso (em ~/movizap_painel):
  ./venv/bin/python scripts/rodar_sync_fpsl.py                 # só LISTA (padrão)
  ./venv/bin/python scripts/rodar_sync_fpsl.py --um <id|doc>   # grava 1 (validação)
  ./venv/bin/python scripts/rodar_sync_fpsl.py --gravar        # grava tudo (cron)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import banco, sync_fpsl  # noqa: E402


def main() -> None:
    banco.abrir()
    args = sys.argv[1:]
    if "--gravar" in args:
        r = sync_fpsl.executar(gravar=True)
    elif "--um" in args:
        r = sync_fpsl.executar(gravar=True, so=args[args.index("--um") + 1])
    else:
        r = sync_fpsl.executar(gravar=False)
    print(json.dumps(r["resumo"], ensure_ascii=False))
    if not r["gravou"]:
        por: dict = {}
        for a in r["acoes"]:
            por.setdefault(a["acao"], []).append(a)
        for nome, lista in por.items():
            print(f"--- {nome}: {len(lista)}")
            for a in lista[:5]:
                print("   ", json.dumps({k: v for k, v in a.items() if k != "entidade"}
                                        | ({"razao": a["entidade"].get("razao"),
                                            "origem": a["entidade"].get("origem")}
                                           if "entidade" in a else {}),
                                        ensure_ascii=False, default=str)[:260])
    for f in r["feitas"]:
        print("gravado:", f)


if __name__ == "__main__":
    main()
