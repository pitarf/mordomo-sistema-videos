# Parte 2 do sistema — Editor em lote (módulo separado, local, sem deploy)

Correção do Rafael em 2026-12-16: a parte 2 **não tem nada a ver com
os vídeos gerados** pelo gerador cartoon. É funcionalidade separada e
independente: área própria no painel (**Editor em lote**, rota
`/editor-lote`), fluxo próprio, sem leva, sem prompt, sem geração.
O @ e a descrição que ele pediu vivem dentro dessa parte 2. O gerador
foi desacoplado: sem campo de @/marca nas levas, sem descrição nos
vídeos gerados, sem entrada em massa de ideias.

Referência: carrosséis da Fábrica de Reels (edição em massa, promessa
de 50 vídeos prontos em 15 minutos segundo a bio pública), o exemplo
do Rafael (@ no vídeo e descrição tipo transcrição) e os prints do
carrossel que ele mandou em 2026-12-16 21:37. Entendimento confirmado
por ele: **o Matheus sobe um vídeo pelo sistema e o sistema monta o
novo canvas em volta dele** — canvas vertical claro, foto redonda +
nome + selo azul + @ no topo, headline abaixo do perfil, vídeo no
meio já sem bordas pretas/brancas e rodapé "link na bio!" sobre a
parte baixa do vídeo.

**Nada baixa vídeo de terceiros.** Esclarecimento do Rafael em
2026-12-16 21:59: são páginas dele mesmo, repostando vídeos próprios
em outros canais dele. A entrada é por upload dos arquivos dele ou
pela exportação oficial (ZIP) que ele fornecer, sem scraping e sem
download de perfil. As variações são legítimas por canal de destino
(canvas, @, cor de borda, legenda, logo e descrição diferentes),
com metadados dos arquivos dele limpos. Sem microcorte/alteração
imperceptível para mascarar duplicidade e sem promessa de alcance.

## Fluxo

1. **Upload, seleção e abas**: arrastar vários vídeos (até 50,
   mp4/mov/mkv/webm) ou enviar a exportação oficial dele em ZIP
   (vídeos + .txt/.srt de transcrição de mesmo nome). Grade com
   prévia de cada vídeo, checkbox por item e **Selecionar todos /
   nenhum**; só os marcados entram no lote. Painel com abas **Bordas / Título / Inferior /
   Overlay / Legendas / Extras**, com preview 9:16 em tempo real ao
   lado (arrastar o vídeo no preview = posição, scroll = zoom).
   - **Bordas**: zoom e posição horizontal/vertical com sliders,
     detectar/remover bordas em todos, fundo do canvas (cor,
     imagem enviada, desfocado ou preencher) e cores.
   - **Título**: liga/desliga, headlines 1 linha por vídeo, fonte,
     tamanho, posição X/Y com presets Topo/Topo Alto/Centro/Rodapé,
     contorno e fundo do texto.
   - **Inferior**: texto padrão em todos, tamanho, cor, posição X/Y
     (0 = automático sobre o vídeo) com os mesmos presets, contorno
     e fundo.
   - **Overlay (Criador de Overlay)**: foto redonda, nome, @, cores
     do nome e do @, alinhamento, fonte, selo azul, imagem de fundo,
     **@ arrastável no preview** (posição % salva na config e no
     preset), **logo própria** com tamanho/posição e **até 7
     pré-definições salvas** no banco (salvar/aplicar/apagar).
   - **Legendas**: headline queimada como legenda e **transcrições
     fornecidas por ele** (1 bloco por vídeo, separados por `---`,
     ou .txt/.srt da exportação) alimentando a descrição.
   - **Extras**: **canais de destino** (1 por linha:
     `Nome | @arroba | #cor-fundo | rodapé | nome do perfil`),
     variações opcionais de arquivo (velocidade/espelhar, desligadas
     por padrão) e limpador de metadados independente.
2. **Detecção de bordas**: cropdetect em 3 pontos do vídeo, normal
   (borda preta) e invertido (borda branca), mediana entre amostras,
   salvaguarda contra cena escura/clara. A página do lote mostra a
   prévia "antes" com o retângulo vermelho do corte e o campo de
   ajuste manual simples `x,y,largura,altura` por vídeo.
3. **Processar todos (N vídeos)**: ffmpeg local, um por vez, em
   thread própria. Canvas 1080x1920 (9:16) montado em volta do vídeo
   enviado: perfil no topo, headline abaixo, vídeo sem bordas
   encaixado na largura com zoom/posição, rodapé sobre a parte baixa
   do vídeo e @ marca d'água opcional. Um item falhar não derruba o
   lote. A página mostra o contador **"N vídeos · M prontos"** e o
   botão **Limpar fila** (apaga o lote e os arquivos dele).
4. **Entrega por canal**: cada vídeo gera uma variante por canal de
   destino (canvas/cor de borda, @, nome, rodapé e descrição do
   canal, contraste de texto automático em fundo escuro). Grade
   antes/depois, download por variante, **descrição pronta para
   copiar por vídeo/canal** (título + transcrição fornecida, chamada,
   segue o @ do canal, palavras-chave e hashtags, determinística,
   custo zero) e **ZIP final agrupado por canal**.

## Repost nos canais dele, sem promessa falsa

A variação é editorial e legítima: identidade visual e descrição de
cada canal dele. Velocidade/espelhar são transformações opcionais
no arquivo dele e limpar metadados é higiene do arquivo. Não há
garantia de alcance nem de detecção de nenhuma plataforma; o
sistema não promete isso, e não mascara vídeo de terceiros.

## Prova

- `prova-parte2-repost.jpg` + `prova-parte2-repost.mp4`: prova do
  repost nos canais dele, antes + canal claro (@meucanal, borda
  branca, "link na bio!") + canal escuro (@meusegundo, borda
  #111827, "segue lá também"), logo própria e @ na posição
  arrastada, frames conferidos em resolução cheia. A conferência
  pegou headline cortada e texto preto no fundo escuro; corrigidos
  quebra de linha, selo e contraste automático antes de entregar.
  Pasta `prova-repost/` com originais, variantes e descrições.
- `prova-parte2-canvas.jpg` + `prova-parte2-canvas.mp4`: prova do
  refinamento dos prints, 3 vídeos sintéticos com bordas (preta,
  branca lateral, branca) virando o canvas novo: perfil com foto
  redonda, nome, selo e @ no topo, headline abaixo, vídeo sem
  bordas no meio, @ marca d'água e "link na bio!" sobre o vídeo.
  Frames conferidos visualmente em resolução cheia.
- `prova-parte2-lote.jpg` / `prova-parte2-lote.mp4`: prova anterior.
- Pastas `prova-canvas/` e `prova-lote/` com originais e editados.

## Testes

- `tests/test_lote.py`: 13 testes (borda preta/branca/sem borda,
  crop manual, processamento completo, fundos, descrição/config,
  canvas novo com pixel conferido, abas/presets até 7, fluxo painel
  upload→detecção→processamento→ZIP, multipart, canais de destino
  parse/config/contraste, descrição com transcrição por canal,
  variante por canal com logo/@/metadados limpos e seleção na grade
  + exportação ZIP oficial com .srt).

## Limites honestos

- Processamento sequencial local: 50 vídeos longos levam o tempo do
  ffmpeg da máquina; não é render paralelo nem GPU.
- Detecção de bordas pode errar em vídeo com cena muito escura/clara
  nas bordas ou borda de outra cor; por isso existe o ajuste manual
  e a prévia do corte antes de processar.
- Headline quebra em até 3 linhas; texto muito longo é cortado.
- Descrição é determinística (sem IA): usa título + transcrição que
  ele fornecer. Transcrever o áudio automaticamente não existe
  ainda; se quiser, é etapa nova com custo.
- Importação por link de perfil não existe: só upload ou exportação
  oficial em ZIP fornecida por ele, por desenho.
- Foto de perfil é a mesma para todos os canais do lote; logo idem.
  Trocar foto/logo por canal é evolução possível.
- Upload guarda os arquivos em `dados/lotes/<id>/`; sem limpeza
  automática de lotes antigos ainda.
- Tudo local. Deploy na VPS é passo separado, com backup, quando
  Rafael mandar.

## Arquivos

- Novo: `sistema/lote.py`, `tests/test_lote.py`,
  `prova-parte2-canvas.jpg`, `prova-parte2-canvas.mp4`, `prova-canvas/`,
  `prova-parte2-lote.jpg`, `prova-parte2-lote.mp4`, `prova-lote/`.
- `sistema/db.py`: tabelas `lotes`, `lote_itens` e `overlay_presets`
  (até 7), independentes de levas/vídeos do gerador; `apagar_lote`
  para o limpar fila.
- `sistema/web.py`: área `/editor-lote` com abas Bordas/Título/
  Inferior/Overlay/Legendas/Extras, preview 9:16, presets de overlay,
  contador "N vídeos · M prontos", limpar fila, processar todos,
  ZIP e arquivos; parser multipart stdlib. `static/app.js`/`style.css`:
  abas, preview ao vivo, arrastar/zoom e presets.
- `sistema/worker.py`: gerador sem `_finalizar_parte2` (não queima @
  nem gera descrição nos vídeos gerados).
- `sistema/parte2.py`: continua como biblioteca do @/descrição usada
  pelo editor em lote.

## Importação dos canais dele (caminho oficial, 2026-12-16)

Rafael quer facilitar: os vídeos dos canais dele já subirem para o
sistema. Preparado local, sem deploy e sem gasto, só pelo caminho
oficial, sem scraping, sem download de terceiros e sem pedir senha
do Instagram:

1. **Exportação oficial em ZIP** (já suportada): a tela do editor em
   lote ganhou o passo a passo dentro dela. No app: perfil → menu →
   Central de Contas (ou Conta Meta) → Suas informações e permissões →
   Exportar suas informações → Criar exportação → perfil do canal →
   Exportar para o dispositivo → mídia/período/qualidade → Iniciar
   exportação. Baixar o ZIP em Downloads disponíveis (4 dias para
   baixar; a Meta pode levar até 30 dias para liberar) e enviar no
   campo de exportação do lote.
2. **Conexão oficial Meta/Instagram** (`/editor-lote/instagram`,
   `sistema/instagram_import.py`): Instagram API with Instagram Login,
   conta profissional (Business/Creator), permissão
   `instagram_business_basic`. Rafael gera o token de longa duração
   (60 dias) no painel do app dele em developers.facebook.com
   (app Business + produto Instagram → API setup with Instagram login
   → adicionar a conta do canal → Generate token) e cola no painel.
   Para canal dele, acesso padrão basta, sem revisão do app. O token
   fica em `dados/instagram.json` com permissão 0600, nunca é exibido,
   vai só no header Authorization para graph.instagram.com e erro da
   Meta é traduzido sem vazar o token. Conectado, o sistema lista os
   vídeos do próprio canal em grade com capa, data e legenda,
   selecionar todos/nenhum, e importa os escolhidos direto para um
   novo lote (headline e descrição a partir da legenda do post),
   baixando só o `media_url` que a API devolve e só de host da Meta.

Limites honestos: sem token oficial, só upload/exportação ZIP. Conta
pessoal não é lida pela API. Vídeo com áudio licenciado pode vir sem
`media_url` e fica fora da grade. Token expira em 60 dias e precisa
ser gerado de novo e colado. Um canal conectado por vez. Nada foi
testado contra a Meta de verdade (testes mock em
`tests/test_instagram_import.py`, 3 testes); a prova real depende do
Rafael gerar e colar o token do canal dele.
