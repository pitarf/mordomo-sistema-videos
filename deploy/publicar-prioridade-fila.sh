#!/usr/bin/env bash
# Publica prioridade-fila e sinal de vida: backup antes, pedidos intactos.
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"; SOCK=/tmp/ssh-mordomo-prioridade.sock; DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
rm -f "$SOCK"; conectou=0
for i in $(seq 1 80); do echo "tentativa $i $(date +%H:%M:%S)"
 if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o ControlMaster=yes -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then echo "CONECTADO na tentativa $i"; conectou=1; break; fi; sleep 2; done
[ "$conectou" = 1 ] || { echo SEM_CONEXAO; exit 2; }
SSH="ssh -o ControlPath=$SOCK"; cd "$RAIZ"
echo "==> Antes"; $SSH "$DESTINO" 'systemctl is-active novo-sistema-videos; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT id,status,atualizado_em FROM pedidos_agente ORDER BY criado_em\").fetchall())
print(\"nao_lidos\",c.execute(\"SELECT destinatario,COUNT(*) FROM recados_agente WHERE lido_em='\'''\'' GROUP BY destinatario\").fetchall())
"' || exit 3
echo "==> Backup"; $SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-prioridade-fila-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-prioridade-fila-*.tgz | head -1' || exit 3
echo "==> Copiando"; rsync -a --relative -e "$SSH" sistema/fila_agente.py sistema/web.py agente-worker/worker.py premium/web/dist premium/web/src/pages/Pedidos.tsx premium/web/src/styles.css FILA-AGENTE.md "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/premium /opt/novo-sistema-videos/sistema /opt/novo-sistema-videos/agente-worker' || exit 3
echo "==> Reiniciando"; $SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Conferencia"; $SSH "$DESTINO" 'curl -s --max-time 15 http://127.0.0.1:8765/api/fila-agente/resumo; echo; curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT id,status FROM pedidos_agente ORDER BY criado_em\").fetchall())
print(\"sinal_backend\",c.execute(\"SELECT identidade,ultima_leitura_em,ultima_acao FROM sinal_backend\").fetchall())
print(\"colunas_prioridade\",[r[1] for r in c.execute(\"PRAGMA table_info(pedidos_agente)\") if r[1] in (\"prioridade\",\"fila_desde\",\"prioridade_motivo\")])
print(\"fila\",c.execute(\"SELECT id,status,prioridade,prioridade_motivo FROM pedidos_agente ORDER BY prioridade DESC,criado_em\").fetchall())
"' || exit 3
echo PUBLICADO_OK; $SSH -O exit "$DESTINO" 2>/dev/null || true
