#!/usr/bin/env bash
# Publica a Galeria de skills em mordomo.digital.
# Só código do git (main já com push) + dist buildado; dados, pedidos,
# usuários, recados, Editor em lote e Garimpo não são tocados.
# As prévias de instalação vivem nos dados (previews-skill/), fora do git.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
python3 -m unittest tests.test_galeria_skills tests.test_info_estilos
(cd premium/web && npm run build)

ssh -i $HOME/.ssh/id_ed25519 root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-galeria-$carimbo.tar.gz \
  -C /opt novo-sistema-videos-92cf057
echo "backup codigo: /root/backups/mordomo-codigo-antes-galeria-$carimbo.tar.gz"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo || true
echo'

rsync -az -e "ssh -i $HOME/.ssh/id_ed25519" \
  sistema/galeria_skills.py sistema/web.py sistema/estilos.py \
  sistema/kit_backend.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/sistema/
rsync -az -e "ssh -i $HOME/.ssh/id_ed25519" \
  agente-worker/worker.py agente-worker/README-AGENTE.md \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/agente-worker/
rsync -az -e "ssh -i $HOME/.ssh/id_ed25519" \
  FILA-AGENTE.md root@mordomo.digital:/opt/novo-sistema-videos-atual/
rsync -az --delete -e "ssh -i $HOME/.ssh/id_ed25519" \
  premium/web/dist/ \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/premium/web/dist/

ssh -i $HOME/.ssh/id_ed25519 root@mordomo.digital '
set -e
chown -R sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/agente-worker \
  /opt/novo-sistema-videos-atual/premium/web/dist \
  /opt/novo-sistema-videos-atual/FILA-AGENTE.md
chmod -R a+rX /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/agente-worker \
  /opt/novo-sistema-videos-atual/premium/web/dist
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
curl -s -o /dev/null -w "galeria sem login: %{http_code}\n" \
  http://127.0.0.1:8765/api/galeria-skills
curl -s http://127.0.0.1:8765/api/fila-agente/resumo
echo'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "Galeria de skills publicada."
