#!/usr/bin/env bash
# Publica junto (2026-12-22, autorizado pelo Rafael):
# - análise de vozes separando fala natural (367baf0)
# - criação em abas: Pedido ao agente x Gerador automático
# - URL própria por hash para qualquer aba, pasta e vídeo aberto
# Conexão SSH persistente com retry: a saída reseta a maioria das
# tentativas novas. Backup de código e banco antes. Sem dado tocado.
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
tar -hczf /root/backups/mordomo-codigo-antes-abas-url-vozes-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; o=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); d=sqlite3.connect(\"/root/backups/mordomo-banco-antes-abas-url-vozes-$carimbo.db\"); o.backup(d); d.close(); o.close()"
ls -lh /root/backups/mordomo-*-antes-abas-url-vozes-$carimbo.*' || exit 3
echo "==> Copiando arquivos"
rsync -az --delete -e "$SSH" premium/web/dist/ \
  "$DESTINO:/opt/novo-sistema-videos-atual/premium/web/dist/" || exit 3
rsync -az --relative -e "$SSH" \
  premium/web/src/App.tsx premium/web/src/styles.css \
  premium/web/src/rota.ts premium/web/src/pages/Pedidos.tsx \
  premium/web/src/components/ui.tsx \
  sistema/vozes.py sistema/web.py tests/test_vozes_elevenlabs.py tests/test_pastas_filtros.py \
  deploy/publicar-criacao-em-abas.sh deploy/publicar-analise-vozes.sh \
  deploy/publicar-abas-url-vozes.sh \
  "$DESTINO:/opt/novo-sistema-videos-atual/" || exit 3
echo "==> Reiniciando e conferindo"
$SSH "$DESTINO" '
set -e
# Pastas pai tambem: premium/ e premium/web/ fechadas fizeram o
# servico cair no layout antigo em silencio (2026-12-22).
chmod 755 /opt/novo-sistema-videos-atual/premium /opt/novo-sistema-videos-atual/premium/web
chmod -R a+rX /opt/novo-sistema-videos-atual/premium/web/dist
# rsync pode fechar a permissao das pastas e derrubar o servico
chmod 755 /opt/novo-sistema-videos-atual/sistema /opt/novo-sistema-videos-atual/tests /opt/novo-sistema-videos-atual/deploy
chmod 644 /opt/novo-sistema-videos-atual/sistema/vozes.py /opt/novo-sistema-videos-atual/sistema/web.py /opt/novo-sistema-videos-atual/tests/test_vozes_elevenlabs.py
chown -R sistema-videos:sistema-videos /opt/novo-sistema-videos-atual/sistema/vozes.py /opt/novo-sistema-videos-atual/premium/web/dist /opt/novo-sistema-videos-atual/premium/web/src
# Conferir leitura como o usuario do servico, nao como root.
sudo -u sistema-videos test -r /opt/novo-sistema-videos-atual/premium/web/dist/index.html
for asset in /opt/novo-sistema-videos-atual/premium/web/dist/assets/*; do
  sudo -u sistema-videos test -r "$asset"
done
echo "leitura como sistema-videos: ok"
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
for rota in /classico /pedidos /galeria-skills /recados /conector /editor-lote /biblioteca /usuarios /leva/teste /video/teste; do
  echo "$rota -> $(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1:8765$rota)"
done
if grep -rl "Painel clássico" /opt/novo-sistema-videos-atual/premium/web/dist/assets; then
  echo "ERRO: link Painel classico ainda no bundle"; exit 1
fi
echo "sem link Painel classico no bundle"
grep -rl "Pedido ao agente" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
grep -rl "Copiar link do vídeo" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
cd /opt/novo-sistema-videos-atual && python3 -m unittest tests.test_vozes_elevenlabs 2>&1 | tail -3' || exit 3
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
