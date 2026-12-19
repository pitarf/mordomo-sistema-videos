# Novo sistema de vídeos (painel + IA diretora + render na Modal)

Painel web + fila + biblioteca + edição por trecho, com **IA diretora**
e render de verdade na GPU temporária Modal T4: o prompt entra, a IA
dirige cena por cena, escreve o código das cenas, confere os stills com
visão, corrige a incoerência e só então o vídeo completo é renderizado.

## Render real (padrão)

Fluxo de cada vídeo: ideia/roteiro -> IA diretora escreve/expande o
roteiro para a duração pedida e dirige cada beat (cenário, objeto herói
de verdade, ação com interação, expressão, câmera, transição) ->
narração Piper local gratuita com velocidade ajustada à duração alvo ->
IA escreve o código das cenas usando o kit de peças (`motor/kit.js`) ->
stills por beat na Modal T4 -> IA com visão confere cada still contra a
frase e corrige o código (até `DIRETOR_MAX_RODADAS` rodadas) -> render
completo na Modal T4 -> música e efeitos sintetizados mixados a -6 dB
da voz -> QA final (frame congelado, tela preta, loudness) -> folha de
frames -> pronto
com custo de IA e de GPU registrados separados, por vídeo.

- Motor em `motor/` (Three.js, boneco 2D do rig próprio, cenário 3D em
  camadas, objeto herói gigante por beat, câmera e transição por beat,
  legenda palavra por palavra). Worker em `motor/modal_app.py`.
- Travas: teto de crédito bem abaixo de US$ 1 por vídeo, US$ 0 do
  bolso, aborta se o WebGL cair para software, stills reprovados no QA
  impedem o render completo.
- Edição por trecho re-renderiza o vídeo com a nova direção nos beats
  afetados, preservando a versão anterior.
- Prova ponta a ponta: `teste-render-real-relogio.mp4` (20s, roteiro
  novo criado pelo painel, 89s do pedido ao pronto, US$ 0,017 de
  crédito, US$ 0 do bolso) e `folha-teste-render-real.jpg`.
- A direção determinística antiga (objeto por palavra-chave em cena
  genérica) foi substituída pela IA diretora em 2026-12-16, depois que
  os vídeos gerados pelo painel saíram incoerentes. O motor genérico
  segue só como fallback sem código de cena e no modo de exemplo.
- Incorporado da skill cartoon-audio-short em 2026-12-16: movimento vivo
  (câmera com creep/smootherstep/roll com critério, boneco respirando e
  piscando, easing antecipação/impacto/mola no kit, movimento secundário),
  contorno de tinta e textura pintada nas peças, profundidade de campo
  seletiva em close, vinheta/grade, música + SFX por evento a 50% do nível
  da voz (-6 dB RMS gated, picos limitados, sting na virada), armadilhas
  do quadro vertical no prompt/QA da diretora, QA final de congelado/
  preto/loudness e roteiro com fórmula gancho -> escalada -> virada ->
  frase final. Mantidos: legenda palavra por palavra, Piper sem
  ElevenLabs, objeto de verdade e render na Modal T4.
- Segurança: o código gerado pela IA roda só no Chromium isolado do
  worker Modal, sem rede/import (validado antes), nunca na VPS. Tetos:
  IA `DIRETOR_TETO_USD` por vídeo, GPU crédito/bolso como antes.

## Stack e por quê

**Python só com biblioteca padrão** (`http.server` + `sqlite3`), sem pip,
sem build, sem `node_modules`. Para um usuário e fila de um vídeo por vez,
isso roda em qualquer VPS Ubuntu com `python3 app.py` e tem menos peça
para quebrar, atualizar ou pagar do que FastAPI/Node. Se um dia precisar
de vários usuários simultâneos, a troca natural é FastAPI mantendo o
mesmo banco e os mesmos contratos.

## Como rodar local

```bash
cd ~/workspace/novo-sistema-videos
PAINEL_SENHA="uma-senha-sua" python3 app.py
# abra http://127.0.0.1:8765  (usuário padrão: rafael)
```

No modo de exemplo (`RENDER_MODO=local-exemplo`), a primeira subida cria
a leva de demonstração com os V7. No render real não semeia nada, para
não disparar render sem pedido.

Senha fixa com hash (recomendado fora do teste local):

```bash
python3 -m sistema.auth          # pede a senha e imprime PAINEL_SENHA_HASH=...
PAINEL_SENHA_HASH='pbkdf2$...' PAINEL_SEGREDO='um-segredo-longo' python3 app.py
```

Sem senha configurada, o painel gera uma temporária e mostra no log de subida.

## Variáveis de ambiente

| Variável | Padrão | Para quê |
|---|---|---|
| `PAINEL_USUARIO` | `rafael` | usuário único do painel |
| `PAINEL_SENHA_HASH` | — | hash pbkdf2 da senha (preferido) |
| `PAINEL_SENHA` | — | senha em texto no ambiente, hasheada na subida |
| `PAINEL_SEGREDO` | gerado | assina o cookie de sessão |
| `HOST` / `PORTA` | `127.0.0.1` / `8765` | onde o painel escuta |
| `PASTA_DADOS` | `./dados` | banco SQLite e arquivos gerados |
| `SEED_DEMO` | `1` | cria leva demo com os V7 na primeira subida |
| `PASTA_VIDEOS_EXEMPLO` | `~/workspace/prova-2d-dentro-3d/out` | material do modo local |
| `RENDER_MODO` | `modal` | `modal` = render real; `local-exemplo` = teste com V7 |
| `MODAL_ATIVADO` | `1` | `0` desliga o worker Modal |
| `MODAL_BIN` / `MODAL_PROFILE` | venv da prova / `rafael-teste-gpu` | cliente e perfil Modal |
| `PIPER_BIN` / `PIPER_MODELO` | ferramentas da prova | narração local gratuita |
| `MODAL_TETO_CREDITO_USD` | `1.00` | teto de crédito por vídeo |
| `MODAL_TETO_BOLSO_USD` | `0.00` | teto de dinheiro do bolso por vídeo |
| `DIRETOR_ATIVADO` | `1` | `0` desliga a IA diretora (render falha claro) |
| `GEMINI_API_KEY` | — | chave da IA diretora (nunca no código nem no chat) |
| `DIRETOR_MODELO` | `gemini-3.8-flash` | modelo de direção/código/visão |
| `DIRETOR_TETO_USD` | `0.50` | teto de custo de IA por vídeo |
| `DIRETOR_MAX_RODADAS` | `5` | rodadas de correção por beat antes da cena de reserva (reprovar nunca é resultado final) |
| `DIRETOR_PRECO_ENTRADA_USD_M` / `DIRETOR_PRECO_SAIDA_USD_M` | `0.75` / `3.75` | preço por 1M tokens p/ custo registrado |

## O que funciona neste MVP

- Login de um usuário, senha por ambiente com hash pbkdf2, cookie assinado.
- Nova leva com nome aleatório renomeável (ID fixo, renomear não quebra link).
- Vários prompts por leva: ideia obrigatória; roteiro opcional corrido ou
  com `[marcações]`; duração, título, personagens, cenário, tom, legenda,
  "não pode faltar" e "evitar" opcionais.
- Seletor de estilo por vídeo ("em qual estilo é para montar?"): Rick
  bean-head 2D no 3D (padrão) ou Sen Yapardın 2.5D pintado, cada um uma
  skill separada trabalhando junto; estilo salvo no banco e no plano e
  passado para direção/QA. Como adicionar estilo novo: `ESTILOS.md`.
- Fila de um vídeo por vez com status: na-fila → roteiro → direção →
  construção → render → conferência → pronto (ou falhou com motivo).
- Plano de cenas estruturado por beat (contrato em
  `biblioteca/plano-cenas.schema.json`), validado pelas regras duras.
- Página do vídeo: player, folha de frames, download individual,
  ZIP da leva, custo estimado antes e real depois, por vídeo.
- Edição por trecho: linha do tempo com seleção início/fim, beats
  afetados ao vivo, prompt de alteração, nova versão preservando a
  anterior e comparação antes/depois.
- Biblioteca global em `biblioteca/catalogo.json`: boneco, expressões,
  bichos 2D, cenários, objetos prontos com licença, ações, câmeras e
  transições, reutilizável entre levas.
- Biblioteca de assets 3D prontos em `motor/assets/` (38 modelos reais,
  catálogo com licença/origem/escala e folha de conferência): a IA usa
  `kit.asset(nome)`; CC-BY gera crédito automático no plano. Para
  adicionar: conferir licença, copiar GLB/glTF leve, registrar no
  catálogo, ler still de conferência e liberar o nome.
- Reprovação é ordem de correção: beat aprovado trava, reprovado ou
  quebrado é refeito e, no limite, cai para a cena de reserva do motor.
  Job só falha por causa externa real.

## Regras embutidas (conferidas no QA antes de "pronto")

- Ser vivo, humano ou animal, é **2D cartoon detalhado** integrado.
- Objeto e cenário são **3D pronto com licença registrada**.
- Expressão sem carimbo: não repete em beats vizinhos, máximo 2x por vídeo.
- Transição dirigida variada, sem repetir em sequência.
- QA obrigatório: plano válido + arquivo íntegro antes de marcar pronto.
- Custo por vídeo: estimado antes, real depois, crédito e bolso separados.

## O que ainda falta

- **Densidade visual**: kit ainda simples perto da referência; engrossar
  peças e cenários conforme os temas pedirem.
- **Voz**: Piper local gratuito, robótico. Voz paga é decisão da Fase 5.
- **Nível visual**: o motor genérico ainda não tem a densidade dos V7
  feitos à mão por tema; é a base que a biblioteca vai engrossando.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Cobrem regras do plano, roteiro com marcação, hash de senha, travas da
Modal, narração Piper com tempos reais e o fluxo completo do painel
(testes rodam em `RENDER_MODO=local-exemplo`, nunca gastam Modal) (login, leva, fila até pronto,
download, folha, edição por trecho preservando versão e ZIP).

## Como subir na VPS Ubuntu (quando aprovar)

1. Contratar VPS Ubuntu comum (2 vCPU / 4 GB já sobra para painel e fila;
   quem renderiza é a GPU temporária, não a VPS).
2. Instalar o básico: `sudo apt update && sudo apt install -y python3 ffmpeg caddy`
3. Copiar esta pasta para a VPS (ex.: `/opt/novo-sistema-videos`).
4. Gerar hash da senha: `python3 -m sistema.auth`
5. Criar serviço systemd rodando `python3 app.py` com as variáveis
   `PAINEL_SENHA_HASH`, `PAINEL_SEGREDO`, `HOST=127.0.0.1`, `SEED_DEMO=0`.
6. Caddy na frente com domínio e HTTPS automático, proxy para `127.0.0.1:8765`.
7. Backup simples: copiar `dados/` (banco + arquivos) com cron diário.

## O que falta decidir

- VPS: provedor, tamanho e domínio do painel.
- Modal: manter como GPU temporária? Limite de gasto do bolso (hoje teto US$ 0).
- Voz: seguir gratuita (Piper) ou testar paga com teto definido.
- Agente na VPS: qual ferramenta e qual conta, sem compartilhar assinatura.

## Agente-API (2026-12-16)

`RENDER_MODO=agente-api`: agente próprio via API do Gemini
(`sistema/agente_api.py`, modelo `AGENTE_API_MODELO`, padrão
`gemini-4-carbon` desde 2026-12-16 21:34) com ferramentas de
arquivo/terminal isolado por vídeo, seguindo a skill cartoon-3d-short
do dono instalada na VPS. Sem cota de assinatura (Antigravity removido
da VPS em 2026-12-16). Teto duro `AGENTE_API_TETO_USD` (padrão
US$ 2,00/vídeo), tokens/custo registrados por vídeo e em
`agente-api-log.json` na pasta de trabalho, inclusive em falha. Prova:
100 anos v2 pronta em 334s, API US$ 0,349 (251k tokens entrada, 10,5k
saída, 19 chamadas), GPU US$ 0,020 de crédito, bolso US$ 0, 56,9s, mas
abaixo do nível da ponte (cena própria simples). Correção 21:34:
template/engine Remotion da skill obrigatório em `trabalho/project`,
trava de código recusando concluir sem remotion+three e sem
`template_skill`/`engine` no resultado, prompt com padrão bean-head,
cenário denso e câmera variada, thinking medium. No deploy, conferir
se o env da VPS não força `AGENTE_API_MODELO=gemini-4-neon`; trocar
para carbon. Rollback: `RENDER_MODO=modal` e reiniciar.

## Sincronização, backup e deploy

Arquitetura real, reconciliação produção x GitHub x local, estratégia de
assets externos, backup cifrado fora da VPS, restauração, deploy futuro
e rollback: `docs/SINCRONIZACAO-PRODUCAO.md`. Manifesto SHA-256 dos
assets e do modelo de voz: `docs/assets-manifest.sha256`.
