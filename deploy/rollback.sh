#!/usr/bin/env bash
# Volta para a versão anterior mais recente guardada pelo update.sh.
set -euo pipefail
APP_DIR=/opt/novo-sistema-videos
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
ANTERIOR="$(ls -dt "$APP_DIR".anterior-* 2>/dev/null | head -1 || true)"
[ -n "$ANTERIOR" ] || { echo "Nenhuma versão anterior guardada."; exit 1; }
echo "Voltando para $ANTERIOR (dados não são tocados)"
rsync -a --delete "$ANTERIOR/" "$APP_DIR/"
systemctl restart novo-sistema-videos.service
sleep 2
bash "$APP_DIR/deploy/healthcheck.sh" && echo "Rollback ok."
