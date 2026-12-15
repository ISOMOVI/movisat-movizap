"""O chamado da Operação vira OS de MANUTENÇÃO pelo próprio MoviZap (10/12/2026).

🔵 Dele: *"os itens da aba 'Chamados' depois de clicar no botão Finalizar, ao
invés de perguntar se virou OS, trazer [...] 'Gerar OS' e ao clicar, permite
gerar as funções de 'Manutenção com troca de tecnologia', 'Manutenção com
troca' e 'Manutenção no local' do FPSL -- o objetivo será 'converter' os dados
possíveis à função e em um modal na tela conforme as etapas do FPSL, o operador
criar a OS [...] ao gerar a OS, as regras são as mesmas e validações também"*.

🚨 A REGRA NÃO É COPIADA: o modal fala com as MESMAS rotas que a tela
"Operações" do FPSL usa (`/painel/api/operacoes/...`), pela ponte das telas
(`ponte_painel_fpsl.repassar`, `X-Ponte-Key` + quem age). Clonar a geração
seria ter duas regras que divergem na primeira mudança de uma delas -- ele
mesmo deu a opção ("se quiser, pode aproveitar a função do FPSL").

🚨 LISTA FECHADA DE ROTAS E DE PERFIS. A ponte das telas deixa as operações do
FPSL fora de alcance de propósito; aqui entram SÓ as rotas das 4 etapas e SÓ os
3 perfis de manutenção. Perfil de contrato (que gera FINANCEIRA) não passa, nem
no lote nem na prévia nem na geração, nem por um lote aberto com outro perfil.

⚠️ O card nasce pelo mapa da etapa inicial (F11), como qualquer OS do FPSL.
Gerada a OS, o chamado é finalizado como "Virou OS" e o número fica num
recado do próprio chamado.
"""
from __future__ import annotations

import json
import logging
import re

from . import banco, pipeline, ponte_painel_fpsl

log = logging.getLogger("movizap.chamado_gera_os")

ABA = pipeline.ABA_DA_OPERACAO          # "PNL_1.1": os chamados moram aqui
PERFIS = ("manutencao_upgrade", "manutencao_troca", "manutencao_local")

# (método, rota relativa a /painel/api/operacoes/) -- as 4 etapas do FPSL
LEITURAS = {"perfis", "cliente", "placas/do-cliente", "modelos", "prioridades",
            "servicos/buscar"}
ESCRITAS = {"lote", "placas/uma", "os/previa"}   # "os/gerar" tem rota própria
_LOTE = re.compile(r"^lote/[A-Za-z0-9_-]{1,80}$")


class Fechado(Exception):
    """Rota fora da lista: 404."""


class Recusado(Exception):
    """Pedido que a lista de perfis não admite, ou card que não pode: 422."""


# ── a porta ───────────────────────────────────────────────────────────────
def card_da_operacao(card_id: int) -> dict:
    """O chamado, se ele pode gerar OS: da aba da Operação e sem desfecho."""
    card = banco.um(
        """SELECT c.id, c.aba_id, c.solicitacao_id, c.cliente_id, c.desfecho,
                  c.titulo, a.codigo_tela
             FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
            WHERE c.id = %s""", (int(card_id),))
    if not card:
        raise Recusado("Este chamado não existe.")
    if card["codigo_tela"] != ABA:
        raise Recusado("Só os chamados da Operação geram OS por aqui.")
    if card["desfecho"]:
        raise Recusado("Este chamado já foi finalizado.")
    return card


def conferir_rota(metodo: str, sub: str) -> str:
    sub = (sub or "").strip("/")
    if ".." in sub:
        raise Fechado(sub)
    if metodo == "GET" and (sub in LEITURAS or _LOTE.match(sub)):
        return sub
    if metodo == "POST" and sub in ESCRITAS:
        return sub
    raise Fechado(sub)


def _corpo_json(corpo: bytes) -> dict:
    try:
        d = json.loads(corpo or b"{}")
    except ValueError as e:
        raise Recusado("Pedido ilegível.") from e
    if not isinstance(d, dict):
        raise Recusado("Pedido ilegível.")
    return d


def conferir_perfil(perfil) -> None:
    if perfil not in PERFIS:
        raise Recusado("Por aqui só se geram as três manutenções.")


def perfil_do_lote(usuario: dict, lote: str) -> str | None:
    r = _fpsl(usuario, "GET", f"lote/{lote}", "", b"", None)
    if r.status_code != 200:
        return None
    try:
        return ((r.json() or {}).get("lote") or {}).get("perfil")
    except ValueError:
        return None


def conferir_corpo(usuario: dict, sub: str, corpo: bytes) -> None:
    """O que vai no corpo também passa pela lista de perfis."""
    if sub in ("lote", "os/previa", "os/gerar"):
        conferir_perfil(_corpo_json(corpo).get("perfil"))
    if sub in ("placas/uma", "os/previa", "os/gerar"):
        lote = _corpo_json(corpo).get("lote")
        if sub != "os/previa" or lote:
            if not lote or perfil_do_lote(usuario, str(lote)) not in PERFIS:
                raise Recusado("Esta rodada não é de manutenção.")


# ── a borda (o teste troca SÓ isto) ───────────────────────────────────────
def _fpsl(usuario, metodo, sub, query, corpo, tipo):
    return ponte_painel_fpsl.repassar(usuario, metodo, "operacoes/" + sub,
                                      query, corpo, tipo)


def repassar(usuario: dict, metodo: str, sub: str, query: str,
             corpo: bytes, tipo: str | None):
    sub = conferir_rota(metodo, sub)
    if metodo == "POST":
        conferir_corpo(usuario, sub, corpo)
    r = _fpsl(usuario, metodo, sub, query, corpo, tipo)
    if sub == "perfis" and r.status_code == 200:
        # só os três -- a lista e a ordem vêm do FPSL, o recorte é daqui
        d = r.json() or {}
        return 200, {"perfis": [p for p in d.get("perfis", [])
                                if p.get("id") in PERFIS]}
    return r.status_code, r


# ── a conversão do chamado ────────────────────────────────────────────────
_PLACA = re.compile(r"\b([A-Z]{3})-?(\d[A-Z0-9]\d{2})\b")
# 🔵 15/12: o cliente escreveu "GGA 5B15" no campo da placa e o modal não
# reconheceu. O ESPAÇO só vale no campo da placa: no texto livre "dia 0912"
# viraria placa.
_PLACA_NO_CAMPO = re.compile(r"\b([A-Z]{3})[-\s]?(\d[A-Z0-9]\d{2})\b")


def _primeiro(v) -> str:
    if isinstance(v, list):
        v = v[0] if v else ""
    return str(v or "").strip()


def _so_digitos(v: str) -> str:
    return re.sub(r"\D", "", v or "")


def placas_do_texto(texto: str, campo_de_placa: bool = False) -> list[str]:
    vistas: list[str] = []
    regra = _PLACA_NO_CAMPO if campo_de_placa else _PLACA
    for a, b in regra.findall((texto or "").upper()):
        p = a + b
        if p not in vistas:
            vistas.append(p)
    return vistas


def converter(card: dict, cliente: dict | None, respostas: list[dict],
              telefone: str | None = None) -> dict:
    """O que o chamado já sabe, no formato das etapas do FPSL.

    Só o que dá para converter com certeza; o resto o operador completa no
    modal, e quem valida é o FPSL.
    """
    por_chave: dict[str, str] = {}
    for r in respostas or []:
        chave = str(r.get("nosso_nome") or r.get("nome") or "").lower()
        valor = _primeiro(r.get("valor"))
        if chave and valor:
            por_chave[chave] = valor

    def achar(*pedacos, evitar=()) -> str:
        for chave, valor in por_chave.items():
            if any(p in chave for p in pedacos) and not any(e in chave for e in evitar):
                return valor
        return ""

    documento = _so_digitos((cliente or {}).get("documento") or "")
    if len(documento) not in (11, 14):
        documento = _so_digitos(achar("cnpj")) or _so_digitos(achar("cpf"))
    placas: list[str] = []
    for chave, valor in por_chave.items():
        if "placa" in chave:
            for p in placas_do_texto(valor, campo_de_placa=True):
                if p not in placas:
                    placas.append(p)
    descricao = achar("descri", "problema", "defeito", "relato", "mensagem",
                      "observ", "ocorr", "motivo")
    for p in placas_do_texto(descricao):
        if p not in placas:
            placas.append(p)
    contato = " ".join(x for x in (achar("nome-do-responsavel", "responsavel", evitar=("sobrenome",)),
                                   achar("sobrenome")) if x).strip()
    fone = telefone or achar("whatsapp", "celular", "telefone")
    linhas = [f"Chamado #{card['id']}" + (f" — {card['titulo']}" if card.get("titulo") else "")]
    if contato or fone:
        linhas.append("Contato: " + " · ".join(x for x in (contato, fone) if x))
    if descricao:
        linhas.append(descricao)
    return {
        "card_id": card["id"],
        "documento": documento,
        "cliente_nome": (cliente or {}).get("nome") or achar("razao-social") or "",
        "harmonit_id": (cliente or {}).get("harmonit_id"),
        "placas": placas,
        "observacao": "\n".join(linhas)[:1500],
        "perfis": list(PERFIS),
    }


def dados_do_chamado(card_id: int) -> dict:
    from . import formularios
    card = card_da_operacao(card_id)
    cliente = None
    if card.get("cliente_id"):
        cliente = banco.um("SELECT nome, documento, harmonit_id FROM cliente "
                           "WHERE id = %s", (card["cliente_id"],))
    respostas = []
    if card.get("solicitacao_id"):
        respostas = (formularios.uma(card["solicitacao_id"]) or {}).get("respostas") or []
    return converter(card, cliente, respostas)


# ── o que o chamado leva para a OS (15/12) ────────────────────────────────
# 🔵 15/12, dele (a Erika achou: o chamado 9311 virou a OS 17239 e os prints
# que o Thiago pôs nas observações do chamado não apareciam na OS): *"manter
# como está mas trazer o log também, indicando quem colocou e quando, origem
# também"*.
#   · cada observação do chamado é COPIADA para a OS com o mesmo texto, autor e
#     horário; os anexos apontam para o MESMO arquivo no disco (apagar uma
#     observação só a marca -- ninguém apaga o arquivo);
#   · uma linha `[sistema]` na OS diz a origem (chamado e formulário), quem
#     gerou e, de cada observação trazida, quem a colocou e quando;
#   · o formulário ganha o número da OS (`numero_ordem`, só se vazio), e a
#     ficha da OS passa a mostrar os "Dados do chamado".
# 🚨 NÃO grava `pipeline_card.numero_os` no chamado: é a identidade do card de
# OS (índice único por aba), e o chamado se passaria pela OS.
# 🚨 `solicitacao_os` também fica de fora: é a fila de "gerar OS do
# formulário", e uma linha ali seria pedido de nova geração.
MARCA_DA_GERADA = "OS gerada por este chamado:"


def _quando(em) -> str:
    return em.strftime("%d/%m %H:%M") if em else "?"


def texto_da_origem(card: dict, formulario: dict | None, origens: list[dict],
                    quem_gerou: str | None) -> str:
    texto = f"[sistema] OS gerada do chamado #{card['id']}"
    if formulario:
        texto += f" (formulário {formulario.get('titulo') or '?'} nº {formulario['id']})"
    if quem_gerou:
        texto += f" por {quem_gerou}"
    texto += "."
    if origens:
        itens = " · ".join(f"{o.get('quem') or 'sem autor'} {_quando(o.get('em'))}"
                           for o in origens)
        texto += (f" {len(origens)} observação(ões) trazida(s) do chamado, "
                  f"com quem colocou e quando: {itens}.")
    return texto


def levar_ao_nascer(card: dict, numeros: list[int], usuario: dict) -> int:
    """Copia as observações do chamado para cada OS nascida, deixa o log de
    origem em cada uma e liga o formulário à OS. Uma transação: ou vai tudo,
    ou nada. Devolve quantas observações foram trazidas (por OS)."""
    sol = card.get("solicitacao_id")
    origens: list[dict] = []
    formulario = None
    if sol:
        origens = banco.varios(
            """SELECT o.id, o.texto, o.atendente_id, o.em, a.nome AS quem
                 FROM os_observacao o
                 LEFT JOIN atendente a ON a.id = o.atendente_id
                WHERE o.solicitacao_id = %s AND o.apagada_em IS NULL
                  AND o.texto NOT LIKE %s
                ORDER BY o.em, o.id""", (sol, MARCA_DA_GERADA + "%"))
        formulario = banco.um(
            """SELECT s.id, f.titulo FROM formulario_solicitacao s
                 JOIN formulario f ON f.id = s.formulario_id
                WHERE s.id = %s""", (sol,))
    log_origem = texto_da_origem(card, formulario, origens, usuario.get("nome"))
    with banco.cursor() as cur:
        for numero in numeros:
            for o in origens:
                cur.execute(
                    """INSERT INTO os_observacao (numero_os, texto, atendente_id, em)
                       VALUES (%s, %s, %s, %s) RETURNING id""",
                    (int(numero), o["texto"], o["atendente_id"], o["em"]))
                novo = cur.fetchone()["id"]
                cur.execute(
                    """INSERT INTO os_observacao_arquivo
                              (observacao_id, nome_original, caminho, bytes, mime, criado_em)
                       SELECT %s, nome_original, caminho, bytes, mime, criado_em
                         FROM os_observacao_arquivo WHERE observacao_id = %s
                        ORDER BY id""", (novo, o["id"]))
            cur.execute(
                "INSERT INTO os_observacao (numero_os, texto, atendente_id) VALUES (%s, %s, %s)",
                (int(numero), log_origem, usuario.get("id")))
        if sol and numeros:
            cur.execute(
                """UPDATE formulario_solicitacao SET numero_ordem = %s
                    WHERE id = %s AND numero_ordem IS NULL""",
                (str(numeros[0]), sol))
    return len(origens)


# ── a geração ─────────────────────────────────────────────────────────────
def gerar(card_id: int, usuario: dict, corpo: bytes) -> tuple[int, dict]:
    """Gera as OS no FPSL e, se alguma nasceu, finaliza o chamado.

    🚨 O "Virou OS" só é gravado com OS NASCIDA (ok e com número). Se todas
    falharam, o chamado fica como estava -- o operador corrige e tenta de novo.
    """
    card = card_da_operacao(card_id)
    conferir_corpo(usuario, "os/gerar", corpo)
    r = _fpsl(usuario, "POST", "os/gerar", "", corpo, "application/json")
    try:
        d = r.json()
    except ValueError:
        d = {"detail": "O FPSL respondeu sem conteúdo legível."}
    if r.status_code != 200:
        return r.status_code, d
    nascidas = [c for c in (d.get("criadas") or [])
                if c.get("ok") and c.get("numero_ordem")]
    d["chamado_finalizado"] = False
    if not nascidas:
        return 200, d
    numeros = ", ".join(f"nº {c['numero_ordem']}" for c in nascidas)
    rotulo = {"manutencao_upgrade": "Manutenção com Upgrade de tecnologia",
              "manutencao_troca": "Manutenção com troca",
              "manutencao_local": "Manutenção no local"}.get(
                  _corpo_json(corpo).get("perfil"), "Manutenção")
    try:
        pipeline.finalizar(card_id, "virou_os", atendente_id=usuario.get("id"))
        d["chamado_finalizado"] = True
    except Exception:  # noqa: BLE001 -- a OS já nasceu; o card se resolve à mão
        log.exception("chamado %s: OS %s nasceu e o finalizar falhou", card_id, numeros)
    # 🔵 15/12: o chamado leva as observações (e o log de origem) para a OS.
    # ⚠️ A OS já nasceu: falha aqui não vira erro da geração, mas fica DITA
    # na resposta e no log -- calar seria repetir o que a Erika achou.
    try:
        d["observacoes_levadas"] = levar_ao_nascer(
            card, [c["numero_ordem"] for c in nascidas], usuario)
    except Exception:  # noqa: BLE001
        d["observacoes_levadas"] = None
        log.exception("chamado %s: OS %s nasceu e as observações NÃO foram levadas",
                      card_id, numeros)
    if card.get("solicitacao_id"):
        banco.executar(
            "INSERT INTO os_observacao (solicitacao_id, texto, atendente_id) "
            "VALUES (%s, %s, %s)",
            (card["solicitacao_id"], f"{MARCA_DA_GERADA} {numeros} ({rotulo}).",
             usuario.get("id")))
    d["os_geradas"] = [c["numero_ordem"] for c in nascidas]
    log.info("chamado %s virou OS %s (%s) por %s", card_id, numeros, rotulo,
             usuario.get("nome"))
    return 200, d
