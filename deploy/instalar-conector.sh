#!/usr/bin/env bash
# Bootstrap do conector (uma vez, via SSH de emergência). Depois dele,
# deploy/backup/rollback/restart/status/logs são comandos pelo painel.
# Backup antes, segredos gerados no env sem imprimir, dados preservados.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode como root."; exit 1; }
ORIGEM="$(cd "$(dirname "$0")/.." && pwd)"
ENV_PAINEL=/etc/novo-sistema-videos.env
ENV_CONECTOR=/etc/mordomo-conector.env
UNIT_PAINEL=/etc/systemd/system/novo-sistema-videos.service
ATUAL_LINK=/opt/novo-sistema-videos-atual

# Release atual: a que o serviço usa hoje.
RELEASE_ATUAL="$(systemctl show -p WorkingDirectory --value novo-sistema-videos.service)"
[ -d "$RELEASE_ATUAL" ] || RELEASE_ATUAL=/opt/novo-sistema-videos
echo "release atual: $RELEASE_ATUAL"

echo "==> Backup antes de instalar"
mkdir -p /root/backups
bash "$ORIGEM/deploy/conector-backup.sh"

echo "==> Código novo na release atual (dados fora, em /var/lib)"
for caminho in sistema/conector.py sistema/web.py sistema/fila_agente.py \
               sistema/kit_backend.py agente-worker/worker.py \
               conector/conector.py CONECTOR.md \
               deploy/conector-backup.sh deploy/conector-deploy.sh \
               deploy/conector-rollback.sh deploy/mordomo-conector.service \
               deploy/instalar-conector.sh; do
  mkdir -p "$RELEASE_ATUAL/$(dirname "$caminho")"
  cp -a "$ORIGEM/$caminho" "$RELEASE_ATUAL/$caminho"
done
chmod +x "$RELEASE_ATUAL"/deploy/conector-*.sh
# Painel roda sem root: código copiado precisa ser legível.
chmod -R a+rX "$RELEASE_ATUAL/sistema" "$RELEASE_ATUAL/conector" \
  "$RELEASE_ATUAL/agente-worker" "$RELEASE_ATUAL/deploy" \
  "$RELEASE_ATUAL/CONECTOR.md"
python3 -m compileall -q "$RELEASE_ATUAL/sistema" "$RELEASE_ATUAL/conector"

echo "==> Segredos do conector no env (gerados se faltarem, sem imprimir)"
touch "$ENV_PAINEL"
chmod 600 "$ENV_PAINEL"
for nome in CONECTOR_TOKEN CONECTOR_SEGREDO; do
  if ! grep -q "^$nome=.\+" "$ENV_PAINEL"; then
    echo "$nome=$(openssl rand -hex 32)" >> "$ENV_PAINEL"
  fi
done
# Env do executor: só o que ele precisa, 600, fora do Git.
{
  grep -E '^CONECTOR_(TOKEN|SEGREDO)=' "$ENV_PAINEL"
  # Caixa de emergência GitHub: conferir assinatura e entregar localmente
  # usa o mesmo token do worker que o painel já tem (sem imprimir).
  grep -E '^AGENTE_WORKER_TOKEN=' "$ENV_PAINEL" || true
  echo "MORDOMO_URL=https://mordomo.digital"
  echo "MORDOMO_LOCAL_URL=http://127.0.0.1:8765"
  echo "GITHUB_CAIXA_REPO=pitarf/mordomo-sistema-videos"
  echo "CONECTOR_IDENTIDADE=conector-vps"
  echo "CONECTOR_ESTADO=/var/lib/mordomo-conector/estado.json"
  echo "CONECTOR_RAIZ=/opt/novo-sistema-videos-atual"
} > "$ENV_CONECTOR"
chmod 600 "$ENV_CONECTOR"

echo "==> Symlink da release atual e unit do painel apontando para ele"
ln -sfn "$RELEASE_ATUAL" "$ATUAL_LINK"
cp -a "$UNIT_PAINEL" "$UNIT_PAINEL.antes-conector-$(date -u +%Y%m%dT%H%M%SZ)"
python3 - "$UNIT_PAINEL" <<'PY'
import re, sys
caminho = sys.argv[1]
texto = open(caminho).read()
texto = re.sub(r"^WorkingDirectory=.*$", "WorkingDirectory=/opt/novo-sistema-videos-atual", texto, flags=re.M)
texto = re.sub(r"^ExecStart=.*app\.py.*$", "ExecStart=/usr/bin/python3 /opt/novo-sistema-videos-atual/app.py", texto, flags=re.M)
open(caminho, "w").write(texto)
PY

echo "==> Executor em /opt/mordomo-conector"
mkdir -p /opt/mordomo-conector /var/lib/mordomo-conector
cp -a "$ORIGEM/conector/conector.py" /opt/mordomo-conector/conector.py
cp -a "$ORIGEM/deploy/mordomo-conector.service" /etc/systemd/system/
systemctl daemon-reload
systemctl restart novo-sistema-videos.service
sleep 3
CODIGO="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8765/ || echo 000)"
case "$CODIGO" in
  200|301|302|303|307|308) echo "painel respondeu $CODIGO" ;;
  *) echo "painel não respondeu ($CODIGO); conector não foi ligado"; exit 1 ;;
esac
systemctl enable --now mordomo-conector.service
sleep 3
systemctl is-active mordomo-conector.service
echo "conector instalado; heartbeat em https://mordomo.digital/conector"
