#!/usr/bin/env bash
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"; SOCK=/tmp/ssh-mordomo-sociedade.sock; DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
rm -f "$SOCK"; conectou=0
for i in $(seq 1 80); do echo "tentativa $i $(date +%H:%M:%S)"
 if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o ControlMaster=yes -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then echo "CONECTADO na tentativa $i"; conectou=1; break; fi; sleep 2; done
[ "$conectou" = 1 ] || { echo SEM_CONEXAO; exit 2; }
SSH="ssh -o ControlPath=$SOCK"; cd "$RAIZ"
echo "==> Antes"; $SSH "$DESTINO" 'systemctl is-active novo-sistema-videos' || exit 3
echo "==> Backup"; $SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-sociedade-simulada-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-sociedade-simulada-*.tgz | head -1' || exit 3
echo "==> Copiando"; rsync -a --relative -e "$SSH" premium/web/dist sistema/estilos.py sistema/fila_agente.py sistema/web.py tests/test_sociedade_simulada.py tests/test_info_estilos.py ESTILOS.md "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/premium /opt/novo-sistema-videos/sistema /opt/novo-sistema-videos/tests' || exit 3
echo "==> Reiniciando"; $SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Perfil e pedido Sociedade Simulada"
$SSH "$DESTINO" 'cd /opt/novo-sistema-videos && python3 - <<PY
from sistema.fila_agente import FilaAgente
fila = FilaAgente("/var/lib/novo-sistema-videos/dados/sistema.db", "/var/lib/novo-sistema-videos/dados")
instrucoes = ("Você é o agente dedicado do perfil Sociedade Simulada teste Rafael, estilo Sociedade Simulada, skill sociedade-simulada na sua conta. "
"Feeling de direção e pronto para qualquer roteiro: mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, "
"personagem agindo e maior no quadro, close, insert com função nova, interação por beat, ritmo de 1,5s a 2s quando aplicável. Saída 16:9, capas e legendas. "
"Portão de QA antes de subir: números da simulação batendo com o painel da cena, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, "
"áudio ouvido de verdade, still conferido. Defeito básico você mesmo reprova, corrige só o beat afetado, gera folha nova e só sobe limpo. "
"Aprovação de roteiro e prévia no painel, final só depois do pode, evidência da skill por vídeo sem chave exposta, custo separado esperado zero. "
"Não misture com Roblox E se, Pixel Art nem Rick, aprendizado isolado neste perfil.")
perfis = [p for p in fila.listar_perfis("admin", True) if p["nome"] == "Sociedade Simulada teste Rafael"]
perfil = perfis[0] if perfis else fila.criar_perfil("Sociedade Simulada teste Rafael", "sociedade-simulada", {"duracao_alvo_s": 60, "palavra_comentario": "ROMA", "observacoes": "Perfil simulado de teste do Rafael.", "regras": "ideia em uma frase, roteiro opcional, saída 16:9, capas e legendas, aprovação no painel, QA antes de subir"}, usuario_id="admin", agente_nome="Agente Sociedade Simulada teste Rafael", agente_instrucoes=instrucoes)
print("perfil", perfil["id"], perfil["nome"], perfil["estilo"], perfil["agente_nome"])
existentes = [p for p in fila.listar(usuario_id="admin", admin=True) if p.get("perfil_id") == perfil["id"] and "roma" in p["ideia"].lower() and "trigo" in p["ideia"].lower()]
pedido = existentes[0] if existentes else fila.criar("E se Roma ficasse sem trigo por um ano?", "", estilo="sociedade-simulada", extras={"duracao_alvo_s": 60, "palavra_comentario": "ROMA", "foco_simulacao": "estoque, preço do pão e reação da cidade", "observacoes": "Prova do fluxo Sociedade Simulada pelo painel: roteiro para aprovação antes de gerar, prévia para aprovação, final só depois do pode. Saída 16:9, capas e legendas, custo esperado zero."}, perfil_id=perfil["id"], usuario_id="admin", admin=True)
print("pedido", pedido["id"], pedido["status"], pedido["estilo"], pedido["perfil_nome"], pedido["agente_nome"], pedido["extras"])
print("perfis", [(p["nome"], p["estilo_nome"], p["agente_nome"]) for p in fila.listar_perfis("admin", True)])
PY' || exit 3
echo "==> Conferencia"; $SSH "$DESTINO" 'curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/' || exit 3
echo PUBLICADO_OK; $SSH -O exit "$DESTINO" 2>/dev/null || true
