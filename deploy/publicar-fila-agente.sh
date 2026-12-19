#!/usr/bin/env bash
# Publica o protótipo "Pedir vídeo (agente)" na VPS do mordomo.digital.
# Uso: bash deploy/publicar-fila-agente.sh root@<host>
# Copia só os arquivos do protótipo e do seletor de estilo; não toca no
# motor, no gerador atual nem no editor em lote. Faz backup antes.
set -euo pipefail
DESTINO="${1:?uso: publicar-fila-agente.sh root@<host>}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
TOKEN_ARQUIVO="$HOME/.config/mordomo/worker-token"
[ -s "$TOKEN_ARQUIVO" ] || { echo "Token local ausente em $TOKEN_ARQUIVO"; exit 1; }
cd "$RAIZ"

echo "==> Backup do código atual na VPS"
ssh "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-fila-agente-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-fila-agente-*.tgz | head -1'

echo "==> Copiando arquivos do protótipo"
rsync -a --relative \
  sistema/fila_agente.py sistema/estilos.py sistema/web.py sistema/db.py \
  premium/web/dist premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx \
  agente-worker/worker.py agente-worker/README-AGENTE.md \
  FILA-AGENTE.md tests/test_fila_agente.py tests/test_recados.py deploy/env.example \
  "$DESTINO:/opt/novo-sistema-videos/"

echo "==> Gravando token do worker no env da VPS (sem imprimir o valor)"
ssh "$DESTINO" 'python3 - <<PYEOF
import sys
token = sys.stdin.read().strip()
caminho = "/etc/novo-sistema-videos.env"
linhas = []
try:
    with open(caminho) as f:
        linhas = [l for l in f if not l.startswith("AGENTE_WORKER_TOKEN=")]
except OSError:
    pass
linhas.append(f"AGENTE_WORKER_TOKEN={token}\n")
with open(caminho, "w") as f:
    f.writelines(linhas)
import os
os.chmod(caminho, 0o600)
print("env atualizado")
PYEOF' < "$TOKEN_ARQUIVO"

echo "==> Reiniciando o serviço"
ssh "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 2 && systemctl is-active novo-sistema-videos'

echo "==> Conferindo em produção"
curl -s --max-time 20 https://mordomo.digital/api/fila-agente/resumo
echo
echo "Publicado. Rollback: restaurar o tgz de /root/backups por cima de"
echo "/opt/novo-sistema-videos e systemctl restart novo-sistema-videos."
