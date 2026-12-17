#!/usr/bin/env bash
# Instalação idempotente na VPS Ubuntu. Pode rodar de novo sem quebrar.
# Uso: sudo DOMINIO=videos.seudominio.com.br PAINEL_SENHA_HASH='pbkdf2$...' bash deploy/install.sh
set -euo pipefail

APP_DIR=/opt/novo-sistema-videos
DATA_DIR=/var/lib/novo-sistema-videos
ENV_FILE=/etc/novo-sistema-videos.env
USUARIO=sistema-videos
ORIGEM="$(cd "$(dirname "$0")/.." && pwd)"
DOMINIO="${DOMINIO:-}"

[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }

echo "==> Pacotes"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 ffmpeg sqlite3 curl rsync ufw caddy >/dev/null

echo "==> Usuário e pastas"
id "$USUARIO" >/dev/null 2>&1 || useradd --system --home "$DATA_DIR" --shell /usr/sbin/nologin "$USUARIO"
mkdir -p "$APP_DIR" "$DATA_DIR/dados" /var/backups/novo-sistema-videos
chown -R "$USUARIO:$USUARIO" "$DATA_DIR" /var/backups/novo-sistema-videos

echo "==> Código (sem dados, sem cache)"
rsync -a --delete \
  --exclude dados/ --exclude dados-teste-render/ --exclude __pycache__/ \
  --exclude 'screenshot*.png' --exclude .git/ \
  "$ORIGEM/" "$APP_DIR/"
chown -R root:root "$APP_DIR"
chmod +x "$APP_DIR"/deploy/*.sh

echo "==> Variáveis de ambiente"
if [ ! -f "$ENV_FILE" ]; then
  SEGREDO="$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
  cat > "$ENV_FILE" <<EOF
PAINEL_USUARIO=rafael
PAINEL_SENHA_HASH=${PAINEL_SENHA_HASH:-}
PAINEL_SEGREDO=$SEGREDO
HOST=127.0.0.1
PORTA=8765
PASTA_DADOS=$DATA_DIR/dados
SEED_DEMO=0
MODAL_ATIVADO=0
MODAL_TETO_CREDITO_USD=1.00
MODAL_TETO_BOLSO_USD=0.00
EOF
  echo "Criado $ENV_FILE (segredo gerado na hora, não sai da VPS)."
else
  echo "$ENV_FILE já existe, mantido."
  if [ -n "${PAINEL_SENHA_HASH:-}" ]; then
    sed -i "s|^PAINEL_SENHA_HASH=.*|PAINEL_SENHA_HASH=$PAINEL_SENHA_HASH|" "$ENV_FILE"
  fi
fi
chmod 600 "$ENV_FILE"
grep -q '^PAINEL_SENHA_HASH=.\+' "$ENV_FILE" || \
  echo "AVISO: PAINEL_SENHA_HASH vazio. Gere com: python3 -m sistema.auth (na pasta do app) e preencha $ENV_FILE"

echo "==> systemd"
cp "$APP_DIR/deploy/novo-sistema-videos.service" /etc/systemd/system/
cp "$APP_DIR/deploy/backup.service" /etc/systemd/system/novo-sistema-videos-backup.service
cp "$APP_DIR/deploy/backup.timer" /etc/systemd/system/novo-sistema-videos-backup.timer
systemctl daemon-reload
systemctl enable --now novo-sistema-videos.service novo-sistema-videos-backup.timer

echo "==> Caddy (HTTPS automático)"
if [ -n "$DOMINIO" ]; then
  sed "s/__DOMINIO__/$DOMINIO/" "$APP_DIR/deploy/Caddyfile" > /etc/caddy/Caddyfile
  systemctl enable --now caddy
  systemctl reload caddy || systemctl restart caddy
  echo "Painel em https://$DOMINIO"
else
  echo "DOMINIO não informado: Caddy não configurado. Rode de novo com DOMINIO=... quando tiver o domínio apontando para esta VPS."
fi

echo "==> Firewall (SSH, HTTP, HTTPS; painel só local)"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

echo "==> Healthcheck"
sleep 2
bash "$APP_DIR/deploy/healthcheck.sh" || echo "Healthcheck falhou: veja journalctl -u novo-sistema-videos -n 50"
echo "Pronto."
