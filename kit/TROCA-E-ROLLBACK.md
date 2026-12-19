# Troca de back end e rollback

Quem consulta a fila do mordomo com o token do worker é o back end.
Trocar o back end é desligar essa consulta numa conta Muse e ligar em
outra. Painel, domínio e pedidos não mudam.

## Princípios da troca

- Um back end por vez. Dois ligados é erro de operação, mesmo com a trava
  de claim impedindo dois vídeos do mesmo pedido.
- Token novo na troca, sempre que possível. O token antigo é aposentado
  quando o novo back end assume, igual trocar a fechadura ao trocar quem
  tem a chave.
- Nenhum segredo em zip, chat, git ou log: token e chave de skill viajam
  por canal seguro ou nem viajam, quando a skill se instala do arquivo
  original do dono.
- Pedido nenhum fica sem dono no meio da troca. Fila limpa ou pedidos
  conhecidos e combinados antes de desligar qualquer coisa.
- Custo da troca em si: US$ 0. Só o vídeo de teste pode custar, dentro
  dos tetos de sempre, e ele é informado separado.

## Procedimento de troca

1. **Publicar o protótipo, se ainda faltar.** Sem a fila no ar, não há o
   que trocar. Passo e conferência em `PUBLICACAO-PENDENTE.md`. Se já
   estiver publicado e respondendo contagens, pule para o passo 2.
2. **Instalar o kit na conta destino** seguindo o `README.md` e o
   `CHECKLIST-INSTALACAO-E-TESTE.md`, com a skill licenciada instalada do
   arquivo original do Matheus e a chave dele. Hook preparado, desligado.
3. **Gerar token novo** para o worker e gravar o valor novo no env da VPS,
   `AGENTE_WORKER_TOKEN` em `/etc/novo-sistema-videos.env`, permissão
   600, reiniciando o serviço, sem imprimir o valor em nenhum lugar.
   Entregar o mesmo token à conta destino por canal seguro, para gravar
   em `~/.config/mordomo/worker-token`, permissão 600.
   Atenção à ordem: ao trocar o token no servidor, a conta antiga perde
   acesso na hora. Faça isso só com a fila limpa e a conta destino
   pronta para assumir.
4. **Desligar o hook da conta antiga** e confirmar o desligamento com
   quem opera ela. A partir daqui, ninguém consulta a fila até o passo 5.
   Pedido que entrar nesse intervalo espera na fila, sem se perder.
5. **Ligar o hook na conta destino**, consulta a cada 3 minutos só nas
   contagens, acordando agente apenas com pedido esperando e nenhum
   ativo.
6. **Pedido de teste marcado, ponta a ponta**, pelo checklist: criar pela
   tela, claim, status andando, vídeo pela skill com QA, player, folha,
   download e custo separado no painel, gerador e editor em lote intactos.
7. **Limpar a fila**: teste cancelado, removido ou claramente
   identificado, nenhum pedido travado, nenhum status pendurado.
8. **Avisar Rafael e Matheus**: quem é o back end agora, que o teste
   passou, custo do teste separado e qualquer limite restante nomeado.

## Rollback: voltar o back end para a conta anterior

Use se o teste falhar, se a skill não rodar na conta destino, se o custo
sair do teto ou se Rafael mandar voltar.

1. Desligue o hook da conta destino e confirme. Ninguém consulta a fila
   durante o rollback.
2. Se houver pedido ativo ou travado, marque erro pelo worker com
   explicação direta, liberando a fila. Não deixe status pendurado.
3. Gere outro token novo, grave no env da VPS sem imprimir, reinicie o
   serviço e entregue à conta anterior por canal seguro, para gravar em
   `~/.config/mordomo/worker-token` com permissão 600. Token que passou
   pela conta destino não volta a valer.
4. Religue o hook na conta anterior e confirme que a consulta responde
   contagens sem acordar agente à toa, com a fila vazia.
5. Faça um pedido de teste marcado e confira claim, status, player,
   download e custo, igual ao teste da troca.
6. Limpe a fila e avise Rafael e Matheus que o back end voltou, com o
   motivo da volta em uma frase direta.

Rollback do código na VPS é outra coisa e está em `FILA-AGENTE.md`:
restaurar o backup em `/root/backups/` por cima de
`/opt/novo-sistema-videos` e reiniciar o serviço. Só faça isso se o
problema for o protótipo publicado, não a conta back end.

## Desligar tudo, se um dia precisar

Remover `AGENTE_WORKER_TOKEN` do env da VPS e reiniciar faz os endpoints
do worker recusarem tudo. Desativar o hook na conta back end para a
consulta. A aba continua no painel registrando pedido, mas ninguém gera
até religar. Avise antes, para ninguém ficar esperando vídeo que não vem.
