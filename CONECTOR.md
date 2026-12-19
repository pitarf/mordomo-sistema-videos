# Conector HTTPS de saída (sem SSH no caminho normal)

Objetivo: nenhuma trava de comunicação derruba a fila, e administração da
VPS não depende de SSH. SSH fica só para emergência/bootstrap.

## Como funciona

- **Painel** (`mordomo.digital`, porta 443 que já existe, nenhuma porta
  nova): fila persistente de comandos administrativos no SQLite,
  heartbeat do conector, página admin `/conector` com última comunicação,
  estado do circuito, quem pediu, quando, resultado e erro legível
  (o que aconteceu e o que está fazendo sozinho).
- **Executor na VPS** (`conector/conector.py`, serviço
  `mordomo-conector.service`): polling/long polling HTTPS de saída para
  `/api/conector/poll`, confere a assinatura HMAC de cada comando e
  executa só a allowlist fechada, com argv fixo. Nada de shell livre
  remoto, nenhum comando vindo da rede.
- **Contas Muse**: `worker.py aguardar` faz long polling de fila +
  recados + autorizações num retrato só; `worker.py comando ...` pede
  comando administrativo autenticado pelo token do worker;
  `worker.py caixa listar|enviar` é a caixa de saída persistente.

## Allowlist fechada

`status`, `logs_resumidos`, `backup`, `deploy_commit` (só commit que já
está na main do GitHub, backup antes, release nova, rollback automático
se não responder), `rollback`, `restart_servico` (só
`novo-sistema-videos.service`). Parâmetro fora do desenho é recusado
antes de enfileirar e de novo no executor.

## Assinatura, token e registro

- `CONECTOR_TOKEN` autentica o executor (poll, heartbeat, resultado).
- `CONECTOR_SEGREDO` assina cada comando (HMAC-SHA256 sobre id, tipo,
  parâmetros, quem, criação, validade e chave de idempotência).
- Os dois só em env/arquivo 600 no servidor. Nunca em chat, recado,
  log, resultado ou Git.
- Cada comando registra quem pediu (`rafael`, `muse-rafael` ou
  `muse-matheus`), quando, tentativas e resultado no painel.

## Resiliência (queda não trava nem duplica)

- Fila persistente dos dois lados: comando no SQLite do painel; recado
  na caixa de saída local do worker; confirmação pendente do executor
  gravada em disco antes de confirmar.
- Confirmação de entrega remove da fila; repetir a mesma chave de
  idempotência devolve o existente, sem executar/enviar duas vezes.
- Retry com espera crescente e jitter, timeout curto, sem martelar.
- Circuit breaker na saída das contas e do executor: abre após falhas
  seguidas, espera, sonda e fecha sozinho quando a conexão volta.
- Heartbeat com última comunicação visível em `/conector`.
- Comando travado (lease de 15 min sem resultado) volta para a fila;
  leitura nunca espera escrita ocupada. Pedido de vídeo ativo sem
  atualização além de `PEDIDO_TRAVADO_MIN` (padrão 180) volta para a
  fila com prioridade de retorno e motivo legível, sem bloquear os
  próximos agentes.
- Retomada automática: quando a conexão volta, caixa, fila e
  confirmações pendentes entregam sozinhos, uma vez só.

Prova: `tests/test_conector.py` inclui queda simulada (derrubar,
enfileirar, voltar, entregou uma vez só, segunda passada vazia) e a
caixa do worker com item travado sem bloquear o próximo.

## Três caminhos, mesma fila (sem Modal em nenhum)

1. **Direto**: contas Muse -> HTTPS `mordomo.digital`.
2. **Relay reserva próprio**: função Vercel `mordomo-relay`
   (`relay-vercel/`, plano gratuito, meta US$ 0), rede independente do
   túnel das contas. Só rotas permitidas de fila/recados/comandos,
   token do worker no cabeçalho validado pelo painel, relay não guarda
   nem loga segredo, limite de ritmo e tamanho. Upload de vídeo não
   passa pelo relay. Cloudflare Worker foi a primeira opção, mas a
   conta Cloudflare não está conectada e o DNS de `mordomo.digital`
   não está nela; se Rafael conectar, o mesmo desenho migra para
   subdomínio próprio.
3. **Caixa postal de emergência**: mensagem assinada (HMAC com o token
   do worker, segredo fora da mensagem) como issue
   `[mordomo-caixa]` no GitHub; a VPS busca por polling de saída,
   confere assinatura/validade/quem pode pedir e entrega na mesma
   fila/recados. Adulterada ou vencida é ignorada sem travar as
   próximas. Hoje o repo é o público do sistema: mensagem assinada e
   idempotente, sem segredo; repo privado + token fino para a VPS
   dependem de Rafael.

Mesma chave de idempotência nos três caminhos: trocar de caminho não
duplica pedido, recado nem comando. Heartbeat em `/conector` mostra
última comunicação por caminho (direto, relay, emergência) e o caminho
ativo, com troca automática. Custo por caminho: direto US$ 0, relay
Vercel gratuito US$ 0, caixa GitHub US$ 0.

## Instalação (bootstrap, uma vez)

`deploy/instalar-conector.sh` roda na VPS como root: backup antes,
gera token/segredo no env se faltarem (sem imprimir), aponta o painel
para o symlink `/opt/novo-sistema-videos-atual`, instala o executor em
`/opt/mordomo-conector` e o serviço. Depois disso, deploy, backup,
rollback, restart, status e logs são comandos pelo painel/worker.

## Limites honestos

- Deploy pelo conector baixa o commit da main pública do GitHub;
  assets/modelo/build premium que vivem só na VPS são preservados da
  release atual. Se o build premium não rodar na VPS, a saída do
  comando avisa e mantém o build preservado.
- O executor roda como root porque restart/deploy/backup exigem; a
  proteção é allowlist fechada + assinatura + validade + registro.
  Quem tem o token do worker pode pedir comando da allowlist; trate
  esse token como credencial administrativa.
- Sem `CONECTOR_TOKEN`/`CONECTOR_SEGREDO` no env, nada enfileira e a
  página `/conector` diz isso em vez de fingir funcionamento.
