#!/usr/bin/env bash
# Publica fila-agente+recados aproveitando uma unica conexao SSH persistente,
# porque a saida de rede reseta a maioria das tentativas novas.
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
SOCK=/tmp/ssh-mordomo.sock
DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
TOKEN_ARQUIVO="$HOME/.config/mordomo/worker-token"
[ -s "$TOKEN_ARQUIVO" ] || { echo "Token local ausente"; exit 1; }
rm -f "$SOCK"
conectou=0
for i in $(seq 1 80); do
  echo "tentativa $i $(date +%H:%M:%S)"
  if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o ControlMaster=yes \
       -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then
    echo "CONECTADO na tentativa $i"; conectou=1; break
  fi
  sleep 2
done
[ "$conectou" = 1 ] || { echo "SEM_CONEXAO apos 80 tentativas"; exit 2; }
SSH="ssh -o ControlPath=$SOCK"
cd "$RAIZ"
echo "==> Servico antes"
$SSH "$DESTINO" 'hostname; systemctl is-active novo-sistema-videos' || exit 3
echo "==> Backup"
$SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-fila-agente-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-fila-agente-*.tgz | head -1' || exit 3
echo "==> Copiando arquivos"
rsync -a --relative -e "$SSH" \
  sistema/fila_agente.py sistema/estilos.py sistema/web.py sistema/db.py \
  premium/web/dist premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx \
  agente-worker/worker.py agente-worker/README-AGENTE.md \
  FILA-AGENTE.md tests/test_fila_agente.py tests/test_recados.py deploy/env.example \
  "$DESTINO:/opt/novo-sistema-videos/" || exit 3
echo "==> Token no env (sem imprimir)"
$SSH "$DESTINO" 'python3 - <<PYEOF
import sys, os
token = sys.stdin.read().strip()
caminho = "/etc/novo-sistema-videos.env"
try:
    with open(caminho) as f:
        linhas = [l for l in f if not l.startswith("AGENTE_WORKER_TOKEN=")]
except OSError:
    linhas = []
linhas.append(f"AGENTE_WORKER_TOKEN={token}\n")
with open(caminho, "w") as f:
    f.writelines(linhas)
os.chmod(caminho, 0o600)
print("env atualizado")
PYEOF' < "$TOKEN_ARQUIVO" || exit 3
echo "==> Reiniciando"
$SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Resumo local na VPS"
$SSH "$DESTINO" 'curl -s --max-time 15 http://127.0.0.1:8765/api/fila-agente/resumo; echo; curl -s -o /dev/null -w "recados %{http_code}\n" --max-time 15 http://127.0.0.1:8765/recados; curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/'
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
