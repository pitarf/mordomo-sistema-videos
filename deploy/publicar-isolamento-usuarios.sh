#!/usr/bin/env bash
# Publica isolamento por usuário (Rafael, 2026-12-22): comum só vê
# a própria criação, vídeos animados e Editor em lote. Backup antes.
# Sem aprovar ou publicar vídeo, sem mexer em Gerenciar usuário.
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
SOCK=/tmp/ssh-mordomo.sock
DESTINO=root@mordomo.digital
cd "$RAIZ"
git pull origin main || exit 1
(cd premium/web && npm run build) || exit 1
rm -f "$SOCK"
conectou=0
for i in $(seq 1 80); do
  echo "tentativa $i $(date +%H:%M:%S)"
  if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o ControlMaster=yes \
       -o ControlPath="$SOCK" -o ControlPersist=900 \
       -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -fN "$DESTINO" 2>/dev/null; then
    echo "CONECTADO na tentativa $i"; conectou=1; break
  fi
  sleep 2
done
[ "$conectou" = 1 ] || { echo "SEM_CONEXAO apos 80 tentativas"; exit 2; }
SSH="ssh -o ControlPath=$SOCK"
echo "==> Servico antes"
$SSH "$DESTINO" 'hostname; systemctl is-active novo-sistema-videos' || exit 3
echo "==> Backup codigo e banco"
$SSH "$DESTINO" '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -hczf /root/backups/mordomo-codigo-antes-isolamento-usuarios-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; o=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); d=sqlite3.connect(\"/root/backups/mordomo-banco-antes-isolamento-usuarios-$carimbo.db\"); o.backup(d); d.close(); o.close()"
ls -lh /root/backups/mordomo-*-antes-isolamento-usuarios-$carimbo.*' || exit 3
echo "==> Copiando arquivos"
rsync -az --delete -e "$SSH" premium/web/dist/ \
  "$DESTINO:/opt/novo-sistema-videos-atual/premium/web/dist/" || exit 3
rsync -az --relative -e "$SSH" \
  CHANGELOG.md premium/web/src/App.tsx premium/web/src/pages/Pedidos.tsx \
  sistema/web.py sistema/db.py sistema/fila_agente.py \
  tests/test_isolamento_usuarios.py \
  deploy/publicar-isolamento-usuarios.sh \
  "$DESTINO:/opt/novo-sistema-videos-atual/" || exit 3
echo "==> Reiniciando e conferindo"
$SSH "$DESTINO" '
set -e
chmod 755 /opt/novo-sistema-videos-atual/premium /opt/novo-sistema-videos-atual/premium/web
chmod -R a+rX /opt/novo-sistema-videos-atual/premium/web/dist
chmod 755 /opt/novo-sistema-videos-atual/sistema /opt/novo-sistema-videos-atual/tests /opt/novo-sistema-videos-atual/deploy /opt/novo-sistema-videos-atual/kit /opt/novo-sistema-videos-atual/agente-worker /opt/novo-sistema-videos-atual/static
chmod -R a+rX /opt/novo-sistema-videos-atual/sistema /opt/novo-sistema-videos-atual/kit /opt/novo-sistema-videos-atual/agente-worker /opt/novo-sistema-videos-atual/static
sudo -u sistema-videos test -r /opt/novo-sistema-videos-atual/premium/web/dist/index.html
for asset in /opt/novo-sistema-videos-atual/premium/web/dist/assets/*; do
  sudo -u sistema-videos test -r "$asset"
done
sudo -u sistema-videos test -r /opt/novo-sistema-videos-atual/kit/README.md
echo "leitura como sistema-videos: ok"
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
for rota in /classico /pedidos /galeria-skills /recados /editor-lote /usuarios; do
  echo "$rota -> $(curl -s -o /dev/null -w "%{http_code} %{redirect_url}" http://127.0.0.1:8765$rota)"
done
grep -rl "Vídeo não encontrado" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
cd /opt/novo-sistema-videos-atual && python3 -m unittest tests.test_isolamento_usuarios tests.test_fila_agente tests.test_pastas_filtros > /tmp/testes-isolamento.log 2>&1 || { tail -20 /tmp/testes-isolamento.log; exit 4; }; tail -3 /tmp/testes-isolamento.log' || exit 3
$SSH "$DESTINO" 'python3 - <<PYEOF
import sqlite3
c=sqlite3.connect("file:/var/lib/novo-sistema-videos/dados/sistema.db?mode=ro",uri=True)
print("usuarios", c.execute("SELECT login,admin,ativo FROM usuarios_painel ORDER BY login").fetchall())
print("pedidos_por_dono", c.execute("SELECT usuario_id,COUNT(*) FROM pedidos_agente GROUP BY usuario_id").fetchall())
print("lotes_por_dono", c.execute("SELECT usuario_id,COUNT(*) FROM lotes GROUP BY usuario_id").fetchall())
cols=[r[1] for r in c.execute("PRAGMA table_info(overlay_presets)")]
print("presets_tem_dono", "usuario_id" in cols)
PYEOF' || exit 3
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
