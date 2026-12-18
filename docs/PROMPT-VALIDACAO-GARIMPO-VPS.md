# Prompt para outra IA: validar o Garimpo na VPS

Você é responsável por executar uma **validação técnica independente** da feature Garimpo de Conteúdo Instagram deste repositório. Não reimplemente a feature e não amplie o escopo.

## Contexto obrigatório

- Repositório: https://github.com/pitarf/mordomo-sistema-videos
- Branch de teste: `feat/garimpo-conteudo`
- Pull request: https://github.com/pitarf/mordomo-sistema-videos/pull/1
- Feature: tela `/garimpo` que lê somente dados já expostos em páginas públicas do Instagram e, quando há URL direta de mídia compatível, permite importar para o Editor em lote.
- A aplicação é Python com biblioteca padrão, SQLite e FFmpeg. Consulte o README e `GARIMPO.md` antes de começar.
- O CI já executa a suíte automatizada. Esta tarefa é a validação complementar no ambiente real da VPS.

## Objetivo

Verificar, no ambiente de teste autorizado, se a versão da branch funciona de ponta a ponta:
1. A aplicação inicia e a rota `/garimpo` abre após autenticação.
2. A inspeção de perfis públicos e links individuais retorna resultados válidos quando a página pública realmente expõe os dados necessários.
3. Os resultados podem ser selecionados e importados para o Editor em lote.
4. Uma falha de download é tratada com mensagem clara, sem deixar lote parcial, arquivos temporários órfãos ou estado inconsistente.
5. A aplicação continua saudável depois dos testes.

## Regras de segurança e limites

- **Não faça merge, deploy, atualização de produção, reinicialização de serviços ou alteração de configuração** sem autorização explícita do responsável.
- Não altere banco, dados, arquivos de usuários ou biblioteca de produção. Prefira staging/cópia isolada e banco temporário.
- Não peça nem imprima senhas, cookies, tokens, chaves, arquivos `.env` ou credenciais. Use o mecanismo seguro de acesso já disponibilizado pelo responsável. Nunca cole segredos no relatório.
- Não faça login no Instagram, não use API da Meta, cookies, endpoints privados, CAPTCHA, proxy rotativo, fingerprint spoofing ou qualquer contorno de bloqueios.
- Use apenas perfis e links públicos, com autorização para testar. Faça poucas requisições, espaçadas, e respeite respostas 401, 403 e 429. Se houver bloqueio, pare; não tente contornar.
- Não baixe nem armazene conteúdo pessoal ou sensível. Use somente material de teste autorizado.
- Não exponha dados pessoais, URLs assinadas de CDN ou conteúdo baixado no relatório. Mascarar parâmetros sensíveis.
- Não altere código para fazer o teste passar. Se encontrar defeito, documente evidência reproduzível e sugira a menor correção.

## Procedimento

### 1. Identificar o ambiente e a versão
- Confirme se o ambiente disponibilizado é VPS de produção, staging ou desenvolvimento. Se for produção e não houver autorização expressa para testes, não execute testes ativos; limite-se a inspeções read-only e solicite staging.
- Registre branch, commit SHA, versão do Python, FFmpeg e estado do serviço.
- Confirme que o código em execução corresponde ao commit mais recente de `feat/garimpo-conteudo`. Não atualize o servidor para obter essa versão.
- Verifique logs recentes e healthcheck sem revelar segredos.

### 2. Teste de interface e autenticação
- Acesse o painel pelo endereço já fornecido pelo responsável.
- Faça login usando o fluxo seguro disponibilizado.
- Abra `/garimpo`, confirme carregamento, navegação, mensagens de validação e ausência de erros no console/log.
- Confirme que a tela não solicita credenciais do Instagram.

### 3. Inspeção de conteúdo público
- Use de 1 a 3 perfis públicos de teste previamente autorizados pelo responsável. Registre apenas os @handles no relatório.
- Inspecione também um link individual público, se disponível.
- Para cada tentativa, registre status, duração, quantidade de itens encontrados e se havia permalink, legenda/thumbnail e URL direta de mídia.
- Diferencie claramente:
  - **Sucesso funcional:** a página pública expôs mídia compatível e o Garimpo a identificou.
  - **Limitação da origem:** o HTML público não continha dados suficientes. Isso não prova defeito no código.
  - **Bloqueio externo:** 401/403/429, timeout ou indisponibilidade do Instagram. Interrompa tentativas, não contorne.
- Não classifique ausência de feed completo como falha automática: a feature só lê o HTML público, não executa JavaScript nem consulta endpoints adicionais.

### 4. Importação no Editor em lote
- Somente se houver mídia de teste autorizada e URL direta compatível, selecione um item e importe.
- Confirme que o lote aparece no Editor em lote, com arquivo acessível e metadados coerentes.
- Verifique se a confirmação de autorização é apresentada e respeitada.
- Não publique, renderize, distribua ou compartilhe o conteúdo.

### 5. Simular falha de download
- Faça o teste em staging/cópia isolada, nunca provocando falha deliberada em produção.
- Use o mecanismo de teste já existente na suíte ou um endpoint/URL de teste controlado que falhe de forma previsível. Não use um perfil real para provocar bloqueio.
- Confirme mensagem de erro clara, ausência de lote incompleto, limpeza de diretórios/arquivos temporários e manutenção da saúde do serviço.
- Não introduza alterações permanentes no banco ou no código.

### 6. Regressão e encerramento
- Execute a suíte documentada no README, incluindo:
  `python3 -m unittest discover -s tests -v`
- Se possível, execute o healthcheck existente.
- Verifique logs por tracebacks e erros novos.
- Encerre somente processos temporários iniciados por você. Não reinicie nem altere serviços persistentes.
- Preserve evidências sem capturar segredos, cookies ou conteúdo privado.

## Formato obrigatório do relatório

Entregue um relatório objetivo com:

1. **Ambiente:** VPS/staging/local, domínio mascarado se necessário, branch e SHA efetivamente testados.
2. **Pré-condições:** acesso disponível, autorização e limitações encontradas.
3. **Resultados por etapa:** PASSOU / FALHOU / BLOQUEADO / NÃO EXECUTADO.
4. **Tabela de testes:** caso, resultado, evidência sanitizada, duração.
5. **Perfis públicos:** somente @handles autorizados, sem dados pessoais.
6. **Importação:** confirmação de entrada no Editor em lote ou motivo objetivo para não executar.
7. **Falha de download:** resultado e confirmação de limpeza.
8. **Regressão:** comando executado, total de testes e resultado.
9. **Erros encontrados:** passos mínimos para reproduzir, impacto e arquivo/função provável, sem corrigir por conta própria.
10. **Conclusão:** pronto para revisão / bloqueado por ambiente / requer correção.

Não declare que a VPS foi validada se só executou testes locais ou CI. Não declare sucesso na importação se não confirmou o lote dentro do Editor. Se faltar domínio, acesso, ambiente isolado ou perfis autorizados, marque a etapa como BLOQUEADA e informe exatamente o que falta.
