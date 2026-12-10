"""O cadastro de clientes do MoviZap vira ESPELHO do FPSL (09/12/2026, mescla 2.2c).

🔵 Dele, 08/12: *"a aba no movizap 'cadastro'... deve ser caminho API para o
cadastros do FPSL, mesclado, deve permanecer em FPSL porém acessado pelo
movizap"*. E em 09/12, as regras da mescla:
  · duplicados do Harmonit: *"N clientes → 1 ficha"*;
  · as 51 fichas só do FPSL (fonte contrato): *"já devem fazer parte daquela
    base unificada, porém especificando origem no banco"* → `origem='fpsl'`;
  · os sem documento: *"entram marcados 'a conferir'"*.

O QUE ESTE MÓDULO FAZ, E SÓ:
  · lê as entidades pela ponte (`/api/cadastro/entidades`, só leitura);
  · casa por DOCUMENTO (dígitos e letras -- o CNPJ novo tem letra);
  · atualiza nome, fantasia e e-mail de TODOS os clientes daquele documento;
  · cria cliente `origem='fpsl'` para a entidade que o MoviZap não tem;
  · marca `revisar` quem não tem documento (e casa quem tem o CNPJ no nome).

🚨 NUNCA muda id, NUNCA apaga: 5 tabelas apontam para `cliente` (contato,
disparo_destino, email_mensagem, formulario_solicitacao, formulario_convite).
🚨 DOCUMENTO ZERADO NÃO É DOCUMENTO: `00000000000000` juntaria empresas
diferentes numa ficha só (memória de 2026).
⚠️ Não mexe em `ativo`, `harmonit_id` dos existentes, contatos nem telefones:
isso segue com o sync do Harmonit (`sync.py`), que com `cliente_fonte='fpsl'`
deixa de escrever nome/fantasia/documento/e-mail (2.2d).
⚠️ E-mail vazio no FPSL não apaga e-mail do MoviZap: vazio é "não sei", não "não tem".
"""
import logging
import re

from . import banco, fpsl_ponte

log = logging.getLogger("movizap.sync_fpsl")

CHAVE_FONTE = "cliente_fonte"           # config: 'fpsl' = a mescla está ligada
SO_RELATO = ("cpf_em_cadastros_diferentes", "espera_sync_harmonit")  # não gravam
MOTIVO_SEM_DOC = "sem documento: não liga ao Cadastro do FPSL (a conferir)"
_RX_DOC_NO_NOME = re.compile(
    r"\b(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2})\b")


def doc(valor) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(valor or "")).upper()


def documento_serve(valor) -> bool:
    d = doc(valor)
    return len(d) in (11, 14) and set(d) != {"0"}


def fonte_ligada() -> bool:
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (CHAVE_FONTE,))
    return bool(linha and str(linha.get("valor") or "").strip().lower() == "fpsl")


def entidades_do_fpsl() -> list[dict]:
    return (fpsl_ponte._pedir("/api/cadastro/entidades", {}) or {}).get("entidades") or []


def _texto(v) -> str | None:
    t = str(v or "").strip()
    return t or None


def plano(entidades: list[dict], clientes: list[dict]) -> dict:
    """O que a sincronização FARIA, sem gravar nada. Compara VALOR, campo a campo."""
    por_doc: dict[str, list[dict]] = {}
    for c in clientes:
        if documento_serve(c.get("documento")):
            por_doc.setdefault(doc(c["documento"]), []).append(c)
    ent_por_doc = {doc(e["documento"]): e for e in entidades if documento_serve(e.get("documento"))}

    acoes: list[dict] = []
    resumo = {"entidades": len(entidades), "entidades_com_documento": len(ent_por_doc),
              "clientes": len(clientes), "clientes_casados": 0, "documentos_n_para_1": 0,
              "atualizar": 0, "campos_a_atualizar": 0, "criar": 0,
              "casar_pelo_nome": 0, "a_conferir": 0, "so_no_movizap": 0}

    # 🚨 O CNPJ ESCRITO NO NOME CASA ANTES DE DECIDIR O QUE CRIAR: sem isto a
    # ficha viraria cliente NOVO ao lado do que já existe (achado pelo teste).
    # O casado entra no mapa e, no laço abaixo, ganha também o nome certo.
    pelo_nome: dict[int, str] = {}
    for c in clientes:
        if documento_serve(c.get("documento")):
            continue
        achado = _RX_DOC_NO_NOME.search(str(c.get("nome") or ""))
        if achado and doc(achado.group(1)) in ent_por_doc:
            pelo_nome[c["id"]] = doc(achado.group(1))
            por_doc.setdefault(pelo_nome[c["id"]], []).append(c)
            acoes.append({"acao": "casar_pelo_nome", "cliente_id": c["id"],
                          "documento": pelo_nome[c["id"]]})
            resumo["casar_pelo_nome"] += 1

    for d, e in ent_por_doc.items():
        mz = por_doc.get(d) or []
        if len(mz) > 1:
            resumo["documentos_n_para_1"] += 1
        if not mz:
            # 🚨 Entidade COM `harmonit_id` que o MoviZap não tem é cliente novo
            # do ERP: quem o cria é o sync do Harmonit, com o id certo. Criada
            # aqui como `fpsl`, o upsert do `sync.py` (WHERE origem='harmonit')
            # a pularia e os contatos dela nunca chegariam. Só se relata.
            if e.get("harmonit_id"):
                acoes.append({"acao": "espera_sync_harmonit", "documento": d,
                              "harmonit_id": e["harmonit_id"]})
                resumo["espera_sync_harmonit"] = resumo.get("espera_sync_harmonit", 0) + 1
                continue
            acoes.append({"acao": "criar", "documento": d, "entidade": e})
            resumo["criar"] += 1
            continue
        for c in mz:
            resumo["clientes_casados"] += 1
            # 🚨 DUPLICADO NO HARMONIT (achado na listagem de 09/12): o mesmo
            # CNPJ com `harmonit_id` diferente é OUTRO cadastro do ERP (filial,
            # contrato) com fantasia e e-mail próprios -- HORSE 951 "SANASA" ×
            # 952 "UNICAMP" --, e a ficha do FPSL guarda só UM deles. N→1 (dele,
            # 09/12) vale para a IDENTIDADE: a razão social segue a ficha. A
            # fantasia e o e-mail daquele cadastro NÃO são sobrescritos, senão
            # a diferença entre os contratos sumiria.
            novos = {"nome": _texto(e.get("razao")), "nome_fantasia": _texto(e.get("fantasia")),
                     "email": _texto(e.get("email"))}
            hid_e = str(e.get("harmonit_id") or "")
            hid_c = str(c.get("harmonit_id") or "")
            if hid_e and hid_c and hid_e != hid_c:
                resumo["duplicado_no_harmonit"] = resumo.get("duplicado_no_harmonit", 0) + 1
                novos = {"nome": novos["nome"]}
                # 🚨 CPF repetido no ERP é PESSOA DIFERENTE, não filial: em 09/12
                # "RELISON POSSIDONIO" viraria "THIAGO TÉCNICO" e "EQUIPE
                # COMERCIAL" viraria uma pessoa. Não se troca nada; só se relata.
                if len(d) == 11:
                    acoes.append({"acao": "cpf_em_cadastros_diferentes", "cliente_id": c["id"],
                                  "documento": d, "nome_aqui": c.get("nome"),
                                  "nome_na_ficha": _texto(e.get("razao"))})
                    resumo["cpf_em_cadastros_diferentes"] = resumo.get("cpf_em_cadastros_diferentes", 0) + 1
                    continue
            mudar = {k: v for k, v in novos.items()
                     if v is not None and (c.get(k) or None) != v}
            if mudar:
                acoes.append({"acao": "atualizar", "cliente_id": c["id"], "documento": d,
                              "campos": mudar, "antes": {k: c.get(k) for k in mudar}})
                resumo["atualizar"] += 1
                resumo["campos_a_atualizar"] += len(mudar)

    for c in clientes:
        if documento_serve(c.get("documento")):
            if doc(c["documento"]) not in ent_por_doc:
                resumo["so_no_movizap"] += 1
            continue
        if c["id"] in pelo_nome:
            continue
        if not (c.get("revisar") and MOTIVO_SEM_DOC in str(c.get("motivo_revisao") or "")):
            acoes.append({"acao": "a_conferir", "cliente_id": c["id"]})
            resumo["a_conferir"] += 1
    return {"resumo": resumo, "acoes": acoes}


def clientes() -> list[dict]:
    return banco.varios(
        "SELECT id, nome, nome_fantasia, documento, email, revisar, motivo_revisao, "
        "       origem, harmonit_id FROM cliente ORDER BY id")


def aplicar(acao: dict) -> str:
    """Grava UMA ação. Nenhuma muda id nem apaga linha."""
    a = acao["acao"]
    with banco.cursor() as cur:
        if a == "atualizar":
            sets = ", ".join(f"{k} = %s" for k in acao["campos"])
            cur.execute(f"UPDATE cliente SET {sets}, atualizado_em = now() WHERE id = %s",
                        tuple(acao["campos"].values()) + (acao["cliente_id"],))
            return f"cliente {acao['cliente_id']}: {', '.join(acao['campos'])} do FPSL"
        if a == "criar":
            e = acao["entidade"]
            hid = None  # só se cria entidade SEM harmonit_id (ver `plano`)
            cur.execute(
                """INSERT INTO cliente (nome, nome_fantasia, documento, tipo_pessoa, email,
                                        origem, harmonit_id, ativo, revisar, atualizado_em)
                   VALUES (%s, %s, %s, %s, %s, 'fpsl', %s, %s, false, now()) RETURNING id""",
                (_texto(e.get("razao")) or f"(sem nome) {acao['documento']}",
                 _texto(e.get("fantasia")), acao["documento"], e.get("tipo_pessoa"),
                 _texto(e.get("email")), hid, bool(e.get("ativo", True))))
            return f"cliente {cur.fetchone()['id']} criado do FPSL ({acao['documento']}, origem fpsl)"
        if a == "casar_pelo_nome":
            cur.execute("UPDATE cliente SET documento = %s, atualizado_em = now() "
                        "WHERE id = %s AND coalesce(documento, '') !~ '[1-9A-Za-z]'",
                        (acao["documento"], acao["cliente_id"]))
            return f"cliente {acao['cliente_id']}: documento {acao['documento']} tirado do nome"
        if a == "a_conferir":
            cur.execute(
                """UPDATE cliente SET revisar = true,
                          motivo_revisao = CASE WHEN coalesce(motivo_revisao, '') = '' THEN %s
                                                ELSE motivo_revisao || ' · ' || %s END
                    WHERE id = %s""", (MOTIVO_SEM_DOC, MOTIVO_SEM_DOC, acao["cliente_id"]))
            return f"cliente {acao['cliente_id']}: marcado a conferir"
    raise ValueError(f"ação desconhecida: {a}")


def executar(gravar: bool = False, so: str | None = None, limite: int | None = None) -> dict:
    """Lista (padrão) ou grava. `so` = um cliente_id ou documento (validação de 1)."""
    p = plano(entidades_do_fpsl(), clientes())
    acoes = p["acoes"]
    if so:
        acoes = [x for x in acoes if x["acao"] not in SO_RELATO
                 and (str(x.get("cliente_id")) == so or x.get("documento") == doc(so))][:1]
    if limite:
        acoes = acoes[:limite]
    # `cpf_em_cadastros_diferentes` é só relatório: não grava nada.
    feitas = [aplicar(x) for x in acoes if x["acao"] not in SO_RELATO] if gravar else []
    if gravar:
        log.info("sync_fpsl: %s ações gravadas", len(feitas))
    return {"resumo": p["resumo"], "acoes": acoes, "feitas": feitas, "gravou": gravar}
