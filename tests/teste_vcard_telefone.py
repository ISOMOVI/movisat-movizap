"""Telefone de contato encaminhado: o vCard com prefixo de grupo (03/12).

🚨 ACHADO PELO RELATO DA CLAUDIA (03/12): contato encaminhado chegava SEM
número na tela. O payload tinha o telefone -- a regex é que não o via.

A correção de 15/09 usava `^TEL[^:\n]*:(.+)$`, ancorada no início da linha,
feita sobre o único formato medido naquele dia. Mas o vCard 3.0 permite
agrupar propriedades por prefixo (RFC 2426 §3), e o WhatsApp usa isso sempre
que o telefone tem RÓTULO: manda `item1.TEL;waid=...:+55 11 92144-6374` ao
lado de `item1.X-ABLabel:Celular`. A linha não começa com `TEL`, a busca
falhava, e o atendente lia só o nome -- sem sinal de que havia número.

📏 MEDIDO EM PRODUÇÃO NO DIA: dos 27 payloads de contato ainda vivos no
`webhook_evento`, **17 usavam `itemN.TEL`** e 10 `TEL` direto. A regex antiga
via 37%, por 2,5 meses, sem uma linha de erro em log. Nenhum payload tinha
vCard sem `TEL`: "contato sem número" nunca foi caso real, era sempre isto.

O que estes testes guardam:
  · o prefixo de grupo é OPCIONAL -- `item1.TEL` e `TEL` direto, os dois
    formatos são reais e os dois têm de casar;
  · DEVOLVE TODOS os telefones, não o primeiro: contato com dois números
    mostrando um faz a tela afirmar um onde há dois, e omissão também é tela
    que mente (a mesma regra de `contatos_da_empresa`);
  · num `contactsArrayMessage` MISTO a regex antiga achava o do formato que
    casava e perdia o outro -- lista parcial com cara de completa, que é pior
    que vazia;
  · `X-ABLabel` fica ao lado do `TEL` e NÃO pode virar telefone;
  · contato de verdade sem número nenhum continua mostrando só o nome.

🔵 Não toca no banco: as duas funções são puras.
"""
import sys

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import conversas  # noqa: E402


# O vCard exato que chegou na conversa 175487 (Paulo, +5511940263422),
# mensagem 232993, 03/12 12:18. A foto em BASE64 foi cortada: ela não
# participa da extração e tem 30 KB.
AGRUPADO = (
    "BEGIN:VCARD\n"
    "VERSION:3.0\n"
    "N:;;;;\n"
    "FN:Alessandra Theodoro Silva\n"
    "item1.TEL;waid=5511921446374:+55 11 92144-6374\n"
    "item1.X-ABLabel:Celular\n"
    "PHOTO;BASE64:/9j/4AAQSkZJRgABAQAAAQABAAD\n"
    "END:VCARD"
)

# O formato que a correção de 15/09 mediu: telefone SEM rótulo, sem prefixo.
DIRETO = (
    "BEGIN:VCARD\n"
    "VERSION:3.0\n"
    "FN:Fulano de Teste\n"
    "TEL;type=CELL;type=VOICE;waid=5511947163809:+55 11 94716-3809\n"
    "END:VCARD"
)

# Contato com DOIS números rotulados. 📏 2 dos 27 payloads eram assim.
DOIS_NUMEROS = (
    "BEGIN:VCARD\n"
    "VERSION:3.0\n"
    "FN:Contato Com Dois\n"
    "item1.TEL;waid=5511900000001:+55 11 90000-0001\n"
    "item1.X-ABLabel:Celular\n"
    "item2.TEL;waid=5511900000002:+55 11 90000-0002\n"
    "item2.X-ABLabel:Trabalho\n"
    "END:VCARD"
)

SEM_TELEFONE = "BEGIN:VCARD\nVERSION:3.0\nFN:Sem Numero\nEND:VCARD"


def test_prefixo_de_grupo_nao_esconde_o_telefone():
    """O caso da Claudia: `item1.TEL` tem de casar."""
    assert conversas._telefones_do_vcard(AGRUPADO) == ["+55 11 92144-6374"]


def test_formato_sem_rotulo_nao_regride():
    """O que funcionava em 15/09 continua funcionando."""
    assert conversas._telefones_do_vcard(DIRETO) == ["+55 11 94716-3809"]


def test_dois_numeros_dao_dois():
    """🚨 Mostrar um de dois é omissão, e omissão é tela que mente."""
    assert conversas._telefones_do_vcard(DOIS_NUMEROS) == [
        "+55 11 90000-0001", "+55 11 90000-0002"]


def test_rotulo_nao_vira_telefone():
    """`item1.X-ABLabel:Celular` fica na linha seguinte ao `TEL`."""
    assert "Celular" not in " ".join(conversas._telefones_do_vcard(AGRUPADO))


def test_bordas_devolvem_lista_vazia():
    assert conversas._telefones_do_vcard("") == []
    assert conversas._telefones_do_vcard(SEM_TELEFONE) == []


def test_texto_que_o_atendente_le():
    """O payload real da conversa do Paulo, como a tela mostra."""
    assert conversas._texto_do_contato({
        "displayName": "Alessandra Theodoro Silva",
        "vcard": AGRUPADO,
    }) == "Alessandra Theodoro Silva — +55 11 92144-6374"


def test_contato_sem_numero_mostra_so_o_nome():
    assert conversas._texto_do_contato({
        "displayName": "Sem Numero",
        "vcard": SEM_TELEFONE,
    }) == "Sem Numero"


def test_sem_display_name_cai_no_rotulo_padrao():
    assert conversas._texto_do_contato({"vcard": "BEGIN:VCARD\nEND:VCARD"}) == "Contato"


def test_array_misto_nao_perde_nenhum():
    """🚨 A regra que a regex antiga violava pior: ela achava o `TEL` direto
    e perdia o agrupado, entregando lista PARCIAL com cara de completa."""
    assert conversas._texto_do_contato({
        "displayName": "Dois Contatos",
        "contacts": [{"vcard": AGRUPADO}, {"vcard": DIRETO}],
    }) == "Dois Contatos — +55 11 92144-6374, +55 11 94716-3809"


def test_array_conta_todos_os_numeros_de_cada_contato():
    """Contato com dois números dentro de um array: os dois entram."""
    assert conversas._texto_do_contato({
        "displayName": "Mistura",
        "contacts": [{"vcard": DOIS_NUMEROS}, {"vcard": DIRETO}],
    }) == "Mistura — +55 11 90000-0001, +55 11 90000-0002, +55 11 94716-3809"
