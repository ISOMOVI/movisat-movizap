# Propostas de 15/12/2026 (noite) — só propostas, nada executado

Pedidos dele: *"proponha apenas"* (engasgo) · *"proponha"* (pendências do cruzamento) · *"explane e proponha"* (Contas a Receber) ·
*"ja existe regra para que eles existam, verifique e proponha e evite nova duplicações"* (botões) · *"apenas proponha, levante e
coloque como demanda"* (sites) · *"é de se propor sim"* (série ao receber).

## 1. Botões da conversa do WhatsApp

Medido na tela (1440x900, conta do admin): aba Todas com 100 linhas — "Entrar" em 92 e "Assumir" em 8; Sem dono 6 linhas, "Assumir"
em 6; Minhas 1 linha, nenhum botão; Time vazia. Conversa sem dono aberta: "Ações" + "Assumir", e "Ações" abre uma faixa SEM botão.
Conversa de outro dono: só "Ações"; o "Entrar" fica dentro da barra, a dois cliques.

| Botão | Onde | Regra e de quem é |
|---|---|---|
| Entrar | linha da lista | DELE, 30/09: *"deveria entrar pelo botão de entrar pois está em andamento"*; DELE, 15/12: fora de "Minhas" e das próprias |
| Entrar | dentro da barra "Ações" | texto meu; é o único caminho para quem abriu sem entrar |
| Assumir / Reabrir | linha da lista | texto meu ("dá para pegar daqui, sem abrir antes"); "Ir para a aberta" é pedido dele de 30/09 |
| Assumir / Reabrir e assumir | cabeçalho | sem origem encontrada para o "Assumir"; o de encerrada vem do conserto de 12/08 |
| Reabrir e assumir | fim do fio (só encerrada) | doc dono, 12/08; nenhum teste trava o rótulo |
| Encerrar para todos | barra, aba Time | DELE, 09/12: *"nas conversas de 'Time' botão de 'Encerrar para todos' somente ali"*. As duas fileiras são alternativas (v-if/v-else): NÃO é duplicação |
| Sair | barra | pedido dele de 12/08 |
| "×" no próprio nome | acompanhando | meu, de 15/12 (bloco C) — virou segundo caminho para a mesma ação |
| Ações | cabeçalho | dele, 07/10: barra recolhida "pelo ganho de tela"; botão e barra não aparecem juntos |

Proposta:
1. "Entrar" na linha de conversa que a pessoa JÁ acompanha: tirar (a lista traz `c.acompanho`). Pequeno, risco baixo.
2. "Reabrir e assumir" do fim do fio: tirar, ficando o do cabeçalho (o aviso "Atendimento concluído…" fica). Pequeno, risco baixo.
3. "Assumir"/"Reabrir" na linha e no cabeçalho: MANTER os dois (pegar sem abrir × pegar depois de ler); fica escrito como exceção.
4. "Entrar" de quem está de fora: sair de dentro da barra e ir para o cabeçalho, no lugar do "Assumir" — o cabeçalho passa a ter sempre UMA ação de entrada, a um clique. Pequeno, risco médio (`caixa_2309` trava o lugar atual).
5. "Ações" não aparecer quando a barra não tem botão (hoje abre vazia em conversa sem dono vista de fora). Pequeno, risco baixo.
6. "×" do próprio nome: voltar a não existir, ficando só o "Sair" da barra. Pequeno, risco baixo.
7. "Encerrar para todos": não mexer.
8. Para não duplicar de novo: tabela "ação → único lugar" em `06_Conteudo_das_Telas.md` (seção "A barra de ações", que está velha), com as exceções, e um teste que reprova rótulo de ação repetido na conversa aberta.
Não confirmado: aba Time (vazia para o admin); o que cada atendente vê na aba Todas.

## 2. Sites do Bitrix24 (Downloads\Sites) — piloto do gerador

Formato: cada zip tem `manifest.json`, `files.json` (id → nome), `files/` (imagens sem extensão) e `LANDING/*.json` (um descritor do
site + páginas com `BLOCKS`). Cada bloco tem `code` (o modelo), `nodes`, `cards`, `style`, `anchor`; só bloco redesenhado traz HTML
pronto. O gerador precisa conhecer cada modelo de bloco.

- 13 páginas da lista dele: 28 tipos de bloco distintos. O piloto traduz 9; com eles, 5 páginas já sairiam inteiras (abastecimentos,
  dashboard, manutenções, visitas e entregas, identificação de motoristas). Faltam 19 tradutores (≈9 simples, 6 médios, 4 trabalhosos:
  carrossel de vídeos do YouTube, carrossel de 6 imagens, slider texto+imagem, segundo formulário).
- 5 páginas pesam ~105 MB por quatro GIFs animados (dois de 36,3 MB e dois de 14,6 MB). Converter para vídeo resolve.
- 27 imagens referenciadas não vieram no export (16 existem em outro zip do pacote; 3 testadas ainda respondem no CDN do Bitrix).
- Toda página tem formulário do Bitrix; nenhum script externo nos blocos; contadores (Analytics, GTM, pixel) ficam no descritor.
- Piloto: `C:\code\fpsl_interno\mockup\site_piloto\index.html` (Gestão de Abastecimentos, 10 blocos, 14 imagens; gerador em `_gerador\`).
Decisões dele: endereço de cada página; qual formulário próprio (forms.movisat.com.br) liga em cada uma; GIFs → vídeo; ícones (o
original usa fontes pagas: licença, conjunto livre ou SVG); quais contadores voltam; e as outras 4 do pacote (`black_friday`,
`p_gina_inicial`, `tabela_de_valores`, `tutorial_movisat` — 21 tipos de bloco a mais).

## 3. Engasgo geral do MoviZap

Medido: as consultas são rápidas (notificações 1 a 53 ms; lista 51 a 53 ms; abrir conversa 18 a 51 ms). O log só registra pedido
lento: 1.262 de notificações acima de 1 s em 129 mil (≈1%); 781 em 09/12 (612 às 15h: volta do canal + importação do histórico);
em 972 dos 1.262 havia outro pedido lento no mesmo segundo. O serviço roda com 1 worker e 8 conexões de banco.
Proposta, nesta ordem: (a) importação de histórico e rotinas pesadas fora do horário; (b) prazo curto na busca de foto de perfil
(chegou a segurar 20 s); (c) notificações de 8 s para 15 s, ou por evento; (d) 2 workers — exige conferir antes o que o app guarda
em memória de processo (travas, caches, o processador de mensagens), senão duplica trabalho; (e) instalar `pg_stat_statements`.

## 4. As 186 pendências que são limite do cruzamento

São 121 de identificador que não é placa (chassi, provisório, "a definir") e 65 de cliente sem placa nenhuma nos termos (20 clientes;
14 sem documento na chave). Proposta: tipo próprio na pendência (coluna `tipo` em `pendencia`, preenchida por `base_cliente`):
`divergencia` (as reais) × `limite_do_cruzamento`; a aba Inventário do cliente mostra as duas listas separadas e o painel de
pendências filtra por tipo. Nada some; só deixa de misturar. Para os 14 clientes sem documento: lista para ele informar o documento.

## 5. Contas a Receber lenta

A grade já aparece em ≈1,1 s (`car/clientes`: 0,3 a 0,4 s, 377 KB). O que alonga é `car/fila-sem-valor` (0,8 a 2,0 s) e, no Gerar,
`car/gerar` (1,3 a 1,6 s, 954 KB) — as duas no servidor do FPSL ATUAL, que não se mexe sem a palavra dele. Proposta (lá): a fila
devolver só a contagem e trazer as linhas ao abrir; o Gerar mandar os lançamentos de um cliente só quando ele é aberto. Alternativa
sem mexer lá: o MoviZap guardar a resposta da fila por 60 s (a tela para de esperar; o dado pode ter até 1 min).

## 6. Série ao receber a compra

Hoje "Receber" soma quantidade. Proposta: para item controlado por série (rastreador, chip), o Receber pede as séries (colar lista ou
ler arquivo), confere a quantidade e a duplicidade, e cada série nasce em `estoque_serie` (item, série, estado, compra de origem);
com o interruptor ligado, cadastra também no Harmonit/WESO pela rota que já existe para isso no FPSL (desligada). Sem interruptor,
fica só na nossa base. Depende dele: se a série já deve nascer na WESO.
