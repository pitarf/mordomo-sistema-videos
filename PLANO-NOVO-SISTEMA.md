# Novo sistema de vídeos por prompt — análise e plano

Data: 15/12/2026. Referência: https://www.youtube.com/shorts/VKsamN3Fk4U
Não gerar vídeo ainda. Este documento é a análise e a arquitetura proposta, do zero.

## 1. Como é o vídeo de referência, de verdade

Não é vídeo gerado por IA de ponta a ponta, nem render 3D completo tipo Blender.
É **2.5D montado por camadas**, e é isso que torna o formato viável e barato:

- Vertical 9:16, cerca de 55 a 65 segundos, narração contínua sem pausa.
- História, não explicação: gancho absurdo nos 3 primeiros segundos, protagonista
  ridicularizado, escalada, revelação por volta de 45-55s, explicação curta no
  fim e fechamento que repete o gancho para dar loop.
- **Cenário é a estrela**: fundo pintado/detalhado com aparência 3D, saturado,
  iluminação cinematográfica, objeto herói grande integrado ao cenário
  (balcão, scanner, bilhete), preenchendo o quadro.
- **Personagem é simples de propósito**: cabeça redonda branca grande, olhos de
  pontinho, membros finos, figurino fixo da profissão. Pequeno, no terço
  inferior, sempre o mesmo. O contraste fundo rico + boneco simples é a
  identidade do formato e o que barateia a produção.
- Corte a cada frase, plano novo a cada 2 a 3 segundos. Câmera nunca parada:
  desliza, aproxima, muda de ângulo dentro do plano.
- Legenda embutida, 1 a 3 palavras por vez, branca, negrito, contorno preto,
  sincronizada palavra por palavra, ao lado do personagem, sem cobrir o objeto.
- Efeito sonoro em quase todo corte. Sem cartela de título, abre já na cena.

Conclusão prática: o que precisa ser gerado por IA é **imagem de cenário por
plano** e **direção**. Personagem, legenda, câmera e ritmo são engenharia
determinística. Quem tenta gerar o vídeo inteiro com modelo de vídeo paga
caro, perde consistência do personagem e erra texto na tela.

## 2. Caminhos possíveis, comparados

### A. Modelo de vídeo por API (Veo, Kling) — não recomendado como base
- Veo 3.1 Lite silencioso: cerca de US$ 0,05/s em 1080p. Fast: US$ 0,10/s.
  Standard: US$ 0,40/s. Kling 3.0 silencioso 1080p: cerca de US$ 0,112/s.
- Um vídeo de 60s custaria US$ 3 a US$ 24 só de geração, antes de refazer
  cena ruim. E cena ruim é comum: personagem muda de rosto e roupa entre
  planos, mão erra, texto sai ilegível, legenda precisa ser refeita por cima.
- Uso certo: no máximo um plano herói ocasional, nunca a base do sistema.

### B. Tudo por código vetorial — já provou que fica chapado
Fundo e objeto desenhados por código não alcançam a pintura detalhada da
referência. Custo zero de API, mas o resultado não compete. Descartado como
visual principal; código fica para personagem, legenda, câmera e montagem.

### C. Blender procedural na VPS — lento demais para o objetivo
Blender roda headless no Ubuntu e Cycles funciona só em CPU, mas EEVEE exige
GPU ou contexto gráfico. Montar cada cenário novo em 3D por código, para cada
prompt, é um projeto de meses e render em VPS sem GPU é lento. Descartado
como caminho principal.

### D. Híbrido imagem + camadas + render HTML — recomendado
1. IA diretora escreve roteiro e plano de cenas estruturado.
2. IA de imagem gera **um cenário completo por plano**, já com o objeto herói
   integrado, sem personagem e sem texto.
3. Personagem é um rig reutilizável (partes em SVG/PNG) com biblioteca de
   poses e expressões, sombra de contato, sempre idêntico.
4. Parallax 2.5D: mapa de profundidade do cenário + câmera deslizando em
   Three.js/GSAP dá a sensação de mundo 3D sem render 3D.
5. Legenda palavra por palavra a partir dos timestamps da narração.
6. Render determinístico com HyperFrames (HTML/CSS/JS, Apache-2.0, grátis,
   Node 22 + FFmpeg + Chrome headless) ou Remotion (grátis para indivíduo e
   empresa de até 3 pessoas, inclusive uso comercial).
7. QA com prints: cada cena é fotografada em 3 momentos, montada em folha de
   contato e conferida por modelo de visão contra checklist, antes de aprovar.

## 3. Antigravity e Claude na VPS: dá, mas não como motor do produto

- **Antigravity CLI (`agy`)**: instala no Ubuntu com um comando, roda por SSH
  e em modo headless (`agy -p`), login por URL + código colado no terminal.
  Plano grátis com cota semanal; Google AI Pro US$ 19,99/mês com cota maior e
  mais modelos; Ultra US$ 99,99 ou US$ 199,99/mês.
- **Claude Code**: instala no Ubuntu 20.04+ com instalador oficial, pede 4 GB
  ou mais de RAM, roda headless com `claude -p`. Plano grátis não inclui.
  Pro US$ 20/mês, Max US$ 100 a US$ 200/mês, ou chave de API pagando por token.
  Não existe "instalar o Claude Cloud": o que instala é o Claude Code CLI.
- **Uso certo dos dois**: assistente de desenvolvimento na VPS, acionado por
  pessoa, para construir e corrigir o sistema e os templates. 
- **Uso errado**: colocar a assinatura como motor automático que gera vídeo de
  cliente a cada prompt. Cota estoura sem aviso, não há garantia de
  disponibilidade, o comportamento não é determinístico e os termos de uso
  pessoal não foram feitos para revender o serviço. Para o motor, API direta
  com JSON estruturado é mais barata, previsível e auditável.

## 4. Ferramentas e custos por vídeo de 60 segundos

Preços conferidos em dezembro de 2026, em dólar, antes de imposto.

| Etapa | Opção gratuita | Opção paga recomendada | Custo estimado |
|---|---|---|---|
| Direção (roteiro + plano) | Cota grátis de API ou Antigravity grátis | Gemini Flash ou DeepSeek Flash por API | US$ 0,01 a 0,05 |
| Cenários (18 a 24 imagens) | Sem opção grátis confiável em qualidade | Nano Banana 1K US$ 0,0336 ou 2K US$ 0,0504 por imagem | US$ 0,60 a 1,20 |
| Refazer cena ruim | — | Orçamento de 50% de retries, só da cena reprovada | + US$ 0,30 a 0,60 |
| Narração | Kokoro-82M local, Apache-2.0, tem português brasileiro, roda em CPU | ElevenLabs cerca de US$ 0,08 por 1.000 caracteres, com timestamps | US$ 0 ou cerca de US$ 0,08 |
| Legenda e sincronia | Whisper local ou timestamps do TTS | — | US$ 0 |
| Render | HyperFrames ou Remotion na própria VPS | — | US$ 0 |
| QA por visão | Prints + conferência humana na tela | Modelo de visão barato por API | US$ 0,01 a 0,05 |

**Total recomendado: cerca de US$ 1 a US$ 2 por vídeo pronto.**
Versão premium, com imagem Pro a US$ 0,134 por cenário e voz paga:
cerca de US$ 3 a US$ 5 por vídeo. Mesmo assim, muito abaixo dos US$ 3 a
US$ 24 do modelo de vídeo, e com personagem consistente.

VPS: sem GPU. Mínimo 4 vCPU, 8 GB de RAM, 80 GB de disco. Recomendado
8 vCPU e 16 GB, porque renderizar 1.800 frames em 1080x1920 no Chrome é a
parte pesada. Uma renderização por vez, em fila.

## 5. Arquitetura nova

```
Navegador (painel web, login)
  -> API (Next.js) + fila (BullMQ + Redis) + banco (PostgreSQL)
  -> Worker diretor: prompt -> roteiro -> plano de cenas JSON validado
  -> Worker de imagens: cenário por plano, com cache e teto de gasto
  -> Worker de áudio: narração + timestamps + trilha + efeitos
  -> Storyboard: folha de contato na tela, aprovar ou refazer cena
  -> Worker de render: HyperFrames, personagem rig + parallax + legenda
  -> Worker de QA: prints por cena, checklist, reprova e refaz só a cena
  -> MP4 final para baixar, com custo real do job na tela
```

Peças e regras que fazem diferença:

- **Plano de cenas em JSON com schema**, nunca código livre gerado pela IA.
  Cada cena declara: trecho da narração, cenário, objeto herói, onde o
  personagem entra, o que faz, expressão, onde sai, câmera, âncora da legenda,
  efeito sonoro e transição. Se não validar, não gasta imagem.
- **Bíblia do personagem**: folha de referência única, paleta e figurino fixos,
  biblioteca de poses. Identidade não muda entre cenas nem entre vídeos.
- **Storyboard antes do render**: o usuário vê os cenários e aprova. Erro de
  imagem se corrige por centavos, não depois de renderizar 60 segundos.
- **Trava de custo por job e por dia**, contador de chamadas pagas, cache por
  hash de prompt e cena. Retry nunca repete o vídeo inteiro.
- **Prints e visualização**: Chromium headless fotografa cada cena em início,
  meio e fim. Se precisar ver a tela da VPS, Xvfb + noVNC atrás de login ou
  VPN, nunca público. No dia a dia, a folha de contato no painel basta.
- **Segurança**: Docker, Caddy com HTTPS, segredos só em variável de ambiente,
  agente de código (Antigravity ou Claude Code) em usuário sem sudo e fora do
  caminho de produção.

## 6. Caminho até o primeiro vídeo

1. **Prova de estilo, 15 segundos, 6 cenas.** Um tema só. Critério de aceite:
   cenário no nível da referência, personagem idêntico, objeto integrado,
   legenda dentro da tela, câmera viva. Se não passar aqui, não escala.
2. **Storyboard aprovável** no painel, com refazer cena individual.
3. **Vídeo completo de 60 segundos**, com QA por prints e checklist sem
   falso positivo: defeito encontrado volta para correção, não passa.
4. **Deploy na VPS** com fila, teto de gasto e custo por job visível.
5. Só depois: variações de estilo, segundo personagem, planos herói com
   modelo de vídeo quando valer o custo.

## 7. Decisões que faltam do Rafael

1. Orçamento aceitável por vídeo: mirar US$ 1 a 2 ou pode ir a US$ 3 a 5?
2. Voz: Kokoro local grátis para começar, ou ElevenLabs desde o início?
3. Antigravity ou Claude Code na VPS só como assistente de construção:
   começar no plano grátis do Antigravity ou já assinar um dos dois?
4. Idioma e mercado dos vídeos: português ou inglês, como a referência?
