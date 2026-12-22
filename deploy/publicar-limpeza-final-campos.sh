#!/usr/bin/env bash
# Limpeza final dos campos antigos (Rafael, 2026-12-22): sem shim,
# colunas antigas removidas do banco na subida, kit 2026-12-22.2.
# Backup de código e banco antes.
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
tar -hczf /root/backups/mordomo-codigo-antes-limpeza-final-campos-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; o=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); d=sqlite3.connect(\"/root/backups/mordomo-banco-antes-limpeza-final-campos-$carimbo.db\"); o.backup(d); d.close(); o.close()"
ls -lh /root/backups/mordomo-*-antes-limpeza-final-campos-$carimbo.*' || exit 3
echo "==> Copiando arquivos"
rsync -az --delete -e "$SSH" premium/web/dist/ \
  "$DESTINO:/opt/novo-sistema-videos-atual/premium/web/dist/" || exit 3
rsync -az --relative -e "$SSH" \
  CHANGELOG.md ESTILOS.md FILA-AGENTE.md \
  agente-worker/worker.py kit/FILA-AGENTE.md \
  premium/web/src/pages/Pedidos.tsx premium/web/src/styles.css \
  sistema/estilos.py sistema/fila_agente.py sistema/kit_backend.py \
  sistema/lote.py sistema/vozes.py sistema/web.py \
  tests/test_conto_da_regra.py tests/test_estilos.py \
  tests/test_fila_agente.py tests/test_info_estilos.py \
  tests/test_linha_do_tempo.py tests/test_paralelo_agentes.py \
  tests/test_pastas_filtros.py tests/test_pixel_art.py \
  tests/test_quatro_estilos.py tests/test_sociedade_simulada.py \
  tests/test_tres_estilos.py tests/test_vozes_elevenlabs.py \
  deploy/publicar-limpeza-final-campos.sh \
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
if grep -rlE "cor_primaria|cor_secundaria|nome_canal|palavra_comentario|foco_simulacao|regra_cidade|megadetalhado|voz_elenco|repetir_" /opt/novo-sistema-videos-atual/premium/web/dist/assets; then
  echo "ERRO: campo antigo ainda no bundle"; exit 1
fi
echo "sem campo antigo no bundle"
python3 -c "
import sqlite3
c=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\")
for tabela in (\"pedidos_agente\",\"perfis_agente\"):
    cols={l[1] for l in c.execute(f\"PRAGMA table_info({tabela})\")}
    print(tabela, sorted(cols & {\"perfil_modelo\",\"modelo\",\"agente_instrucoes\"}))
    assert not (cols & {\"perfil_modelo\",\"modelo\",\"agente_instrucoes\"})
print(\"colunas antigas removidas do banco\")"

grep -rl "Escolha o estilo para liberar" /opt/novo-sistema-videos-atual/premium/web/dist/assets | head -1
cd /opt/novo-sistema-videos-atual && python3 -c "from sistema.kit_backend import manifesto; m=manifesto(); print(\"kit\", m[\"versao\"], len(m[\"arquivos\"]), \"arquivos\")"
cd /opt/novo-sistema-videos-atual && python3 -m unittest tests.test_estilos tests.test_fila_agente tests.test_galeria_skills tests.test_kit_backend tests.test_vozes_elevenlabs tests.test_info_estilos 2>&1 | tail -3' || exit 3
echo "PUBLICADO_OK"
$SSH -O exit "$DESTINO" 2>/dev/null || true
