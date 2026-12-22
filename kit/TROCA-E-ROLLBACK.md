# Troca de back end e rollback

Quem consulta a fila do mordomo com o token do worker é o back end.
Trocar o back end é desligar essa consulta numa conta e ligar em
outra. Painel, domínio e pedidos não mudam. Direção do vídeo é da
skill do estilo em qualquer conta; aqui é só operação.

## Princípios

- Um back end por vez. Dois ligados é erro de operação.
- Token novo na troca, sempre que possível, e o antigo aposentado
  quando o novo back end assume.
- Segredo, chave e token nunca vão por chat, recado, git ou log, e
  nunca são impressos. Token viaja por canal seguro ou nem viaja.
  Skill licenciada se instala pelo caminho oficial do dono dela, sem
  cópia.
- Pedido nenhum fica sem dono no meio da troca: fila limpa ou pedidos
  conhecidos e combinados antes de desligar qualquer coisa.
- Custo da troca em si é zero. Só o vídeo de teste pode custar, e o
  custo dele é informado por vídeo, separado em IA/API, GPU e bolso.

## Procedimento de troca

1. Instalar o kit na conta destino seguindo
   `CHECKLIST-INSTALACAO-E-TESTE.md`, com a consulta da fila preparada
   e desligada. Atualizar e conferir a versão:

   ```bash
   python3 agente-worker/worker.py atualizar
   python3 agente-worker/worker.py versao
   ```

2. Gerar token novo e gravar o valor novo no env da VPS,
   `AGENTE_WORKER_TOKEN` em `/etc/novo-sistema-videos.env`, permissão
   600, reiniciando o serviço, sem imprimir o valor. Entregar o mesmo
   token à conta destino por canal seguro, para gravar em
   `~/.config/mordomo/worker-token`, permissão 600, fora de git.
   Atenção à ordem: ao trocar o token no servidor, a conta antiga
   perde acesso na hora. Fazer isso só com a fila limpa e a conta
   destino pronta para assumir.
3. Desligar a consulta da fila na conta antiga e confirmar com quem
   opera ela. Pedido que entrar no intervalo espera na fila, sem se
   perder.
4. Ligar a consulta na conta destino.
5. Pedido de teste marcado, ponta a ponta, pelo checklist: claim,
   solicitação recebida, lida e início registrados, status e evento
   na linha do tempo, prévia com `previa` aguardando aprovação, final
   com `resultado`, custo separado por vídeo e nada publicado pelo
   back end. Se precisar de decisão do usuário, a pergunta exata sobe
   com `autorizacao` e o pedido espera a resposta do painel.
6. Limpar a fila: teste encerrado ou claramente identificado, nenhum
   pedido pendurado.
7. Avisar os donos: quem é o back end agora, se o teste passou, custo
   do teste separado e qualquer bloqueio nomeado. Recado de operação
   vai pela caixa do mordomo, sem segredo no texto.

Se a skill do estilo não rodar na conta destino, parar e nomear o
bloqueio exato no painel, sem substituto disfarçado. Isso é motivo de
rollback, não de improvisar outro caminho.

## Rollback: voltar para a conta anterior

Use se o teste falhar, se a skill não rodar na conta destino ou se o
dono mandar voltar.

1. Desligar a consulta da fila na conta destino e confirmar.
2. Pedido ativo ou travado se encerra com
   `worker.py erro <id> "o que falhou, direto"`, sem status pendurado.
3. Gerar outro token novo, gravar no env da VPS sem imprimir,
   reiniciar o serviço e entregar à conta anterior por canal seguro,
   para gravar em `~/.config/mordomo/worker-token`, permissão 600.
   Token que passou pela conta destino não volta a valer.
4. Na conta anterior, atualizar o kit e conferir a versão com
   `worker.py atualizar` e `worker.py versao`, depois religar a
   consulta da fila.
5. Pedido de teste marcado igual ao da troca: claim, status e evento
   no painel, prévia ou final subindo, custo separado.
6. Limpar a fila e avisar os donos que o back end voltou, com o motivo
   em uma frase direta.

## Desligar tudo, se um dia precisar

Remover `AGENTE_WORKER_TOKEN` do env da VPS e reiniciar faz os
endpoints do worker recusarem tudo. Desativar a consulta da fila na
conta back end para a operação. O painel continua registrando pedido,
mas ninguém gera até religar. Avisar antes, para ninguém ficar
esperando vídeo que não vem.

## Rick

Rick está pausado e intocado em qualquer troca: não gerar, não testar,
não reativar e não mexer em `kit/agente-rick/AGENTE.md` sem decisão
nova do dono.
