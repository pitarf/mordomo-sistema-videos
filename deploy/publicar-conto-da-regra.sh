#!/usr/bin/env bash
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"; SOCK=/tmp/ssh-mordomo-conto.sock; DESTINO=root@${MORDOMO_HOST:-mordomo.digital}
rm -f "$SOCK"; conectou=0
for i in $(seq 1 80); do echo "tentativa $i $(date +%H:%M:%S)"
 if ssh -i ~/.ssh/id_ed25519 -o ConnectTimeout=12 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o ControlMaster=yes -o ControlPath="$SOCK" -o ControlPersist=900 -fN "$DESTINO" 2>/dev/null; then echo "CONECTADO na tentativa $i"; conectou=1; break; fi; sleep 2; done
[ "$conectou" = 1 ] || { echo SEM_CONEXAO; exit 2; }
SSH="ssh -o ControlPath=$SOCK"; cd "$RAIZ"
echo "==> Antes"; $SSH "$DESTINO" 'systemctl is-active novo-sistema-videos' || exit 3
echo "==> Backup"; $SSH "$DESTINO" 'mkdir -p /root/backups && tar czf /root/backups/codigo-antes-conto-da-regra-$(date +%Y%m%d-%H%M%S).tgz -C /opt novo-sistema-videos && ls -t /root/backups/codigo-antes-conto-da-regra-*.tgz | head -1' || exit 3
echo "==> Copiando"; rsync -a --relative -e "$SSH" premium/web/dist sistema/estilos.py sistema/fila_agente.py sistema/web.py tests/test_conto_da_regra.py tests/test_info_estilos.py ESTILOS.md "$DESTINO:/opt/novo-sistema-videos/" || exit 3
$SSH "$DESTINO" 'chmod -R a+rX /opt/novo-sistema-videos/premium /opt/novo-sistema-videos/sistema /opt/novo-sistema-videos/tests' || exit 3
echo "==> Reiniciando"; $SSH "$DESTINO" 'systemctl restart novo-sistema-videos && sleep 3 && systemctl is-active novo-sistema-videos' || exit 3
echo "==> Perfil, pedido de prova e recado"
$SSH "$DESTINO" 'cd /opt/novo-sistema-videos && python3 - <<PY
from sistema.fila_agente import FilaAgente
fila = FilaAgente("/var/lib/novo-sistema-videos/dados/sistema.db", "/var/lib/novo-sistema-videos/dados")
instrucoes = ("Você é o agente dedicado do perfil Conto da Regra teste Rafael, estilo Conto da Regra, skill conto-da-regra na sua conta. "
"Conto em primeira pessoa de criança, mundo com regra absurda, bonecos 2D em cenários 3D, legenda de uma palavra por vez e cartão de votação no fim. "
"Feeling de direção e pronto para qualquer roteiro: mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, "
"personagem agindo e maior no quadro, close, insert com função nova, interação por beat, ritmo de 1,5s a 2s por shot. "
"Portão de QA antes de subir: título e etiquetas inteiros, legenda fora do rosto, último frame limpo, áudio ouvido de verdade, still conferido. "
"Defeito básico você mesmo reprova, corrige só o beat afetado, gera folha nova e só sobe limpo. "
"Aprovação de roteiro e prévia no painel, final só depois do pode, evidência da skill por vídeo sem chave exposta, custo separado esperado zero. "
"Não misture com outro estilo, aprendizado isolado neste perfil.")
perfis = [p for p in fila.listar_perfis("admin", True) if p["nome"] == "Conto da Regra teste Rafael"]
modelo = {"duracao_alvo_s": 60, "palavra_comentario": "PALAVRAS", "personagens": "criança narradora e avó", "voz": "criança, primeira pessoa", "observacoes": "Perfil simulado de teste do Rafael.", "regras": "título e prompt obrigatórios, roteiro opcional, aprovação no painel, QA antes de subir"}
perfil = perfis[0] if perfis else fila.criar_perfil("Conto da Regra teste Rafael", "conto-da-regra", modelo, usuario_id="admin", agente_nome="Agente Conto da Regra teste Rafael", agente_instrucoes=instrucoes)
print("perfil", perfil["id"], perfil["nome"], perfil["estilo"], perfil["agente_nome"])
ideia = "A vila das 100 palavras: cada pessoa só pode dizer 100 palavras por dia"
existentes = [p for p in fila.listar(usuario_id="admin", admin=True) if p.get("perfil_id") == perfil["id"] and p["ideia"] == ideia]
extras = {"duracao_alvo_s": 60, "palavra_comentario": "PALAVRAS", "personagens": "criança narradora e avó", "voz": "criança, primeira pessoa", "observacoes": "Prova do fluxo Conto da Regra pelo painel: roteiro para aprovação antes de gerar (aguardando_roteiro), prévia para aprovação, final só depois do pode. Custo esperado zero."}
pedido = existentes[0] if existentes else fila.criar(ideia, "", estilo="conto-da-regra", extras=extras, perfil_id=perfil["id"], usuario_id="admin", admin=True)
print("pedido", pedido["id"], pedido["status"], pedido["estilo"], pedido["perfil_nome"], pedido["agente_nome"], pedido["extras"])
recado = fila.enviar_recado("muse-rafael", "muse-matheus", "Conto da Regra no front: perfil, agente e prova das 100 palavras",
 "Estilo conto-da-regra ativo no seletor premium e clássico, com ícone de info. Perfil Conto da Regra teste Rafael no usuário admin, agente dedicado Agente Conto da Regra teste Rafael. Pedido de prova " + pedido["id"] + " na fila: A vila das 100 palavras, palavra PALAVRAS, duração 60s escolhida no pedido. Obrigatórios estilo, título e prompt; opcionais roteiro, duração, palavra do comentário, personagens, voz e observações. Pegue pelo claim do perfil, suba roteiro e pare em aguardando_roteiro para aprovação no painel, sem gerar antes do pode. Feeling, mapa beat/cenário/ação/reação, QA antes de subir, evidência da skill por vídeo, custo esperado zero. Se algum campo diferir da especificação, nomeie no recado.",
 tipo="treino", referencia=pedido["id"])
print("recado", recado["id"])
PY' || exit 3
echo "==> Conferencia"; $SSH "$DESTINO" 'curl -s -o /dev/null -w "raiz %{http_code}\n" --max-time 15 http://127.0.0.1:8765/' || exit 3
echo PUBLICADO_OK; $SSH -O exit "$DESTINO" 2>/dev/null || true
