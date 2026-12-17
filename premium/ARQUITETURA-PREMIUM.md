# Mordomo premium · React + Node + PostgreSQL

Preparação local de 2026-12-16. Nada deployado, VPS e sistema atual intactos, custo US$ 0.

## Escolhas a partir do catálogo de skills do Rafael

Combo aplicado: **Combo 1, SaaS B2B / Dashboard**, com critério:

- **Uma direção visual só: `design-taste-frontend`** (dashboard denso). Dials: variância 4, densidade 8, movimento 3. Tema escuro premium com dourado de mordomo, tabelas densas, custo sempre visível.
- **Não** misturar Apple Design nem frontend-design no mesmo painel, como o próprio catálogo manda. Apple fica como opção se um dia houver app mobile; frontend-design, se houver landing page.
- **shadcn como base de componentes**: primitivos no padrão shadcn (tokens, variantes, Button/Card/Badge/Tabs/Switch) escritos à mão em `web/src/components/ui.tsx`. Sem instalar MCP nem código de terceiro não revisado. Se um dia quiser os componentes oficiais, entram pelo CLI do shadcn com revisão arquivo a arquivo.
- **`web-design-guidelines` como norma técnica**: HTML semântico, foco visível, contraste, alvo de clique de 40px, `role=tablist/switch`, labels em português.
- Grill-me/gstack/Graphify: úteis como processo, não entram como dependência do produto. Magic MCP: só se precisar de bloco de destaque, revisando o código antes.

## Stack

| Camada | Escolha | Por quê |
|---|---|---|
| Front | React 19 + Vite + TypeScript | SPA de painel, build estático servido pelo Caddy. Next só se precisar de SSR/SEO, que painel logado não precisa |
| API | Node 22, `node:http` + `pg` | Sem framework pesado no começo; rotas explícitas. Fastify entra se a API crescer |
| Banco | PostgreSQL 16 | Pedido do Rafael, fila durável no próprio banco, jsonb para plano/config |
| Fila | Tabela `jobs` + `FOR UPDATE SKIP LOCKED` | Um usuário, sem Redis para operar. Worker é processo Node separado |
| Storage | Disco da VPS, caminho relativo no banco | Vídeo é arquivo, não blob. ZIP gerado sob demanda |
| Proxy | Caddy com HTTPS (já existe) | `/` serve o build, `/api` vai para a API Node |

## Onde entra cada funcionalidade

- **Login**: `usuarios` + `sessoes`, senha scrypt com sal, cookie httpOnly assinado. Um usuário, sem cadastro público.
- **Gerador cartoon**: `levas`, `videos`, `versoes`, `edicoes_trecho`. Job `gerar-video` chama o mesmo motor de hoje (agente-API Gemini + skill do Matheus + render Modal T4), só muda quem orquestra: worker Node em vez do worker Python. Custo IA/GPU/bolso por vídeo em colunas próprias, tetos no env.
- **Editor em lote (parte 2)**: `lotes`, `lote_itens`, `overlay_presets` (até 7). Upload multipart para o storage, job `processar-lote` roda ffmpeg (bordas, canvas, headline, rodapé, anti-duplicidade), job `gerar-zip` fecha com vídeos + descrições. Separado do gerador, como Rafael corrigiu.
- **Uploads**: limite por arquivo e por lote (50), validação de tipo, nome saneado, arquivo fora da pasta pública.
- **Custo**: estimado antes na tela, real depois no banco e no dashboard. Teto duro continua: IA US$ 2,00, GPU US$ 1,00 de crédito, bolso US$ 0 por vídeo.

## Migração a partir do atual, sem perder dados

1. Subir Postgres ao lado, rodar `db/schema.sql`.
2. Script de migração lê o SQLite atual (levas, videos, versoes, lotes, lote_itens, overlay_presets) e insere no Postgres gerando uuid novo, guardando o id antigo em mapa para reescrever os caminhos de arquivo.
3. Arquivos de vídeo não se movem na primeira etapa: o banco novo aponta para os mesmos caminhos.
4. Usuário admin nasce com hash novo a partir da senha atual definida pelo Rafael, sem exibir nem registrar o valor.
5. Rodar os dois em paralelo em porta separada, conferir contagens e um vídeo de cada tipo, só então trocar o Caddy. Rollback é voltar o Caddy para o Python, que continua intacto.

## O que já está pronto nesta preparação

- `web/` React+Vite+TS buildando, telas de login, dashboard, gerador e editor em lote com dados mock e as 6 abas do editor. Screenshots conferidos.
- `api/` Node com rotas principais, login com cookie, tetos e modo mock sem banco; com `DATABASE_URL` usa Postgres via `pg`.
- `db/schema.sql` completo, espelhando o SQLite atual e adicionando usuários, sessões, jobs e custos.
- `docker-compose.yml` só para Postgres local de desenvolvimento.

## O que falta para ligar de verdade

1. Ligar o front na API (trocar `web/src/lib/mock.ts` por fetch com cookie) e upload multipart real.
2. Worker Node chamando o motor atual (agente-API, Modal, ffmpeg do lote) e gravando status/custo.
3. Script de migração SQLite para Postgres e conferência de contagens.
4. Deploy na VPS com backup e rollback, só quando Rafael mandar.

Estimativa: ligar front+API+banco, 1 dia de trabalho; worker e migração conferidos, mais 1 a 2 dias. Custo de infraestrutura: US$ 0 além da VPS atual e do uso por vídeo já conhecido. Postgres roda na mesma VPS.
