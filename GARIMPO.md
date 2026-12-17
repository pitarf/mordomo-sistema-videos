# Garimpo de conteúdo

Branch de desenvolvimento: feat/garimpo-conteudo.

O módulo sistema/garimpo.py implementa a primeira camada de inspeção
pública, sem API da Meta. Aceita @, link de perfil e links individuais
de publicações/Reels. Faz uma requisição HTTPS comum à página pública e
lê apenas metadados Open Graph que a própria página entregar.

## Limites técnicos importantes

- O link individual pode retornar título, legenda, miniatura e, em alguns
  casos, uma URL direta de vídeo em CDN pública.
- O link de perfil é reconhecido, mas o HTML público normalmente não
  fornece uma listagem completa e confiável de Reels/publicações. O módulo
  não inventa uma galeria quando esses dados não vêm na resposta.
- Respostas 401, 403 e 429 são tratadas como restrição. Não há login,
  cookies de sessão, CAPTCHA, endpoints privados, proxy ou tentativa de
  contornar rate limit.
- O download só é oferecido quando a página pública expõe diretamente
  uma mídia em host CDN permitido. A reutilização depende de autorização.
- Quando o Instagram não expõe a mídia, o caminho seguro é importar o
  arquivo próprio/autorizado por upload ou ZIP no Editor em lote.

## Execução

Sem dependências extras: biblioteca padrão do Python. Compatível com a
execução atual na VPS Ubuntu. Os testes usam respostas simuladas e não
fazem requisições externas:

    python3 -m unittest tests.test_garimpo -v

## Próxima etapa de integração no painel

Adicionar a tela Garimpo com duas entradas (perfil e links individuais),
fila em segundo plano, grade de resultados e ação de importar os itens
autorizados para o Editor em lote. Essa integração deve preservar o
processamento sequencial e os limites de CPU/disco da VPS.
