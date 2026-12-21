#!/usr/bin/env bash
# Publica a correção do previa_oficial da Galeria de skills.
# Origem "instalacao/teste confirmado por Rafael" marca oficial;
# prova aguardando confirmação continua não oficial. Backfill só
# grava o campo nos metadados já subidos, sem reenviar vídeo e sem
# tocar nos pedidos da rodada 6.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
python3 -m unittest tests.test_galeria_skills tests.test_linha_do_tempo

SSH_OPTS="-i $HOME/.ssh/id_ed25519 -o UserKnownHostsFile=$HOME/.ssh/known_hosts"

ssh $SSH_OPTS root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-galeria-oficial-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-92cf057
tar -czf /root/backups/mordomo-previews-skill-antes-oficial-$carimbo.tar.gz \
  -C /var/lib/novo-sistema-videos/dados previews-skill
echo "backup codigo: /root/backups/mordomo-codigo-antes-galeria-oficial-$carimbo.tar.gz"
echo "backup previews: /root/backups/mordomo-previews-skill-antes-oficial-$carimbo.tar.gz"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'

rsync -az -e "ssh $SSH_OPTS" \
  sistema/galeria_skills.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/sistema/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chown sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/sistema/galeria_skills.py
chmod a+r /opt/novo-sistema-videos-atual/sistema/galeria_skills.py
cd /opt/novo-sistema-videos-atual
python3 -c "
from sistema.galeria_skills import backfill_oficiais, listar_galeria
dados = \"/var/lib/novo-sistema-videos/dados\"
print(\"backfill:\", backfill_oficiais(dados))
for s in listar_galeria(dados):
    print(s[\"id\"], \"tem_previa=\", s[\"tem_previa\"],
          \"oficial=\", s[\"previa_oficial\"], \"|\", s[\"previa_origem\"][:70])
"
chown -R sistema-videos:sistema-videos \
  /var/lib/novo-sistema-videos/dados/previews-skill
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "Galeria oficial publicada."
