"""Exemplos megadetalhados de prompt por estilo para o modal de info.

Texto de orientação para quem pede o vídeo. Não é instrução de skill
licenciada: é um modelo de pedido completo, pronto para copiar e adaptar.
"""

EXEMPLOS_PROMPT = {
    "roblox-e-se": """IDEIA/TÍTULO: E se a campainha da escola tocasse sozinha a cada 10 segundos?
DURAÇÃO: 40 segundos, vertical 1080x1920, pt-BR.
REGRA ABSURDA: a cada 10 segundos a campainha toca e todo mundo é obrigado a trocar de lugar na hora, levando só o que estiver na mão.
PERSONAGENS: Lia, aluna de mochila amarela que quer terminar a prova; Rafa, colega que vive perdendo a borracha; Professora Marta, calma até a terceira troca. Nada repetir de vídeo anterior: elenco, cores, voz, ritmo, legenda e capa novos, salvo o que eu marcar no bloco Repetir.
ROTEIRO BEAT A BEAT:
0,0-1,6s | Sala de aula, plano aberto. Narração: "E se a campainha tocasse a cada dez segundos?" Lia escreve na prova, Rafa procura a borracha embaixo da mesa. A campainha vermelha está na parede, inteira no quadro, no beat em que é citada.
1,6-3,2s | Close na campainha tocando sozinha. Narração: "E todo mundo tivesse que trocar de lugar?" A turma levanta de uma vez, cadeiras arrastam, Lia segura a prova com as duas mãos.
3,2-4,8s | Corredor da sala, câmera lateral acompanhando. Narração: "Na primeira troca, eu perdi minha mesa." Lia senta na mesa do Rafa e acha a borracha dele; Rafa senta no lugar dela e encara a prova sem nome.
4,8-6,4s | Close no rosto da Lia. Narração: "Na segunda, perdi a resposta da questão três." Ela olha para a prova antiga do outro lado da sala, levanta a mão, a campainha toca de novo antes de ela falar.
6,4-8,0s | Refeitório, plano médio. Narração: "No almoço, troquei de lugar com o suco na mão." Lia senta, o copo de suco único passa da mão dela para a mesa sem duplicar, Rafa recebe o prato vazio e reage.
8,0-9,6s | Pátio, câmera baixa. Narração: "Na educação física, ninguém sabia de que time era." Coletes trocam de corpo a cada toque, a bola única fica no centro e todo mundo aponta para si mesmo confuso.
9,6-11,2s | Biblioteca da escola, mas só como cenário desta cena, sem misturar com sala de aula. Narração: "Até na biblioteca o silêncio trocava de lugar." Lia sussurra, senta no lugar do Rafa, ele solta um "shhh" alto sem querer.
11,2-12,8s | Sala de aula de novo, plano fechado na Professora Marta. Narração: "A professora tentou desligar a campainha." Ela sobe numa cadeira, alcança a campainha única com a mão, o fio balança e a campainha toca na cara dela.
12,8-14,4s | Close nas mãos da Lia com a prova. Narração: "Foi aí que eu tive uma ideia." Ela escreve o nome bem grande no topo da prova e segura a folha contra o peito.
14,4-16,0s | Plano aberto da sala em movimento. Narração: "Se tudo troca de lugar, a prova troca comigo." Lia troca de mesa abraçada à prova única, Rafa troca segurando só a borracha e finalmente acha onde ela estava.
16,0-17,6s | Close no Rafa. Narração: "Ele achou a borracha. Eu achei minha resposta." Rafa apaga um risco da prova dele, Lia escreve a questão três sorrindo.
17,6-19,2s | Corredor, câmera seguindo de costas. Narração: "No fim do dia, a campainha cansou." A campainha dá um toque fraco, metade da turma levanta e senta de novo rindo.
19,2-21,0s | Cartão final em 3 planos curtos: campainha dormindo, Lia entregando a prova, Rafa mostrando a borracha. Narração: "Comenta CAMPAINHA se você trocaria de lugar também."
CÂMERA E TRANSIÇÃO: corte seco no toque da campainha, close de reação logo depois, nenhum shot acima de 1,8s planejado e teto duro de 2,0s medido. Transição varia: corte no som, chicote curto no corredor, zoom rápido no close.
LEGENDA: palavra por palavra, dentro da tela, faixa livre embaixo, nunca sobre rosto, prova, campainha ou mão em ação.
CAPA/TÍTULO/DESCRIÇÃO: capa com Lia abraçada à prova e a campainha vermelha inteira atrás, título "A campainha tocava a cada 10 segundos", descrição curta com aviso de animação de fã sem ligação com a Roblox Corporation e palavra CAMPAINHA.
EVITAR NESTE ESTILO: regra que muda no meio, objeto duplicado ou gigante de fundo, personagem parado narrando sem agir, cenário misturado sem lógica, legenda sobre a ação e shot longo esperando a piada acontecer.
ANTES DE RENDERIZAR: still de cada beat conferido, objeto citado visível no beat da fala, tabela objeto x frase x timestamp x frame na entrega.""",
    "animacao-pixel-art": """IDEIA: Um carteiro pixelado precisa entregar uma carta dourada antes que a maré apague o farol.
DURAÇÃO: 30 segundos, vertical 1080x1920, pt-BR, pixel art legível e consistente.
PERSONAGEM: Tomás, carteiro pequeno de boné azul e bolsa marrom; a carta dourada é única, brilha na mão dele e nunca aparece duplicada nem gigante atrás. Nada repetir de vídeo anterior salvo marcação minha no bloco Repetir.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Vila pixelada ao amanhecer, plano aberto. Narração: "Tomás tinha uma carta que não podia molhar." Ele sai da agência segurando a carta dourada com as duas mãos, o farol aceso aparece longe, inteiro no quadro.
1,7-3,4s | Close nas botas na areia. Narração: "A maré já estava subindo." A água avança sobre as pegadas dele, Tomás aperta o passo e levanta a bolsa.
3,4-5,1s | Ponte de madeira, câmera lateral. Narração: "A ponte balançava a cada passo." Ele atravessa segurando a corda com uma mão e a carta com a outra, a ponte range e inclina.
5,1-6,8s | Close no rosto pixelado. Narração: "O vento queria levar a carta." A carta única vibra na mão dele, o boné quase voa, ele morde a alça da bolsa para segurar tudo.
6,8-8,5s | Mercado da vila, plano médio. Narração: "Ele desviou das caixas de peixe." Tomás pula uma caixa, um peixe pula de volta para a água, a vendedora reage com as mãos na cabeça.
8,5-10,2s | Escada de pedra do farol, câmera baixa. Narração: "Faltavam cem degraus e a luz já falhava." A luz do farol pisca no topo, Tomás sobe de dois em dois degraus.
10,2-11,9s | Close na carta dourada. Narração: "Na carta estava o nome da filha do faroleiro." O nome aparece escrito na carta única, sem placa solta substituindo o objeto.
11,9-13,6s | Interior do farol, plano fechado. Narração: "Ele entregou antes da última onda." Tomás entrega a carta na mão da menina, ela abraça a carta e o faroleiro acende a lamparina.
13,6-15,3s | Janela do farol, plano aberto. Narração: "E o farol voltou a brilhar para todo o mar." A luz gira, barcos pixelados passam embaixo, Tomás acena da janela.
15,3-17,0s | Cartão final em 3 planos curtos: carta aberta, farol aceso, Tomás descendo a escada sorrindo. Narração: "Comenta CARTA se você também entregaria."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 2s, close de rosto e insert da carta com função nova, transição de varredura pixelada só na subida da escada.
LEGENDA: curta, dentro da tela, fora do rosto, da carta e das mãos.
CAPA/TÍTULO/DESCRIÇÃO: capa com Tomás segurando a carta dourada diante do farol, título "A carta que não podia molhar", descrição com palavra CARTA.
EVITAR NESTE ESTILO: pixel borrado ou misturado com outro estilo, paisagem parada sem personagem agindo, objeto citado fora de cena, carta duplicada, cenário repetido sem mudança e legenda cobrindo a ação.
ANTES DE RENDERIZAR: still pixelado de cada beat em resolução cheia, contato mão e carta legível, tabela objeto x frase x timestamp x frame.""",
    "sen-yapardin-25d": """IDEIA: Uma dona de padaria tenta fechar a loja, mas o sino da porta toca toda vez que alguém lembra do pão dela.
DURAÇÃO: cerca de 35 segundos, vertical, pt-BR, cartoon 2.5D desenhado à mão em mundo pintado, contorno de tinta marrom, brilho e névoa sem tampar a ação.
PERSONAGENS: Dona Cida, de avental florido e cabelo preso; Seu Jorge, cliente de chapéu que sempre volta; o sino dourado da porta é único, fica sobre a porta e só toca quando a cena mostra alguém lembrando do pão. Nada repetir de vídeo anterior salvo marcação minha.
ROTEIRO BEAT A BEAT:
0,0-1,8s | Fachada da padaria ao entardecer, plano aberto pintado. Narração: "Dona Cida só queria fechar a padaria." Ela vira a placa de ABERTO para FECHADO com a mão, a placa única gira inteira no quadro.
1,8-3,6s | Interior, balcão de madeira. Narração: "Mas o sino da porta tinha outros planos." O sino único toca sobre a porta, Seu Jorge entra tirando o chapéu, Cida suspira e sorri.
3,6-5,4s | Close nas mãos dela embrulhando o pão. Narração: "Ele lembrou do pão de queijo no meio da rua." O pão único passa do balcão para a sacola de papel, vapor subindo, contato mão e sacola legível.
5,4-7,2s | Porta de novo, câmera lateral. Narração: "Ela fechou a porta. O sino tocou de novo." Cida gira a chave, o sino balança sozinho, uma vizinha aparece na vitrine acenando.
7,2-9,0s | Cozinha da padaria, plano médio. Narração: "Era a vizinha que lembrou do bolo de cenoura." Cida tira o bolo único da prateleira, a vizinha aponta para ele e bate palmas.
9,0-10,8s | Close no rosto da Cida. Narração: "Na terceira vez, ela nem levantou da cadeira." Sentada, ela só aponta para a prateleira, o cliente pega o pão e deixa a moeda no balcão.
10,8-12,6s | Rua em frente, névoa leve. Narração: "A rua inteira começou a lembrar junto." Janelas acendem uma a uma, pessoas saem de casa em direção à padaria, sem multidão cortada na borda.
12,6-14,4s | Interior cheio, câmera com microzoom. Narração: "E a padaria virou a sala da vizinhança." Clientes conversam, Cida serve café da garrafa única, Seu Jorge ajuda a fechar a vitrine.
14,4-16,2s | Close no sino parado. Narração: "Quando ninguém mais lembrou, o sino descansou." O sino único para de balançar, Cida apaga a luz do balcão e sorri cansada.
16,2-18,0s | Cartão final em 3 planos curtos: placa FECHADO, sino dormindo, Cida comendo o último pão. Narração: "Comenta SINO se a sua rua também é assim."
CÂMERA E TRANSIÇÃO: enquadramento novo a cada 1,3s a 2s, microzoom contínuo, movimento vivo em todo shot, transição por corte no toque do sino e dissolução pintada só na rua à noite.
LEGENDA: curta, dentro da tela, faixa livre, fora de rosto, sino, placa e mãos.
CAPA/TÍTULO/DESCRIÇÃO: capa com Cida sob o sino dourado segurando a sacola de pão, título "O sino que não deixava fechar", descrição com palavra SINO.
EVITAR NESTE ESTILO: personagem parado como adesivo, contorno ausente, brilho e névoa tampando a ação, objeto duplicado ou gigante de fundo, cenário misturado sem lógica e bean-head de outro estilo.
ANTES DE RENDERIZAR: still pintado de cada beat, cabeça inteira com respiro, contato mão e objeto, tabela objeto x frase x timestamp x frame.""",
    "sociedade-simulada": """IDEIA: E se uma cidade de 50 mil pessoas ficasse 30 dias sem dinheiro de papel, resolvendo tudo pelo celular?
DURAÇÃO: 60 segundos, 16:9, pt-BR, com capas, legendas e números da simulação conferidos contra o painel mostrado na cena.
REGRA DA SIMULAÇÃO: notas e moedas somem no dia 1; todo pagamento é por celular; quem não tem celular usa cartão da prefeitura com saldo visível. Nada repetir de vídeo anterior salvo marcação minha.
ROTEIRO BEAT A BEAT:
0-3s | Vista aérea da cidade, painel lateral com população e dia 1. Narração: "No dia um, o dinheiro de papel sumiu da cidade." Carteiras abrem vazias numa feira, o painel mostra 50.000 moradores e 0 notas em circulação.
3-6s | Feira livre, plano médio. Narração: "Na feira, quem tinha celular pagou em segundos." Uma cliente aproxima o celular único da maquininha do feirante, o valor aparece na tela dos dois aparelhos.
6-9s | Close no feirante. Narração: "Quem não tinha, travou a fila." Um senhor segura a carteira vazia, a fila atrás dele reage, o feirante aponta para o posto da prefeitura ao fundo.
9-12s | Posto da prefeitura, plano aberto. Narração: "Em uma semana, 8 mil cartões foram entregues." O painel da cena atualiza para 8.000 cartões, uma funcionária entrega um cartão único na mão do senhor da feira.
12-15s | Ônibus, interior. Narração: "O ônibus ficou mais rápido sem troco." Passageiros aproximam celular ou cartão na catraca, a fila anda, o motorista sorri.
15-18s | Pequena loja, close no caixa. Narração: "Mas a lojinha perdeu venda quando a internet caiu." A maquininha mostra sem sinal, a cliente guarda o produto de volta na prateleira.
18-21s | Mapa da cidade com bairros acendendo. Narração: "Os bairros com sinal fraco sentiram primeiro." O painel mostra 12% das vendas falhando no bairro norte e 2% no centro, números legíveis e iguais aos da narração.
21-24s | Escola, plano médio. Narração: "Na escola, a cantina virou aula de conta." Crianças conferem o saldo no cartão antes de comprar o lanche, a merendeira mostra o valor na tela.
24-27s | Rua de comércio à noite. Narração: "No dia vinte, ninguém mais perguntava pelo troco." Lojas com placa de pagamento por celular, rua movimentada, nenhum dinheiro de papel em cena.
27-30s | Painel final da simulação. Narração: "No dia trinta, a cidade tinha mudado de hábito." Painel mostra dia 30, 96% dos pagamentos digitais e 4% ainda dependendo de ajuda.
30-33s | Cartão final em 3 planos curtos: feira pagando por celular, senhor usando o cartão, painel com 96%. Narração: "Comenta CELULAR se a sua cidade aguentaria."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 2s dentro de cada bloco quando houver ação, plano aberto para situar, close para o pagamento acontecer, transição por mapa só entre bairros.
LEGENDA: dentro do quadro 16:9, fora de rostos, telas de celular e números do painel.
CAPA/TÍTULO/DESCRIÇÃO: capa com feira e celular em primeiro plano e painel 96% ao fundo, título "30 dias sem dinheiro de papel", descrição com os números principais e palavra CELULAR.
EVITAR NESTE ESTILO: número falado diferente do painel, multidão genérica sem ação, celular duplicado na mesma mão, objeto citado fora do beat, gráfico cobrindo personagem e conclusão sem mostrar quem ficou para trás.
ANTES DE RENDERIZAR: still de cada bloco com painel legível, conferência número a número, tabela objeto x frase x timestamp x frame.""",
    "cidade-absurda": """IDEIA: Uma cidade onde as faixas de pedestre tocam piano conforme o passo de quem atravessa.
DURAÇÃO: 40 segundos, vertical, pt-BR.
REGRA DA CIDADE: cada faixa branca é uma tecla; pisar toca a nota, e atravessar correndo toca a música rápido demais. Nada repetir de vídeo anterior salvo marcação minha.
PERSONAGENS: Bia, estudante de mochila verde que atravessa todo dia; Seu Nilo, guarda de trânsito que virou maestro sem querer; um cachorro que só atravessa no ritmo certo.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Cruzamento da cidade, plano aberto. Narração: "Naquela cidade, atravessar a rua fazia música." Bia pisa na primeira faixa branca única sob o pé dela e uma nota de piano toca, a faixa acende.
1,7-3,4s | Close nos pés da Bia. Narração: "Cada faixa era uma tecla do piano." Ela pisa faixa por faixa, cada uma acende na ordem, sem faixa duplicada flutuando.
3,4-5,1s | Plano médio do Seu Nilo. Narração: "O guarda virou maestro do cruzamento." Ele levanta os braços no ritmo, carros param, motoristas batem o dedo no volante.
5,1-6,8s | Faixa em frente à escola. Narração: "Na saída da escola, virava orquestra." Crianças atravessam em fila pisando nas faixas, notas sobem em sequência, Bia rege com a mochila nas costas.
6,8-8,5s | Close num entregador apressado. Narração: "Quem corria tocava tudo errado." Ele atravessa correndo, as notas atropelam, o cachorro tampa as orelhas com as patas.
8,5-10,2s | Faixa da praça, câmera baixa. Narração: "O cachorro era o único que nunca errava." O cachorro atravessa devagar, nota por nota, Seu Nilo faz reverência para ele.
10,2-11,9s | Cruzamento à noite, plano aberto. Narração: "À noite, a cidade tocava baixinho." Faixas acendem suaves, um casal atravessa de mãos dadas no ritmo lento.
11,9-13,6s | Close na Bia com fone no pescoço. Narração: "Bia aprendeu a atravessar compondo." Ela pisa de propósito numa sequência bonita, Seu Nilo sorri e anota num caderninho.
13,6-15,3s | Cartão final em 3 planos curtos: faixa acendendo, Seu Nilo regendo, cachorro atravessando. Narração: "Comenta PIANO se você atravessaria tocando."
CÂMERA E TRANSIÇÃO: corte no ritmo das notas, close de pé e reação alternando, nenhum shot acima de 2,0s medido, transição por chicote seguindo a faixa.
LEGENDA: palavra por palavra, dentro da tela, fora de pés, faixas acesas e rostos.
CAPA/TÍTULO/DESCRIÇÃO: capa com Bia no meio da faixa-piano e Seu Nilo regendo, título "A faixa de pedestre tocava piano", descrição com palavra PIANO.
EVITAR NESTE ESTILO: regra que só aparece uma vez, faixa duplicada ou gigante sem pé em cima, cidade genérica sem consequência em lugares diferentes, personagem parado e legenda sobre a ação dos pés.
ANTES DE RENDERIZAR: still de cada cruzamento, pé plantado na faixa citada no beat, tabela objeto x frase x timestamp x frame.""",
    "palito-a4-acolhedor": """IDEIA: Palito conserta a cerca da vizinha e um passarinho traz uma flor para ele.
DURAÇÃO: 45 segundos, vertical, pt-BR, tom acolhedor, lugar pode durar mas corte a cada 1,5s a 2s.
PERSONAGENS: Palito de cachecol amarelo; Dona Rosa, vizinha de vestido azul; um passarinho marrom que observa tudo do poste. A flor é única, pequena, e só aparece na cena em que o passarinho a traz. Nada repetir de vídeo anterior salvo marcação minha.
ROTEIRO BEAT A BEAT:
0,0-1,8s | Quintal com cerca de madeira torta, plano aberto. Narração: "A cerca da Dona Rosa tinha caído de novo." Uma tábua única está caída no chão, Dona Rosa olha para ela com a mão na cintura.
1,8-3,6s | Close no Palito chegando com caixa de ferramentas. Narração: "Palito ouviu da janela e desceu com a caixa." Ele carrega a caixa única com as duas mãos, o passarinho pousa no poste e observa.
3,6-5,4s | Plano médio na cerca. Narração: "Ele levantou a tábua e pediu para ela segurar." Palito levanta a tábua caída, Dona Rosa segura a ponta, contato das mãos com a madeira legível.
5,4-7,2s | Close no martelo e no prego. Narração: "Um prego, dois pregos, sem pressa." O martelo único bate no prego que está na madeira, nada de martelo duplicado nem gigante atrás.
7,2-9,0s | Close no rosto da Dona Rosa. Narração: "Ela contou que a cerca era do tempo do marido." Ela sorri triste, Palito para de martelar e escuta, cabeça inteira com respiro.
9,0-10,8s | Plano aberto do quintal. Narração: "Ele consertou a cerca inteira, não só a tábua." Palito aperta a última tábua, Dona Rosa testa o portãozinho abrindo e fechando.
10,8-12,6s | Close no poste. Narração: "O passarinho tinha visto tudo." O passarinho voa do poste para um canteiro, pega uma florzinha única com o bico.
12,6-14,4s | Plano médio dos três. Narração: "E trouxe uma flor para quem consertou sem pedir nada." O passarinho entrega a flor na mão do Palito, Dona Rosa bate palmas baixinho.
14,4-16,2s | Close na flor na caixa de ferramentas. Narração: "Palito guardou a flor na caixa, para não esquecer." A flor única fica apoiada na caixa fechada, ele fecha a tampa com cuidado.
16,2-18,0s | Cartão final em 3 planos curtos: cerca firme, flor na caixa, os três acenando. Narração: "Comenta FLOR se você também ajuda sem pedir nada."
CÂMERA E TRANSIÇÃO: corte suave a cada 1,5s a 2s mesmo no mesmo quintal, close de mão e rosto alternando, transição por dissolução só na lembrança da Dona Rosa.
LEGENDA: dentro da tela, faixa livre, fora de rosto, flor, martelo e mãos.
CAPA/TÍTULO/DESCRIÇÃO: capa com Palito segurando a flor diante da cerca consertada, título "O passarinho trouxe uma flor", descrição com palavra FLOR.
EVITAR NESTE ESTILO: cena parada e fofa sem ação, objeto duplicado, flor aparecendo antes da hora, personagem sem reação, legenda sobre a entrega da flor e final sem gesto de cuidado visível.
ANTES DE RENDERIZAR: still de cada beat, contato mão e tábua, mão e flor, tabela objeto x frase x timestamp x frame.""",
    "palito-b6-meme": """IDEIA: Palito tenta fechar um guarda-chuva que abre sozinho toda vez que ele entra no elevador.
DURAÇÃO: 30 segundos, vertical, pt-BR, meme curto com piada visual clara.
PERSONAGENS: Palito de verde; uma moça de vestido roxo esperando o elevador. O guarda-chuva é UM SÓ, roxo, sempre na mão do Palito ou cobrindo quem a cena manda cobrir. Nunca guarda-chuva gigante aberto atrás dos personagens, nunca um segundo guarda-chuva fechado na mão ao mesmo tempo. Nada repetir de vídeo anterior salvo marcação minha.
CENÁRIO: só o hall e o interior do elevador, coerente do começo ao fim. Nada de biblioteca, sala ou fundo trocado sem a narração mandar.
ROTEIRO BEAT A BEAT:
0,0-1,6s | Hall do prédio, plano aberto. Narração: "Palito entrou no elevador com o guarda-chuva fechado." Ele entra segurando o guarda-chuva único fechado na mão direita, a moça já está dentro, a placa ELEVADOR inteira aparece sobre a porta.
1,6-3,2s | Interior do elevador, plano médio. Narração: "A porta fechou e o guarda-chuva abriu sozinho." O mesmo guarda-chuva abre na mão dele e cobre os dois, a moça se encosta na parede surpresa.
3,2-4,8s | Close no Palito lutando com o cabo. Narração: "Ele tentou fechar. Não fechou." Ele puxa o cabo com as duas mãos, o guarda-chuva único continua aberto sobre os dois, expressão de esforço.
4,8-6,4s | Close no painel de botões inteiro, com margem. Narração: "Ele apertou o botão do térreo com o cotovelo." O cotovelo dele encosta no botão citado, o botão acende, painel inteiro no quadro sem corte na borda.
6,4-8,0s | Plano médio dos dois sob o guarda-chuva. Narração: "A moça só disse: bom dia." Ela fala olhando para ele, os dois continuam sob o mesmo guarda-chuva aberto, ele responde com um sorriso sem graça.
8,0-9,6s | Porta do elevador abrindo, plano aberto do hall. Narração: "No térreo, o guarda-chuva fechou sozinho." Ao sair, o mesmo guarda-chuva fecha na mão dele, a moça sai andando e acena.
9,6-11,2s | Close no Palito olhando o guarda-chuva fechado. Narração: "Ele entrou de novo só para testar." Ele volta para dentro do elevador segurando o guarda-chuva fechado, a porta começa a fechar.
11,2-12,8s | Interior, plano médio. Narração: "Abriu de novo. Na cara dele." O guarda-chuva único abre e cobre o Palito inteiro, só os pés aparecem embaixo.
12,8-14,4s | Cartão final em 3 planos curtos: guarda-chuva aberto no elevador, Palito sentado no chão do elevador sob ele, placa ELEVADOR. Narração: "Comenta ELEVADOR se o seu também faz isso."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 1,8s, close de reação depois de cada abertura, transição por corte seco no som do guarda-chuva abrindo.
LEGENDA: palavra por palavra, dentro da tela, fora de rosto, guarda-chuva, painel de botões e placa.
CAPA/TÍTULO/DESCRIÇÃO: capa com os dois sob o guarda-chuva único dentro do elevador, título "O guarda-chuva abria sozinho no elevador", descrição com palavra ELEVADOR.
EVITAR NESTE ESTILO: guarda-chuva duplicado, gigante de fundo ou aberto atrás com outro fechado na mão, cenário misturado, ação que não encena a narração, legenda desencontrada da imagem, painel cortado na borda e cabeça cortada.
ANTES DE RENDERIZAR: still de cada beat conferido mostrando um guarda-chuva só com lógica de mão e cobertura, tabela objeto x frase x timestamp x frame.""",
    "conto-da-regra": """TÍTULO: A vila onde os relógios andavam para trás aos domingos.
PROMPT/IDEIA: conto em primeira pessoa de criança, mundo com uma regra absurda clara e consequência visível, bonecos 2D em cenários 3D, legenda de uma palavra por vez e cartão de votação no fim.
DURAÇÃO: 60 segundos, vertical, pt-BR. Nada repetir de vídeo anterior salvo marcação minha.
PERSONAGENS: Nina, narradora de 9 anos de vestido vermelho; o avô dela, relojoeiro da vila; o relógio da praça é único e marca a regra para todo mundo.
ROTEIRO BEAT A BEAT:
0,0-1,8s | Praça da vila, plano aberto. Narração da Nina: "Na minha vila, domingo o relógio andava para trás." O relógio único da torre gira os ponteiros ao contrário, Nina aponta para ele.
1,8-3,6s | Close no relógio da torre. Narração: "Meu avô dizia que era para a vila descansar." Os ponteiros voltam devagar, pombos voam em círculo ao redor da torre.
3,6-5,4s | Cozinha da casa da Nina. Narração: "O café da manhã acontecia duas vezes." A mãe serve o pão, o relógio de parede volta uma hora e ela serve de novo, Nina comemora com as mãos.
5,4-7,2s | Rua da vila, plano médio. Narração: "Quem ia para a feira chegava antes de sair." Um feirante empurra o carrinho para trás sem perceber, Nina ri segurando a cesta.
7,2-9,0s | Relojoaria do avô, interior. Narração: "Meu avô consertava todos, menos o da praça." Ele abre um relógio de bolso único na bancada, ferramentas ao lado, contato mão e relógio legível.
9,0-10,8s | Close no rosto da Nina. Narração: "Eu queria que domingo durasse para sempre." Ela olha o relógio da praça pela janela, expressão sonhadora, cabeça inteira com respiro.
10,8-12,6s | Praça de novo, plano aberto. Narração: "Mas a segunda-feira sempre chegava." Os ponteiros voltam ao normal ao amanhecer, a vila acorda, Nina coloca a mochila nas costas.
12,6-14,4s | Porta da escola. Narração: "E eu contava para todo mundo o que o domingo fez." Colegas ouvem em roda, Nina gesticula imitando os ponteiros para trás.
14,4-16,2s | Cartão de votação em 3 planos curtos: relógio para trás, Nina sorrindo, duas placas na cena. Narração: "Você queria um domingo que anda para trás? Comenta SIM ou NÃO."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 2s, cenário novo por bloco ligado à frase, close de rosto e insert do relógio com função nova, transição por giro dos ponteiros só no domingo.
LEGENDA: uma palavra por vez, dentro da tela, fora de rosto, relógio e placas do cartão.
CAPA/TÍTULO/DESCRIÇÃO: capa com Nina apontando para o relógio da torre com ponteiros ao contrário, título igual ao do conto, descrição com a votação SIM ou NÃO.
EVITAR NESTE ESTILO: regra confusa ou mudando no meio, relógio duplicado ou gigante sem função, narração adulta, legenda de frase inteira cobrindo o rosto, cartão de votação com texto sobre personagem e cenário sem relação com a frase.
ANTES DE RENDERIZAR: still de cada bloco, relógio citado visível no beat, tabela objeto x frase x timestamp x frame.""",
    "rick-bean-head": """ESTILO PAUSADO: este exemplo é só para quando o Rafael mandar reativar. Não gera pedido novo agora.
IDEIA: E se o Wi-Fi do mundo caísse por um dia?
DURAÇÃO: cerca de 40 segundos, vertical, pt-BR, personagem 2D de cabeça oval enorme em cenário 3D detalhado, objeto herói único integrado à cena. Nada repetir de vídeo anterior salvo marcação minha.
ROTEIRO BEAT A BEAT:
0,0-1,6s | Quarto com roteador na prateleira, plano aberto. Narração: "E se o Wi-Fi do mundo caísse por um dia?" O roteador único apaga as luzes, o personagem olha para o celular sem sinal.
1,6-3,2s | Close de rosto enorme. Narração: "Na primeira hora, todo mundo reiniciou o roteador." Ele tira e coloca o cabo do mesmo roteador com a mão, expressão de esperança.
3,2-4,8s | Rua da cidade, plano aberto 3D. Narração: "Na rua, ninguém sabia pedir comida." Pessoas olham para cardápios de papel, um entregador pergunta o endereço para um morador.
4,8-6,4s | Escritório, plano médio. Narração: "No trabalho, a reunião virou conversa de verdade." Colegas largam os notebooks fechados e conversam em roda.
6,4-8,0s | Praça ao entardecer. Narração: "As crianças descobriram a praça de novo." Bola única rolando, personagem chutando com o pé plantado e sombra no chão.
8,0-9,6s | Quarto à noite, close. Narração: "À noite, o roteador piscou de novo." A luz do mesmo roteador acende, o personagem segura o celular e sorri.
9,6-11,2s | Cartão final em 3 planos curtos: roteador aceso, praça cheia, rosto reagindo. Narração: "Comenta WIFI se você aguentaria um dia."
CÂMERA E TRANSIÇÃO: câmera em movimento quase contínuo, corte rápido entre médio, close de rosto, objeto e reação, nenhum shot longo parado.
LEGENDA: palavra por palavra com destaque, dentro da tela, fora do rosto enorme e do objeto herói.
CAPA/TÍTULO/DESCRIÇÃO: capa com o rosto enorme diante do roteador apagado, título "Um dia sem Wi-Fi", descrição com palavra WIFI.
EVITAR NESTE ESTILO: objeto herói duplicado ou primitiva juntada, cenário reciclado sem relação com a frase, personagem chibi ou 3D low-poly, legenda sobre o rosto e ação que não encena a narração.
ANTES DE RENDERIZAR: still de cada beat, objeto citado no beat da fala, tabela objeto x frase x timestamp x frame.""",
    "palito-a1-preto-e-branco": """IDEIA: Um palito em preto e branco procura a própria sombra que sumiu.
DURAÇÃO: 40 segundos, vertical, pt-BR. Traço do estilo pelo nome: visual só em preto, branco e cinza, contraste forte, sem cor nenhuma na cena. Quem manda nos detalhes é a skill do estilo com este prompt.
PERSONAGENS: um palito protagonista expressivo e um coadjuvante simples que reage a ele. O objeto marcante é a sombra do palito, único, sempre com lógica de mão, lugar e tamanho, nunca duplicado nem gigante atrás dos personagens. Nada repetir de vídeo anterior salvo marcação minha no bloco Repetir.
CENÁRIO: começa em uma rua vazia de manhã e muda de bloco conforme a frase, sem misturar lugares sem lógica e sem fundo trocado sem a narração mandar.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Plano aberto em uma rua vazia de manhã. O palito entra em cena e a sombra do palito aparece inteiro no quadro, no beat em que é citado, com o palito olhando para ele e reagindo. Narração: "Um palito em preto e branco tinha um problema bem visível."
1,7-3,4s | Close no palito tentando o caminho mais simples, com contato de mão legível em a sombra do palito, expressão de confiança e cabeça inteira com respiro. Narração: "No começo, parecia fácil de resolver."
3,4-5,1s | Plano médio com a consequência acontecendo na frente dele, outro personagem reagindo ao lado, objeto único sem duplicar e sem virar gigante de fundo. Narração: "Mas a primeira tentativa só piorou tudo."
5,1-6,8s | Câmera lateral acompanhando o palito mudando de estratégia, cenário novo ligado à frase, ação clara do começo ao fim do shot. Narração: "Ele tentou de outro jeito, com mais calma."
6,8-8,5s | Close de rosto e depois insert em a sombra do palito, com função nova na história, o palito apontando para o detalhe e a expressão mudando. Narração: "Foi aí que ele percebeu o detalhe que faltava."
8,5-10,2s | Plano aberto mostrando o resultado da nova tentativa, personagens reagindo juntos e o objeto citado interagindo com o palito, não só aparecendo. Narração: "Com o detalhe no lugar, tudo começou a andar."
10,2-11,9s | Plano médio de fechamento da ação, palito satisfeito, cenário coerente com o começo e nenhum elemento novo sem a narração mandar. Narração: "No fim, a solução era mais simples do que parecia."
11.9-13.7s | Cartão final em 3 planos curtos: o palito reagindo, o objeto marcante inteiro no quadro e os dois personagens acenando. Narração: "Comenta SOMBRA se você já passou por isso."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 1,8s, close de reação depois de cada virada, nenhum shot acima de 1,8s planejado e teto duro de 2,0s medido, transição variada ligada ao beat e nunca repetida em sequência.
LEGENDA: palavra por palavra, dentro da tela, faixa livre, fora de rosto, corpo, objeto marcante e mão em ação.
CAPA/TÍTULO/DESCRIÇÃO: capa com o palito e o objeto marcante inteiros no quadro, título curto contando o problema da ideia, descrição curta com a palavra SOMBRA.
EVITAR NESTE ESTILO: objeto duplicado ou gigante de fundo, cenário misturado sem lógica, personagem parado narrando sem agir, ação que não encena a narração, legenda sobre rosto ou objeto, cabeça cortada e shot longo esperando a história acontecer.
ANTES DE RENDERIZAR: still de cada beat conferido em resolução cheia, objeto citado visível e interagindo no beat da fala, tabela objeto x frase x timestamp x frame na entrega, folha inteira do arquivo subido e custo separado por vídeo.""",
    "palito-a2-pop-moderno": """IDEIA: Um palito tenta acompanhar as notificações do celular que não param.
DURAÇÃO: 35 segundos, vertical, pt-BR. Traço do estilo pelo nome: visual pop moderno, cores vivas, formas gráficas simples e ritmo rápido. Quem manda nos detalhes é a skill do estilo com este prompt.
PERSONAGENS: um palito protagonista expressivo e um coadjuvante simples que reage a ele. O objeto marcante é o celular do palito, único, sempre com lógica de mão, lugar e tamanho, nunca duplicado nem gigante atrás dos personagens. Nada repetir de vídeo anterior salvo marcação minha no bloco Repetir.
CENÁRIO: começa em um quarto colorido e muda de bloco conforme a frase, sem misturar lugares sem lógica e sem fundo trocado sem a narração mandar.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Plano aberto em um quarto colorido. O palito entra em cena e o celular do palito aparece inteiro no quadro, no beat em que é citado, com o palito olhando para ele e reagindo. Narração: "Um palito tinha um problema bem visível."
1,7-3,4s | Close no palito tentando o caminho mais simples, com contato de mão legível em o celular do palito, expressão de confiança e cabeça inteira com respiro. Narração: "No começo, parecia fácil de resolver."
3,4-5,1s | Plano médio com a consequência acontecendo na frente dele, outro personagem reagindo ao lado, objeto único sem duplicar e sem virar gigante de fundo. Narração: "Mas a primeira tentativa só piorou tudo."
5,1-6,8s | Câmera lateral acompanhando o palito mudando de estratégia, cenário novo ligado à frase, ação clara do começo ao fim do shot. Narração: "Ele tentou de outro jeito, com mais calma."
6,8-8,5s | Close de rosto e depois insert em o celular do palito, com função nova na história, o palito apontando para o detalhe e a expressão mudando. Narração: "Foi aí que ele percebeu o detalhe que faltava."
8,5-10,2s | Plano aberto mostrando o resultado da nova tentativa, personagens reagindo juntos e o objeto citado interagindo com o palito, não só aparecendo. Narração: "Com o detalhe no lugar, tudo começou a andar."
10,2-11,9s | Plano médio de fechamento da ação, palito satisfeito, cenário coerente com o começo e nenhum elemento novo sem a narração mandar. Narração: "No fim, a solução era mais simples do que parecia."
11.9-13.7s | Cartão final em 3 planos curtos: o palito reagindo, o objeto marcante inteiro no quadro e os dois personagens acenando. Narração: "Comenta NOTIFICA se você já passou por isso."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 1,8s, close de reação depois de cada virada, nenhum shot acima de 1,8s planejado e teto duro de 2,0s medido, transição variada ligada ao beat e nunca repetida em sequência.
LEGENDA: palavra por palavra, dentro da tela, faixa livre, fora de rosto, corpo, objeto marcante e mão em ação.
CAPA/TÍTULO/DESCRIÇÃO: capa com o palito e o objeto marcante inteiros no quadro, título curto contando o problema da ideia, descrição curta com a palavra NOTIFICA.
EVITAR NESTE ESTILO: objeto duplicado ou gigante de fundo, cenário misturado sem lógica, personagem parado narrando sem agir, ação que não encena a narração, legenda sobre rosto ou objeto, cabeça cortada e shot longo esperando a história acontecer.
ANTES DE RENDERIZAR: still de cada beat conferido em resolução cheia, objeto citado visível e interagindo no beat da fala, tabela objeto x frase x timestamp x frame na entrega, folha inteira do arquivo subido e custo separado por vídeo.""",
    "palito-b3-tv-retro": """IDEIA: Um palito apresenta o jornal da vila numa TV antiga que só pega um canal.
DURAÇÃO: 40 segundos, vertical, pt-BR. Traço do estilo pelo nome: clima de TV retrô, como programa antigo de televisão, sem copiar programa nem marca de ninguém. Quem manda nos detalhes é a skill do estilo com este prompt.
PERSONAGENS: um palito protagonista expressivo e um coadjuvante simples que reage a ele. O objeto marcante é a TV antiga da sala, único, sempre com lógica de mão, lugar e tamanho, nunca duplicado nem gigante atrás dos personagens. Nada repetir de vídeo anterior salvo marcação minha no bloco Repetir.
CENÁRIO: começa em uma sala com TV antiga e muda de bloco conforme a frase, sem misturar lugares sem lógica e sem fundo trocado sem a narração mandar.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Plano aberto em uma sala com TV antiga. O palito entra em cena e a TV antiga da sala aparece inteiro no quadro, no beat em que é citado, com o palito olhando para ele e reagindo. Narração: "Um palito tinha um problema bem visível."
1,7-3,4s | Close no palito tentando o caminho mais simples, com contato de mão legível em a TV antiga da sala, expressão de confiança e cabeça inteira com respiro. Narração: "No começo, parecia fácil de resolver."
3,4-5,1s | Plano médio com a consequência acontecendo na frente dele, outro personagem reagindo ao lado, objeto único sem duplicar e sem virar gigante de fundo. Narração: "Mas a primeira tentativa só piorou tudo."
5,1-6,8s | Câmera lateral acompanhando o palito mudando de estratégia, cenário novo ligado à frase, ação clara do começo ao fim do shot. Narração: "Ele tentou de outro jeito, com mais calma."
6,8-8,5s | Close de rosto e depois insert em a TV antiga da sala, com função nova na história, o palito apontando para o detalhe e a expressão mudando. Narração: "Foi aí que ele percebeu o detalhe que faltava."
8,5-10,2s | Plano aberto mostrando o resultado da nova tentativa, personagens reagindo juntos e o objeto citado interagindo com o palito, não só aparecendo. Narração: "Com o detalhe no lugar, tudo começou a andar."
10,2-11,9s | Plano médio de fechamento da ação, palito satisfeito, cenário coerente com o começo e nenhum elemento novo sem a narração mandar. Narração: "No fim, a solução era mais simples do que parecia."
11.9-13.7s | Cartão final em 3 planos curtos: o palito reagindo, o objeto marcante inteiro no quadro e os dois personagens acenando. Narração: "Comenta CANAL se você já passou por isso."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 1,8s, close de reação depois de cada virada, nenhum shot acima de 1,8s planejado e teto duro de 2,0s medido, transição variada ligada ao beat e nunca repetida em sequência.
LEGENDA: palavra por palavra, dentro da tela, faixa livre, fora de rosto, corpo, objeto marcante e mão em ação.
CAPA/TÍTULO/DESCRIÇÃO: capa com o palito e o objeto marcante inteiros no quadro, título curto contando o problema da ideia, descrição curta com a palavra CANAL.
EVITAR NESTE ESTILO: objeto duplicado ou gigante de fundo, cenário misturado sem lógica, personagem parado narrando sem agir, ação que não encena a narração, legenda sobre rosto ou objeto, cabeça cortada e shot longo esperando a história acontecer.
ANTES DE RENDERIZAR: still de cada beat conferido em resolução cheia, objeto citado visível e interagindo no beat da fala, tabela objeto x frase x timestamp x frame na entrega, folha inteira do arquivo subido e custo separado por vídeo.""",
    "palito-b5-explicador": """IDEIA: Um palito explica por que a lua muda de formato no céu.
DURAÇÃO: 60 segundos, vertical, pt-BR. Traço do estilo pelo nome: explicação passo a passo com exemplo visual a cada etapa, sem texto longo parado na tela. Quem manda nos detalhes é a skill do estilo com este prompt.
PERSONAGENS: um palito protagonista expressivo e um coadjuvante simples que reage a ele. O objeto marcante é a lua desenhada no quadro, único, sempre com lógica de mão, lugar e tamanho, nunca duplicado nem gigante atrás dos personagens. Nada repetir de vídeo anterior salvo marcação minha no bloco Repetir.
CENÁRIO: começa em um quintal à noite e muda de bloco conforme a frase, sem misturar lugares sem lógica e sem fundo trocado sem a narração mandar.
ROTEIRO BEAT A BEAT:
0,0-1,7s | Plano aberto em um quintal à noite. O palito entra em cena e a lua desenhada no quadro aparece inteiro no quadro, no beat em que é citado, com o palito olhando para ele e reagindo. Narração: "Um palito tinha um problema bem visível."
1,7-3,4s | Close no palito tentando o caminho mais simples, com contato de mão legível em a lua desenhada no quadro, expressão de confiança e cabeça inteira com respiro. Narração: "No começo, parecia fácil de resolver."
3,4-5,1s | Plano médio com a consequência acontecendo na frente dele, outro personagem reagindo ao lado, objeto único sem duplicar e sem virar gigante de fundo. Narração: "Mas a primeira tentativa só piorou tudo."
5,1-6,8s | Câmera lateral acompanhando o palito mudando de estratégia, cenário novo ligado à frase, ação clara do começo ao fim do shot. Narração: "Ele tentou de outro jeito, com mais calma."
6,8-8,5s | Close de rosto e depois insert em a lua desenhada no quadro, com função nova na história, o palito apontando para o detalhe e a expressão mudando. Narração: "Foi aí que ele percebeu o detalhe que faltava."
8,5-10,2s | Plano aberto mostrando o resultado da nova tentativa, personagens reagindo juntos e o objeto citado interagindo com o palito, não só aparecendo. Narração: "Com o detalhe no lugar, tudo começou a andar."
10,2-11,9s | Plano médio de fechamento da ação, palito satisfeito, cenário coerente com o começo e nenhum elemento novo sem a narração mandar. Narração: "No fim, a solução era mais simples do que parecia."
11.9-13.7s | Cartão final em 3 planos curtos: o palito reagindo, o objeto marcante inteiro no quadro e os dois personagens acenando. Narração: "Comenta LUA se você já passou por isso."
CÂMERA E TRANSIÇÃO: corte a cada 1,5s a 1,8s, close de reação depois de cada virada, nenhum shot acima de 1,8s planejado e teto duro de 2,0s medido, transição variada ligada ao beat e nunca repetida em sequência.
LEGENDA: palavra por palavra, dentro da tela, faixa livre, fora de rosto, corpo, objeto marcante e mão em ação.
CAPA/TÍTULO/DESCRIÇÃO: capa com o palito e o objeto marcante inteiros no quadro, título curto contando o problema da ideia, descrição curta com a palavra LUA.
EVITAR NESTE ESTILO: objeto duplicado ou gigante de fundo, cenário misturado sem lógica, personagem parado narrando sem agir, ação que não encena a narração, legenda sobre rosto ou objeto, cabeça cortada e shot longo esperando a história acontecer.
ANTES DE RENDERIZAR: still de cada beat conferido em resolução cheia, objeto citado visível e interagindo no beat da fala, tabela objeto x frase x timestamp x frame na entrega, folha inteira do arquivo subido e custo separado por vídeo.""",
}
