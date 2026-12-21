#!/usr/bin/env bash
# Publica a correção final de exibição: card sem corte no meio da
# palavra, poster da prévia de cada skill (frame do próprio
# arquivo, pulando começo preto), Atualizações sem descrição
# duplicada em sequência e selo da galeria com acento.
# Só código do git (main já com push) + dist buildado. Backup do
# código, do banco e das prévias antes. Vídeo de prévia não é
# reenviado nem gerado de novo; poster é derivado do arquivo que
# já está lá. Pedidos da rodada 6 não são tocados.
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
tar -czf /root/backups/mordomo-codigo-antes-exibicao-final-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-92cf057
tar -czf /root/backups/mordomo-previews-skill-antes-exibicao-$carimbo.tar.gz \
  -C /var/lib/novo-sistema-videos/dados previews-skill
python3 -c "import sqlite3; origem=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); destino=sqlite3.connect(\"/root/backups/mordomo-banco-antes-exibicao-final-$carimbo.db\"); origem.backup(destino); destino.close(); origem.close()"
echo "backup codigo: /root/backups/mordomo-codigo-antes-exibicao-final-$carimbo.tar.gz"
echo "backup previews: /root/backups/mordomo-previews-skill-antes-exibicao-$carimbo.tar.gz"
echo "backup banco: /root/backups/mordomo-banco-antes-exibicao-final-$carimbo.db"
echo "resumo antes:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'

rsync -az -e "ssh $SSH_OPTS" \
  sistema/fila_agente.py sistema/galeria_skills.py sistema/web.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/sistema/
rsync -az --delete -e "ssh $SSH_OPTS" \
  premium/web/dist/ \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/dist/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chown -R sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/premium/web/dist
chmod -R a+rX /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/premium/web/dist
cd /opt/novo-sistema-videos-atual
python3 -c "
from sistema.galeria_skills import backfill_posters, listar_galeria
dados = \"/var/lib/novo-sistema-videos/dados\"
print(\"posters:\", backfill_posters(dados))
for s in listar_galeria(dados):
    print(s[\"id\"], \"previa=\", s[\"tem_previa\"],
          \"poster=\", bool(s[\"previa_poster_url\"]),
          \"oficial=\", s[\"previa_oficial\"], \"|\",
          s[\"previa_origem_exibicao\"][:70])
"
chown -R sistema-videos:sistema-videos \
  /var/lib/novo-sistema-videos/dados/previews-skill
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
echo "resumo depois:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "Exibição final publicada."
