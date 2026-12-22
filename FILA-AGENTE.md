# Fila do agente

O painel registra o pedido e o agente gerador pega pela fila com
`agente-worker/worker.py claim`. Um pedido por agente; agentes de
perfis diferentes podem andar em paralelo.

O pedido carrega só: estilo, perfil opcional, ideia/tema, roteiro
opcional e, só se o usuário escolheu, duração, formato onde a skill
aceita, vozes por papel (`extras.voz_papeis`) e render com ou sem
GPU. Perfil no claim é só identidade: id, nome, estilo, dono e
agente. Quem manda é a skill do estilo, seguida do jeito dela.

O manual operacional do back end é o kit servido pelo painel
(`kit/FILA-AGENTE.md`, versão em `sistema/kit_backend.py`): claim,
status, evento, solicitação/autorização pelo painel, upload de
prévia/final, voz congelada, custo separado por vídeo e nunca
publicar pelo usuário.
