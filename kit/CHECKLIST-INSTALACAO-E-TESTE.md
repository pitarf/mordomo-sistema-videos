# Checklist de instalação e teste do novo back end

Marque item por item. Não ligue a consulta da fila antes de fechar a
parte de instalação e a troca em `TROCA-E-ROLLBACK.md`.

## Instalação na conta destino

- [ ] Zip do kit anexado e prompt de `PROMPT-PARA-OUTRO-MUSE.md` colado
      inteiro na conta destino
- [ ] Kit descompactado em `~/workspace/kit-backend-muse/`
- [ ] Skill mestra instalada em
      `~/workspace/custom-skills/cartoon_shorts_mestra` e lida inteira,
      incluindo `references/regras-detalhadas.md`
- [ ] `AGENTE.md` em `~/workspace/agente-rick/AGENTE.md`, versão atual,
      com skill obrigatória e proibição de motor disfarçado
- [ ] Chat dedicado do agente Rick criado nessa conta, instruído a ler
      `AGENTE.md` e a skill mestra
- [ ] Worker em `~/workspace/mordomo-backend/agente-worker/worker.py`,
      com `README-AGENTE.md` lido
- [ ] Skill licenciada `cartoon-3d-short` instalada a partir do arquivo
      original do Matheus, com a chave dele, sem chave em chat, zip ou log
- [ ] Token da fila recebido por canal seguro, fora do zip, gravado em
      `~/.config/mordomo/worker-token` com permissão 600 e fora de git
- [ ] Token novo gerado para a troca e token antigo aposentado, ou
      decisão explícita de manter o mesmo registrada
- [ ] ffmpeg presente e voz local gratuita pt-BR funcionando, ou a voz
      gratuita que a skill mandar
- [ ] Se a skill pedir GPU Modal: conta acessível, teto abaixo de US$ 1
      de crédito por vídeo combinado e limite de gasto da conta
      confirmado antes do primeiro render
- [ ] Hook de consulta preparado: a cada 3 minutos, só contagens em
      `GET /api/fila-agente/resumo`, acordando agente só com pedido
      esperando e nenhum ativo. Ainda desligado nesta etapa
- [ ] Nenhum gasto feito na instalação: IA/API US$ 0, GPU US$ 0, bolso
      US$ 0, nenhuma cota drenada

## Antes de ligar

- [ ] Protótipo publicado na VPS e conferido, ver
      `PUBLICACAO-PENDENTE.md`
- [ ] `GET https://mordomo.digital/api/fila-agente/resumo` responde
      contagens, sem token e sem conteúdo
- [ ] Hook da conta antiga desligado e confirmado por quem opera ela
- [ ] Só um back end com consulta ligada: este
- [ ] Fila vazia ou pedidos existentes conhecidos e combinados, nenhum
      pedido travado em `gerando` ou `conferindo` herdado sem dono

## Teste ponta a ponta

- [ ] Pedido de teste criado pela tela, ideia claramente marcada como
      teste de pipeline, estilo Rick
- [ ] Hook acordou o agente em até poucos minutos, sem acordar à toa
      antes disso
- [ ] `worker.py claim` pegou o pedido de teste, e um segundo claim
      enquanto ele está ativo devolve pedido null
- [ ] Status andou na tela: `na_fila`, `gerando`, `conferindo`, `pronto`
- [ ] Vídeo gerado pela skill de verdade, não por motor próprio, com QA
      frame a frame em resolução cheia contra a ponte e a narração
- [ ] Player abre no painel, folha de frames aparece, download do MP4
      funciona
- [ ] Custo do teste aparece separado: IA/API, GPU crédito e bolso
- [ ] Gerador automático e editor em lote do painel seguem respondendo
- [ ] Pedido de teste cancelado, removido ou claramente identificado
      para não confundir o Matheus, e fila limpa no fim
- [ ] Aviso no chat com ideia, tempo e custo separado, sem token, sem
      senha, sem travessão longo

## Se algo falhar no teste

- [ ] Não entregue substituto nem vídeo abaixo da ponte como aprovado
- [ ] Marque erro no pedido com explicação direta, liberando a fila
- [ ] Anote onde travou: publicação, token, hook, skill, render ou QA
- [ ] Consulte o troubleshooting no `README.md`, seção 10
- [ ] Se a troca não fechar, execute o rollback de
      `TROCA-E-ROLLBACK.md` e volte o back end para a conta anterior

## Caixa de recados e treinamento

- [ ] Identidade gravada em `~/.config/mordomo/identidade` com
      `muse-matheus`, fora do git, sem token no mesmo arquivo
- [ ] `TREINAMENTO.md` lido inteiro e etapa atual conhecida
- [ ] Hook preparado para acordar também com `recados_nao_lidos`
      maior que zero para `muse-matheus`, sem ler conteúdo no resumo
- [ ] Depois da publicação: recado de teste marcado recebido, listado,
      respondido e marcado lido, com a conversa visível no painel
- [ ] Primeira mensagem de treino da etapa 0 respondida com instalação,
      regras que não negocia e dúvidas, custo US$ 0
- [ ] Nenhum token, senha ou chave enviado por recado em nenhum teste
