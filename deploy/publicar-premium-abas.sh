#!/usr/bin/env bash
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"; SOCK=/tmp/ssh-mordomo-premium.sock; DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
rm -f "$SOCK"; conectou=0
for i in $(seq 1 80); do echo "tentativa $i $(date +%H:%M:%S)"
 if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o ControlMaster=yes -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then echo "CONECTADO na tentativa $i"; conectou=1; break; fi; sleep 2; done
[ "$conectou" = 1 ] || { echo SEM_CONEXAO; exit 2; }
SSH="ssh -o ControlPath=$SOCK"; cd "$RAIZ"
echo "==> Antes"; $SSH "$DESTINO" 'systemctl is-active novo-sistema-videos; python3 -c "
import sqlite3,os
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT status,COUNT(*) FROM pedidos_agente GROUP BY status\").fetchall())
print(\"usuarios\",c.execute(\"SELECT login,nome,admin,ativo FROM usuarios_painel ORDER BY login\").fetchall())
print(\"principal_env\",os.environ.get(\"PAINEL_USUARIO\",\"(nao no shell)\"))
"' || exit 3
echo "==> Backup"; $SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-premium-abas-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-premium-abas-*.tgz | head -1' || exit 3
echo "==> Copiando"; rsync -a --relative -e "$SSH" premium/web/dist premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx premium/web/src/styles.css "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/premium' || exit 3
echo "==> Admins Rafael e admin_mt, sem mexer senha"
$SSH "$DESTINO" 'python3 - <<PY
import sqlite3
c=sqlite3.connect("/var/lib/novo-sistema-videos/dados/sistema.db")
# admin_mt do Matheus: admin e ativo, senha intacta
cur=c.execute("UPDATE usuarios_painel SET admin=1, ativo=1 WHERE login=?",("admin_mt",))
print("admin_mt atualizados",cur.rowcount)
# principal do Rafael: se houver linha dele, garante admin/ativo sem tocar senha
for login in ("admin","rafael"):
    cur=c.execute("UPDATE usuarios_painel SET admin=1, ativo=1 WHERE login=?",(login,))
    if cur.rowcount: print("principal linha",login,"garantido admin ativo")
c.commit()
print("usuarios",c.execute("SELECT login,nome,admin,ativo FROM usuarios_painel ORDER BY login").fetchall())
PY
grep -E "^PAINEL_USUARIO=" /etc/novo-sistema-videos.env || echo "PAINEL_USUARIO nao definido no env, vale o padrao do sistema"' || exit 3
echo "==> Reiniciando"; $SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Conferencia"; $SSH "$DESTINO" 'curl -s --max-time 15 http://127.0.0.1:8765/api/fila-agente/resumo; echo; curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
print(\"pedidos\",c.execute(\"SELECT id,status,usuario_id FROM pedidos_agente ORDER BY criado_em\").fetchall())
print(\"usuarios\",c.execute(\"SELECT login,nome,admin,ativo FROM usuarios_painel ORDER BY login\").fetchall())
"' || exit 3
echo PUBLICADO_OK; $SSH -O exit "$DESTINO" 2>/dev/null || true
