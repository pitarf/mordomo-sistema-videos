# Checklist de instalação e teste do back end

Só operação: kit atualizado, fila respondendo, pedido andando no
painel. Direção do vídeo é da skill do estilo, nada aqui confere
padrão visual nosso. Não ligue a consulta da fila antes de fechar a
instalação e a troca em `TROCA-E-ROLLBACK.md`.

## Instalação na conta destino

- [ ] Kit presente e atualizado pelo próprio mordomo, sem zip na mão:

  ```bash
  python3 agente-worker/worker.py atualizar
  python3 agente-worker/worker.py versao
  ```

- [ ] Skill de cada estilo ativo instalada pelo caminho oficial do
      dono dela. Skill licenciada não se copia, não se repassa e a
      chave dela nunca vai por chat, recado, git ou log
- [ ] Token do worker recebido por canal seguro, gravado em
      `~/.config/mordomo/worker-token`, permissão 600, fora de git e
      nunca impresso
- [ ] Identidade gravada em `~/.config/mordomo/identidade`, fora de
      git, sem token no mesmo arquivo
- [ ] Consulta da fila preparada e ainda desligada nesta etapa
- [ ] Nenhum gasto na instalação: IA/API, GPU e bolso em zero

## Antes de ligar

- [ ] Só um back end com consulta ligada: este. O anterior desligado e
      confirmado por quem opera ele
- [ ] Fila vazia ou pedidos existentes conhecidos e combinados, nenhum
      pedido ativo herdado sem dono
- [ ] `worker.py versao` conferida e sem atraso apontado no painel

## Teste ponta a ponta

- [ ] Recado de teste enviado, listado, lido e respondido pela caixa,
      sem segredo nenhum no texto
- [ ] Pedido de teste criado pela tela, ideia claramente marcada como
      teste, em estilo ativo não-Rick
- [ ] `worker.py claim` pegou o pedido de teste. Do pedido vale só a
      ideia, duração e formato se escolhidos, e as vozes escolhidas
- [ ] Solicitação registrada no painel: recebida, lida e início com
      `worker.py solicitacao <id> recebida|lida|iniciar`
- [ ] Status e evento aparecem na linha do tempo do pedido no painel,
      com carimbo do servidor e descrição curta
- [ ] Se o teste pedir decisão do usuário, `worker.py autorizacao`
      sobe a pergunta exata e o pedido espera sem gasto até a resposta
      registrada no painel
- [ ] Prévia sobe com `worker.py previa <id> previa.mp4` e para
      aguardando aprovação; final sobe com
      `worker.py resultado <id> final.mp4`. Nada publicado pelo back
      end
- [ ] Custo do teste aparece por vídeo e separado: IA/API, GPU e
      bolso, nos parâmetros `--ia`, `--gpu` e `--bolso`
- [ ] Se o teste usar voz ElevenLabs, a fala sai pelo endpoint do
      worker com a voz congelada no pedido
      (`worker.py voz <id> --papel <nome> --texto-arquivo fala.txt
      --saida fala.mp3`), sem troca em silêncio
- [ ] Pedido de teste encerrado ou claramente identificado, fila limpa
      no fim, nenhum status pendurado

## Se algo falhar no teste

- [ ] Skill não rodou: parar, nomear o bloqueio exato no painel com
      `evento <id> bloqueio "..."` e, conforme o caso, `autorizacao`
      ou `erro <id> "o que falhou"`. Sem substituto disfarçado
- [ ] Anotar onde travou: kit, token, consulta da fila, skill, voz ou
      subida do arquivo
- [ ] Se a troca não fechar, executar o rollback de
      `TROCA-E-ROLLBACK.md`

## Rick

- [ ] Rick segue pausado e intocado: sem teste, sem geração, sem
      reativar e sem mexer em `kit/agente-rick/AGENTE.md`
