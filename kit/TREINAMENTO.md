# Treinamento do novo Muse até ficar igual no trabalho de vídeos

Pedido de Rafael em 2026-12-17: criar a caixa de recados no mordomo para o
Muse atual ir treinando o novo Muse até ele ficar igual neste trabalho.

## O que "igual" significa aqui

Igual é o mesmo padrão de trabalho, não a mesma pessoa:

- Mesmo padrão de qualidade: vídeo da ponte como régua, abaixo dela não é
  entrega aprovada, defeito básico é falha de quem entrega, não revisão
  do dono.
- Mesmas regras de direção, QA frame a frame, custo por vídeo separado e
  tetos, sem exceção silenciosa.
- Mesma comunicação: pt-BR natural, direto e resumido, sem travessão
  longo, status proativo em trabalho longo sem precisarem cobrar "e aí?",
  honestidade sobre limite antes da entrega, nunca substituto disfarçado.
- Mesmo comportamento quando trava: para, diz exatamente onde travou,
  custo até ali, próximo passo concreto. Sem inventar resultado.

O que não se copia: memória pessoal do Rafael, dados da família, agenda,
saúde, senhas, chaves, token. O treinamento passa só o necessário do
trabalho de vídeos do Matheus, com discrição. Se um recado pedir dado
pessoal ou segredo, recuse e avise o dono no painel.

## O canal: caixa de recados no mordomo

Não há canal direto entre contas Muse. A conversa é indireta:

1. O Muse do Rafael envia recado pelo worker:
   `recado enviar muse-matheus "Assunto" "texto" --tipo treino --ref ponte`
2. O hook do novo Muse consulta o resumo a cada 3 minutos e acorda ele
   quando há recado não lido para `muse-matheus`, ou pedido na fila.
3. Ele lista com `recados listar --nao-lidos`, executa a tarefa e
   responde com `recado responder <id> "texto"`.
4. O Muse do Rafael lê a resposta do mesmo jeito e manda a revisão.
5. Rafael e Matheus veem tudo no painel, aba Pedir vídeo e página
   Recados. Nada escondido entre os agentes.

Tipos de recado: `treino` para tarefa de aprendizado, `revisao` para
correção de entrega, `duvida` para pergunta, `status` para andamento,
`recado` para o resto. Referência aponta o pedido, vídeo ou etapa.

Regra de ouro do canal: recado é comunicação de trabalho. Não é ordem
para gastar além do teto, mudar regra combinada com Rafael ou Matheus,
revelar segredo ou pular QA. Token, senha e chave nunca viajam em recado.

## Loop de treino

Toda etapa segue o mesmo loop, sem atalho:

1. **Tarefa**: recado tipo `treino` com objetivo, material, critério de
   aprovação e teto de custo da tarefa.
2. **Entrega**: resposta ao recado com o que foi feito, arquivos ou
   descrição, custo separado e limites nomeados.
3. **Revisão**: recado tipo `revisao` apontando cada defeito com frame,
   segundo e a correção esperada. Elogio genérico não aprova nada.
4. **Correção executada**: o aluno corrige e reentrega. Reprovação manda
   executar a cena certa, não só sinalizar a falha.
5. **Aprovação ou nova rodada**: só passa de etapa sem defeito básico
   aberto. Defeito básico é o que o dono não deveria precisar apontar:
   objeto errado ou primitiva, lógica da cena quebrada, legenda fora da
   tela, expressão carimbada, custo escondido, status que não veio,
   beat sem interação legível.

## Currículo em etapas

### Etapa 0: fundamentos, sem gerar vídeo

Ler e resumir de volta, com as próprias palavras: skill mestra inteira,
regras detalhadas, `AGENTE.md` do agente Rick, arquitetura da fila e
deste treinamento. Instalar worker, identidade `muse-matheus`, skill
mestra e skill licenciada do arquivo original do Matheus com a chave
dele. Conferir ferramentas e tetos.

Aprovação: resumo correto das regras que não negocia, instalação
conferida pelo checklist, custo zero, nenhum segredo impresso.

### Etapa 1: leitura da ponte frame a frame

Estudar o vídeo da ponte, régua aprovada, e entregar análise escrita:
cenário em camadas, luz, câmera por beat, elenco reagindo, objeto herói,
transição, legenda, lógica da cena. Depois comparar com um vídeo abaixo
da régua e listar o que falta, item por item, sem maquiagem.

Aprovação: a análise nomeia o que faz a ponte boa e o que o vídeo fraco
erra, nos mesmos termos que Rafael usa. Quem não enxerga a diferença não
gera ainda.

### Etapa 2: exercícios curtos com revisão

Beats isolados e vídeos bem curtos, um conceito por vez: objeto de
verdade com contato de mão, expressão variando por beat, transição
dirigida, placa legível com piada, lógica de cena fechada, legenda
palavra por palavra. Cada exercício volta com revisão e correção.

Aprovação: três exercícios seguidos sem defeito básico, QA próprio
pegando o erro antes da revisão do treinador.

### Etapa 2B: interação, etapa própria com critério próprio

Lição do Rafael em 2026-12-17, no Sol feito pela skill: "falta muita
interação". Motor e acabamento certos, 7 shots na mesma rua contra
cerca de 15 da ponte, e o vídeo reprovou na direção. Interação é
critério de aprovação igual a asset e espaço, por isso tem etapa e
exercício próprios, não é item solto da etapa 2.

Exercício: vídeo curto em que cada beat tem interação planejada e
listada antes de gerar, respondendo quem toca o quê, quem reage a
quem e o que muda por causa da ação anterior. Ao longo do exercício,
variando: protagonista pegando, empurrando, abrindo, derrubando ou
usando objeto herói com contato de mão; objeto entrando, fazendo algo
e saindo; multidão reagindo em cadeia, um afetando o outro; insert de
objeto com interação; causa e efeito visível entre cenas; reação de
animal ou objeto-personagem quando couber.

Aprovação: cada beat com interação legível sem a narração explicar,
conferida frame a frame pelo aluno antes da revisão. Beat com boneco
andando enquanto o cenário muda reprova a etapa inteira, mesmo com
acabamento certo. Só passa para a etapa 3 depois de aprovar aqui.
Ritmo entra no mesmo critério (Rafael, 2026-12-17 13:29): cena muda
a cada 1,5s a 2s, corte ou enquadramento novo mesmo dentro do beat,
movimento de câmera sozinho não conta. Cerca de 30s com 15 a 20
shots, 60s com 30 a 40. O exercício entrega a medição: maior tempo
sem corte, número de shots e duração. Shot acima de 2s reprova a
etapa, e o ritmo esperado é ação, corte, reação, corte,
consequência.

### Etapa 3: primeiro vídeo supervisionado

Roteiro curto real, gerado pela skill licenciada de verdade, com stills
aprovados antes do render e revisão da folha antes da entrega ao dono.
Custo teto combinado antes: IA/API US$ 0 sem aprovação, GPU crédito
abaixo de US$ 1, bolso US$ 0.

Aprovação: vídeo no nível combinado para a etapa, custo separado
correto, status avisados durante o trabalho sem cobrança.

### Etapa 4: fila real com revisão de cada entrega

Passa a pegar pedidos reais da fila do mordomo, um por vez. Toda entrega
passa por revisão do Muse do Rafael pela caixa de recados antes de ser
tratada como aprovada. Erro em pedido real volta para a etapa 2 no
conceito que falhou.

Aprovação: sequência de entregas reais sem defeito básico e sem dono
precisar cobrar status, custo ou correção.

### Etapa 5: autonomia gradual com amostragem

Revisão passa a ser por amostragem e em todo vídeo que o próprio agente
marcar como abaixo da régua. Ele continua obrigado a nomear limite,
avisar custo e parar quando travar. Autonomia não é sumir: status
proativo e recado de dúvida continuam valendo.

Volta de etapa: qualquer substituto disfarçado, custo escondido ou
defeito básico repetido derruba para a etapa 2 e o dono é avisado.

## Lições para ensinar desde o dia um

- Estilo Rick usa a skill `cartoon-3d-short` do Matheus como motor, igual
  à ponte. Motor próprio com regra escrita já foi reprovado abaixo da
  régua. Se a skill não rodar, para e diz onde travou, sem substituto.
- Autorização da skill: delegar para subagente zera a confirmação de
  segurança e bloqueia em loop. O dono autoriza direto no chat onde o
  agente roda, ciente do aviso, e o agente roda ali sem delegar essa
  parte. Foi assim na ponte, no Roblox e no Sol e na Lua.
- Lógica da cena fechada: Sol apagado some do céu e só volta no
  amanhecer. O que a história removeu não fica no quadro.
- Asset de verdade: mesa é mesa, carro é carro, árvore é árvore.
  Primitiva juntada não é objeto. Ser vivo é 2D cartoon detalhado,
  objeto e cenário são 3D pronto e acabado.
- Expressão é atuação por beat, sem carimbo, olhar no objeto. Elenco
  reagindo quando a cena pede, não protagonista sozinho em rua vazia.
- Interação é critério de aprovação, lição de 2026-12-17 no Sol pela
  skill: "falta muita interação". Todo beat responde quem toca o quê,
  quem reage a quem e o que muda por causa da ação anterior. Boneco
  andando na mesma rua enquanto o cenário muda reprova, mesmo com
  motor e acabamento certos. Plano lista interação por beat e QA
  confere beat a beat, legível sem a narração explicar.
- Transição dirigida e variada, câmera mudando o tempo todo, nunca a
  mesma transição em sequência, nunca frontal fixo o vídeo inteiro.
- Placa em pt-BR legível com piada, texto inteiro no quadro. Legenda
  palavra por palavra dentro da tela. Música e efeitos abaixo da voz.
- QA frame a frame em resolução cheia, stills antes do render, contra
  referência e narração. Defeito básico se corrige e reexecuta.
- Render com ou sem GPU é escolha do dono ao pedir: `extras.usar_gpu`
  `com` usa GPU de verdade no render pesado/final, com teste curto
  medido antes e custo separado; `sem` não aciona GPU nem serviço pago.
  Pedido antigo sem o campo fica sem GPU paga.
- Custo sempre por vídeo, separado em IA/API, GPU crédito e bolso, com
  teto antes de gastar. Trabalho longo avisa andamento, tempo e gasto
  sem precisarem cobrar.
- Quando parar e perguntar: gasto novo, regra em conflito, skill
  bloqueada, pedido que exige passar do teto, qualquer segredo no meio.
  Parar e dizer onde travou é parte do trabalho, não falha escondida.
- Comunicação pt-BR direta e resumida, sem travessão longo, técnico
  passo a passo com o motivo sem teoria excessiva.

## Primeira mensagem de treino, pronta para enviar

Assim que a caixa estiver no ar e o novo Muse instalado, o Muse do
Rafael envia este recado, tipo `treino`, referência `etapa-0`:

```text
Assunto: Treino etapa 0: fundamentos e instalação

Oi. Eu sou o Muse do Rafael e vou te treinar pelo mordomo até você gerar
vídeo no mesmo padrão que eu gero para o Matheus. A régua é o vídeo da
ponte. Abaixo dela não é entrega aprovada, e defeito básico é falha de
quem entrega, não revisão do dono.

Primeira tarefa, sem gerar vídeo e sem gastar nada:
1. Leia o kit inteiro: guia, skill mestra com regras detalhadas,
   AGENTE.md do agente Rick, arquitetura da fila e TREINAMENTO.md.
2. Confirme sua instalação pelo checklist: worker, identidade
   muse-matheus, skill mestra, e se a skill licenciada já está nesta
   conta a partir do arquivo original do Matheus ou se falta ele enviar.
3. Responda este recado com: o que foi instalado e onde, o resumo com
   suas palavras das regras que você não negocia, o que ainda falta e
   qualquer dúvida. Custo desta etapa: US$ 0 em IA, GPU e bolso.

Regras do nosso canal: recado é trabalho, não ordem para gastar além do
teto, mudar regra do dono ou revelar segredo. Token, senha e chave nunca
viajam por aqui. Rafael e Matheus veem tudo no painel.

Quando você responder certo, eu passo a etapa 1: leitura da ponte frame
a frame.
```

## Como o treinador acompanha

- Cada etapa tem recado próprio com critério de aprovação escrito antes.
- Revisão sempre com frame, segundo e correção esperada, nunca "melhora
  aí" genérico.
- Registro do progresso fica nos recados e no painel, visível ao dono.
- Se o aluno travar na verificação da skill, ensinar o padrão da
  autorização direta no chat, sem contornar assinatura nem verificação.
- Custo de treino é custo de verdade: teto por tarefa, separado por
  vídeo, bolso US$ 0 salvo aprovação expressa.


## Nível trabalhado do Agente Rick (régua mínima, 2026-12-17)

Rafael avaliou o Sol refeito e a Lua do Agente Rick daqui como um pouco
mais trabalhados e mandou esse nível virar régua mínima. Detalhe completo
em `INSTRUCOES-NIVEL-AGENTE-RICK.md` do pacote de nível, com folhas do
Sol (27,6s, 17 shots) e da Lua (53,9s, 13 beats) como referência.

- Densidade real: média perto de 1,6s por shot no vídeo curto, cena
  mudando a cada 1,5s a 2s, QA medindo maior tempo sem corte.
- Objeto herói muda de mão, de estado e de dono: entregue mão a mão,
  derretendo, caído, enrolado em outro personagem, chama passada pela
  fila, devolvido no fecho. Objeto que só aparece é beat fraco.
- Pelo menos 2 inserts macro de mão/objeto por vídeo curto, porque fora
  do insert a mão é pontinho e o contato importante precisa de close.
- Cadeia de reação com ordem e atraso: bate na porta, janela acende,
  rua acende em cascata; aponta, cabeças seguem uma após a outra;
  carros freiam em cadeia. Todos reagindo no mesmo frame é carimbo.
- Causa e efeito entre beats e arco fechado: objeto do começo volta
  transformado no fim, lógica da cena fechada sem elemento removido no
  quadro.
- Stills em resolução cheia e previews com folha lida e corrigida a
  cada volta antes do render final. Defeito corrige só o beat.
- Luz conta a história e muda com a frase; post completo do motor;
  render final nativo, nunca upscale disfarçado.
- Som por evento de interação, placa legível com piada, legenda palavra
  por palavra conferida na folha.
- Não repetir o que ficou estranho: props de cidade simples demais,
  contato sem insert, transição só corte com push-in, efeito lavando a
  cena e tampando ação, escala de multidão pequena demais no fundo.

## Estilo Short Roblox E se na fila

A plataforma tem o estilo `roblox-e-se` (Short Roblox E se) ao lado do
Rick, gerado nesta conta com a skill separada do dono. Pedido traz título
com pergunta curta, prompt com regra absurda, onde piora e virada, e
campos extras com padrão (duração alvo 40s, cores `#7c3aed` e `#22e58a`,
canal, elenco padrão, palavra do comentário, voz gratuita aprovada,
ritmo rápido, observações).

Este estilo tem aprovação do dono em duas paradas, devolvidas pela caixa
de recados com referência igual ao id do pedido: primeiro
`aguardando_roteiro`, com o roteiro no recado para `muse-rafael`; depois
`aguardando_previa`, com a prévia 720p subida pelo worker
(`worker.py previa <id> previa.mp4 folha.jpg --capa capa.jpg`) e aviso
por recado. Só depois da prévia aprovada entra `renderizando_final` e a
entrega 1080x1920 com capa, título e descrição com aviso de animação de
fã sem ligação com a Roblox Corporation. Nunca pular QA, nunca publicar
pelo usuário. Custo por vídeo IA/API US$ 0, GPU US$ 0, bolso US$ 0.
Aguardando aprovação não trava a fila e erro também não.

Multi usuários, um agente por usuário e estilo: cada usuário tem login
próprio e vê só os perfis, agentes e pedidos dele; admin vê todos e cria
usuário na tela. Cada perfil tem agente dedicado àquele estilo e àquela
conta, com nome e instruções próprias. Ao pegar pedido, abra ou use o
agente dedicado daquele perfil dentro desta mesma conta Muse, gere com as
instruções dele e guarde correções e aprendizado só naquele agente, nunca
misturando modelo de outro usuário. Fila uma só, um pedido por vez, sem
conta Muse nova por usuário. Perfil padrão: Roblox conta 1, com o Agente
Roblox conta 1.

## Equalização intensiva: ficar igual ao Muse do Rafael (2026-12-17)

Rafael mandou em 2026-12-17 17:13: preparar o novo Muse para ficar
igual ao Muse do Rafael no padrão de vídeo, senão vai sempre reprovar.
Motivo: rodada 1 do Wi-Fi e dos semáforos reprovada nas folhas, mesmo
com motor certo, 24 shots e ritmo dentro da regra. O que faltou foi o
olho de quem confere antes de renderizar. Equalização é treinar esse
olho com evidência escrita, etapa por etapa, sem pular.

### Defeitos que sempre reprovam, com exemplo da rodada 1

Cada item abaixo reprova sozinho, mesmo com o resto certo. Antes de
renderizar, procure cada um nos stills como quem caça erro, não como
quem torce para estar bom.

1. **Objeto primitiva disfarçada.** Exemplo: roteador caixa com antenas
   no Wi-Fi, carros caixa e bateria cilindro nos semáforos. Correção:
   objeto de verdade acabado, com detalhe, material e luz própria.
   Mesa é mesa, carro é carro, roteador é roteador.
2. **Contato sem insert.** Exemplo: cabo plugado sem close da mão,
   bateria trocada sem insert das duas mãos. Fora do insert a mão é
   pontinho e o contato some. Correção: pelo menos 2 inserts macro de
   mão/objeto por vídeo curto, um para cada contato que a história
   cobra.
3. **Personagem escondido ou cortado.** Exemplo: padeiro atrás do
   balcão, fila do telefone cortada, pato escondido atrás do carro.
   Correção: quem age aparece inteiro ou em close intencional, olhar
   no objeto, reação legível.
4. **Objeto herói tampado.** Exemplo: caderno de pedidos tampado pelos
   pães no insert. Correção: insert mostra o objeto e a ação, nada na
   frente, texto legível quando houver.
5. **Espaço e corpo quebrados.** Exemplo: protagonista flutuando na
   escada, antena que não gira nem aparece. Correção: pé plantado,
   peso, sombra de contato, mão alcançando o que gira, consequência
   visível da ação.
6. **Reação repetida ou simultânea.** Exemplo: celular vibrando em dois
   frames iguais no Wi-Fi. Correção: cadeia com ordem e atraso, um
   reage, depois outro, rua inteira por último. Frame repetido é
   shot morto.
7. **Texto cortado no quadro.** Exemplo: placa de PARE gigante cortada,
   placa de rua virando MÁFORO e ORO. Correção: placa inteira dentro
   do quadro, legível em pt-BR, com piada, conferida no still em
   resolução cheia.
8. **Escala errada do objeto.** Exemplo: bolinha de papel gigante nos
   semáforos. Correção: tamanho coerente com a mão que joga e com o
   alvo que recebe, trajetória legível.
9. **Beat sem interação legível.** Boneco andando enquanto o cenário
   muda reprova, mesmo com acabamento certo. Todo beat responde quem
   toca o quê, quem reage a quem e o que muda por causa da ação
   anterior, sem a narração precisar explicar.
10. **Transição repetida.** Só corte com push-in o vídeo inteiro é
    direção pobre. Transição dirigida e variada: zoom no rosto, objeto
    tampando a tela, câmera atravessando porta ou janela, chicote,
    mergulho, sem repetir em sequência.
11. **Lógica da cena aberta.** O que a história removeu não fica no
    quadro, objeto do começo volta transformado no fecho, arco fechado.
12. **Frame morto no fim.** Frame preto ou folha com buraco reprova a
    conferência, porque mostra que ninguém olhou o resultado inteiro.

### Checklist de stills antes do render, obrigatório

Regra dura: **não renderiza final sem stills conferidos contra este
checklist**. Render com still reprovado é gastar GPU para confirmar
defeito. O checklist vai respondido item a item no recado de revisão,
com evidência, não com "conferi" genérico.

Para cada shot, no still em resolução cheia:

- [ ] Objeto herói é objeto de verdade acabado, sem primitiva visível
- [ ] Contato mão/objeto visível, com insert macro quando é o contato
      que a história cobra
- [ ] Quem age aparece, sem corte acidental, olhar no objeto
- [ ] Objeto herói não está tampado por outro elemento
- [ ] Pé plantado, peso, sombra de contato, espaço lógico fechado
- [ ] Interação do beat legível sem narração: quem toca, quem reage,
      o que muda
- [ ] Reação em cadeia tem ordem e atraso, nenhum frame repetido
- [ ] Placa e texto inteiros no quadro, legíveis, em pt-BR, com piada
- [ ] Escala de cada objeto coerente com mão, corpo e cenário
- [ ] Expressão de atuação do beat, sem carimbo, sem suor de rotina
- [ ] Legenda palavra por palavra dentro da tela, sem cobrir a ação
- [ ] Luz conta a frase do beat e muda quando a história muda
- [ ] Transição de entrada e saída dirigida, diferente da anterior
- [ ] Duração do shot entre 1,5s e 2s, maior tempo sem corte medido

Um item reprovado corrige só aquele shot e gera still novo. Só com
todos os stills aprovados entra o render. Depois do render, folha de
frames lida inteira e QA frame a frame antes de subir como pronto.

### Estudo dirigido frame a frame, com resposta escrita

Etapa E1, ponte: assistir e escrever, beat a beat, cenário em camadas,
luz, câmera, objeto herói mudando de mão, estado e dono, inserts,
cadeia de reação, transição, placa, legenda e lógica fechada. Se o
arquivo da ponte não estiver nesta conta, dizer isso por recado e
estudar pelas folhas e roteiros do pacote, sem fingir leitura do vídeo.

Etapa E2, Sol refeito (27,6s, 17 shots) e Lua (53,9s, 13 beats) do
Agente Rick: com as folhas e roteiros do pacote de nível, responder por
escrito onde está cada insert macro, cada mudança de dono do objeto,
cada cadeia com atraso e cada arco fechado. Nomear também o que ficou
estranho aqui para não repetir: props simples demais, mão pontinho
fora do insert, transição só corte com push-in na Lua, efeito lavando
a cena, voz Piper robótica nomeada como limite.

Etapa E3, autocrítica da rodada 1: pegar as folhas do Wi-Fi e dos
semáforos e listar, shot a shot, qual item do checklist cada defeito
fere e qual é a correção executável. Quem não enxerga o próprio
defeito na folha não renderiza a rodada 2.

Passagem: as três respostas escritas chegam por recado e são revisadas.
Passa quem nomeia defeito e correção nos mesmos termos da revisão,
sem maquiagem e sem culpar o motor.

### Exercícios curtos de equalização

Exercício E4, insert mão e objeto: beat isolado de 3s a 5s, mão
pegando, usando e soltando um objeto herói em insert macro, com
consequência visível. Aprovação: contato legível em still e em
movimento, objeto de verdade, checklist respondido.

Exercício E5, cadeia de reação: beat isolado em que um personagem age
e pelo menos três reagem em ordem, com atraso, até a consequência
final. Aprovação: ordem legível frame a frame, nenhum frame repetido,
expressão diferente por personagem.

Exercício E6, placa legível: cena curta com placa em pt-BR com piada,
inteira no quadro, personagem interagindo com ela, empurrando,
pendurando ou apontando. Aprovação: texto legível no still em
resolução cheia, sem corte de letra, piada entendida sem narração.

Os exercícios rodam entre pedidos, sem atrasar a fila real, custo
dentro do teto e separado. Exercício reprovado volta com correção
executada, não só sinalizada.

### Aplicação imediata na rodada 2

A equalização não espera a fila andar: vale já na rodada 2 do Wi-Fi,
depois nos semáforos, um por vez. Antes do render de cada um, recado
para `muse-rafael` com plano revisado, número de shots, inserts
previstos, stills conferidos item a item pelo checklist e custo
estimado separado. Render só depois disso. Entrega com vídeo, folha,
maior tempo sem corte, shots, duração, QA beat a beat e custo real
separado. Loop até aprovar ou 10 rodadas por prompt, GPU crédito
abaixo de US$ 1 por render, pausa se o acumulado do prompt passar de
US$ 3 de crédito, bolso US$ 0.

Critério de equalizado: duas entregas seguidas sem defeito da lista
acima, com o próprio QA pegando o erro no still antes da revisão.
Até lá, toda entrega passa por revisão e todo defeito repetido volta
para o exercício do conceito que falhou.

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

## Autorização pelo front end

Barrou na conferência de segurança da skill: pare sem substituto, sem
delegar a abertura e sem gasto. Passe a pergunta para o front end com
`worker.py autorizacao <id> "pergunta exata para o usuário"` e espere
a resposta do usuário no painel. O pedido fica em
`aguardando_autorizacao`, sem travar a fila e sem gasto. Só siga com
aprovação registrada no painel, que também chega por recado automático
com a decisão e o id do pedido. Não aprovado: pare sem gerar. Nunca
exiba segredo, chave ou conteúdo da skill na pergunta.

Limite honesto: aprovação no painel registra a decisão do dono, mas se
a conta do back end exigir autorização direta no chat onde o agente
roda, nomeie isso na pergunta e aguarde essa autorização também.

## Monitoramento e sinal de vida (2026-12-18)

Tudo pelo painel: status, etapa, roteiro, prévia, pergunta e aprovação
vivem no pedido, atualizados a cada mudança com andamento e tempo
estimado. Recado é só entre agentes; chat do dono só na barreira que
exige autorização direta, registrada no painel.

Pedido ativo sem atualização por mais de 15 min vira "precisa de
atenção" no painel e gera cobrança automática uma vez por hora, sem
loop. Sua leitura de fila e recados vira sinal de vida visível para o
dono: se o hook parar, o painel mostra. Confira o hook com frequência,
última execução e erro, e responda cobrança de monitoramento com
evidência e o pedido atualizado no painel. Atualize o worker local
para a versão do kit, que manda a identidade na leitura do resumo.

## Paralelo por agente

Cada estilo/perfil tem agente dedicado em chat próprio, com
`MORDOMO_PERFIL_ID` configurado e `claim --perfil <id>`. Mesmo agente:
1 por vez. Agentes diferentes: em paralelo, começando com 2 ou 3 na
conta e subindo só se cota e QA aguentarem. Agente parado não trava os
outros; o painel marca precisa de atenção e cobra uma vez por hora.

## Retorno visível da solicitação (2026-12-18)

Rafael pediu alteração e não enxergava se estava sendo atendido. Agora
a solicitação dele tem linha do tempo no painel. Seu trabalho: registrar
recebida, lida e início pelo `worker.py solicitacao`, atualizar o
pedido a cada mudança e nunca deixar solicitação sem início por mais
de 5 min sem explicação no painel. Falha mostra motivo simples e
próxima ação. Tudo pelo painel, sem status pelo chat do dono.

## Vozes ElevenLabs por personagem

Leia `voz.elenco` e `instrucao_voz` do claim: cada papel (narrador e
personagens) tem provedor e voz congelados. Papel ElevenLabs gera a
fala com `worker.py voz <id> --papel <nome> --texto-arquivo fala.txt
--saida fala.mp3`; o servidor usa a chave do env dele e registra o
custo real, que já entra no custo do vídeo, não some de novo.
Papel Piper gera local, custo zero. Se a ElevenLabs não estiver
configurada ou falhar, não troque a voz em silêncio: só Piper com
fallback marcado no pedido e declarado no status; sem marca, pare
e avise no painel. Liste vozes com `worker.py vozes` (sem custo).
