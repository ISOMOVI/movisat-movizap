"""Avisos de evento — o cartão que aparece no canto do painel antes da hora (11/12/2026).

🔵 Dele (11/12): *"notificações de eventos que aparecem na tela inicial para
cada colaborador, inicialmente o que está na agenda do google 30min antes e
depois 5min antes"* e, ao aprovar: *"documente a estrutura pois futuramente
outras tarefas e internas e da agenda tbm, mas com cores diferentes e a fonte
(oriundo) deve aparecer como no caso do 'google meet' - por enquanto suba
somente do google agenda"*.

A ESTRUTURA (doc dono: `docs/20_Avisos_de_Evento.md`):
  · cada FONTE é uma função `fn(atendente_id) -> list[dict]` registrada em
    `FONTES`; ela devolve só o que é DA PESSOA e começa dentro da janela;
  · todas devolvem o MESMO formato (`CAMPOS`), e a tela não sabe de onde veio:
    desenha pela família (`tipo`, que escolhe cor e ícone) e escreve a
    `origem` na linha de apoio;
  · a regra de QUANDO aparecer (30 e 5 min, 10 s, uma vez) mora na tela
    (`frontend/src/util/avisos.js`), igual para toda fonte.

🚨 UMA FONTE QUE QUEBRA NÃO DERRUBA AS OUTRAS: cada uma roda no seu `try`.
"""
import logging

from . import agenda

log = logging.getLogger("movizap.avisos")

# Quanto à frente a rota entrega. Maior que os 30 min do primeiro aviso: a tela
# relê a cada 5 min e precisa já ter o evento quando ele cruzar a marca.
JANELA_MIN = 45

# O formato de TODO aviso, de qualquer fonte. `id` é estável e começa pela
# fonte (`agenda:<id do evento>`); `acao` e `abrir` são opcionais.
CAMPOS = ("id", "tipo", "origem", "titulo", "inicio", "fim", "local", "acao", "abrir")

# 🔵 11/12: só a agenda do Google. Tarefa e evento interno entram AQUI, com a
# própria família (`tipo`) -- e a cor dela nasce no componente.
FONTES = {
    "agenda": agenda.avisos_da_pessoa,
}


def da_pessoa(atendente_id: int | None) -> list[dict]:
    """Os avisos de TODAS as fontes para esta pessoa, por ordem de início."""
    if not atendente_id:
        return []
    juntos = []
    for nome, fonte in FONTES.items():
        try:
            for a in fonte(atendente_id, JANELA_MIN):
                juntos.append({c: a.get(c) for c in CAMPOS})
        except Exception:  # noqa: BLE001 -- uma fonte nunca cala as outras
            log.exception("fonte de avisos %s quebrou para o atendente %s", nome, atendente_id)
    juntos.sort(key=lambda a: (a["inicio"] or "", a["titulo"] or ""))
    return juntos
