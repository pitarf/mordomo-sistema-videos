#!/usr/bin/env bash
# Atualiza o código guardando a versão anterior para rollback.
# Uso: sudo bash deploy/update.sh   (a partir da pasta nova já copiada para a VPS)
set -euo pipefail
APP_DIR=/opt/novo-sistema-videos
ORIGEM="$(cd "$(dirname "$0")/.." && pwd)"
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
[ "$ORIGEM" != "$APP_DIR" ] || { echo "Copie a versão nova para outra pasta e rode o update de lá."; exit 1; }

CARIMBO="$(date +%Y%m%d-%H%M%S)"
echo "==> Backup antes de atualizar"
bash "$APP_DIR/deploy/backup.sh" || true
echo "==> Guardando versão atual em $APP_DIR.anterior-$CARIMBO"
cp -a "$APP_DIR" "$APP_DIR.anterior-$CARIMBO"
ls -dt "$APP_DIR".anterior-* | tail -n +4 | xargs -r rm -rf

echo "==> Código novo (dados ficam fora, em /var/lib)"
rsync -a --delete --exclude dados/ --exclude dados-teste-render/ \
  --exclude __pycache__/ --exclude 'screenshot*.png' --exclude .git/ \
  "$ORIGEM/" "$APP_DIR/"
chmod +x "$APP_DIR"/deploy/*.sh
systemctl restart novo-sistema-videos.service
sleep 2
if bash "$APP_DIR/deploy/healthcheck.sh"; then
  echo "Atualizado e respondendo."
else
  echo "Não respondeu. Rollback: sudo bash $APP_DIR/deploy/rollback.sh"
  exit 1
fi
