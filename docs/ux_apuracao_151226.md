# Apuração de UX do MoviZap — 15/12/2026 (só sugestões, nada executado)

Pedido dele: *"apurar e sugerir apenas melhorias de UX/UE para o movizap pensando nos usuários mesmo"*.

## Base da apuração
- Log do serviço, 7 dias: 481.706 pedidos (sem saúde e webhook); pico às 9h, 12h e 17h.
- Banco, 7 dias: 1.561 mensagens de WhatsApp enviadas (Erika 443, Ludmila 369, Claudia 271, Aline 224), 1.074 no chat interno, 93 movimentos de card (Erika 41, Aline 41), 30 erros de botão.
- Navegador: 67 telas abertas no Chromium em 1440x900 e 390x800, só navegando; 0 erro de script.
- Fotos: pasta temporária `scratchpad\ux\fotos\` da sessão de 15/12 (some com a limpeza; refazer com a sonda se precisar).

## Melhorias, por ganho para quem usa todo dia

| # | O que a pessoa sente hoje (medido) | Proposta | Esforço · risco |
|---|---|---|---|
| 1 | Mover card demora: `POST /api/paineis/operacao/mover` passou de 1 s em 75 ocasiões (mediana 1,46 s, pior 2,26 s) para 93 movimentos | O card muda de coluna na hora, com marca de "gravando"; volta com aviso se o servidor recusar | médio · médio |
| 2 | Enviar mensagem falha sem dizer o que fazer: 23 dos 30 erros de botão são `enviar_mensagem`; em 18, "O WhatsApp recusou: Bad Request"; 23 respostas 409 em `/responder` | Traduzir o motivo, manter o texto digitado e oferecer "Tentar de novo" no balão | médio · baixo |
| 3 | A tela oferece ação que não pode funcionar: "Só dá para citar mensagem desta conversa" (Erika, 4), "Este grupo já tem uma conversa aberta" (Thiago, 2), "Para sair você mesmo, use 'sair'", "Você não está nesta conversa. Use Entrar" (Aline), "O texto não mudou" (Claudia, 2) | Trocar o erro pela ação certa no lugar ("Ir para a #N", "Entrar e concluir", "Sair"; "Salvar" desabilitado sem mudança) | pequeno a médio · baixo |
| 4 | Lentidão nas consultas automáticas: `/api/eu/notificacoes` (a cada 8 s) = 129.095 pedidos, 27% do tráfego, 1.193 vezes acima de 1 s (pior 11 s); abrir conversa passou de 1 s 444 vezes (mediana 2,1 s, pior 24,5 s); `/conversas` + `/conversas/resumo` e `/chat/nao-lidas` + `/chat/mencoes` sempre em par | Unir cada par numa chamada; mostrar a conversa com o que já está em tela enquanto o resto carrega | médio · médio |
| 5 | Menu lateral longo: 9 grupos e 67 telas para o dono; tudo aberto mede 2.617 px numa área de 673 px. Claudia vê 36 telas em 7 grupos, Rodrigo 41 em 8, Erika 25 em 6, Aline 17 e Thiago 16 em 5 | **Pedido dele:** ao abrir um grupo, os outros fecham; o grupo da tela atual fica aberto; interruptor nas Configurações | pequeno · baixo |
| 6 | Painel Operação: 5.763 px de largura numa área de 1.176 px para 2 cards abertos; coluna vazia mostra "solte um card aqui..." (Financeiro 4.162 px, Contratual 2.964 px) | Coluna vazia vira faixa estreita com nome e zero; abre ao arrastar um card por cima | médio · baixo |
| 7 | Lista do WhatsApp corta nome e prévia (9 textos a 1440 px) com o painel da direita vazio | Lista mais larga em tela grande, prévia em duas linhas, nome da empresa inteiro | pequeno · baixo |
| 8 | Contas a Receber leva 5,2 s para assentar; Gerar desenha tudo de uma vez (55.009 px de altura no celular) | Paginar ou carregar por rolagem; grade antes dos totais | médio · médio |
| 9 | Alvos de clique pequenos: Permissão dos painéis 73, Operação 26, E-mail 19, Contatos 15 (desktop, < 24 px); o "?" de ajuda é pequeno em todas | Área mínima de 32 px no desktop e 44 px no celular | pequeno · baixo |
| 10 | Mais de um botão principal: Fila 5, WhatsApp 3, Agendamentos 3; E-mail tem 51 controles e nenhum principal | Um principal por tela; os demais em contorno | pequeno · baixo |
| 11 | Título diferente do menu: "Serviço dos técnicos" abre como "Financeiro"; "Credenciamento de técnicos" como "Técnicos"; "Configurações" como "Geral"; dois itens "Pós-venda"; WhatsApp e Catálogo fora do cabeçalho padrão | Título igual ao nome do menu; cabeçalho padrão nas duas | pequeno · baixo |
| 12 | 516 respostas 404 em `/api/conversas/N/foto` na semana (maior fonte de erro do log) | A lista informa se há foto; o navegador nem pede | pequeno · baixo |
| 13 | Cinco telas rolam de lado no celular: Regras de Cobrança, Empresas e Pessoas, Parceiros, Atendentes, Interno | Prender a rolagem dentro da tabela | pequeno · baixo |
| 14 | Tela que comenta o dado: Conferência de Fechamento ("Roda sozinha a cada 60 min..."); "solte um card aqui..." em cada coluna vazia | Tirar a frase; só estado e ação | pequeno · baixo |
| 15 | Inventário e Ordem de serviço no celular: abas passam da largura (466–468 px em 358 px); grade do Inventário com 1.032 px | Abas com rolagem visível; grade resumida em tela estreita | pequeno · baixo |

## Menu lateral (item 5), como está hoje
- Estado guardado no navegador de cada pessoa: chave `movizap_menu_grupos` do `localStorage`, com a lista dos grupos FECHADOS. Código em `frontend/src/componentes/MenuLateral.vue`.
- O comentário de 19/10 registra a decisão anterior dele de permitir vários abertos.
- Sugestão do interruptor: por pessoa, em "Minha conta", tabela `preferencia_atendente`, ligado por padrão.
- O teste `menu_grupos_2110.teste.js` trava o comportamento atual e precisa acompanhar.

## Não medido
- Uso de tela por pessoa (o log não registra quem pediu, só o IP).
- Cliques por tarefa (a sonda não clicou em nada que grava).
- Contraste e leitor de tela.
- O que a pessoa vê quando a sessão expira com a aba aberta (cerca de 230 respostas 401 na semana).
- Quanto do uso é no celular; tempo de resposta no navegador de cada pessoa.
