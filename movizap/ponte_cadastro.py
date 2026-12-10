"""Os CONTATOS de uma entidade, para a ficha do FPSL (09/12/2026, mescla 2.3).

🔵 Dele, 08/12: *"isso mesmo e cruzar no movizap com os vinculados e daí ter a
base oficial de entidades"*. O FPSL é dono da ENTIDADE; os contatos (pessoas,
telefones, WhatsApp) vivem aqui, e a ficha do FPSL os lê por esta ponte.

🚨 SÓ LEITURA e SEM SESSÃO: quem chama é o FPSL, máquina, com a mesma chave
`X-Ponte-Key` das outras pontes (`ponte_interno.chave_vale`).
⚠️ CAMPOS UM A UM: nome, relação, e-mail e telefones (com o "tem WhatsApp").
Nada de conversa, mensagem ou nota.
"""
import re

from . import banco


def _doc(valor) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(valor or "")).upper()


def contatos(documento: str) -> dict:
    d = _doc(documento)
    if len(d) not in (11, 14) or set(d) == {"0"}:
        return {"documento": d, "clientes": [], "contatos": []}
    clientes = banco.varios(
        "SELECT id FROM cliente WHERE upper(regexp_replace(coalesce(documento,''), "
        "'[^0-9A-Za-z]', '', 'g')) = %s", (d,))
    ids = [c["id"] for c in clientes]
    if not ids:
        return {"documento": d, "clientes": [], "contatos": []}
    linhas = banco.varios(
        """SELECT ct.id, ct.nome, ct.relacao, ct.email, ct.ativo,
                  COALESCE((SELECT json_agg(json_build_object(
                                'e164', t.e164, 'whatsapp', t.tem_whatsapp,
                                'principal', t.principal) ORDER BY t.principal DESC, t.id)
                              FROM contato_telefone t WHERE t.contato_id = ct.id), '[]') AS telefones
             FROM contato ct
            WHERE ct.cliente_id = ANY(%s)
            ORDER BY ct.ativo DESC, lower(ct.nome), ct.id""", (ids,))
    return {"documento": d, "clientes": ids, "contatos": [{
        "id": r["id"], "nome": r["nome"], "relacao": r["relacao"], "email": r["email"],
        "ativo": bool(r["ativo"]), "telefones": r["telefones"] or []} for r in linhas]}
