# -*- coding: utf-8 -*-
r"""O TETO DO CAMPO CURTO: 1.000, e não 255. 02/12/2026.

🔵 Pedido dele, 02/12: *"O limite de caracteres dos formulários onde pede
descrição é 255 aumente para 1000"*, e depois, perguntado se era medido:
*"ok, mas há erro de limites em alguns forms, se houve, 1000"*.

🚨 **O QUE FOI MEDIDO ANTES DE MEXER.** O 255 era **uma constante no código** e
mais nada: o valor da resposta mora em `formulario_solicitacao.valores`, que é
`jsonb` — **nenhuma coluna limita texto de resposta**, e a tela do cliente não
tem `maxlength`. Então o número não tinha cópia em outro lugar para divergir.

🚨 **E SÓ UM DOS CAMINHOS RECUSAVA.** `double`, `email` e `phone` **cortam** no
teto em silêncio; `text` e `product` têm teto próprio de 4.000. Quem levanta
*"passa de N caracteres"* é o caminho final — o dos **64 campos `string`**, e é
onde moram *"Detalhe o máximo a ocorrência/solicitação"*, *"Justifique a nota
escolhida"*, *"Quais são seus objetivos com nossa solução?"* e *"observação"*.
⚠️ Por isso o caso 1 usa um campo `string` de verdade: provar o teto chamando a
constante provaria que eu sei somar.

⚠️ **ESTA TRAVA PRENDE O NÚMERO DELE, nos dois lados.** Aceitar 600 não basta:
sem o segundo caso, apagar o teto inteiro ficaria verde — e teto é decisão
dele, não folga minha.

Roda:  venv/bin/python -m pytest tests/teste_teto_do_campo_curto.py
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import formularios  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

TETO = 1000


def um_campo(tipo: str) -> dict:
    """Um campo cru, do mesmo formato que `definicao()` devolve."""
    return {"nome": "ZZ_CAMPO", "nosso_nome": "zz-campo", "tipo": tipo,
            "rotulo": "zz Detalhe a ocorrência", "validacao": None,
            "opcoes": None, "obrigatorio": False}


def test_o_teto_do_campo_curto_e_o_numero_dele():
    """🚨 O número está escrito, e não derivado: ele escolheu 1.000."""
    assert formularios.TETO_CURTO == TETO, (
        "o teto do campo curto saiu de 1.000 — e 1.000 é decisão dele (02/12)")


def test_uma_descricao_de_600_passa():
    """🔴 Era exatamente isto que dava erro: 600 > 255."""
    texto = "z" * 600
    assert formularios._um_valor(um_campo("string"), texto) == texto


def test_mil_passa_e_mil_e_um_e_recusado_com_o_numero_na_mensagem():
    """⚠️ O outro lado do teto. Sem este caso, apagar o limite ficaria verde.

    🚨 E a mensagem carrega o NÚMERO: *"passa de 1000 caracteres"* diz quanto
    cabe. *"Texto muito longo"* manda a pessoa adivinhar.
    """
    assert formularios._um_valor(um_campo("string"), "z" * TETO)
    with pytest.raises(DadoInvalido) as e:
        formularios._um_valor(um_campo("string"), "z" * (TETO + 1))
    assert str(TETO) in str(e.value), str(e.value)


def test_o_texto_longo_continua_com_o_teto_DELE_e_nao_virou_1000():
    """⚠️ Os dois tetos são dois, e subir um não pode baixar o outro.

    `text` e `product` valem 4.000 desde que nasceram. Se alguém "unificasse"
    os tetos, os 6 campos `text` **perderiam 3.000 caracteres** — e nenhum
    outro caso veria.
    """
    assert formularios.TETO_LONGO == 4000
    assert formularios._um_valor(um_campo("text"), "z" * 3000)
    with pytest.raises(DadoInvalido):
        formularios._um_valor(um_campo("text"), "z" * 4001)


def test_nenhuma_coluna_do_banco_limita_a_resposta():
    """🚨 O teto é do CÓDIGO, e esta trava é o que mantém isso verdade.

    Se um dia alguém guardar resposta em `varchar(255)`, o teto de 1.000 passa
    a aceitar na porta e cortar no armário — e a pessoa perde texto sem aviso.
    """
    from movizap import banco
    env = Path("/home/claude/movizap_painel/.env")
    if not env.exists():
        pytest.skip("banco nao configurado no .env")
    banco.abrir()
    linha = banco.um("""SELECT data_type, character_maximum_length AS teto
                          FROM information_schema.columns
                         WHERE table_name = 'formulario_solicitacao'
                           AND column_name = 'valores'""")
    assert linha and linha["data_type"] == "jsonb", linha
    assert linha["teto"] is None, linha
