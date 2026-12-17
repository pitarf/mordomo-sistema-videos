# Garimpo de conteúdo

Branch: feat/garimpo-conteudo.

## O que está implementado

- Rota autenticada /garimpo, ligada à navegação do painel.
- Campo para @/URL de perfil público.
- Campo para até 20 links individuais, um por linha.
- Leitura de metadados Open Graph da página pública.
- Galeria server-rendered com miniatura, título, descrição e link original.
- Seleção dos resultados que expõem um arquivo de vídeo direto.
- Confirmação obrigatória de autorização antes da importação.
- Importação dos arquivos selecionados para um lote real do Editor em lote,
  com preparação de prévia/corte pelo pipeline já existente.
- Limpeza da integração antiga baseada na API da Meta e dos testes obsoletos.
- Tudo roda no processo Python da VPS, sem Playwright, Node ou dependências
  extras.

## Limitações de acesso

O módulo não consegue garantir a listagem completa de publicações de um
perfil. O HTML público do Instagram pode omitir os Reels e seus arquivos.
Nesses casos, a tela mostra o perfil como consultado, mas não inventa uma
galeria. O caminho alternativo é upload de arquivo próprio/autorizado ou ZIP
no Editor em lote.

Não há API da Meta, login, cookies, endpoints privados, CAPTCHA, proxy ou
tentativa de contornar bloqueios. Respostas 401, 403 e 429 são tratadas como
restrição. Downloads só são permitidos quando a página expõe URL HTTPS
direta em hosts CDN aprovados; redirecionamentos também são validados.
Cada mídia tem limite de 500 MB. A pesquisa aceita até 20 links por vez.

## Testes

Os testes são offline, com HTML simulado:

    python3 -m unittest tests.test_garimpo -v

A execução de ponta a ponta na VPS ainda precisa ser validada com links que
estejam publicamente acessíveis. Não implante em produção antes de rodar os
testes do projeto e conferir o fluxo na VPS.
