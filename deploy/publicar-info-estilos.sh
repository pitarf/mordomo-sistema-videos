#!/usr/bin/env bash
# Publica ícone de info com modal de instruções por estilo: backup antes, pedidos intactos.
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"; SOCK=/tmp/ssh-mordomo-info.sock; DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
rm -f "$SOCK"; conectou=0
for i in $(seq 1 80); do echo "tentativa $i $(date +%H:%M:%S)"
 if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o ControlMaster=yes -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then echo "CONECTADO na tentativa $i"; conectou=1; break; fi; sleep 2; done
[ "$conectou" = 1 ] || { echo SEM_CONEXAO; exit 2; }
SSH="ssh -o ControlPath=$SOCK"; cd "$RAIZ"
echo "==> Antes"; $SSH "$DESTINO" 'systemctl is-active novo-sistema-videos; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT COUNT(*) FROM pedidos_agente\").fetchone()[0])
"' || exit 3
echo "==> Backup"; $SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-info-estilos-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-info-estilos-*.tgz | head -1' || exit 3
echo "==> Copiando"; rsync -a --delete --relative -e "$SSH" premium/web/dist premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx premium/web/src/components/InfoEstilo.tsx premium/web/src/styles.css sistema/estilos.py sistema/web.py static/app.js static/style.css tests/test_info_estilos.py "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/premium /opt/novo-sistema-videos/sistema /opt/novo-sistema-videos/static /opt/novo-sistema-videos/tests' || exit 3
echo "==> Reiniciando"; $SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Conferencia"; $SSH "$DESTINO" 'curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/; grep -R "info-estilo-modal" -n /opt/novo-sistema-videos/premium/web/src/components/InfoEstilo.tsx /opt/novo-sistema-videos/static/style.css | head; ls /opt/novo-sistema-videos/premium/web/dist/assets/; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT COUNT(*) FROM pedidos_agente\").fetchone()[0])
"' || exit 3
echo PUBLICADO_OK; $SSH -O exit "$DESTINO" 2>/dev/null || true
