# Regras de direção do sistema de vídeos

Documento exaustivo pedido por Rafael em 2026-12-16: tudo que foi
corrigido no decorrer dos vídeos gerados no chat (prova curta, réplicas
do astronauta e do Oeste, leva 01 dinossauros / 02 segunda Lua / 03
vulcões V1-V7, prova cinematográfica, gravidade v1/v2, oceanos e futuro
incoerentes) mais a skill cartoon-audio-short, codificado no sistema.
Nada aqui é texto solto: cada regra diz onde é aplicada e conferida.
Legenda de aplicação: **P** = prompt da IA diretora (`sistema/diretor.py`
REGRAS_VISUAIS/API_KIT/dirigir/gerar_codigo), **Q** = QA visual da IA
(`conferir_stills`, reprova e corrige), **V** = validação dura em código
(`sistema/regras.py`, `_validar_codigo`, QA final do worker),
**K** = kit/motor (`motor/kit.js`, `motor/diretor-engine.js`,
`motor/characters.js`), **W** = worker/painel (`sistema/worker.py`,
`sistema/audio.py`, `sistema/narracao.py`).

## Formato e história
- Short vertical 9:16, 720x1280, 30fps, ~55-65s no padrão; duração perto
  do pedido (30/45/60/90), desvio grande reprova. [P,V,W]
- Curiosidade como historinha: gancho absurdo nos primeiros 3s (frame 0
  já é a imagem do gancho), cenário em 1-2 frases, escalada 2-4 beats
  com dúvida/zombaria e piada de exagero, pivô perto de 75%, virada e
  frase final curta e irônica. [P]
- Roteiro ~3,25 palavras/s do alvo (200-230 palavras em 60s), frases
  curtas de 8-15 palavras, números por extenso, nunca descrever o que o
  espectador já vê, sem colchetes no texto falado. [P,W]
- Tudo em pt-BR: narração, legenda, placa, documento, celular. [P,Q]
- História nova começa do próprio cenário/elenco, sem reaproveitar
  elementos do vídeo anterior. [P]

## Entrada do usuário
- Obrigatório só a ideia; campo vazio é liberdade da IA, campo
  preenchido vira regra dura (inclusive "não pode faltar"/"evitar",
  conferidos na direção, no código e no QA). [P,Q]
- Roteiro em três jeitos: sem roteiro (IA escreve), texto corrido (IA
  quebra em frases e inventa a cena de cada uma), marcações [entre
  colchetes] como instrução visual daquele trecho, nunca faladas. [P]
- Roteiro enviado: preservar ideias e ordem, expandir se curto para a
  duração, enxugar se longo. [P]
- Uma pasta por leva, nome aleatório renomeável; biblioteca global entre
  levas; fila um por vez com status por etapa; reprocessar preservando
  versão anterior; edição por trecho com prompt, antes/depois e versão
  anterior preservada; download individual e ZIP da leva. [W]

## Personagem
- Cabeça branca oval enorme (40-45% da altura), contorno preto grosso,
  rosto mínimo, olhos pequenos afastados, sobrancelha grossa, boca
  pequena, sem nariz, sem orelha, sem massa de cabelo colorido;
  chapéu/cabelo só peça no topo sem cortar o rosto. Nada de chibi de
  olhos grandes. [K,P,Q]
- Tronco pequeno em feijão com figurino detalhado (armadura com brilho
  e articulação desenhada é o nível), figurino consistente o vídeo
  inteiro; trocar de roupa entre beats é defeito grave, validado no
  código gerado. Figurante nunca copia o principal. [P,Q,V,K]
- Braços/pernas pretos finos e longos como linhas contínuas que dobram
  suavemente, sem articulação marcada, sem cotovelo/joelho pontudo, sem
  braço virado, dobra no sentido certo; mãos/pés elipses pretas. [K,P,Q]
- Anatomia/proporção certas em todo frame; personagem grande e
  presente, nunca cortado sem intenção, nunca fundido com objeto atrás,
  nunca tampado por objeto herói (xícara tampando o rosto, gravidade
  v2). [P,Q]
- Idle vivo: respiração, piscada natural, cabeça reagindo, boca falando,
  billboard suave para a câmera, sombra de contato. [K]
- Limite conhecido: personagem plano 2D multivista, sem giro corporal
  real; rotação Y limitada para não virar linha de perfil. [K,P]

## Expressão
- Atuação por beat, nunca carimbo: biblioteca ampla variando
  sobrancelha, pálpebra, olhar, boca, piscada; suor só ocasional ligado
  à frase; olhar aponta para o objeto; mesma expressão nunca em beats
  vizinhos nem mais de 2x no vídeo (validado); folha de stills prova a
  variedade no conjunto. [P,Q,V,K]
- Expressão extrema desenhada quando pede (olho > <, dente cerrado, mão
  na cabeça, marcas de dor); boca invertida é defeito. [P,Q,K]

## Bicho
- Animal sempre 2D cartoon detalhado (gato laranja, contorno grosso,
  listras, olho grande, barriga branca); dinossauro e qualquer animal
  também 2D, nunca modelo 3D low-poly facetado. [K,P,Q,V]
- Integrado com sombra de contato, luz da cena e idle (bob, cauda, asa). [K]
- Objeto pode virar personagem 2D com rosto e bracinhos quando a
  história pede (cápsula no spa de ácido). [P]

## Objeto e cenário
- Mesa é mesa, carro é carro, árvore é árvore: asset pronto e acabado
  ou desenho 2D detalhado; nunca primitivas visíveis juntadas
  (esfera+cubo+cone) sugerindo objeto; forma geométrica só quando o
  objeto real tem aquela forma e mesmo assim acabado (cone de trânsito
  completo com base e faixa refletiva; esfera só bola, cubo só caixa,
  cilindro só lata). Primitiva do kit é só material de construção de
  peça acabada. [K,P,Q]
- Nunca objeto solto aleatório sem relação com a frase (relógio, livro,
  chave, globo genéricos: defeito clássico dos vídeos incoerentes).
  Objeto que a narração nomeia presente, grande e legível. [P,Q]
- Objeto herói gigante em primeiro plano com perspectiva quando a frase
  pede, sem tampar o rosto; veículo em escala que não esmaga o boneco;
  objeto grande por natureza (onda, prédio, vulcão) no fundo com o
  boneco reagindo na frente. [P,Q]
- Placa/documento/mapa com arte completa e texto legível em pt-BR
  contando a piada (carimbo, preço riscado, "você está aqui"), texto
  inteiro dentro do quadro, nunca cortado, nunca espelhado, nunca
  escondido atrás de outro objeto; objeto e placa são parte da piada,
  não enfeite. Mensagem dentro da tela do celular, sem vazar. [K,P,Q]
- Cenário detalhado em camadas com profundidade até o horizonte, fundo
  nunca ilustração chapada, nunca limpo demais (fio, detrito, cinza,
  poça); casa com janela/porta de verdade, nunca placa preta; veículo
  com roda/vidro/farol/lataria; vulcão com encosta irregular, rocha e
  rio de lava, nunca cone liso; Lua com cratera; Terra com continente
  e nuvem parcial sem cobrir de branco. [K,P,Q]
- Textura pintada e contorno de tinta nas peças 3D; grade/vinheta
  consistentes; profundidade de campo seletiva em close sem tampar
  ação/legenda. [K]
- Licença registrada por objeto no plano; peça própria do kit é a
  licença atual. Asset externo futuro só com licença clara e crédito
  gerado para a descrição (CC-BY obriga, CC0 não). [V,P]

## Espaço e enquadramento
- Lógica espacial declarada: dentro/fora, frente/fundo, oclusão; nenhum
  corpo atravessa parede, janela, chão ou outro corpo; Lua nunca dentro
  da casa; janela é abertura que oclui, céu/Lua fora e longe com
  parallax menor. [P,Q]
- Pé plantado com chão de verdade e sola no piso, sombra de contato
  coerente; erro do pier (boneco sobre a água, deck desconectado, vazio
  sob calçadão) proibido. [P,Q,K]
- Escala coerente; contato mão-objeto real (segurar, entregar, empurrar,
  usar, filmar, scanner lendo bilhete), nunca só apontar de perto;
  objeto na altura da mão. [P,Q]
- Nada cortado na borda sem intenção (texto, personagem, objeto, gato,
  despertador, placa); nada flutuando (planta em floreira/vaso);
  regador reconhecível como regador, não balde; helicóptero nivelado,
  um rotor, sem placa solta. [P,Q]
- Armadilhas do quadro vertical: objeto tampando rosto, câmera dentro
  de parede/móvel/arbusto, herói atrás de poste/pilar, primeiro plano a
  menos de 2 unidades tampando ação, grade atravessando rosto, ação
  pequena no fundo; encenar em profundidade. Limites numéricos de
  câmera/escala/posição no prompt do código. [P,Q]

## Direção, câmera, transição, dinamismo
- Imaginação a partir de prompt curto: inventar momento visual, objeto
  herói, trajetória, efeito, reação, enquadramento; literal/template
  não basta. Cada cena montada: objeto entra, faz algo, sai; ação e
  expressão ligadas à frase falada naquele beat. [P,Q]
- Nada de poucos cenários reciclados trocando adereço; cenário muda
  quando a história muda de lugar, mesmo ambiente reaproveitado só no
  mesmo lugar. [P,Q]
- Composição nova a cada ~2s, câmera em movimento quase contínuo
  (creep/smootherstep/roll com critério no motor, cameraFim diferente),
  poucos cortes secos; variação extrema de escala: macro, plano aberto
  baixo, close no rosto, órbita, revelação subindo, primeiro plano
  desfocado. Beat longo demais sem composição nova reprova. [K,P,V]
- Transições dirigidas variadas, nunca repetidas em sequência
  (validado): zoom no olho saindo em outra cena, papel em close jogado
  revelando cena, atravessar porta/janela/objeto, objeto gigante
  tampando e saindo, chicote seguindo objeto, mergulho céu-chão e
  inverso, giro ao redor do boneco; folha de sequência confere. [K,P,Q,V]
- Trajetória visível quando a frase pede (bala em câmera lenta seguida
  pela câmera, revólver de verdade no coldre, faíscas no saque). [P]
- Movimento vivo: nada congelado 4+ frames; antecipação -> impacto ->
  acomodação (kit.antecipa/impacto/mola), movimento secundário
  (poeira/folhas/fagulhas, chuva, água, fogueira, pano), reação na
  palavra que provoca; movimento linear é robô, proibido. [K,P]

## Luz, material, atmosfera
- Luz com direção, sombra suave (shadow map 2048, normalBias), rim/
  contraluz integrando o 2D, céu de verdade por clima, névoa com
  profundidade quando pede, sem estouro de branco nem cena escura
  ilegível. [K,P,Q]
- Limite conhecido: sem luz global/PBR cinematográfico de Blender nem
  volumetria real no motor atual; prova Eevee existiu e não foi
  aprovada como motor principal. [K]

## Áudio e legenda
- Narração Piper pt-BR local gratuita, velocidade ajustada à duração
  alvo; sem ElevenLabs até liberação; voz robótica é limite nomeado. [W]
- Música e efeitos sintetizados por evento (whoosh, impacto, splash,
  rumble, ting, sting na virada com música parando e drone), mix
  travado a 50% do nível da voz (-6 dB RMS gated), picos de SFX até
  0,7x o pico da voz, um ganho linear + limitador, loudness consistente
  medida e registrada no plano/QA. [W,V]
- Legenda palavra por palavra grande, dentro da tela, sincronizada,
  sem cobrir rosto/objeto; ação principal fora do terço inferior. [K,P,Q]

## Defeitos de render proibidos (todos já vistos)
Distorção progressiva de cabeça/membro, sombra pontilhada, cunha escura
desenhada, z-fighting de planos sobrepostos, sombra dupla desenhada,
casa placa preta, objeto cortado na borda, planta flutuando, legenda
vazando/tampando, mensagem vazando do celular, texto cortado/espelhado,
cabeça fundida com objeto, figurante cortado ou copiando o principal,
objeto importante fora de quadro, placa escondida, vazio sob deck,
nuvem pesada tampando cena, terminal/banheiro estourando branco, poça
como mancha, frames pretos, congelamento. [P,Q,V,K]

## QA e processo
- Stills por beat em resolução cheia + folha de sequência (início/fim de
  cada beat) conferidos pela IA com visão contra cada frase ANTES do
  render completo; grave reprova e corrige cirurgicamente só os beats
  apontados, até o limite de rodadas; falso positivo proibido: se a
  análise mostra incoerência, corrige, nunca passa como certo. [Q,W]
- QA final antes de pronto: plano válido, arquivo íntegro, frame
  congelado, tela preta, loudness e níveis de áudio medidos. [V,W]
- Código da IA só no Chromium isolado da Modal, sem rede/import/eval/
  storage, determinístico (sem Math.random/setTimeout/Date.now). [V,W]
- REPROVAÇÃO É ORDEM DE CORREÇÃO, nunca resultado final (ordem do
  Rafael em 2026-12-16): beat reprovado ou quebrado é refeito pelo
  próprio sistema até entregar o vídeo coerente; beat aprovado fica
  travado, só o reprovado muda; rodadas de correção dentro do teto e,
  se o teto apertar, simplificar a cena em vez de desistir. Beat
  quebrado regenera só aquele beat com peças garantidas; se quebrar de
  novo, entra a cena de reserva do motor (ambiente + objeto herói +
  boneco interagindo, só kit/assets testados). Placa "CENA QUEBRADA"
  no vídeo/painel como resultado é proibida. Job só falha por causa
  externa real (GPU fora, chave inválida, teto estourado), com o que já
  foi gerado preservado e motivo claro. [W,V]
- Biblioteca de assets 3D prontos em `motor/assets/` (38 modelos,
  catálogo com licença/origem/escala em `catalogo.json`, folha de
  conferência `folha-assets.jpg` lida antes de entrar): mesa é mesa,
  carro é carro, árvore é árvore. CC0 preferencial; CC-BY só com
  crédito automático gerado no plano (`creditos_assets`). Asset torto,
  distorcido ou sem textura não entra (tanque, trator, arbusto e
  regador foram descartados na conferência). `kit.asset(nome, tamanho?)`
  clona normalizado pela maior dimensão, origem no chão. Para adicionar
  asset novo: conferir licença na fonte, copiar GLB/glTF leve para
  `motor/assets/`, registrar no catálogo, gerar/ler still de
  conferência e só então liberar o nome para a IA diretora. [W,V]
- Render na GPU T4 temporária; se cair para software, aborta. Tetos:
  IA US$ 0,50/vídeo, GPU crédito abaixo de US$ 1/vídeo, bolso US$ 0;
  custo por vídeo separado IA/GPU/bolso, estimado antes e real depois.
  Versões anteriores preservadas; backup e rollback na VPS. [W,V]
- Entrega nomeia limites honestos com cena e o que falta; usuário julga
  gosto/direção, não caça defeito básico. [W]

## Não incorporado ainda (explícito)
- Prévia aprovável de roteiro/cenas antes de gerar e campos extras da
  entrada (referência visual, áudio próprio, personagem salvo, formato
  horizontal): painel atual cobre ideia/roteiro/duração/título/
  personagens/cenário/tom/legenda/não-pode-faltar/evitar.
- Voz melhor que Piper, nível cinematográfico Blender, compra de
  asset/modelo pago: decisões pendentes do Rafael, nada gasto sem
  aprovação.
- Edição por trecho ainda re-renderiza o vídeo inteiro e não passa pela
  conferência visual de stills; render só do trecho é evolução.

## Detalhes finos minerados das análises (prova, astronauta, Oeste, leva V1-V7, cinematográfico)
- Personagem: figurino com lapela/botão/cinto/bolso/crachá, brilho diagonal e sombra cel; boné raso com aba para o olhar; multivista frente/três-quartos/perfil/costas sem deformar cabeça (forma quase constante no perfil) nem tronco (centros a no máximo 10px); IK de braço escolhendo cotovelo para baixo/fora, nunca virado nem espantalho; contorno claro fino nos membros em fundo escuro sem virar listra; bob zero parado com pé plantado; quem dorme só cabeça fora do saco; atuação contínua com respiração, piscada por personagem, olhar derivando, micro-gesto e boca nas janelas de fala; coadjuvante reage; interpolação Hermite sem para-e-anda; andar com fase pela distância real, sem deslize; cabeça lidera a virada; flutuar com braço alcançando e perna chutando. [K,P,Q]
- Expressão: rosto parametrizado contínuo, não string fixa; carimbo olho amarelo+dente+suor só 1x no pico; suor no máximo 2 beats e ligado à causa, frio é tremor/bochecha rosada; transição suave 0,42-0,55s, suor/anel saem rápido; piscada também em olho arregalado; olhar muda no meio do beat para o objeto; folha de rostos pelo mesmo código lida em resolução cheia (pegou boca invertida). [K,P,Q,V]
- Bicho: desenho detalhado por espécie com gradiente, mancha, escama, olho expressivo; animação por beat (andar com peso, rugir com boca/língua/dente, mastigar, cauda, piscada); multivista sem deformar; gato/gaivota/cavalo com detalhe e sombra acompanhando; escala real normalizada pelo boneco; miniatura sobre a superfície do globo, nunca dentro. [K,P,Q]
- Objeto/cenário: prop ancorado na mão exata e orientado ao alvo, legível também em miniatura; fenda/fechadura na altura da cintura; asset com eixo/escala conferidos, candidato com rig que distorce é descartado; modelo repetido mitigado por variação; fundo pintado com perspectiva atmosférica (longe mais claro/azulado, névoa de horizonte, grão); dressing fora do centro sem anacronismo; vulcão terreno com ravinas/cratera/lago/rios seguindo a encosta, neve em manchas irregulares nunca faixa reta; árvore/milho/casa/carro/avião/termômetro/mercado acabados peça a peça; primeiro plano desfocado nunca tampa ação/legenda/placa. [K,P,Q]
- Espaço: profundidade/oclusão/contato declarados por elemento; janela com abertura real, céu fora longe com parallax menor e luar entrando no piso; sola alinhada ao chão e sombra sobre o piso, nunca enterrada; deck contínuo com pilares na água e grade atrás dos bonecos; cerca entre pessoas e bicho do lado certo; mirante fora do recinto; separação de profundidade entre personagens para cabeça não fundir; seta de força ancorada na origem. [P,Q,K]
- Direção: FOV variando de verdade e cortando seco entre beats, roll/sway, câmera fechada e baixa sem chão vazio; trajetória de bala como sequência dirigida com fundo desfocado; efeito de saque com chama 2D atrás do corpo; escala muda por beat sem repetir enquadramento vizinho; transição 0,28s fim+início ou assentando em 0,58s, legenda legível por cima, stills de transição conferidos. [K,P,Q]
- Legenda/texto: 1-2 palavras a 65-72% da altura, largura máxima com margem segura, grupo longo quebrado, desenhada nítida depois de transição/DOF; texto de cenário inteiro com margem, placa cortada é pior que placa nenhuma; placa/documento/mapa com arte completa, piada em pt-BR, carimbo sem cobrir texto, fonte encolhe para nunca cortar. [K,P,Q]
- Luz/material: quente/frio, HDRI/PBR, bloom contido sem estourar rosto, grade por mood interpolada, rim separando 2D do fundo sem halo, boneco tingido pela luz do mood, sombra projetada com silhueta do desenho na direção da luz + oclusão de contato, cel com volume; tint de modelo sem escurecer até preto, casa matte com janela acesa; água com espuma/reflexo sem faixa branca, poça escura refletiva; Lua/Terra com textura, terminador e nuvem parcial; névoa com profundidade sem lavar o fundo. [K,P,Q]
- Render: z-fighting é plano sobreposto na mesma altura, não shadow acne; shadow map 2048 com normalBias; cunha é sombra desenhada opaca, usar alpha suave ancorado nos pés; distorção progressiva é rotação acumulada por frame, corrigir restaurando pose antes do update, nunca trocar modelo sem corrigir a causa; helicóptero nivelado com rotor como malha separada e nada solto; eixo do modelo conferido; NaN de normal degenerada gera frame preto; captura com gl.finish; render nativo 720p sem upscale borrado; partícula redonda/cristal, nunca quadrada; comentário nunca engole código. [K,P,Q,V]
- Processo/custo: plano de cenas antes de renderizar; roteiro na íntegra quando enviado; determinístico como função de t; stills antes do render final em várias rodadas; varredura do vídeo inteiro em sequência e tiras densas em resolução cheia; comparação referência x versão e anterior x nova nos mesmos tempos; contact sheet relida depois do render; detector de frame preto/luminância; validação em código do que é contável; ffprobe e volume conferidos; versão anterior preservada; defeito descarta a passada e corrige na causa; trava anti-software com GPU real no log; custo por vídeo e por rodada incluindo stills e passadas descartadas; nenhum frame/áudio/arte da referência no vídeo final; licença conferida e crédito registrado. [W,Q,V]

## Ritmo e acabamento (2026-12-17, útil de cada skill sem copiar licenciado)
- Regra do Rafael em 2026-12-17 13:29: cena muda a cada 1,5s a 2s,
  no máximo 2s por cena, corte ou enquadramento novo mesmo dentro
  do beat (aberto, close na mão no objeto, reação, insert, outro
  ângulo); movimento de câmera sozinho não conta. Cerca de 30s com
  15 a 20 shots, 60s com 30 a 40. QA mede maior tempo sem corte,
  número de shots e duração; shot acima de 2s reprova. Ritmo de
  interação: ação, corte, reação, corte, consequência.
- Ritmo de corte no motor: plano novo a cada ~0,85s dentro do beat
  (médio, close de rosto, objeto, reação, médio invertido), com punch
  de entrada; cena declara `focoRosto`/`focoObjeto`. Nada de beat
  inteiro num enquadramento só. [K,P]
- Rosto é a piada: `expressao` aceita lista e troca a cada plano com
  pop de squash; reação na palavra forte. [K,P,Q]
- Visual pintado quente da prova 2.5D no grade do motor: saturação/
  contraste suaves, véu de luz, brilho contido, névoa perto em camadas,
  desfoque de profundidade nas bordas com centro nítido e contorno de
  tinta marrom mais presente, sem apagar ação nem legenda. [K]
- Legenda palavra por palavra com pop na palavra atual, pilula escura
  atrás e título com entrada; sempre dentro da tela. [K]
- Boneco bean-head, objeto de verdade, espaço, transição dirigida e QA
  frame a frame seguem as regras acima; estilo novo continua separado
  no seletor, o útil dele entra no motor como código nosso. [K,P,Q]

## Nível ponte (2026-12-17)
- Céu por beat: `beat.ceu`/`ceuFim` interpolam céu, névoa e luz dentro
  do beat (dia vira noite, amanhecer clareia). Nunca noite o vídeo
  inteiro quando a história muda de luz.
- Rua densa em camadas dos dois lados, calçada, prédio com cornija,
  telhado, caixilho, vitrine e toldo. Fundo vazio reprova.
- Multidão em profundidade reagindo ao evento, câmera própria por
  beat (baixa, alta, lateral), protagonista grande em primeiro plano.
