"""A aparência da pessoa (09/12/2026, noite): fundo e letra do menu, e a fonte.

🔵 Dele (mockup aprovado): fundo nas cores da logo, letra preta ou branca, fonte
Inter / Arial / Roboto, e só combinação com contraste. Ver `movizap/preferencia.py`.

🚨 Escrito ANTES do código (M17.1). Pessoa de sentinela, apagada antes e depois.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, preferencia, tema  # noqa: E402

LOGIN = "zz_teste_aparencia_0912"


def limpar():
    banco.abrir()
    banco.executar(
        """DELETE FROM preferencia_atendente WHERE atendente_id IN
           (SELECT id FROM atendente WHERE login = %s)""", (LOGIN,))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


@pytest.fixture()
def eu():
    limpar()
    aid = banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('Teste Aparencia', %s, %s, 'x', 'atendimento', true) RETURNING id",
        (LOGIN, LOGIN + "@exemplo.invalid"))["id"]
    yield aid
    limpar()


def _contraste(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    x, y = lum(a), lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def test_a_tabela_de_fundos_e_a_conta_do_contraste():
    """A letra permitida em cada fundo é a que passa 4,5:1, medido aqui."""
    hexa = {"branco": "#FFFFFF", "preto": "#111111"}
    for chave, (fundo, letra) in preferencia.FUNDOS_MENU.items():
        assert _contraste(fundo, hexa[letra]) >= 4.5, chave
        outra = "preto" if letra == "branco" else "branco"
        assert _contraste(fundo, hexa[outra]) < 4.5, (chave, "as duas passam: liberar as duas")


def test_padrao_e_gravar(eu):
    # 🆕 18/12: a aparência traz também o perfil de cores (`cores`; nulo = o painel de sempre).
    assert preferencia.aparencia(eu) == {"fundo": "navy", "letra": "branco", "fonte": "inter", "cores": None}
    assert preferencia.definir_aparencia(eu, "amarelo", "preto", "roboto")["ok"]
    assert preferencia.aparencia(eu) == {"fundo": "amarelo", "letra": "preto", "fonte": "roboto", "cores": None}


def test_recusa_o_que_esta_fora_da_lista_e_sem_contraste(eu):
    assert not preferencia.definir_aparencia(eu, "rosa", "branco", "inter")["ok"]
    assert not preferencia.definir_aparencia(eu, "amarelo", "branco", "inter")["ok"]
    assert not preferencia.definir_aparencia(eu, "navy", "cinza", "inter")["ok"]
    assert not preferencia.definir_aparencia(eu, "navy", "branco", "comic")["ok"]
    assert preferencia.aparencia(eu)["fundo"] == "navy"


def test_rota_e_sessao(eu):
    # 🚨 17/12: desde os temas de época (todos nascem com o tema LIGADO, e ele entra 20 dias antes da data), a
    # rota recusa trocar COR com tema aplicado. Este teste mede a rota das cores, então a pessoa de sentinela
    # escolhe "Sem tema" -- sem isso ele passava ou falhava conforme o calendário (falhou em 17/12, em pleno
    # Natal: 422). A regra do tema tem o teste dela logo abaixo.
    assert tema.definir(eu, "nenhum")["ok"]
    cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    with TestClient(main.app) as c:
        r = c.put("/api/eu/aparencia", headers=cab,
                  json={"fundo": "verde", "letra": "preto", "fonte": "arial"})
        assert r.status_code == 200, r.text
        ruim = c.put("/api/eu/aparencia", headers=cab,
                     json={"fundo": "verde", "letra": "branco", "fonte": "arial"})
        assert ruim.status_code == 422
        s = c.get("/api/sessao/eu", headers=cab)
    assert s.status_code == 200
    assert s.json()["aparencia"] == {"fundo": "verde", "letra": "preto", "fonte": "arial", "cores": None}


def test_com_tema_aplicado_a_cor_nao_muda_e_a_fonte_muda(eu):
    """🔵 17/12, dele: *"Se o tema estiver aplicado, cores não podem ser alteradas, somente a fonte com aviso"*.
    A recusa mora na rota, não só na tela -- e não tinha teste (achado quando a suíte inteira acusou o de cima)."""
    um_tema = next(iter(tema.TEMAS))
    assert tema.definir(eu, um_tema)["ok"]              # escolhido à mão: vale em qualquer dia do ano
    antes = preferencia.aparencia(eu)
    cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    with TestClient(main.app) as c:
        cor = c.put("/api/eu/aparencia", headers=cab,
                    json={"fundo": "verde", "letra": "preto", "fonte": antes["fonte"]})
        assert cor.status_code == 422, cor.text
        assert "Com um tema aplicado as cores não mudam" in cor.json()["detail"]
        assert "Sem tema" in cor.json()["detail"]
        fonte = c.put("/api/eu/aparencia", headers=cab,
                      json={"fundo": antes["fundo"], "letra": antes["letra"], "fonte": "arial"})
        assert fonte.status_code == 200, fonte.text
        # ⚠️ Dentro do `with`: ao sair, o ciclo de vida do app fecha o banco.
        depois = preferencia.aparencia(eu)
    assert (depois["fundo"], depois["letra"], depois["fonte"]) == (antes["fundo"], antes["letra"], "arial")
