"""API EXTERNA v1 — o CRM e o Prospect consultam o catálogo; o CRM envia o termo assinado (16/12).

🔵 Dele, 16/12: *"os dois usarão consulta ao catalogo e codigo - sem valores, só dados mesmo e o
CRM enviará para cá o assinado enviado - nascendo no chamado da OP"* · *"atenção a segurança"* ·
*"os termos que entrarem de la estarão todos no novo padrão ja, com codigo, independente da
nomenclatura"* · valores do contrato: *"sim, completo, pois precisaremos deles para o inventario e
gestao do financeiro"* · *"teremos um hash para essas operações tbm, rastrear"*.

🚨 NÃO ESTÁ LIGADO. Este módulo e o `rotas_api_externa.py` não são importados pelo `main.py`, e a
migração 158 não foi aplicada. Ligar é publicação: exige a palavra dele (M16).

O QUE ESTE MÓDULO GARANTE
- Uma chave por consumidor; no banco fica só o SHA-256 dela. A permissão é do consumidor:
  o Prospect não envia termo.
- O envio do termo leva assinatura HMAC do corpo, com horário (janela de 5 min).
- O catálogo sai por LISTA DE CAMPOS escrita aqui (`CAMPOS_DO_CATALOGO`): preço, valor patrimonial
  e ids internos não têm como sair.
- O termo recebido NÃO cria cliente, OS nem contrato: grava a solicitação, o card em `Chamados`
  e a linha de rastreio. Reenvio do mesmo `id_externo` devolve o mesmo chamado.
"""
import hashlib
import hmac
import json
import logging
import re
import secrets
import time

from . import banco, cifra
from .operacao import DadoInvalido

log = logging.getLogger("movizap.api_externa")

ESCOPOS = {"crm": frozenset({"catalogo:ler", "termo:enviar"}),
           "prospect": frozenset({"catalogo:ler"})}
CAMPOS_DO_CATALOGO = ("codigo", "nome", "tipo", "cobranca", "unidade", "ativo", "atualizado_em")
JANELA_DA_ASSINATURA = 300          # segundos; proposta minha, confirmada por ele em 16/12
TETO_PDF = 25 * 1024 * 1024         # o teto de arquivo do painel (3.2 do Proximos_Passos)
TETO_ANEXOS = 5
TETO_ITENS = 200
TETO_VEICULOS = 500
SLUG_DO_FORMULARIO = "termo-assinado"
TIPOS_DE_OPERACAO = ("contrato", "aditivo", "rescisao", "substituicao", "transferencia", "upgrade")
MODALIDADES = ("comodato", "compra", "mensal")

_RX_CHAVE = re.compile(r"^mvz_(crm|prospect)_([0-9a-f]{8})_([A-Za-z0-9_-]{40,})$")
_RX_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_RX_ID = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")
_RX_CODIGO = re.compile(r"^[A-Za-z0-9-]{1,20}$")


class NaoAutenticado(Exception):
    """Chave ausente, desconhecida, revogada, ou assinatura que não confere. Vira 401 SECO."""


class SemPermissao(Exception):
    """A chave vale, mas o consumidor não tem esta permissão. Vira 403."""


def _sha(texto: str | bytes) -> str:
    return hashlib.sha256(texto.encode() if isinstance(texto, str) else texto).hexdigest()


# ── chaves ──────────────────────────────────────────────────────────────────
def gerar_chave(consumidor: str, criado_por: int | None) -> dict:
    """Cria a chave e o segredo de assinatura. 🚨 É A ÚNICA VEZ que os dois existem em claro:
    quem chama mostra uma vez e não guarda. No banco: o hash da chave e o segredo CIFRADO
    (o HMAC precisa dele em claro na hora de conferir; hash não serviria)."""
    if consumidor not in ESCOPOS:
        raise DadoInvalido("Consumidor desconhecido.")
    prefixo = secrets.token_hex(4)
    chave = f"mvz_{consumidor}_{prefixo}_{secrets.token_urlsafe(32)}"
    assinatura = secrets.token_urlsafe(32)
    cifrado = cifra.cifrar(assinatura)
    if not str(cifrado).startswith(cifra.PREFIXO):
        # ⚠️ O `cifrar` grava em claro quando falta a chave de cifra. Aqui, não.
        raise DadoInvalido("O servidor está sem a chave de cifra: não gero chave de integração.")
    linha = banco.um(
        """INSERT INTO api_externa_chave (consumidor, prefixo, hash_chave, segredo_assinatura, criada_por)
           VALUES (%s, %s, %s, %s, %s) RETURNING id, criada_em""",
        (consumidor, prefixo, _sha(chave), cifrado, criado_por))
    log.info("api externa: chave %s criada para %s", linha["id"], consumidor)
    return {"id": linha["id"], "consumidor": consumidor, "prefixo": prefixo,
            "chave": chave, "segredo_de_assinatura": assinatura}


def revogar_chave(chave_id: int, quem: int | None) -> bool:
    return bool(banco.um(
        """UPDATE api_externa_chave SET revogada_em = now(), revogada_por = %s
            WHERE id = %s AND revogada_em IS NULL RETURNING id""", (quem, int(chave_id))))


def autenticar(recebida: str | None, escopo: str) -> dict:
    """A linha da chave, ou levanta. 🚨 Toda recusa de chave é a MESMA exceção, sem dizer o porquê."""
    m = _RX_CHAVE.match(recebida or "")
    if not m:
        raise NaoAutenticado()
    linha = banco.um(
        """SELECT id, consumidor, hash_chave, segredo_assinatura
             FROM api_externa_chave WHERE prefixo = %s AND revogada_em IS NULL""", (m.group(2),))
    # ⚠️ Compara mesmo sem linha, para o tempo de resposta não contar se o prefixo existe.
    esperado = (linha or {}).get("hash_chave") or "0" * 64
    if not hmac.compare_digest(_sha(recebida), esperado) or not linha:
        raise NaoAutenticado()
    if linha["consumidor"] != m.group(1) or escopo not in ESCOPOS.get(linha["consumidor"], ()):
        raise SemPermissao()
    return linha


def texto_a_assinar(metodo: str, caminho: str, horario: str, corpo: bytes) -> str:
    """O que o consumidor assina: `horario.METODO.caminho.sha256(corpo)`. Está na documentação."""
    return f"{horario}.{metodo.upper()}.{caminho}.{_sha(corpo)}"


def conferir_assinatura(linha: dict, metodo: str, caminho: str, horario: str | None,
                        assinatura: str | None, corpo: bytes, agora: float | None = None) -> None:
    agora = time.time() if agora is None else agora
    if not horario or not str(horario).isdigit() or not _RX_HEX64.match(assinatura or ""):
        raise NaoAutenticado()
    if abs(agora - int(horario)) > JANELA_DA_ASSINATURA:
        raise NaoAutenticado()
    segredo = cifra.decifrar(linha["segredo_assinatura"]) or ""
    if not segredo:
        raise NaoAutenticado()
    esperado = hmac.new(segredo.encode(), texto_a_assinar(metodo, caminho, horario, corpo).encode(),
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperado, assinatura):
        raise NaoAutenticado()


def registrar_chamada(consumidor: str | None, chave_id: int | None, metodo: str, rota: str,
                      status: int, ip: str | None) -> None:
    """🚨 Sem corpo e sem chave. Falha aqui não derruba a resposta."""
    try:
        banco.executar(
            """INSERT INTO api_externa_chamada (consumidor, chave_id, metodo, rota, status, ip)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (consumidor, chave_id, metodo, rota[:120], int(status), (ip or "")[:60] or None))
        if chave_id and status < 400:
            banco.executar("UPDATE api_externa_chave SET ultimo_uso_em = now() WHERE id = %s", (chave_id,))
    except Exception:  # noqa: BLE001
        log.exception("api externa: não registrei a chamada")


# ── catálogo (só leitura, sem valores) ──────────────────────────────────────
def item_publico(linha: dict) -> dict:
    """🚨 A ÚNICA porta de saída de um item: campo que não está na lista não sai."""
    saida = {c: linha.get(c) for c in CAMPOS_DO_CATALOGO}
    if saida["atualizado_em"] is not None and hasattr(saida["atualizado_em"], "isoformat"):
        saida["atualizado_em"] = saida["atualizado_em"].isoformat()
    return saida


def catalogo(tipo: str | None = None, ativo: bool | None = None,
             atualizado_desde: str | None = None) -> dict:
    if tipo is not None and tipo not in ("produto", "servico", "adicional"):
        raise DadoInvalido("tipo: use produto, servico ou adicional.")
    onde, args = [], []
    if tipo:
        onde.append("tipo = %s"); args.append(tipo)
    if ativo is not None:
        onde.append("ativo = %s"); args.append(bool(ativo))
    if atualizado_desde:
        onde.append("COALESCE(atualizado_em, criado_em) >= %s::timestamptz"); args.append(atualizado_desde)
    linhas = banco.varios(
        "SELECT codigo, nome, tipo, cobranca, unidade, ativo, "
        "COALESCE(atualizado_em, criado_em) AS atualizado_em FROM catalogo_item"
        + (" WHERE " + " AND ".join(onde) if onde else "") + " ORDER BY codigo", tuple(args))
    return {"itens": [item_publico(l) for l in linhas], "total": len(linhas)}


def item_do_catalogo(codigo: str) -> dict | None:
    if not _RX_CODIGO.match(codigo or ""):
        return None
    linha = banco.um(
        "SELECT codigo, nome, tipo, cobranca, unidade, ativo, "
        "COALESCE(atualizado_em, criado_em) AS atualizado_em FROM catalogo_item WHERE codigo = %s",
        (codigo,))
    return item_publico(linha) if linha else None


def codigos_do_catalogo() -> set:
    return {l["codigo"] for l in banco.varios("SELECT codigo FROM catalogo_item")}


# ── o termo assinado: validação (sem banco) ─────────────────────────────────
def _texto(d: dict, chave: str, teto: int, obrigatorio: bool = False) -> str:
    v = d.get(chave)
    if v is None or str(v).strip() == "":
        if obrigatorio:
            raise DadoInvalido(f"{chave}: obrigatório.")
        return ""
    if not isinstance(v, (str, int)) or isinstance(v, bool):
        raise DadoInvalido(f"{chave}: texto esperado.")
    v = str(v).strip()
    if len(v) > teto:
        raise DadoInvalido(f"{chave}: até {teto} caracteres.")
    return v


def _centavos(d: dict, chave: str) -> int | None:
    """Dinheiro entra em CENTAVOS, inteiro. Texto e número com vírgula são recusados (o `SUM` em
    dinheiro texto já perdeu centavos nesta casa)."""
    v = d.get(chave)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > 10**11:
        raise DadoInvalido(f"{chave}: inteiro em centavos, sem sinal.")
    return v


def _documento(valor) -> str:
    so = re.sub(r"\D", "", str(valor or ""))
    if len(so) not in (11, 14) or set(so) == {"0"}:
        raise DadoInvalido("cliente.documento: CPF (11) ou CNPJ (14) dígitos.")
    return so


def validar_termo(dados, codigos: set) -> tuple[dict, list[str]]:
    """Devolve `(limpo, pendencias)`. Recusa (DadoInvalido) o que não dá para guardar; o que dá
    para guardar e o operador precisa ver vira pendência.

    🚨 CÓDIGO FORA DO CATÁLOGO NÃO RECUSA, VIRA PENDÊNCIA (recomendação minha, sem objeção dele):
    o que está assinado não se assina de novo. O NOME do item não é lido para nada: a chave é o
    código (dele: *"com codigo, independente da nomenclatura"*)."""
    if not isinstance(dados, dict):
        raise DadoInvalido("O corpo `dados` precisa ser um objeto JSON.")
    pend: list[str] = []
    limpo: dict = {"id_externo": _texto(dados, "id_externo", 80, True)}
    if not _RX_ID.match(limpo["id_externo"]):
        raise DadoInvalido("id_externo: letras, números, ponto, hífen, sublinhado e dois-pontos.")
    limpo["tipo_operacao"] = _texto(dados, "tipo_operacao", 20, True)
    if limpo["tipo_operacao"] not in TIPOS_DE_OPERACAO:
        raise DadoInvalido("tipo_operacao: " + ", ".join(TIPOS_DE_OPERACAO) + ".")
    limpo["numero_termo"] = _texto(dados, "numero_termo", 12, True)
    if not limpo["numero_termo"].isdigit():
        raise DadoInvalido("numero_termo: só dígitos (a sequência de termos).")
    limpo["teste"] = dados.get("teste") is True
    limpo["observacoes"] = _texto(dados, "observacoes", 4000)

    cli = dados.get("cliente")
    if not isinstance(cli, dict):
        raise DadoInvalido("cliente: obrigatório.")
    contato = cli.get("contato") if isinstance(cli.get("contato"), dict) else {}
    limpo["cliente"] = {
        "documento": _documento(cli.get("documento")),
        "razao_social": _texto(cli, "razao_social", 200, True),
        "fantasia": _texto(cli, "fantasia", 200),
        "contato": {"nome": _texto(contato, "nome", 120), "telefone": _texto(contato, "telefone", 30),
                    "email": _texto(contato, "email", 200)}}

    ass = dados.get("assinatura")
    if not isinstance(ass, dict):
        raise DadoInvalido("assinatura: obrigatório.")
    signatarios = ass.get("signatarios") if isinstance(ass.get("signatarios"), list) else []
    if len(signatarios) > 20:
        raise DadoInvalido("assinatura.signatarios: até 20.")
    limpo["assinatura"] = {
        "plataforma": _texto(ass, "plataforma", 60, True),
        "id_envelope": _texto(ass, "id_envelope", 120, True),
        "assinado_em": _texto(ass, "assinado_em", 40, True),
        "signatarios": [{"nome": _texto(s, "nome", 120, True), "documento": _texto(s, "documento", 20)}
                        for s in signatarios if isinstance(s, dict)]}

    cond = dados.get("condicoes") if isinstance(dados.get("condicoes"), dict) else {}
    limpo["condicoes"] = {
        "dia_vencimento": cond.get("dia_vencimento") if isinstance(cond.get("dia_vencimento"), int)
        and not isinstance(cond.get("dia_vencimento"), bool) and 1 <= cond["dia_vencimento"] <= 31 else None,
        "forma_pagamento": _texto(cond, "forma_pagamento", 40),
        "fidelidade_meses": cond.get("fidelidade_meses") if isinstance(cond.get("fidelidade_meses"), int)
        and not isinstance(cond.get("fidelidade_meses"), bool) and 0 <= cond["fidelidade_meses"] <= 120 else None,
        "inicio_vigencia": _texto(cond, "inicio_vigencia", 40),
        "reajuste": _texto(cond, "reajuste", 120),
        "adesao_centavos": _centavos(cond, "adesao_centavos")}

    itens = dados.get("itens")
    if not isinstance(itens, list) or not itens:
        raise DadoInvalido("itens: pelo menos um.")
    if len(itens) > TETO_ITENS:
        raise DadoInvalido(f"itens: até {TETO_ITENS}.")
    limpo["itens"] = []
    for n, it in enumerate(itens, 1):
        if not isinstance(it, dict):
            raise DadoInvalido(f"itens[{n}]: objeto esperado.")
        codigo = _texto(it, "codigo", 20, True)
        if not _RX_CODIGO.match(codigo):
            raise DadoInvalido(f"itens[{n}].codigo: formato de código do catálogo.")
        qtd = it.get("quantidade")
        if isinstance(qtd, bool) or not isinstance(qtd, int) or not 1 <= qtd <= 10000:
            raise DadoInvalido(f"itens[{n}].quantidade: inteiro de 1 a 10000.")
        modalidade = _texto(it, "modalidade", 12, True)
        if modalidade not in MODALIDADES:
            raise DadoInvalido(f"itens[{n}].modalidade: " + ", ".join(MODALIDADES) + ".")
        if codigo not in codigos:
            pend.append(f"item {n}: o código {codigo} não está no catálogo")
        limpo["itens"].append({
            "codigo": codigo, "quantidade": qtd, "modalidade": modalidade,
            "valor_unitario_centavos": _centavos(it, "valor_unitario_centavos"),
            "desconto_centavos": _centavos(it, "desconto_centavos"),
            "valor_final_centavos": _centavos(it, "valor_final_centavos")})

    veiculos = dados.get("veiculos") if isinstance(dados.get("veiculos"), list) else []
    if len(veiculos) > TETO_VEICULOS:
        raise DadoInvalido(f"veiculos: até {TETO_VEICULOS}.")
    doc_itens = {i["codigo"] for i in limpo["itens"]}
    limpo["veiculos"] = []
    for n, v in enumerate(veiculos, 1):
        if not isinstance(v, dict):
            raise DadoInvalido(f"veiculos[{n}]: objeto esperado.")
        cods = v.get("itens") if isinstance(v.get("itens"), list) else []
        cods = [str(c) for c in cods][:50]
        fora = [c for c in cods if c not in doc_itens]
        if fora:
            pend.append(f"veículo {n}: cita item que não está no contrato ({', '.join(fora[:5])})")
        veic = {"placa": _texto(v, "placa", 12).upper(), "chassi": _texto(v, "chassi", 25).upper(),
                "marca_modelo": _texto(v, "marca_modelo", 120), "itens": cods,
                "sai": v.get("sai") is True}
        if not veic["placa"] and not veic["chassi"]:
            pend.append(f"veículo {n}: sem placa e sem chassi (a definir)")
        limpo["veiculos"].append(veic)
    return limpo, pend


def conferir_pdf(dados: bytes, sha256_informado: str | None, rotulo: str = "termo") -> str:
    """Só PDF, pelo CONTEÚDO; tamanho; e o hash que o CRM informou. Devolve o sha256."""
    if not dados:
        raise DadoInvalido(f"{rotulo}: arquivo vazio.")
    if len(dados) > TETO_PDF:
        raise DadoInvalido(f"{rotulo}: maior que {TETO_PDF // (1024 * 1024)} MB.")
    if not dados.startswith(b"%PDF-"):
        raise DadoInvalido(f"{rotulo}: não é um PDF.")
    real = _sha(dados)
    if sha256_informado is not None and not hmac.compare_digest(real, str(sha256_informado).lower()):
        raise DadoInvalido(f"{rotulo}: o sha256 informado não confere com o arquivo recebido.")
    return real


def protocolo(consumidor: str, id_externo: str, sha_pdf: str) -> str:
    """O hash de rastreio da operação (dele: *"teremos um hash para essas operações"*)."""
    return _sha(f"{consumidor}|{id_externo}|{sha_pdf}")[:20]


# ── o termo assinado: gravação ──────────────────────────────────────────────
def _reais(c: int | None) -> str:
    return "" if c is None else f"R$ {c // 100:,}".replace(",", ".") + f",{c % 100:02d}"


def valores_do_chamado(limpo: dict, pend: list[str], prot: str) -> dict:
    """O que o operador lê no chamado. 🚨 Tudo TEXTO: nada do CRM é interpretado pela tela."""
    cli, ass, cond = limpo["cliente"], limpo["assinatura"], limpo["condicoes"]
    itens = "\n".join(
        f"{i['codigo']} × {i['quantidade']} ({i['modalidade']})"
        + (f" · unitário {_reais(i['valor_unitario_centavos'])}" if i["valor_unitario_centavos"] is not None else "")
        + (f" · final {_reais(i['valor_final_centavos'])}" if i["valor_final_centavos"] is not None else "")
        for i in limpo["itens"])
    veiculos = "\n".join(
        " | ".join(p for p in (v["placa"] or "placa a definir", v["chassi"], v["marca_modelo"],
                               "SAI" if v["sai"] else "", ", ".join(v["itens"])) if p)
        for v in limpo["veiculos"])
    condicoes = " · ".join(p for p in (
        f"vencimento dia {cond['dia_vencimento']}" if cond["dia_vencimento"] else "",
        cond["forma_pagamento"], f"fidelidade {cond['fidelidade_meses']} meses"
        if cond["fidelidade_meses"] is not None else "",
        f"vigência {cond['inicio_vigencia']}" if cond["inicio_vigencia"] else "",
        f"reajuste {cond['reajuste']}" if cond["reajuste"] else "",
        f"adesão {_reais(cond['adesao_centavos'])}" if cond["adesao_centavos"] is not None else "") if p)
    v = {"OPERACAO": limpo["tipo_operacao"], "NUMERO_DO_TERMO": limpo["numero_termo"],
         "CLIENTE": f"{cli['razao_social']} ({cli['documento']})",
         "CONTATO": " · ".join(p for p in cli["contato"].values() if p),
         "ASSINATURA": f"{ass['plataforma']} · envelope {ass['id_envelope']} · {ass['assinado_em']}",
         "ITENS": itens, "VEICULOS": veiculos, "CONDICOES": condicoes,
         "OBSERVACOES": limpo["observacoes"], "PENDENCIAS": "\n".join(pend),
         "PROTOCOLO": prot, "ID_NO_CRM": limpo["id_externo"]}
    if limpo["teste"]:
        v["TESTE"] = "ENVIO DE TESTE — não executar"
    return {k: val for k, val in v.items() if val}


def termo_recebido(consumidor: str, id_externo: str) -> dict | None:
    linha = banco.um(
        """SELECT protocolo, recebido_em, numero_termo, solicitacao_id, card_id, teste, pendencias
             FROM api_externa_termo WHERE consumidor = %s AND id_externo = %s""",
        (consumidor, id_externo))
    if not linha:
        return None
    return {"id_externo": id_externo, "protocolo": linha["protocolo"],
            "recebido_em": linha["recebido_em"].isoformat() if hasattr(linha["recebido_em"], "isoformat")
            else linha["recebido_em"],
            "numero_termo": linha["numero_termo"], "chamado": linha["card_id"],
            "teste": linha["teste"], "pendencias": linha["pendencias"] or []}


def receber_termo(chave: dict, dados, pdf: bytes, sha_pdf_informado: str | None,
                  anexos: list[tuple[str, bytes]] | None = None, ip: str | None = None) -> dict:
    """Valida, reserva o `id_externo`, guarda os arquivos, grava a solicitação e o card.

    🚨 A RESERVA VEM ANTES DE TUDO (`ON CONFLICT DO NOTHING`): dois envios iguais ao mesmo tempo
    não viram dois chamados. O card NUNCA derruba o recebimento (a ordem do formulário: gravar
    primeiro, card depois)."""
    from . import formularios, pipeline
    anexos = anexos or []
    if len(anexos) > TETO_ANEXOS:
        raise DadoInvalido(f"anexos: até {TETO_ANEXOS}.")
    limpo, pend = validar_termo(dados, codigos_do_catalogo())
    sha_pdf = conferir_pdf(pdf, sha_pdf_informado)
    for nome, conteudo in anexos:
        conferir_pdf(conteudo, None, rotulo=f"anexo {nome!r}")
    consumidor = chave["consumidor"]
    prot = protocolo(consumidor, limpo["id_externo"], sha_pdf)

    reserva = banco.um(
        """INSERT INTO api_externa_termo
               (consumidor, chave_id, id_externo, protocolo, numero_termo, tipo_operacao,
                dados, sha256_pdf, teste, pendencias, ip)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (consumidor, id_externo) DO NOTHING RETURNING id""",
        (consumidor, chave["id"], limpo["id_externo"], prot, limpo["numero_termo"],
         limpo["tipo_operacao"], json.dumps(limpo, ensure_ascii=False), sha_pdf, limpo["teste"],
         json.dumps(pend, ensure_ascii=False), ip))
    if not reserva:
        ja = termo_recebido(consumidor, limpo["id_externo"])
        return {**(ja or {}), "repetido": True}

    try:
        d = formularios.definicao(SLUG_DO_FORMULARIO, so_ativo=False)
        guardados = []
        for campo, nome, conteudo in [("TERMO_ASSINADO", f"termo_{limpo['numero_termo']}.pdf", pdf)] + [
                ("ANEXOS", nome, conteudo) for nome, conteudo in anexos]:
            g = formularios.guardar_arquivo(nome, conteudo)
            g.update(campo=campo, mime="application/pdf")
            guardados.append(g)
        r = formularios.registrar(d, valores_do_chamado(limpo, pend, prot), guardados, ip=ip)
    except Exception:
        # 🚨 Sem solicitação gravada, a reserva SAI: senão o reenvio do CRM leria "já recebido"
        # de um termo que não chegou a lugar nenhum.
        banco.executar("DELETE FROM api_externa_termo WHERE id = %s AND solicitacao_id IS NULL",
                       (reserva["id"],))
        raise
    card = None
    try:
        etapa = pipeline.etapa_dos_chamados()
        if etapa:
            card = pipeline.criar(etapa["aba_id"], etapa["id"], solicitacao_id=r["id"],
                                  titulo=f"Termo {limpo['numero_termo']} assinado · "
                                         f"{limpo['cliente']['fantasia'] or limpo['cliente']['razao_social']}"[:120])
    except Exception:  # noqa: BLE001
        log.exception("api externa: termo %s gravado (solicitação %s) e o card estourou",
                      limpo["id_externo"], r["id"])
    banco.executar("UPDATE api_externa_termo SET solicitacao_id = %s, card_id = %s WHERE id = %s",
                   (r["id"], (card or {}).get("id"), reserva["id"]))
    log.info("api externa: termo %s de %s -> solicitação %s, card %s, protocolo %s",
             limpo["id_externo"], consumidor, r["id"], (card or {}).get("id"), prot)
    return {**termo_recebido(consumidor, limpo["id_externo"]), "repetido": False}
