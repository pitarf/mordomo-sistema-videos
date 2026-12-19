# Garimpo (oficial)

Fluxo: **@perfil ou URL → buscar → galeria → selecionar → importar →
Editor em lote** (mesmo lote, itens e processamento existentes).

## Como funciona

Usa **Business Discovery** do Instagram Graph API, mecanismo oficial da
Meta: uma conta profissional conectada ao app consulta outra conta
profissional pública pelo @ e recebe metadados e, quando disponível, o
`media_url`. O download é só desse URL, só do CDN da Meta
(`*.cdninstagram.com`, `*.fbcdn.net`), com redirect validado, timeout,
teto de 500 MB, tipo de conteúdo e assinatura MP4/MOV conferidos. Na
importação a busca é refeita e só IDs que a API acabou de listar entram;
URL vinda do navegador nunca é baixada.

Telas: premium (aba Editor em lote, cartão Garimpo) e clássica
(`/editor-lote/garimpo`). API: `POST /api/garimpo/buscar` e
`POST /api/garimpo/importar`, só admin logado. A galeria não recebe
`media_url`.

## Configuração (servidor, fora do Git)

No ambiente do serviço (arquivo de env com permissão restrita):

- `GARIMPO_IG_BUSINESS_ID`: id numérico da conta profissional conectada
  ao app da Meta.
- `GARIMPO_META_TOKEN`: token oficial com as permissões que a Meta exige
  para Business Discovery no app aprovado.
- `GARIMPO_GRAPH_VERSION`: opcional, padrão `v21.0`.

Sem isso a tela diz claramente que a busca por @ não está conectada.
Nunca cole senha do Instagram; token não é exibido nem vai para log.

## Limitações reais

- Só conta **profissional (Business/Creator) pública**. Conta pessoal,
  privada ou inexistente não é descoberta pela API oficial.
- Vídeo sem `media_url` na API (ex.: áudio licenciado) aparece como
  indisponível e não é baixado por outro caminho.
- 401/403/429 da Meta viram erro específico na tela; rate limit não é
  contornado.
- Sem scraping de HTML, cookie de sessão, endpoint privado, proxy ou
  CAPTCHA. O PR #1 antigo (HTML público) não foi integrado; dele só
  ficou a lição de validar host/redirect, reimplementada aqui.
- Alternativas sempre disponíveis: upload manual, exportação oficial
  em ZIP e importação do próprio canal conectado
  (`/editor-lote/instagram`).
- Direitos: importe só conteúdo que você tem autorização para usar.

## Testes

`tests/test_garimpo_oficial.py`: normalização, SSRF, parsing (inclui
carrossel e indisponível), 401/403/429, timeout, download/MIME/magic,
redirect e fluxo completo com fonte controlada que imita o contrato da
Meta. Isso não prova conta real: a prova final exige app/token oficial
do dono configurados no servidor.
