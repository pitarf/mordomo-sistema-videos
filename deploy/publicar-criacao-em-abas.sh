#!/usr/bin/env bash
# Publica a tela de criação em abas (2026-12-22, pedido do Rafael):
# "Pedido ao agente" e "Gerador automático" separados, um por vez,
# com deep link por hash. URL própria também para vídeo aberto e
# pasta de estilo/perfil: recarregar mantém o lugar. Só frontend.
# Backup do código e do banco antes. Nenhum dado é tocado.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
(cd premium/web && npm run build)

SSH_OPTS="-i $HOME/.ssh/id_ed25519 -o UserKnownHostsFile=$HOME/.ssh/known_hosts"

ssh $SSH_OPTS root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-criacao-abas-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; origem=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); destino=sqlite3.connect(\"/root/backups/mordomo-banco-antes-criacao-abas-$carimbo.db\"); origem.backup(destino); destino.close(); origem.close()"
echo "backup codigo: /root/backups/mordomo-codigo-antes-criacao-abas-$carimbo.tar.gz"
echo "backup banco: /root/backups/mordomo-banco-antes-criacao-abas-$carimbo.db"'

rsync -az --delete -e "ssh $SSH_OPTS" \
  premium/web/dist/ \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/dist/
rsync -az -e "ssh $SSH_OPTS" \
  premium/web/src/App.tsx premium/web/src/styles.css \
  premium/web/src/rota.ts \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/src/
rsync -az -e "ssh $SSH_OPTS" \
  premium/web/src/pages/Pedidos.tsx \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/src/pages/
rsync -az -e "ssh $SSH_OPTS" \
  premium/web/src/components/ui.tsx \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/src/components/
rsync -az -e "ssh $SSH_OPTS" \
  deploy/publicar-criacao-em-abas.sh \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/deploy/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chmod -R a+rX /opt/novo-sistema-videos-atual/premium/web/dist
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
grep -rl "Pedido ao agente" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
grep -rl "Copiar link do vídeo" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
grep -rl "Gerador automático" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "publicado: criacao em abas"
