#!/usr/bin/env bash
# Backup pelo conector: dados consistentes + unit + env, restrito.
# Chamado só pelo executor com comando assinado "backup" ou pelo deploy.
set -euo pipefail
DADOS="${PASTA_DADOS:-/var/lib/novo-sistema-videos/dados}"
# /root pode estar somente leitura no serviço do conector; nesse caso
# o backup vai para a pasta persistente do conector.
DESTINO="${BACKUP_DESTINO:-/root/backups}"
mkdir -p "$DESTINO" 2>/dev/null || DESTINO=/var/lib/mordomo-conector/backups
mkdir -p "$DESTINO"
chmod 700 "$DESTINO" || true
CARIMBO="$(date -u +%Y%m%dT%H%M%SZ)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/dados"
# Banco consistente via sqlite backup API (python stdlib).
python3 - "$DADOS" "$TMP/dados" <<'PY'
import os, sqlite3, sys
origem, destino = sys.argv[1], sys.argv[2]
for nome in os.listdir(origem):
    if nome.endswith((".db", ".sqlite", ".sqlite3")):
        fonte = sqlite3.connect(f"file:{os.path.join(origem, nome)}?mode=ro",
                                uri=True)
        alvo = sqlite3.connect(os.path.join(destino, nome))
        fonte.backup(alvo)
        alvo.close(); fonte.close()
PY
rsync -a --exclude '*.db' --exclude '*.sqlite*' "$DADOS/" "$TMP/dados/" 2>/dev/null || true
cp -a /etc/systemd/system/novo-sistema-videos.service "$TMP/" 2>/dev/null || true
cp -a /etc/novo-sistema-videos.env "$TMP/" 2>/dev/null || true
readlink -f /opt/novo-sistema-videos-atual > "$TMP/release-atual.txt" 2>/dev/null || true
ARQUIVO="$DESTINO/conector-backup-$CARIMBO.tar.gz"
tar -czf "$ARQUIVO" -C "$TMP" .
chmod 600 "$ARQUIVO"
HASH="$(sha256sum "$ARQUIVO" | cut -d' ' -f1)"
echo "backup=$ARQUIVO"
echo "sha256=$HASH"
echo "tamanho=$(stat -c%s "$ARQUIVO")"
