#!/usr/bin/env bash
# Publica a correção da análise de vozes do roteiro (2026-12-22):
# fala natural em pt-BR ("o palito fala ...: "..." e outra no fim:
# "..."") separa o personagem do narrador, sem IA paga. Só código
# do git (main já com push). Backup do código e do banco antes.
# Nenhum pedido ou dado existente é tocado.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
python3 -m unittest tests.test_vozes_elevenlabs

SSH_OPTS="-i $HOME/.ssh/id_ed25519 -o UserKnownHostsFile=$HOME/.ssh/known_hosts"

ssh $SSH_OPTS root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-analise-vozes-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; origem=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); destino=sqlite3.connect(\"/root/backups/mordomo-banco-antes-analise-vozes-$carimbo.db\"); origem.backup(destino); destino.close(); origem.close()"
echo "backup codigo: /root/backups/mordomo-codigo-antes-analise-vozes-$carimbo.tar.gz"
echo "backup banco: /root/backups/mordomo-banco-antes-analise-vozes-$carimbo.db"'

rsync -az -e "ssh $SSH_OPTS" \
  sistema/vozes.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/sistema/
rsync -az -e "ssh $SSH_OPTS" \
  tests/test_vozes_elevenlabs.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/tests/
rsync -az -e "ssh $SSH_OPTS" \
  deploy/publicar-analise-vozes.sh \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/deploy/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chown sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/sistema/vozes.py \
  /opt/novo-sistema-videos-atual/tests/test_vozes_elevenlabs.py
chmod a+r /opt/novo-sistema-videos-atual/sistema/vozes.py \
  /opt/novo-sistema-videos-atual/tests/test_vozes_elevenlabs.py
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
cd /opt/novo-sistema-videos-atual && python3 -m unittest \
  tests.test_vozes_elevenlabs 2>&1 | tail -3
cd /opt/novo-sistema-videos-atual && python3 - <<PY
from sistema import vozes
texto = (
    "IDEIA: Palito tenta levar um bolo de aniversário pelo corredor "
    "e as velas acendem sozinhas toda vez que ele apaga.\n\n"
    "ROTEIRO: Narrador conta a história. O palito fala só uma frase "
    "no meio: \"Apaga de uma vez!\" e outra no fim: \"Tá bom, "
    "parabéns pra mim.\"\n"
    "As velas acendem sozinhas 3 vezes, cada vez mais rápido. Na "
    "última, o palito desiste, senta no chão e sopra as velas como "
    "quem faz pedido de aniversário.\n\n"
    "REGRAS: usar a skill do estilo provada neste pedido, sem "
    "substituto. Legenda palavra por palavra dentro da tela. Nada "
    "publicar sem eu ouvir o áudio.")
analise = vozes.analisar_roteiro(texto)
print("analise producao:", analise)
papeis = {p["papel"]: p for p in analise["papeis"]}
assert set(papeis) == {"Narrador", "Palito"}, papeis
assert papeis["Palito"]["falas"] == 2, papeis
print("analise vozes OK: Narrador + Palito (2 falas)")
PY'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "publicado: analise de vozes com fala natural"
