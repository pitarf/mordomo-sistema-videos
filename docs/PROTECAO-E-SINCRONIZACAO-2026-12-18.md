# Mordomo: proteção, inventário e preparação de sincronização

Data da operação: 2026-12-18 23:39 America/Sao_Paulo, backup concluído 2026-12-19 02:40 UTC.
Sem deploy, sem merge, sem Garimpo, sem alteração de produção além de criar backup novo restrito.

## Acesso

- SSH funcional com a chave Ed25519 já existente, usando identidade explícita e `IdentitiesOnly=yes`.
- Porta 22 aberta, servidor OpenSSH 9.6p1 Ubuntu, autenticação aceita `publickey,password`; a chave existente foi aceita.
- A falha anterior foi de seleção de identidade na chamada, não ausência da chave no servidor.
- Nenhuma senha, token ou chave privada foi exibida ou copiada para este relatório.
- Pendência de segurança: backup ainda está só na VPS. Criar cópia fora da VPS, cifrada, com chave guardada separadamente.

## Backup validado

- Local: `/root/backups/mordomo-protecao-20261219T024021Z/`
- Arquivo: `mordomo-backup-20261219T024021Z.tar.gz`
- Tamanho: 121.018.744 bytes, cerca de 116 MiB.
- Permissões: diretório 700, arquivos 600.
- SHA-256: `0aa826c46f46f1f0a0ed11a30dfb98cbc54f2f060ed208d8ee40fa2e91714c00`
- Entradas no tar: 656. Arquivos com hash no manifesto interno: 507.
- Conteúdo: código atual de `/opt/novo-sistema-videos` sem `venv`, `node_modules`, `__pycache__` e `.pyc`; projeto antigo `/root/sistema-videos-rp` sem dependências e caches; dados completos de `/var/lib/novo-sistema-videos/dados`; banco consistente por SQLite `.backup`; dump SQL; env, Caddyfile e unit systemd somente dentro do backup restrito; inventário e `pip freeze` do venv.
- Validação: extração em diretório isolado temporário, `sha256sum -c` OK nos 507 arquivos, `PRAGMA integrity_check = ok`, contagens conferidas: usuarios_painel 1, pedidos_agente 10, perfis_agente 8, lotes 2, lote_itens 2, recados_agente 458. Arquivos críticos presentes: app, web, build premium, assets, banco, dump e Caddyfile. A cópia temporária de restauração foi removida depois do teste.
- Serviços seguiram ativos e HTTPS respondeu 200 depois do backup.
- Limite: `venv` e `node_modules` não estão no tar porque são reconstruíveis; versões Python ficaram registradas. Para reconstrução completa ainda é preciso instalar dependências e gerar ou restaurar o build premium, que está incluído.

## Inventário dos três ambientes

### GitHub

- Repositório público, main `1eeb9a6675b61e9e149274f41720bcbfbce4cd2e`, PR #2 mesclado, PR #1 Garimpo aberto em draft e fora da main.
- 139 arquivos, 1.399.867 bytes no tree. Nenhum binário de asset, imagem, fonte, modelo ou build premium.
- Só no GitHub em relação à VPS: 32 arquivos, principalmente scripts `deploy/publicar-*.sh`, `app/` antigo, workflow CI, documento de integração e 5 testes que não foram publicados na VPS.

### Local

- `~/workspace/novo-sistema-videos`, branch main local `7a3fb9e015c6ac2be4e9b4eed50464310e213dcb`, sem remote, história paralela.
- 199 arquivos rastreados, working tree limpo, único não rastreado `app/static/` com 5 JPG e 1 fonte.
- Em relação ao GitHub: 137 arquivos comuns, 135 iguais, 2 diferentes (`sistema/web.py`, `tests/test_fluxo.py`), 2 só no GitHub (CI e documento de integração).
- Local tem assets e provas ignoradas que não devem entrar no Git sem curadoria.

### VPS produção

- Ubuntu 24.04.5 LTS, 2 CPU, 7,8 GiB RAM, disco 96G com 30% usado.
- Código real em `/opt/novo-sistema-videos`, sem `.git`; dados em `/var/lib/novo-sistema-videos/dados`; projeto antigo em `/root/sistema-videos-rp`, também sem `.git`.
- Serviço `novo-sistema-videos` e Caddy ativos. Painel em 127.0.0.1:8765, Caddy em 80/443, SSH em 22. Docker ativo, nenhum container listado.
- Python 3.12.3, SQLite, FFmpeg e ffprobe presentes. Node e npm não estavam no PATH da sessão SSH.
- Código comparável da VPS, sem venv e caches: 180 arquivos. Dados: 18 arquivos, 56M, banco de 864.256 bytes, 7 MP4, 7 JPG, 1 PNG, 2 TXT.
- Banco íntegro, journal mode delete, user_version 0. Tabelas e contagens no backup acima.
- Versão real de produção: não é um commit Git. É uma árvore publicada diretamente, mais próxima do local do que do GitHub: 177 arquivos comuns com o local, 168 iguais, 9 diferentes e 3 só na VPS. Contra o GitHub: 107 comuns, 96 iguais, 11 diferentes, 73 só na VPS e 32 só no GitHub.
- Só na VPS contra o GitHub: 63 arquivos de `motor/assets`, modelo Piper e JSON, 4 screenshots premium e 4 arquivos do build premium. Binários por extensão na VPS: 30 GLB, 25 JPG, 8 BIN, 4 PNG e 1 ONNX.
- Arquivos diferentes VPS contra local e GitHub: `.gitignore`, `README.md`, `REGRAS-DIRECAO.md`, `motor/diretor-engine.js`, `motor/kit.js`, `motor/render.mjs`, `premium/web/src/pages/Pedidos.tsx`, `sistema/diretor.py`, `sistema/plano.py`. Contra o GitHub também `sistema/web.py` e `tests/test_fluxo.py`, porque a VPS está na versão anterior ao PR #2 nesses dois.
- Só na VPS contra o local: modelo Piper ONNX, JSON do modelo e um JS antigo do build premium. O build da VPS tem dois bundles JS, sinal de resíduo de publicação anterior.

## Funcionalidades conferidas no código da VPS

Presentes por código e testes na árvore de produção: fila de agente e pedidos, multiusuário, upload manual, importação ZIP oficial, editor em lote, foto ou vídeo, posição do @, modal de informações, botão Eu autorizo, etapas roteiro, prévia e autorização, perfis e agentes, monitoramento, prioridade e paralelo por agente. Estilos no registro: Roblox E se, Pixel Art, Sociedade Simulada, Cidade Absurda, Palito A4 Acolhedor, Palito B6 Meme, Conto da Regra e Rick bean-head pausado no fluxo conhecido. Isso prova presença no código, não qualidade visual de cada vídeo. Garimpo não foi integrado.

## Riscos

- Crítico: backup validado existe, mas só na mesma VPS. Perda do servidor ainda leva produção e backup juntos.
- Alto: GitHub sozinho não reconstrói produção, faltam assets, modelo de voz, build premium, dados e env.
- Alto: local e GitHub têm histórias paralelas; push ou pull direto pode sobrescrever ou conflitar.
- Alto: 9 arquivos da VPS divergem do local e do GitHub. Sincronizar sem revisar esses 9 pode apagar comportamento de produção.
- Médio: build premium da VPS com bundle JS duplicado e Node ausente no PATH dificultam rebuild reproduzível na VPS.
- Médio: `app/static/` local não rastreado e ausente da comparação de produção; decidir se é requisito ou resíduo antes de versionar.
- Médio: repositório público. Nunca versionar env, banco, pedidos, vídeos de cliente, token, chave ou skill licenciada.

## Preparação de sincronização, sem executar

1. Referências: VPS para comportamento atual e dados; local para assets e código de texto já publicado; GitHub para CI e histórico revisado.
2. Criar branch de sincronização a partir da main `1eeb9a6`, sem tocar a main direto.
3. Revisar manualmente os 9 arquivos divergentes da VPS e os 2 do PR #2, trazendo para a branch o comportamento real de produção mais CI e compatibilidade Python 3.11.
4. Decidir destino dos 32 arquivos só no GitHub: scripts de publicação e testes provavelmente entram na referência; `app/` antigo só se ainda for usado.
5. Assets: versionar por Git LFS ou pacote de release com manifesto SHA-256. Incluir `motor/assets`, decidir `app/static`, modelo Piper por download reproduzível ou release, nunca banco e env.
6. Build premium: gerar em CI ou máquina de build a partir da fonte, publicar artefato com hash, limpar bundle duplicado no deploy controlado.
7. Dados persistentes ficam fora do Git, com backup cifrado fora da VPS e restauração testada periodicamente.
8. Antes de qualquer sincronização: novo backup datado, hash, restauração isolada e lista fechada de arquivos que mudam.

## Plano de deploy futuro e rollback, sem executar

Pré-requisitos: branch revisada, testes completos, build premium gerado, assets conferidos por hash, backup novo validado, janela combinada e autorização expressa.

Deploy: publicar em diretório novo versionado ao lado do atual, instalar dependências em venv novo, copiar dados somente se houver migração aprovada, apontar serviço para a versão nova, reiniciar só o painel, conferir raiz, login, fila, editor em lote, um pedido em leitura e logs. Caddy só muda se a rota mudar.

Rollback: voltar o serviço para o diretório anterior, restaurar env e unit do backup se tiverem mudado, manter banco atual se não houve migração; se houve migração, restaurar banco consistente do backup e aceitar perda apenas do intervalo nomeado antes do deploy. Conferir HTTPS 200, serviço ativo e contagens do banco. Nunca rollback por apagar dados novos sem decisão expressa.

## Veredito

1. Backup confiável? Sim na VPS, validado com hash e restauração isolada. Ainda falta cópia cifrada fora da VPS.
2. Acesso seguro à VPS? Sim, chave existente aceita por SSH.
3. Versão real de produção conhecida? Sim como árvore de arquivos com hashes, não como commit Git.
4. Três ambientes inventariados? Sim, GitHub, local e VPS comparados por SHA-256.
5. Sincronização segura preparável? Sim, com revisão dos 9 divergentes e destino dos assets definido.
6. Pronto para planejar deploy? Sim para planejar. Não para executar sem autorização, branch sincronizada, build reproduzível e backup fora da VPS.
