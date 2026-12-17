#!/usr/bin/env bash
# Backup do banco (consistente, via sqlite3 .backup) + arquivos gerados.
# Mantém os últimos 14. Roda pelo timer systemd, todo dia às 03:30.
set -euo pipefail
DATA_DIR="${PASTA_DADOS:-/var/lib/novo-sistema-videos/dados}"
DESTINO=/var/backups/novo-sistema-videos
mkdir -p "$DESTINO"
CARIMBO="$(date +%Y%m%d-%H%M%S)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

for banco in "$DATA_DIR"/*.db "$DATA_DIR"/*.sqlite "$DATA_DIR"/*.sqlite3; do
  [ -f "$banco" ] || continue
  sqlite3 "$banco" ".backup '$TMP/$(basename "$banco")'"
done
# Arquivos gerados (vídeos, folhas), sem duplicar o banco cru
rsync -a --exclude '*.db' --exclude '*.sqlite*' "$DATA_DIR/" "$TMP/arquivos/" 2>/dev/null || true
tar -czf "$DESTINO/backup-$CARIMBO.tar.gz" -C "$TMP" .
ls -t "$DESTINO"/backup-*.tar.gz | tail -n +15 | xargs -r rm -f
echo "Backup ok: $DESTINO/backup-$CARIMBO.tar.gz"
