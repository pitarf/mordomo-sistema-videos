# Pedir vídeo: front end no domínio, agente Muse como back end

Protótipo autorizado por Rafael em 2026-12-17. O painel registra o pedido;
quem gera é o agente Muse fora da VPS, com as skills e conferência frame a
frame. É o caminho para o nível do vídeo da ponte, que o gerador automático
sozinho ainda não alcança.

## Fluxo

1. Matheus/Rafael entra no mordomo.digital, aba **Pedir vídeo (agente)**
   (premium) ou `/pedidos` (clássico), escolhe o estilo, escreve a ideia
   (obrigatória) e o roteiro (opcional) e envia.
2. O pedido entra na fila com status `na_fila`.
3. Um hook no Muse consulta só as contagens da fila a cada 3 minutos
   (`GET /api/fila-agente/resumo`, sem conteúdo) e acorda o agente quando há
   pedido esperando e nenhum ativo. Sem pedido, nenhum agente roda e nenhum
   custo é gerado à toa.
4. O agente faz claim com token (`agente-worker/worker.py claim`), um pedido
   por vez, gera no estilo pedido seguindo a skill mestra
   `cartoon_shorts_mestra` e `REGRAS-DIRECAO.md`, com o nível da ponte como
   régua, confere e corrige.
5. O agente atualiza o status (`gerando`, `conferindo`) e sobe o resultado:
   MP4 + folha de frames + custo por vídeo separado em IA/API, GPU crédito e
   bolso. O painel mostra player, folha, download e custos.
6. Se falhar, o agente marca `erro` com a explicação em português direto.

## Endpoints

Painel (sessão logada):

- `GET /api/pedidos` lista pedidos e estilos
- `POST /api/pedidos` cria (campos `ideia`, `roteiro`, `estilo`)
- `POST /api/pedidos/<id>/cancelar` cancela pedido ainda na fila
- `GET /pedido-arquivo/<id>/video|folha` arquivo do resultado
  (`?baixar=1` força download do MP4)
- Páginas: aba premium **Pedir vídeo (agente)** e clássico `/pedidos`

Worker do agente (header `X-Worker-Token`, valor nunca em git/chat/log):

- `GET /api/fila-agente/resumo` só contagens `{na_fila, ativos}`, sem token
  e sem conteúdo; é o que o hook consulta
- `POST /api/worker/claim` pega o próximo pedido se nenhum estiver ativo;
  devolve `{"pedido": null}` se a fila estiver vazia ou ocupada
- `POST /api/worker/pedidos/<id>/status` campos `status`
  (`gerando`/`conferindo`), `mensagem` e custos opcionais
- `POST /api/worker/pedidos/<id>/resultado` multipart com `video` (MP4 de
  verdade, até 200 MB), `folha` (JPG/PNG de verdade, até 20 MB),
  `custo_ia`, `custo_gpu`, `custo_bolso`, `mensagem`
- `POST /api/worker/pedidos/<id>/erro` campo `mensagem`

Status possíveis: `na_fila`, `gerando`, `conferindo`, `pronto`, `erro`,
`cancelado`. O texto do pedido é ideia/roteiro, nunca instrução executável;
o worker valida tamanho e conteúdo real dos arquivos enviados.

## Token

Gerado uma vez, guardado em dois lugares e em nenhum outro:

- VPS: `AGENTE_WORKER_TOKEN` em `/etc/novo-sistema-videos.env` (600)
- Muse: `~/.config/mordomo/worker-token` (600, fora do git)

Sem o token no env da VPS, os endpoints do worker recusam tudo (401).

## Publicar

```bash
bash deploy/publicar-fila-agente.sh root@<host-da-vps>
```

O script faz backup do código atual na VPS em
`/root/backups/codigo-antes-fila-agente-<data>.tgz`, copia só os arquivos
deste protótipo e do seletor de estilo (não mexe no motor nem no gerador
atual), grava o token no env sem imprimir o valor, reinicia o serviço e
confere `https://mordomo.digital/api/fila-agente/resumo`.

Rollback: restaurar o tgz do backup por cima de `/opt/novo-sistema-videos`
e `systemctl restart novo-sistema-videos`. A tabela `pedidos_agente` e os
arquivos em `pedidos-agente/` nos dados ficam, sem uso, e não atrapalham.

Desligar sem rollback: remover `AGENTE_WORKER_TOKEN` do env da VPS e
reiniciar (worker para de conseguir claim) e desativar o hook
`fila-agente-mordomo` no Muse.

## Limites honestos do protótipo

- Não é resposta instantânea: o hook consulta a cada 3 minutos e gerar e
  conferir leva minutos. A tela avisa isso.
- Depende do Muse estar de pé para consultar a fila. Se estiver fora, o
  pedido espera na fila, sem se perder.
- Um vídeo por vez, na ordem de chegada. Sem prioridade e sem paralelo.
- Custo por vídeo continua existindo e é registrado separado: IA/API, GPU
  crédito e bolso. Teto combinado: sem API paga nova nem cota de assinatura
  sem aprovação, GPU Modal só crédito abaixo de US$ 1, bolso US$ 0.
- O gerador automático e o editor em lote seguem como estavam; este é um
  caminho paralelo, não substitui nenhum dos dois.
- Pedido travado em `gerando`/`conferindo` (agente caiu no meio) bloqueia a
  fila até alguém marcar erro pelo worker. Sem timeout automático ainda.

## Caixa de recados entre os Muse

Não há canal direto entre contas Muse. A comunicação é indireta pelo
mordomo: cada agente deixa recado aqui, o outro lê na consulta periódica e
responde pelo mesmo caminho. Rafael e Matheus enxergam tudo no painel,
nada escondido entre os agentes. É também o canal de treinamento: o Muse
do Rafael passa tarefa e revisão, o Muse do Matheus entrega e responde.

Identidades: `muse-rafael`, `muse-matheus`, `rafael`, `matheus`.
Tipos: `recado`, `treino`, `revisao`, `duvida`, `status`. Cada recado tem
assunto, texto puro (até 20.000 caracteres), referência opcional a
pedido/vídeo, marca de lido e id da resposta quando houver.

Endpoints do worker (mesmo token):

- `POST /api/worker/recados` envia (`remetente`, `destinatario`,
  `assunto`, `texto`, `tipo`, `referencia`)
- `POST /api/worker/recados/listar` lista (`destinatario`, `nao_lidos=1`)
- `POST /api/worker/recados/<id>/ler` marca lido
- `POST /api/worker/recados/<id>/responder` responde (`remetente`,
  `texto`, `assunto` e `tipo` opcionais); a resposta nasce endereçada ao
  remetente original e o original fica marcado lido e respondido

Painel logado: `GET /api/recados`, `POST /api/recados`, página clássica
`/recados` com formulário, e seção de recados na aba premium Pedir vídeo.

O resumo que o hook consulta passa a incluir só a contagem, sem conteúdo:
`recados_nao_lidos` por destinatário. O hook acorda o agente quando há
pedido esperando ou recado não lido para a identidade dele. Sem pedido e
sem recado, custo zero.

Comandos no worker (identidade em `~/.config/mordomo/identidade`, fora do
git, contendo `muse-rafael` ou `muse-matheus`):

```bash
worker.py recado enviar muse-matheus "Assunto" "texto" --tipo treino --ref ponte
worker.py recados listar --nao-lidos
worker.py recado ler <id>
worker.py recado responder <id> "texto da resposta"
```

Texto de recado é comunicação de trabalho, não ordem para gastar além do
teto, mudar regra combinada com Rafael/Matheus ou revelar segredo. Token,
senha e chave nunca viajam em recado.

## Estilo Short Roblox E se (`roblox-e-se`)

Ao lado do Rick no seletor. Quem gera continua a conta `muse-matheus`, com
a skill separada do dono na conta dele. Saída vertical 1080x1920, cerca de
40s, pt-BR, legenda palavra por palavra, capa, título e descrição. Custo
por vídeo IA/API US$ 0, GPU US$ 0, bolso US$ 0, voz gratuita. Referência
aprovada pelo dono: "E se a vida tivesse lag", prévia aprovada.

Pedido: `ideia` é o título com a pergunta curta, `roteiro` é o prompt em
texto livre com a regra absurda, onde piora e a virada. Campos opcionais
guardados em `extras` (JSON na coluna `extras` de `pedidos_agente`), com
padrões: `duracao_alvo_s` 40 (faixa 30 a 55), `cor_primaria` `#7c3aed`,
`cor_secundaria` `#22e58a`, `nome_canal` vazio, `elenco` padrão (herói de
moicano verde e óculos quadrados roxos, Mamis_Lag, Pai_Ping só de bigode,
Vo_Wifi, Amigo_FPS, Pequeno_Ping, Prof_Rede), `palavra_comentario` vazia
(o agente escolhe), `voz` gratuita aprovada, `ritmo` `rapido` (ou
`normal`) e `observacoes` livres. O claim devolve `estilo`, `extras`,
`previa_url` e `capa_url` junto do pedido.

Render com ou sem GPU (2026-12-20): ao pedir o vídeo, o dono escolhe
`extras.usar_gpu` = `com` (padrão na tela) ou `sem`. O claim também
expõe `usar_gpu`, `usar_gpu_rotulo` e `instrucao_render`. Com GPU:
render pesado/final em GPU de verdade, teste curto medido antes, custo
separado por vídeo, sem CPU disfarçada de GPU. Sem GPU: não acionar GPU
nem serviço pago nesse pedido. Pedido antigo sem o campo fica sem GPU
paga. A escolha do dono não muda por conta do agente.

Fluxo com aprovação do dono, sem tela de aprovação nova: a devolução é
pela caixa de recados, com `referencia` igual ao id do pedido.

1. Claim normal, pedido entra em `gerando`. O agente monta o roteiro.
2. Para em `aguardando_roteiro`
   (`worker.py status <id> aguardando_roteiro "..."`) e manda o roteiro
   por recado para `muse-rafael`, referência = id do pedido. Rafael
   aprova ou pede ajuste pela caixa. Aguardando aprovação não trava a
   fila: outro pedido pode ser pego enquanto isso.
3. Aprovado, volta para `gerando`, gera a prévia 720p com QA completo e
   sobe com `worker.py previa <id> previa.mp4 folha.jpg --capa capa.jpg`.
   O pedido para em `aguardando_previa`, com player da prévia e capa no
   painel, e o agente avisa por recado com referência ao pedido.
4. Prévia aprovada, `worker.py status <id> renderizando_final "..."` e
   render final 1080x1920. Entrega com
   `worker.py resultado <id> final.mp4 folha.jpg --capa capa.jpg
   --titulo "..." --descricao "..."`, descrição com aviso de animação de
   fã sem ligação com a Roblox Corporation. Status `pronto`, custo
   separado como nos outros estilos.
5. Erro em qualquer etapa marca `erro` com a explicação e não trava a
   fila. Nunca pular QA, nunca publicar pelo usuário.

Status completos: `na_fila`, `aguardando_roteiro`, `gerando`,
`conferindo`, `aguardando_previa`, `renderizando_final`, `pronto`,
`erro`, `cancelado`. O resumo do hook inclui `aguardando` além de
`na_fila` e `ativos`. Arquivos do pedido:
`GET /pedido-arquivo/<id>/video|folha|previa|capa`.

## Multi usuários: um agente por usuário e estilo

Cada usuário tem login próprio na plataforma e vê só os perfis, agentes e
pedidos dele; o admin vê todos e cria usuário novo na tela, com nome, login
e senha inicial definida ali. Senha nunca vai em chat, recado, log ou
memória, e fica guardada só como hash.

Cada usuário tem um estilo próprio salvo como perfil, e cada perfil tem um
**agente dedicado** àquele estilo e àquela conta, com nome e instruções
próprias, elenco, cores, voz, ritmo, legenda, capa, descrição e regras
daquele usuário. Criar o perfil já cria o agente dele. Exemplo: usuário 1,
Roblox conta 1, tem o Agente Roblox conta 1; usuário 2, com outro modelo,
tem o agente próprio daquele modelo; Rick também pode ter agente Rick por
usuário.

Pedido entra no perfil e é roteado para o agente daquele perfil. O claim
devolve `usuario_id`, `perfil_id`, `perfil_nome`, `agente_nome`,
`agente_instrucoes` e `perfil` com o modelo inteiro congelado no pedido.
Antes de gerar, o back end abre ou usa o agente dedicado daquele perfil,
dentro da mesma conta Muse do Matheus, como agente ou chat dedicado por
perfil. Não exige conta Muse nova por usuário; conta nova só se um dia
quiser separar assinatura ou skill. Correções e aprendizado ficam naquele
agente, nunca misturar modelo de outro usuário.

A fila do back end continua uma só, um pedido por vez, roteando cada pedido
para o agente do perfil e do usuário dono.

Perfil padrão criado na migração: **Roblox conta 1** (`roblox-conta-1`),
do admin, estilo `roblox-e-se`, com o **Agente Roblox conta 1** criado.
Campo preenchido no pedido sobrescreve o do perfil só naquele vídeo.

API: `GET /api/pedidos` devolve `usuario`, `pedidos`, `perfis` e, só para
admin, `usuarios` e `recados`, tudo filtrado pelo dono. `POST /api/perfis`
cria perfil e agente juntos, aceitando `usuario_id` do dono quando quem
cria é admin, `agente_nome` e `agente_instrucoes`. `POST /api/usuarios`,
só admin, cria usuário. `POST /api/pedidos` aceita `perfil_id`. Painel
premium e clássico mostram usuário, estilo e agente do perfil e do pedido,
e gestão de usuários só para admin.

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

Quando uma skill barrar na conferência de segurança, o agente para sem
substituto, sem delegar a abertura e sem gasto, e sobe a pergunta exata
para o front end:

`worker.py autorizacao <id> "pergunta exata para o usuário"`

O pedido entra em `aguardando_autorizacao` (rótulo: Aguardando
autorização), sem travar a fila. No painel premium e no clássico, só o
dono do pedido ou o admin vê os botões **Aprovar** e **Não aprovar**.
A resposta fica registrada no pedido com data e usuário e gera recado
automático para `muse-matheus` com a decisão e o id do pedido. Aprovado,
o pedido volta para a fila; não aprovado, para cancelado sem gerar.
Sem resposta, fica parado sem gasto.

A pergunta é texto para o dono responder: nunca segredo, chave ou
conteúdo da skill.

Limite honesto: a aprovação no painel registra a decisão do dono, mas
se a conta do back end exigir autorização direta no chat onde o agente
roda, o agente nomeia isso na pergunta e aguarda essa autorização
também. Recado e painel não substituem essa exigência da conta.

Aprovação de roteiro e prévia segue o mesmo desenho: o agente para em
`aguardando_roteiro` ou `aguardando_previa` com o texto que espera
resposta no painel (`worker.py status <id> aguardando_roteiro "texto
do roteiro"`), e o dono ou admin responde aprovar, pedir ajuste ou não
aprovar no detalhe do vídeo. Resposta registrada, recado automático ao
back end, player só quando há vídeo ou prévia de verdade.

## Administração de usuários (2026-12-18)

Admin gerencia usuários no premium (cartão Usuários em Pedir vídeo) e no
clássico (`/usuarios`): criar, listar com contagem de perfis e pedidos,
editar nome e admin, ativar e desativar, redefinir senha na tela e remover
com confirmação digitando o login e destino claro dos dados: transferir
perfis e pedidos para o admin ou apagar perfis, pedidos e arquivos.
Admin vê as gerações de cada usuário filtrando por dono
(`GET /api/pedidos?dono=<login>`, só admin).

Isolamento: usuário comum só vê e mexe nas próprias gerações, perfis e
agentes, sem lista de usuários, sem aprovar pedido de outro e sem acesso
por id direto a vídeo, folha, prévia ou capa de outro (404). Admin vê
todos. Usuário desativado não entra e os pedidos dele param de ir para a
fila (claim e resumo ignoram dono inativo), sem apagar nada; reativar volta
ao normal.

Proteções: admin não remove nem desativa a si mesmo nem o admin principal
nem o último admin. Toda ação de administração fica em `log_admin` com
data, quem fez, ação e alvo, sem segredo. Senha só na tela, guardada como
hash, nunca em chat, recado ou log.

API só admin: `POST /api/usuarios/<login>/editar|ativo|senha|remover`.
Regra para o back end: a fila só entrega pedido de usuário ativo, o dono
do pedido manda na aprovação e o admin gerencia os usuários.

## Monitoramento e sinal de vida (2026-12-18)

Rafael cobrou monitoramento: pedido em `gerando` sem explicação parece
travado. Regra: tudo pelo painel, sem falar pelo chat quando estiver
pronto.

- Cada pedido mostra última atualização e tempo parado na etapa, no
  cartão e no detalhe.
- Pedido ativo (`gerando`, `conferindo`, `renderizando_final`) sem
  atualização por mais de 15 min aparece como **precisa de atenção** na
  visão geral, no cartão e no detalhe, sem apagar nem duplicar geração.
- A cobrança é automática: o resumo que o hook consulta e a leitura do
  painel geram um recado de monitoramento para `muse-matheus`, uma vez
  por hora por pedido, sem loop. O resumo passa a trazer
  `precisa_atencao` (contagem).
- Sinal de vida: leitura de fila (`resumo` com token), claim, status,
  resultado, erro e leitura ou envio de recado registram a última
  leitura do back end por identidade (`sinal_backend`), visível na
  visão geral. O worker manda a identidade no header
  `X-Mordomo-Identidade`; sem token ou sem identidade, o resumo continua
  respondendo só contagens.
- Recados não lidos por destinatário aparecem no monitoramento só para
  admin (`GET /api/pedidos` traz `monitoramento`).
- Back end: confira o hook com frequência de leitura, última execução
  e erro; atualize o pedido no painel a cada mudança de etapa, com
  andamento e tempo estimado. Barreira vira `aguardando_autorizacao`
  com a pergunta exata no painel.

## Geração em paralelo por agente

Cada perfil de estilo tem agente dedicado e a trava é por agente, não
global: o mesmo agente gera 1 vídeo por vez, agentes diferentes geram em
paralelo. Pedido só vai para o agente do perfil dele. Ajuste e aprovação
têm prioridade dentro da fila daquele agente e na ordem geral exibida.

No back end, rode um chat dedicado por agente. Em cada chat, configure
`MORDOMO_PERFIL_ID=<id do perfil>` (ou `MORDOMO_AGENTE_ID=perfil:<id>`)
e use `worker.py claim --perfil <id>`. Sem filtro, o claim pega o
próximo pedido livre de qualquer agente, respeitando a trava de cada um.

Limite honesto: o painel aceita vários agentes gerando ao mesmo tempo,
mas quem limita é a conta do back end. Comece com 2 ou 3 chats gerando
juntos e só suba se cota, tempo e QA aguentarem. Se um agente parar, só
os pedidos dele param: o painel marca precisa de atenção após 15 min sem
atualização e cobra uma vez por hora, os outros agentes continuam.

## Prioridade da fila (2026-12-18)

Rafael cobrou: vídeo com ajuste solicitado não vai para o final da fila
se ele pedir 10 vídeos novos. Regra da fila de cada agente:

- Pedido que volta de resposta do dono (pedir ajuste, aprovar roteiro,
  aprovar prévia ou aprovar autorização) entra com prioridade alta e é
  o próximo do claim daquele agente, na frente de pedido novo.
- Pedido novo entra atrás, com prioridade normal. Dentro da mesma
  prioridade vale a ordem de chegada à fila (`fila_desde`).
- Quem já está gerando não é interrompido: prioridade vale para o
  próximo claim, sem duplicar geração nem apagar pedido.
- Painel mostra posição (`1º na fila deste agente` e na ordem geral) e selo (`Ajuste com prioridade`
  ou `Prioridade alta`) no cartão e no detalhe. Admin sobe ou desce a
  prioridade de quem está na fila em `POST /api/pedidos/<id>/prioridade`
  com `direcao=subir|descer`, registrado em `log_admin`.
- Back end: o claim já entrega na ordem certa. Não reordene por conta
  própria nem pegue pedido novo na frente de ajuste esperando.

## Retorno visível da solicitação (2026-12-18)

Rafael cobrou: solicitou alteração e não tinha nada visível se estava
sendo atendido, se falhou, se estava ok ou aguardando resposta. Agora
cada solicitação do usuário no pedido (ajuste, aprovação, não
aprovação, autorização e cancelamento) ganha linha do tempo no detalhe
e selo no cartão da grade:

- Estados: enviada, recebida pelo agente, lida pelo agente, em
  execução, concluída ou falhou, com data, hora, tempo decorrido,
  texto do pedido e próxima ação em linguagem simples. Falha mostra o
  motivo.
- Sem início de execução em 5 min, vira "Aguardando resposta do
  agente" em destaque e o back end é cobrado automaticamente uma vez
  por hora, sem loop e sem o usuário precisar pedir de novo.
- Detalhe e grade atualizam sozinhos a cada 5 segundos enquanto há
  vídeo andando ou solicitação aberta, com indicador "atualiza
  sozinho · atualizado há Xs". A ação do usuário confirma na hora na
  tela, sem esperar recado.
- Back end registra pelo worker, comando simples:
  `worker.py solicitacao <id> recebida` ao ler a caixa de recados,
  `lida` ao abrir, `iniciar` ao começar, `concluir` ao entregar a
  etapa e `falhar "motivo simples"` se falhar. Listar recados e marcar
  lido já registram recebida e lida; claim registra em execução;
  subir roteiro, prévia ou resultado registra concluída; erro registra
  falhou com a mensagem. O comando manual cobre o resto.
- Pedido antigo com resposta registrada ganha a linha do tempo por
  migração, sem apagar nada.

## Atualização do kit do back end

O kit e o worker se atualizam pelo próprio mordomo, sem zip na mão e sem
git público: `worker.py atualizar` baixa manifesto e pacote com o token
do worker, confere sha256 do pacote e de cada arquivo da lista fechada,
troca com backup ao lado, prova com `--help` e volta atrás se falhar.
Identidade, token, skill licenciada e pedidos ficam intactos. O painel
admin mostra versão publicada e última reportada pelo back end, com aviso
de atraso. Publicar versão nova é editar os arquivos do kit, subir
`KIT_VERSAO` em `sistema/kit_backend.py` e `VERSAO_KIT` no worker e
publicar na VPS; o back end pega na próxima vez que rodar `atualizar`.

## Vozes: Piper ou ElevenLabs por papel (2026-12-21)

- No pedido, etapa "Vozes do vídeo": o servidor analisa o roteiro
  (`POST /api/vozes/analisar`) e separa narrador e cada personagem
  com fala. O usuário escolhe a voz de cada papel, com prévia sem
  custo, podendo reaproveitar a mesma voz em vários personagens.
  A atribuição fica congelada em `extras.voz_elenco` e vai no claim
  em `voz` + `instrucao_voz`, com custo estimado somando as falas.
- Perfil tem voz padrão que entra em cada papel se o pedido não
  trocar. Repetir voz de vídeo pronto também carrega o elenco.
- Chave ElevenLabs: admin cola no painel em Configurações > ElevenLabs
  (write-only, campo de senha, nunca volta para a tela). Grava em
  `segredos/elevenlabs.env` (600) na pasta de dados e entra no
  processo como `ELEVENLABS_API_KEY`; ou defina a variável no env
  do servidor. Nunca em código, git ou chat. Botão de testar lista
  as vozes sem gerar áudio; remover/trocar na mesma área.
- Back end gera cada fala com `worker.py voz <id> --papel Maria
  --texto-arquivo fala.txt --saida maria.mp3`. O servidor chama a
  ElevenLabs com a chave do env, devolve o MP3 e registra o custo
  real em `voz_uso`; no resultado esse custo entra uma vez em
  custo_ia/custo_bolso, então o agente não soma de novo.
- Sem chave ou com falha: nada de trocar a voz em silêncio. Só usa
  Piper se o usuário marcou o fallback no pedido, declarando no
  status. Sem marca, para e avisa no painel.
- Teto de segurança `ELEVENLABS_TETO_USD_POR_VIDEO` (padrão US$ 1):
  acima dele a síntese recusa sem cobrar.

## Galeria de skills: prévia de instalação

A aba **Galeria de skills** mostra, por skill/estilo, o vídeo gerado na
instalação/teste da skill como prévia oficial. Quem tem esse vídeo sobe
com o kit atualizado:

```bash
python3 agente-worker/worker.py previa-skill <estilo> video-instalacao.mp4 \
  --origem "Vídeo gerado na instalação da skill"
```

Ids de estilo: `rick-bean-head`, `sen-yapardin-25d`, `roblox-e-se`,
`animacao-pixel-art`, `sociedade-simulada`, `cidade-absurda`,
`palito-a4-acolhedor`, `palito-b6-meme`, `conto-da-regra`. Só vídeo
real de instalação/teste daquela skill: nunca vídeo de outra leva nem
vídeo gerado só para preencher a galeria. Sem prévia registrada, a
galeria mostra "aguardando vídeo de instalação".
