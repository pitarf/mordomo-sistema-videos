# Sincronização produção x GitHub x local (Operação 2, 2026-12-18)

Branch `sync/producao-reconciliada`, baseada na `main` `1eeb9a6`
(PR #2 mesclado). Sem merge na main, sem deploy, sem alteração na VPS
além de leitura e transferência do backup. PR #1 (Garimpo) não
integrado; nenhum scraping ou download não oficial do Instagram.

## Arquitetura real

- Código de produção: `/opt/novo-sistema-videos` na VPS (sem `.git`),
  serviço systemd `novo-sistema-videos`, painel em 127.0.0.1:8765,
  Caddy em 80/443 para `mordomo.digital`.
- Dados persistentes: `/var/lib/novo-sistema-videos/dados` (SQLite,
  pedidos, vídeos, uploads). Nunca entram no Git.
- Projeto antigo `/root/sistema-videos-rp`: legado, só no backup.
- Frontend premium: fonte em `premium/web/src`, build Vite em
  `premium/web/dist` (gerado, não versionado). Build local reproduzido
  em 2026-12-18 gera o mesmo bundle em produção
  (`index-BTVe3m01.js`, 310163 bytes); o bundle antigo
  `index-BkfZACMU.js` na VPS é resíduo de publicação anterior e deve
  sair no próximo deploy controlado, não antes.
- Dependências: Python 3.12.3 na VPS (CI testa 3.11), SQLite, FFmpeg,
  Node/npm só para build do premium, modelo Piper em `modelos/`.
- Ambiente: segredos só no env da VPS e no backup cifrado. Nunca
  documentar valores.

## Reconciliação dos 11 arquivos divergentes

Comparação por SHA-256 e diff entre GitHub `main`, local
(`7a3fb9e`, história paralela) e VPS. Resultado central: nos 9
arquivos em que a VPS diverge, produção está **mais antiga** que
local/GitHub, que são superconjunto. Copiar a VPS por cima regrediria
funcionalidade. Decisão arquivo a arquivo:

| Arquivo | Decisão | Motivo |
|---|---|---|
| `.gitignore` | Manter GitHub/local + regras novas de backup | VPS falta scratch/logs; branch adiciona `*.tar.gz(.gpg)`, `backups-externos/`, `premium/web/dist/` |
| `README.md` | Manter GitHub/local + seção de sincronização | VPS falta o seletor de estilo; branch aponta para este documento |
| `REGRAS-DIRECAO.md` | Manter GitHub/local | VPS falta a seção de ritmo 1,5s-2s e acabamento de 2026-12-17 |
| `motor/diretor-engine.js` | Manter GitHub/local | VPS sem foco rosto/objeto, ritmo e inserts novos |
| `motor/kit.js` | Manter GitHub/local | VPS sem peças e ritmo novos do kit |
| `motor/render.mjs` | Manter GitHub/local | VPS sem a trava `PERMITIR_SOFTWARE` explícita; padrão continua GPU real e aborta em software |
| `premium/web/src/pages/Pedidos.tsx` | Manter GitHub/local | VPS sem rótulos dos estilos novos e com aviso antigo; build reproduzido confere com o bundle atual |
| `sistema/diretor.py` | Manter GitHub/local | VPS sem estilo no plano e sem regra de estilo na direção/QA |
| `sistema/plano.py` | Manter GitHub/local | VPS sem `estilo`/`estilo_nome` no plano |
| `sistema/web.py` | Manter GitHub (PR #2) | VPS e local iguais entre si, anteriores ao PR #2; GitHub tem f-string compatível com Python 3.11, comportamento igual |
| `tests/test_fluxo.py` | Manter GitHub (PR #2) | VPS e local anteriores; GitHub gera fixtures no CI e aceita raiz sem build premium |

Consequência honesta: o próximo deploy controlado leva para produção
o código mais novo de estilo/ritmo que hoje só está no GitHub/local.
Isso é mudança de comportamento e exige testes e janela aprovados,
não é sincronização silenciosa.

## Os 32 arquivos só no GitHub em relação à VPS

Classificação, nenhum removido nesta branch:

- CI: `.github/workflows/testes.yml` (necessário para desenvolvimento).
- Documentação: `docs/INTEGRACAO-MERGE-CLEANUP.md`,
  `AUDITORIA-VPS-GARIMPO-2026-12-18.md`.
- Testes (5): `tests/test_kit_backend.py`, `test_monitoramento.py`,
  `test_paralelo_agentes.py`, `test_solicitacoes.py`,
  `test_worker_retry.py`. Necessários; rodam no CI e local.
- Scripts de publicação (20): `deploy/publicar-*.sh`. Desenvolvimento/
  operação; não são necessários em runtime na VPS e contêm o histórico
  de como cada frente foi publicada. Manter no Git, revisar antes de
  reutilizar qualquer um.
- Legado `app/` (4): `app/README.md`, `app/adapters.py`,
  `app/render.py`, `app/server.py`. Prova antiga de 2026-12-15,
  sem importação pelo sistema atual (`app.py`/`sistema/` não usam).
  Manter marcado como legado; remoção só em PR próprio com decisão.

## Assets e binários fora do Git

Inventário e hashes em `docs/assets-manifest.sha256` (80 arquivos):

- `motor/assets/`: 72 arquivos, cerca de 6,1 MB. Catálogo em
  `motor/assets/catalogo.json` com autor, licença e fonte por asset
  (CC0 e CC-BY; CC-BY exige crédito, já gerado pelo sistema).
  Os `.gltf` de texto já estão no Git; `.glb`, `.bin` e texturas
  `.jpg` estão fora.
- `modelos/pt_BR-faber-medium.onnx` (63.221.984 bytes) e `.onnx.json`:
  voz Piper. Não redistribuir sem conferir a licença da voz;
  caminho preferido é download reproduzível da fonte oficial com
  hash conferido contra o manifesto.
- `app/static/` local: 5 fundos JPG e `montserrat.ttf`, cerca de
  3,2 MB, não rastreado e ausente da VPS. Resíduo da prova antiga
  `app/`; não é requisito de produção. Não versionar sem decisão.
- Screenshots premium na VPS (4 PNG): evidência, não requisito.
- Build premium: gerado da fonte, nunca versionado.

Estratégia recomendada: pacote de release externo versionado
(assets + manifesto SHA-256) ou Git LFS, decidido pelo dono.
Enquanto não decide, o manifesto nesta branch permite conferir
qualquer cópia. Nunca versionar banco, usuários, pedidos, vídeos
privados, `.env`, senhas, tokens, chaves, certificados ou dados
pessoais. O repositório é público.

## Backup externo cifrado

- Original validado na VPS:
  `/root/backups/mordomo-protecao-20261219T024021Z/mordomo-backup-20261219T024021Z.tar.gz`,
  121.018.744 bytes, SHA-256
  `0aa826c46f46f1f0a0ed11a30dfb98cbc54f2f060ed208d8ee40fa2e91714c00`,
  656 entradas, restauração isolada testada na Operação 1.
- Cópia externa: Google Drive do dono, arquivo
  `mordomo-backup-20261219T024021Z.tar.gz.gpg`, 121.018.855 bytes,
  SHA-256
  `a0e395562538626692399ccfb65677c445bdfa1a0eeb80d7018d7eaa86203f11`,
  não compartilhado. Cifra: GPG simétrico AES-256, S2K iterado.
- Validação: download de volta do Drive com o mesmo hash do cifrado;
  descriptografia em fluxo reproduz o SHA-256 original. Cópia
  cifrada também guardada fora da VPS no ambiente de trabalho.
- Chave: frase-senha guardada separada do arquivo, fora do Drive e
  fora do Git, permissão 600. Pendência do dono: copiar a frase-senha
  para o gerenciador de senhas dele; sem ela o backup externo não
  abre. Valor nunca vai para chat, recado ou documento.
- Original da VPS não foi excluído.

Restauração: baixar o `.gpg`, conferir SHA-256 do cifrado,
descriptografar com a frase-senha, conferir SHA-256 do tar,
extrair em diretório isolado, `PRAGMA integrity_check` no banco e
contagens, só então planejar qualquer troca em produção.

## Testes desta branch

- Suíte completa local em Python 3.12.3: 128 testes, OK
  (login, fila, upload, ZIP oficial, editor em lote, foto/vídeo,
  perfis, pedidos, monitoramento, estilos).
- Sintaxe: `compileall` em `sistema/` e `tests/`, OK.
- Build premium: `npm run build` OK, bundle idêntico ao de produção.
- Python 3.11: sem interpretador local; CI do PR roda 3.11 + FFmpeg.
- Fixtures isoladas dos testes; nenhum dado real de produção usado.

## Deploy futuro e rollback (não executado)

Pré-requisitos: PR revisado e mesclado com autorização, backup novo
validado e cifrado fora da VPS, assets conferidos pelo manifesto,
build premium gerado, janela combinada.

Deploy: publicar em diretório novo versionado ao lado do atual,
venv novo, dados só com migração aprovada, apontar o serviço,
reiniciar só o painel, conferir raiz, login, fila, editor em lote,
um pedido em leitura e logs. Remover o bundle JS antigo do dist.

Rollback: voltar o serviço ao diretório anterior, restaurar env/unit
se mudaram, manter o banco se não houve migração; com migração,
restaurar o banco consistente do backup aceitando só a perda do
intervalo nomeado antes do deploy. Conferir HTTPS 200, serviço ativo
e contagens do banco. Nunca apagar dados novos sem decisão expressa.
