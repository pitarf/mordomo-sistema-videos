# Estilos do gerador

Na hora de passar a ideia/roteiro, o sistema pergunta **em qual estilo é
para montar**. Cada estilo é uma skill separada trabalhando junto com a
direção e o QA do sistema, sem virar uma skill só.

## Estilos atuais

| Id | Nome | Skill |
|---|---|---|
| `rick-bean-head` | Rick bean-head 2D no 3D (padrão) | Regras de direção do sistema (`REGRAS-DIRECAO.md`) + QA contra referência |
| `sen-yapardin-25d` | Sen Yapardın 2.5D pintado | `sen-yapardin-blender-shorts-25d-cartoon` |
| `roblox-e-se` | Short Roblox E se | `short-roblox-e-se` (separada, na conta do agente gerador) |
| `animacao-pixel-art` | Animação Pixel Art | `animacao-pixel-art` (separada, na conta do agente gerador) |
| `sociedade-simulada` | Sociedade Simulada | `sociedade-simulada` (separada, na conta do agente gerador) |

Se não escolher, ou se vier um valor desconhecido, o vídeo nasce no
padrão **Rick bean-head**.

## Onde o estilo vive

- **Banco**: coluna `videos.estilo` (migração automática em banco antigo,
  vídeos existentes ficam no padrão).
- **Plano de cenas**: campos `estilo` e `estilo_nome` no JSON do plano,
  tanto no plano determinístico (`sistema/plano.py`) quanto no da IA
  diretora (`sistema/diretor.py`).
- **Direção e QA**: os prompts de direção, de código de cena e de
  conferência de stills recebem a regra do estilo escolhido
  (`regra_direcao` / `regra_qa` de `sistema/estilos.py`) como regra do
  vídeo, além das regras visuais gerais.
- **Painel premium e clássico**: seletor "Em qual estilo é para montar?"
  no formulário de novo vídeo, estilo mostrado no dashboard, na lista da
  leva e na página do vídeo. A API `/api/dashboard` devolve `estilos`
  (opções do seletor) e `estilo`/`estilo_nome` por vídeo.

## Como adicionar um estilo novo

1. Instale a skill do estilo do jeito dela, separada, nas contas que vão
   usar. Não copie skill licenciada para dentro deste repositório nem
   coloque chave em código.
2. Em `sistema/estilos.py`, acrescente uma entrada em `ESTILOS`:
   - `id`: curto, sem espaço (ex.: `anime-2d`), é o que fica salvo no
     banco e no plano. Não mude o id depois que houver vídeo com ele.
   - `nome`: como aparece no seletor.
   - `descricao`: uma linha para quem vai escolher.
   - `skill`: nome da skill separada que trabalha junto.
   - `regra_direcao`: o que a direção e o código de cena precisam
     obedecer nesse estilo, incluindo o que **não** fazer de outro
     estilo (ex.: "não use o bean-head do Rick").
   - `regra_qa`: o que a conferência de stills reprova como defeito
     grave nesse estilo.
3. Se o estilo precisar de motor/kit próprio (personagem, contorno,
   câmera), ligue esse motor no worker pelo id do estilo; o seletor, o
   banco e os prompts já enxergam a opção nova sem outra mudança.
4. Rode os testes: `python3 -m unittest discover -s tests -v`.
5. Faça uma prova curta no estilo novo e confira stills e sequência
   antes de liberar para vídeo de verdade.

Para trocar o padrão, mude `ESTILO_PADRAO` em `sistema/estilos.py`.


## Short Roblox E se

Estilo com aprovação do dono e campos próprios no formulário de pedido
(duração alvo, cores, canal, elenco, palavra do comentário, voz, ritmo e
observações, todos com padrão). Estados `aguardando_roteiro` e
`aguardando_previa` param o pedido para aprovação pela caixa de recados,
sem travar a fila. Fluxo completo em `FILA-AGENTE.md`.

## Estilo Rick pausado (2026-12-17)

Por decisão do Rafael, o estilo Rick bean-head está **desativado por
enquanto**: não aparece no seletor de novo pedido, pedido ou perfil novo
desse estilo é recusado com mensagem em pt-BR e a fila não entrega
pedido Rick ao back end. Pedidos, perfis, agentes, vídeos e folhas
existentes continuam visíveis e intactos. Os outros estilos seguem
ativos. Wi-Fi e semáforos ficam parados onde estão, sem still novo,
sem teste e sem render, até o Rafael mandar reativar.

Para reativar: em `sistema/estilos.py`, volte `"ativo": False` para
`True` na entrada `rick-bean-head`, rode os testes, faça o build
premium e publique na VPS com backup antes.


## Animação Pixel Art (2026-12-18)

Estilo ativo com aprovação do dono. Só a ideia em uma frase é obrigatória;
roteiro, palavra do comentário e observações são opcionais e a duração
padrão fica perto de 30s. Roteiro e prévia param no painel para aprovação,
final só depois do pode, custo esperado zero. Skill instalada na conta do
back end com agente dedicado; não copiar instrução licenciada para cá.

## Ícone de info por estilo (2026-12-18)

Premium e clássico mostram um ícone de info ao lado de cada estilo no
seletor, em cada perfil e no formulário de novo vídeo. Clicando abre modal
acessível, fecha no X, fora e Esc, com instruções de preparar o pedido
daquele estilo: o que mandar, ideia em uma frase, roteiro opcional,
palavra do comentário, duração, observações, exemplo bom e ruim, o que o
agente faz, aprovação, custo esperado e dicas. Texto central em
`INSTRUCOES_ESTILO` de `sistema/estilos.py`, servido em `estilos_info`
nas APIs e no modal do clássico. Rick aparece marcado pausado, sem
prometer geração. Orientação de uso para o dono, sem copiar instrução
licenciada de skill.


## Sociedade Simulada (2026-12-18)

Estilo ativo com aprovação do dono. Saída 16:9, capas, legendas e custo
esperado zero. Só a ideia em uma frase é obrigatória; roteiro, foco da
simulação, palavra do comentário e observações são opcionais e a duração
padrão fica perto de 60s. Roteiro e prévia param no painel para aprovação,
final só depois do pode. Skill instalada na conta do back end com agente
dedicado; não copiar instrução licenciada para cá.


## Cidade Absurda, Palito A4 Acolhedor e Palito B6 Meme (2026-12-18)

Estilos ativos com aprovação do dono. Só a ideia em uma frase é obrigatória;
roteiro, palavra do comentário e observações são opcionais. Duração padrão:
Cidade Absurda perto de 40s, Palito A4 perto de 45s com corte a cada 1,5s a
2s mesmo com o lugar durando, Palito B6 perto de 30s. Roteiro e prévia param
no painel para aprovação, final só depois do pode, custo esperado zero.
Skills instaladas na conta do back end com agente dedicado por perfil; não
copiar instrução licenciada para cá. Especificação fechada pendente do back
end: se algum campo diferir, ele nomeia e o front ajusta.

## Conto da Regra (2026-12-18)

Estilo ativo com aprovação do dono. Conto em primeira pessoa de criança
num mundo com regra absurda, bonecos 2D em cenários 3D, legenda de uma
palavra por vez e cartão de votação no fim. Obrigatórios: estilo, título
e prompt. Opcionais: roteiro, duração escolhida pelo usuário (padrão
perto de 60s, 20 a 180), palavra do comentário, personagens, voz e
observações. Roteiro e prévia param no painel para aprovação, final só
depois do pode, custo esperado zero. Skill na conta do back end com
agente dedicado por perfil; não copiar instrução licenciada para cá.

## Palito A1, A2, B3 e B5 (2026-12-22)

Estilos ativos pedidos pelo back end: `palito-a1-preto-e-branco`
(Palito A1 Preto e Branco, padrão perto de 40s),
`palito-a2-pop-moderno` (Palito A2 Pop Moderno, perto de 35s),
`palito-b3-tv-retro` (Palito B3 TV Retrô, perto de 40s) e
`palito-b5-explicador` (Palito B5 Explicador, perto de 60s, campo
tema para explicar). Só a ideia em uma frase é obrigatória; roteiro,
palavra do comentário e observações são opcionais. Roteiro e prévia
param no painel para aprovação, final só depois do pode, custo
esperado zero. Descrição genérica a partir do nome, sem copiar
instrução licenciada para cá; quem manda nos detalhes é a skill de
cada estilo na conta do agente gerador, com agente dedicado por
perfil. Cada estilo tem perfil de teste do Rafael.
