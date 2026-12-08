# -*- coding: utf-8 -*-
"""A ponte de LEITURA para o FPSL: quem atende aqui (08/12/2026).

🔵 A tela `CAD_2.4 Interno` do FPSL cruza as contas do painel dela com os
atendentes do MoviZap (decisão dele de 03/12: *"a tela de interno deve ser
baseada no Movizap -- ajuste e cruze os dados"*). Ela chama
`GET /api/ponte-fpsl/atendentes` com a chave `X-Ponte-Key`
(`fpsl_weso/painel/movizap_ponte.py`, `atendentes()`).

🚨 A ROTA NÃO EXISTIA. O plano de 03/12 dizia que este arquivo estava escrito,
mas ele ficou numa pasta temporária de sessão e se perdeu: 📏 a tela do FPSL
tomou **404** em 07/12 (08:45) e 08/12 (14:44, 14:52, 14:52). Esta é a
reescrita, pelo contrato que o lado de lá lê.

🚨 SÓ LEITURA E SÓ O NECESSÁRIO. A seleção é EXPLÍCITA, coluna por coluna:
`senha_hash`, `google_sub`, `convite_token`, assinatura e foto NUNCA saem —
nem por um `SELECT *` que alguém amplie depois sem perceber.

🚨 A CHAVE É A MESMA DA OUTRA PONTE (`PONTE_FPSL_SEGREDO`, nos dois `.env`),
comparada em TEMPO CONSTANTE, e segredo vazio NUNCA vale: `.env` sem a chave
não pode abrir a rota. O FPSL chama por `127.0.0.1:8008`, sem nginx; pelo
domínio público a rota também responde, e é a chave que a protege.

O contrato (o que o FPSL lê, um item por atendente):
`id, login, nome, email, ativo, owner, estado, ramal, times[], jornada_faixas,
jornada_dias[]`.
"""
from __future__ import annotations

import secrets
from zoneinfo import ZoneInfo

from . import banco
from .config import settings

_SP = ZoneInfo("America/Sao_Paulo")


def chave_vale(recebida: str | None) -> bool:
    segredo = settings.ponte_fpsl_segredo or ""
    if not segredo or not recebida:
        return False
    return secrets.compare_digest(str(recebida), segredo)


def atendentes() -> dict:
    """`{"atendentes": [...]}`, todos (ativos e inativos), por nome."""
    linhas = banco.varios("""
        SELECT a.id, a.login, a.nome, a.email, a.ativo, a.owner, a.estado,
               (SELECT l.ramal FROM agente_ligacao l
                 WHERE l.atendente_id = a.id AND l.revogado_em IS NULL
                 ORDER BY l.criado_em DESC LIMIT 1)                       AS ramal,
               COALESCE((SELECT array_agg(t.nome ORDER BY t.nome)
                          FROM atendente_time x JOIN time t ON t.id = x.time_id
                         WHERE x.atendente_id = a.id AND t.ativo), '{}')   AS times,
               (SELECT count(*) FROM atendente_jornada j
                 WHERE j.atendente_id = a.id)                             AS jornada_faixas,
               COALESCE((SELECT array_agg(DISTINCT j.dia_semana ORDER BY j.dia_semana)
                          FROM atendente_jornada j
                         WHERE j.atendente_id = a.id), '{}')              AS jornada_dias
          FROM atendente a
         ORDER BY lower(coalesce(a.nome, a.login)), a.id""")
    return {"atendentes": [{
        "id": r["id"], "login": r["login"], "nome": r["nome"], "email": r["email"],
        "ativo": bool(r["ativo"]), "owner": bool(r["owner"]), "estado": r["estado"],
        "ramal": r["ramal"], "times": list(r["times"] or []),
        "jornada_faixas": int(r["jornada_faixas"] or 0),
        "jornada_dias": [int(d) for d in (r["jornada_dias"] or [])],
    } for r in linhas]}


def _hora(v) -> str | None:
    return v.astimezone(_SP).strftime("%H:%M") if v else None


def acessos(atendente_id: int, dias: int = 30) -> dict:
    """🆕 08/12: os dias de uma pessoa (migração 132) e o agente do MicroSIP.

    `dias` fica entre 1 e 90 — o teto do filtro de período que ele deu para o
    financeiro vale aqui também, e impede pedir o histórico inteiro de uma vez.
    O histórico começa em 08/12/2026: antes disso nada guardava entrada e saída.
    """
    dias = max(1, min(int(dias or 30), 90))
    linhas = banco.varios(
        """SELECT dia, primeiro_login, ultimo_login, logins, primeiro_visto,
                  ultimo_visto, ip_ultimo
             FROM atendente_dia
            WHERE atendente_id = %s
              AND dia >= (now() AT TIME ZONE 'America/Sao_Paulo')::date - %s
            ORDER BY dia DESC""", (atendente_id, dias))
    ag = banco.um(
        """SELECT ramal, ultimo_pc, ultimo_ip, ultima_versao, ultimo_contato_em
             FROM agente_ligacao
            WHERE atendente_id = %s AND revogado_em IS NULL
            ORDER BY criado_em DESC LIMIT 1""", (atendente_id,))
    return {
        "atendente_id": atendente_id,
        "dias": [{
            "dia": r["dia"].isoformat(),
            "entrada": _hora(r["primeiro_login"] or r["primeiro_visto"]),
            "saida": _hora(r["ultimo_visto"]),
            "logins": int(r["logins"] or 0),
            "ip": r["ip_ultimo"],
        } for r in linhas],
        "microsip": ({
            "ramal": ag["ramal"], "maquina": ag["ultimo_pc"], "ip": ag["ultimo_ip"],
            "versao": ag["ultima_versao"],
            "ultimo_contato": (ag["ultimo_contato_em"].astimezone(_SP).strftime("%d/%m/%Y %H:%M")
                               if ag["ultimo_contato_em"] else None),
        } if ag else None),
    }
