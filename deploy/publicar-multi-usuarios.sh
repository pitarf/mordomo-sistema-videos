#!/usr/bin/env bash
# Publica multi usuários + agente por perfil numa conexão SSH persistente.
# Não toca dados, senha nem token.
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
SOCK=/tmp/ssh-mordomo-multi.sock
DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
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
echo "==> Servico e pedidos antes"
$SSH "$DESTINO" 'systemctl is-active novo-sistema-videos; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
for r in c.execute(\"SELECT id,status,ideia FROM pedidos_agente ORDER BY criado_em\"): print(r)
"' || exit 3
echo "==> Backup"
$SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-multi-usuarios-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-multi-usuarios-*.tgz | head -1' || exit 3
echo "==> Copiando arquivos"
rsync -a --relative -e "$SSH" \
  sistema/fila_agente.py sistema/auth.py sistema/web.py \
  premium/web/dist premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx \
  agente-worker/worker.py agente-worker/README-AGENTE.md \
  FILA-AGENTE.md tests/test_fila_agente.py \
  "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/sistema /opt/novo-sistema-videos/premium /opt/novo-sistema-videos/agente-worker' || exit 3
echo "==> Reiniciando"
$SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Conferencia depois"
$SSH "$DESTINO" 'curl -s --max-time 15 http://127.0.0.1:8765/api/fila-agente/resumo; echo; curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/; python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
for r in c.execute(\"SELECT id,status,usuario_id,agente_nome FROM pedidos_agente ORDER BY criado_em\"): print(r)
for r in c.execute(\"SELECT id,nome,usuario_id,agente_nome FROM perfis_agente\"): print(r)
print(\"usuarios\", c.execute(\"SELECT COUNT(*) FROM usuarios_painel\").fetchone())
"' || exit 3
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
