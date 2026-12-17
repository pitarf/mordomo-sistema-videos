-- Mordomo premium · PostgreSQL 16 · schema inicial
-- Espelha o SQLite atual (levas, videos, versoes, lotes, lote_itens, overlay_presets)
-- e adiciona usuarios/sessoes/jobs/custos. Migração sem perder dados: ver ARQUITETURA-PREMIUM.md.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE usuarios (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario text UNIQUE NOT NULL,
  senha_hash text NOT NULL,              -- scrypt sal:hash, nunca texto puro
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE sessoes (
  token text PRIMARY KEY,
  usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  expira_em timestamptz NOT NULL
);

-- Gerador cartoon
CREATE TABLE levas (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nome text NOT NULL,
  criada_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE videos (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  leva_id uuid NOT NULL REFERENCES levas(id) ON DELETE CASCADE,
  titulo text NOT NULL,
  ideia text NOT NULL,
  roteiro text,
  duracao_s int NOT NULL DEFAULT 60,
  tom text, nao_pode_faltar text, evitar text,
  status text NOT NULL DEFAULT 'na-fila'
    CHECK (status IN ('na-fila','roteiro','direcao','construcao','render','conferencia','pronto','falhou')),
  detalhe text,
  custo_ia_usd numeric(10,4) NOT NULL DEFAULT 0,
  custo_gpu_credito_usd numeric(10,4) NOT NULL DEFAULT 0,
  custo_bolso_usd numeric(10,4) NOT NULL DEFAULT 0,
  criado_em timestamptz NOT NULL DEFAULT now(),
  atualizado_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE versoes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id uuid NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  numero int NOT NULL,
  arquivo text NOT NULL,                 -- caminho relativo no storage
  folha_frames text,
  plano jsonb,                           -- plano de cenas por beat (edição por trecho)
  custo_ia_usd numeric(10,4) NOT NULL DEFAULT 0,
  custo_gpu_credito_usd numeric(10,4) NOT NULL DEFAULT 0,
  criada_em timestamptz NOT NULL DEFAULT now(),
  UNIQUE (video_id, numero)
);
CREATE TABLE edicoes_trecho (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id uuid NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  inicio_s numeric(8,2) NOT NULL, fim_s numeric(8,2) NOT NULL,
  pedido text NOT NULL, status text NOT NULL DEFAULT 'na-fila',
  criada_em timestamptz NOT NULL DEFAULT now()
);

-- Editor em lote (parte 2, separado do gerador)
CREATE TABLE overlay_presets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nome text NOT NULL,
  foto text, nome_perfil text, arroba text,
  cor_nome text, cor_arroba text, cor_fundo text, imagem_fundo text,
  fonte text NOT NULL DEFAULT 'Inter', selo boolean NOT NULL DEFAULT true,
  alinhamento text NOT NULL DEFAULT 'esquerda',
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE lotes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  preset_id uuid REFERENCES overlay_presets(id),
  config jsonb NOT NULL DEFAULT '{}',    -- bordas, título, inferior, extras (anti-dup, velocidade, espelhar)
  status text NOT NULL DEFAULT 'recebendo'
    CHECK (status IN ('recebendo','processando','pronto','falhou')),
  zip_arquivo text,
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE lote_itens (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  lote_id uuid NOT NULL REFERENCES lotes(id) ON DELETE CASCADE,
  arquivo_original text NOT NULL,
  arquivo_final text,
  headline text, descricao text,
  corte jsonb,                           -- retângulo de borda detectado/ajustado
  status text NOT NULL DEFAULT 'na-fila'
    CHECK (status IN ('na-fila','processando','pronto','falhou')),
  detalhe text
);

-- Fila durável no próprio Postgres (sem Redis no começo: FOR UPDATE SKIP LOCKED)
CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tipo text NOT NULL CHECK (tipo IN ('gerar-video','reprocessar','editar-trecho','processar-lote','gerar-zip')),
  payload jsonb NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'na-fila' CHECK (status IN ('na-fila','rodando','pronto','falhou')),
  tentativas int NOT NULL DEFAULT 0,
  erro text,
  criado_em timestamptz NOT NULL DEFAULT now(),
  iniciado_em timestamptz, terminado_em timestamptz
);
CREATE INDEX jobs_fila_idx ON jobs (status, criado_em) WHERE status = 'na-fila';
CREATE INDEX videos_leva_idx ON videos (leva_id, criado_em);
CREATE INDEX lote_itens_lote_idx ON lote_itens (lote_id);
