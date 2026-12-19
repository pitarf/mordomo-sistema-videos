#!/usr/bin/env bash
# Rollback pelo conector: volta o symlink para a release anterior
# registrada no último deploy, reinicia e confere. Dados não são tocados.
set -euo pipefail
ATUAL_LINK=/opt/novo-sistema-videos-atual
ESTADO=/var/lib/mordomo-conector/deploy.json
[ -f "$ESTADO" ] || { echo "sem deploy registrado; nada para voltar"; exit 1; }
ANTERIOR="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("anterior",""))' "$ESTADO")"
ATUAL="$(readlink -f "$ATUAL_LINK")"
case "$ANTERIOR" in
  /opt/novo-sistema-videos*) ;;
  *) echo "release anterior fora do padrão; rollback recusado"; exit 1 ;;
esac
[ -d "$ANTERIOR" ] || { echo "release anterior não existe mais: $ANTERIOR"; exit 1; }
[ "$ANTERIOR" != "$ATUAL" ] || { echo "já está na release anterior"; exit 0; }
bash "$ATUAL/deploy/conector-backup.sh" || true
ln -sfn "$ANTERIOR" "$ATUAL_LINK"
systemctl restart novo-sistema-videos.service
sleep 3
CODIGO="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8765/ || echo 000)"
case "$CODIGO" in
  200|301|302|303|307|308) echo "rollback ok para $ANTERIOR http=$CODIGO" ;;
  *) echo "rollback não respondeu ($CODIGO)"; exit 1 ;;
esac
