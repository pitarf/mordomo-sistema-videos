#!/usr/bin/env bash
# Publica o ajuste ao padrão simples das skills (Rafael, 2026-12-22):
# ideia/duração/formato opcionais, skill do jeito dela, sem exemplo
# megadetalhado nem regra nossa fora do Rick, kit operacional mínimo
# 2026-12-22.1 e manifesto do kit corrigido. Backup antes. Sem dado tocado.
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
tar -hczf /root/backups/mordomo-codigo-antes-padrao-simples-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; o=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); d=sqlite3.connect(\"/root/backups/mordomo-banco-antes-padrao-simples-$carimbo.db\"); o.backup(d); d.close(); o.close()"
ls -lh /root/backups/mordomo-*-antes-padrao-simples-$carimbo.*' || exit 3
echo "==> Copiando arquivos"
rsync -az --delete -e "$SSH" premium/web/dist/ \
  "$DESTINO:/opt/novo-sistema-videos-atual/premium/web/dist/" || exit 3
rsync -az --relative -e "$SSH" \
  CHANGELOG.md \
  agente-worker/README-AGENTE.md agente-worker/worker.py \
  kit/README.md kit/TREINAMENTO.md kit/FILA-AGENTE.md \
  kit/CHECKLIST-INSTALACAO-E-TESTE.md kit/TROCA-E-ROLLBACK.md \
  premium/web/src/components/InfoEstilo.tsx \
  premium/web/src/pages/GaleriaSkills.tsx premium/web/src/pages/Pedidos.tsx \
  sistema/estilos.py sistema/fila_agente.py sistema/galeria_skills.py \
  sistema/kit_backend.py sistema/vozes.py sistema/web.py static/app.js \
  tests/test_conto_da_regra.py tests/test_estilos.py tests/test_fila_agente.py \
  tests/test_galeria_skills.py tests/test_info_estilos.py \
  tests/test_linha_do_tempo.py tests/test_opcao_gpu.py \
  tests/test_pixel_art.py tests/test_quatro_estilos.py \
  tests/test_sociedade_simulada.py tests/test_tres_estilos.py \
  tests/test_vozes_elevenlabs.py \
  deploy/publicar-padrao-simples-skills.sh \
  "$DESTINO:/opt/novo-sistema-videos-atual/" || exit 3
echo "==> Reiniciando e conferindo"
$SSH "$DESTINO" '
set -e
rm -f /opt/novo-sistema-videos-atual/sistema/exemplos_prompt.py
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
if grep -rl "megadetalhado" /opt/novo-sistema-videos-atual/premium/web/dist/assets; then
  echo "ERRO: megadetalhado ainda no bundle"; exit 1
fi
echo "sem megadetalhado no bundle"
grep -rl "jeito dela" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
cd /opt/novo-sistema-videos-atual && python3 -c "from sistema.kit_backend import manifesto; m=manifesto(); print(\"kit\", m[\"versao\"], len(m[\"arquivos\"]), \"arquivos\")"
cd /opt/novo-sistema-videos-atual && python3 -m unittest tests.test_info_estilos tests.test_kit_backend tests.test_vozes_elevenlabs tests.test_galeria_skills 2>&1 | tail -3' || exit 3
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
