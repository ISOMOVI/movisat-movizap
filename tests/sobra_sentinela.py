"""M20 (09/12): o que de SENTINELA sobrou no banco de produção. Só leitura.

Usado pelo `tests/conftest.py` no fim da rodada, e rodável à mão:
    PYTHONPATH=. venv/bin/python tests/sobra_sentinela.py
"""
from __future__ import annotations

# Os prefixos EXATOS de telefone que os testes usam (medidos em 09/12 nos
# `tests/*.py`). Exatos, e não "+55999%": DDD 99 existe (Maranhão) e cliente
# real teria esse começo.
PREFIXOS_FONE = ("+559992222", "+559993333", "+559993337", "+559993338",
                 "+559994444", "+559995555", "+559995556", "+559995557",
                 "+559995558", "+559996666", "+559997777")
OS_DE_TESTE = 99_000_000


def consultas(desde=None) -> dict[str, tuple[str, tuple]]:
    """Cada pergunta: nome -> (SQL que devolve `n`, parâmetros).

    `desde` (timestamptz) limita as conversas às criadas na rodada; sem ele,
    conta todas com o prefixo (uso à mão)."""
    fones = list(PREFIXOS_FONE)
    q = {
        "atendente zz_/teste_": (
            "SELECT count(*) AS n FROM atendente WHERE login LIKE %s OR login LIKE %s",
            ("zz\\_%", "teste\\_%")),
        "mensagem id_externo ZZ-": (
            "SELECT count(*) AS n FROM mensagem WHERE id_externo LIKE %s", ("ZZ-%",)),
        "os_passagem de OS de teste": (
            "SELECT count(*) AS n FROM os_passagem WHERE numero_os >= %s", (OS_DE_TESTE,)),
        "os_observacao de OS de teste": (
            "SELECT count(*) AS n FROM os_observacao WHERE numero_os >= %s", (OS_DE_TESTE,)),
    }
    if desde is None:
        q["conversa com telefone de teste"] = (
            "SELECT count(*) AS n FROM conversa WHERE left(telefone_e164, 10) = ANY(%s)",
            (fones,))
    else:
        q["conversa com telefone de teste"] = (
            "SELECT count(*) AS n FROM conversa "
            " WHERE left(telefone_e164, 10) = ANY(%s) AND criada_em >= %s",
            (fones, desde))
    return q


def medir(banco, desde=None) -> dict[str, int]:
    """Só as perguntas com sobra (n > 0). Pergunta que falha vira -1."""
    sobra = {}
    for nome, (sql, params) in consultas(desde).items():
        try:
            n = (banco.um(sql, params) or {}).get("n") or 0
        except Exception:  # noqa: BLE001 -- uma pergunta ruim não cala as outras
            n = -1
        if n:
            sobra[nome] = n
    return sobra


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from movizap import banco as b
    b.abrir()
    print(medir(b) or "nenhuma sobra de sentinela")
