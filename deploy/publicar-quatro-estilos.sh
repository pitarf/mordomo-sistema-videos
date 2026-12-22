#!/usr/bin/env bash
# Publica os 4 estilos novos pedidos pelo back end em 2026-12-22:
# palito-a1-preto-e-branco, palito-a2-pop-moderno, palito-b3-tv-retro
# e palito-b5-explicador, cada um com perfil de teste do Rafael.
# Só código do git (main já com push). Backup do código e do banco
# antes. Nenhum pedido novo é criado: perfil de teste não carrega a
# fila. Pedidos e dados existentes não são tocados.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull origin main
python3 -m unittest tests.test_quatro_estilos tests.test_info_estilos \
  tests.test_galeria_skills

SSH_OPTS="-i $HOME/.ssh/id_ed25519 -o UserKnownHostsFile=$HOME/.ssh/known_hosts"

ssh $SSH_OPTS root@mordomo.digital '
set -e
carimbo=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /root/backups
tar -czf /root/backups/mordomo-codigo-antes-quatro-estilos-$carimbo.tar.gz \
  --exclude=.git --exclude=premium/web/node_modules \
  --exclude=__pycache__ \
  -C /opt novo-sistema-videos-atual
python3 -c "import sqlite3; origem=sqlite3.connect(\"/var/lib/novo-sistema-videos/dados/sistema.db\"); destino=sqlite3.connect(\"/root/backups/mordomo-banco-antes-quatro-estilos-$carimbo.db\"); origem.backup(destino); destino.close(); origem.close()"
echo "backup codigo: /root/backups/mordomo-codigo-antes-quatro-estilos-$carimbo.tar.gz"
echo "backup banco: /root/backups/mordomo-banco-antes-quatro-estilos-$carimbo.db"
echo "resumo antes:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'

rsync -az -e "ssh $SSH_OPTS" \
  sistema/estilos.py sistema/exemplos_prompt.py sistema/fila_agente.py \
  sistema/web.py sistema/galeria_skills.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/sistema/
rsync -az -e "ssh $SSH_OPTS" \
  tests/test_quatro_estilos.py tests/test_info_estilos.py \
  tests/test_galeria_skills.py \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/tests/
rsync -az -e "ssh $SSH_OPTS" ESTILOS.md \
  deploy/publicar-quatro-estilos.sh \
  root@mordomo.digital:/opt/novo-sistema-videos-atual/

ssh $SSH_OPTS root@mordomo.digital '
set -e
chown -R sistema-videos:sistema-videos \
  /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/tests
chmod -R a+rX /opt/novo-sistema-videos-atual/sistema \
  /opt/novo-sistema-videos-atual/tests
systemctl restart novo-sistema-videos
sleep 3
systemctl is-active novo-sistema-videos
curl -s -o /dev/null -w "raiz local: %{http_code}\n" http://127.0.0.1:8765/
cd /opt/novo-sistema-videos-atual && python3 - <<PY
from sistema.estilos import listar_estilos
from sistema.fila_agente import FilaAgente
fila = FilaAgente("/var/lib/novo-sistema-videos/dados/sistema.db",
                  "/var/lib/novo-sistema-videos/dados")
casos = [
    ("palito-a1-preto-e-branco", "Palito A1 Preto e Branco", 40,
     "SOMBRA", {"personagem": ""}),
    ("palito-a2-pop-moderno", "Palito A2 Pop Moderno", 35,
     "NOTIFICA", {"personagem": ""}),
    ("palito-b3-tv-retro", "Palito B3 TV Retrô", 40,
     "CANAL", {"personagem": ""}),
    ("palito-b5-explicador", "Palito B5 Explicador", 60,
     "LUA", {"tema": ""}),
]
ids = [e["id"] for e in listar_estilos()]
for estilo_id, nome, duracao, palavra, extra in casos:
    assert estilo_id in ids, estilo_id
    existentes = [p for p in fila.listar_perfis("admin", True)
                  if p["nome"] == f"{nome} teste Rafael"
                  and p["estilo"] == estilo_id]
    modelo = {"duracao_alvo_s": duracao,
              "palavra_comentario": palavra,
              "observacoes": "Perfil simulado de teste do Rafael.",
              "regras": "ideia em uma frase, roteiro opcional, "
                        "aprovação no painel, QA antes de subir"}
    modelo.update(extra)
    perfil = existentes[0] if existentes else fila.criar_perfil(
        f"{nome} teste Rafael", estilo_id, modelo,
        usuario_id="admin",
        agente_nome=f"Agente {nome} teste Rafael")
    print("perfil", perfil["id"], perfil["nome"], perfil["estilo"],
          perfil["agente_nome"])
print("estilos ativos", len(ids), ids)
PY
echo "resumo depois:"
curl -s http://127.0.0.1:8765/api/fila-agente/resumo | head -c 200
echo'
curl -s -o /dev/null -w "https mordomo.digital: %{http_code}\n" \
  https://mordomo.digital/
echo "Quatro estilos novos publicados com perfis de teste."
