# Relay reserva do Mordomo (Vercel)

Por que existe: o túnel de saída das contas Muse para `mordomo.digital` cai
de vez em quando. A rede da Vercel é independente desse túnel e alcança a
VPS, então esta função vira o caminho reserva. Sem Modal em nenhum caminho.

Ordem de uso nas contas Muse (`agente-worker/worker.py`):
1. Direto HTTPS `mordomo.digital`.
2. Este relay (`MORDOMO_RELAY_URL`, padrão `https://mordomo-relay-pitarfs-projects.vercel.app/api/relay`).
3. Caixa postal de emergência no GitHub (mensagem assinada).

Mesma fila persistente e mesma chave de idempotência nos três caminhos:
trocar de caminho não duplica pedido, recado nem comando.

Segurança:
- Só rotas permitidas: resumo, aguardar, claim, recados, comandos fechados
  e status/erro/solicitação de pedido. Nada de rota livre nem shell.
- Token do worker exigido no cabeçalho, repassado ao painel que valida.
  O relay não guarda nem loga o token.
- Limite de ritmo por IP e de tamanho do pedido. Upload de vídeo não passa
  pelo relay: resultado com arquivo vai direto ou espera o direto voltar,
  sem travar os outros itens da fila.
- Custo: função no plano gratuito da Vercel, meta US$ 0.

Prova de alcance: `GET /api/relay?ping=1` mostra se a Vercel alcança a VPS.
