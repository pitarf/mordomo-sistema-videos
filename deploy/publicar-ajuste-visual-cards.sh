#!/usr/bin/env bash
# Publica o ajuste visual fino dos cards e das Atualizações:
# rodapé do card quebra linha sem cortar palavra, nome do perfil
# inteiro quebrando linha e caixa Atualizações abrindo no topo.
# Só dist buildado do git (main já com push). Backup do código e
# do banco antes. Pedidos da rodada 6 e dados não são tocados.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
python3 -m unittest tests.test_galeria_skills tests.test_linha_do_tempo
(cd premium/web && npm run build)

SSH_OPTS="-i $HOME/.ssh/id_ed25519 -o UserKnownHostsFile=$HOME/.ssh/known_hosts"

ssh $SSH_OPTS root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-ajuste-visual-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-92cf057
python3 -c "import sqlite3; origem=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); destino=sqlite3.connect(\"/root/backups/mordomo-banco-antes-ajuste-visual-$carimbo.db\"); origem.backup(destino); destino.close(); origem.close()"
echo "backup codigo: /root/backups/mordomo-codigo-antes-ajuste-visual-$carimbo.tar.gz"
echo "backup banco: /root/backups/mordomo-banco-antes-ajuste-visual-$carimbo.db"
echo "resumo antes:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'

rsync -az --delete -e "ssh $SSH_OPTS" \
  premium/web/dist/ \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/dist/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chown -R sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/premium/web/dist
chmod -R a+rX /opt/novo-sistema-videos-atual/premium/web/dist
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
echo "resumo depois:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "Ajuste visual dos cards publicado."
