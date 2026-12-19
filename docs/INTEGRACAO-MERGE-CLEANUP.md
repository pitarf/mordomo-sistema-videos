# Integração seletiva main x feat/garimpo-conteudo

Branch `integration/merge-cleanup`, baseada na `main` (`b1a9c3c`).
Base comum das duas branches: `429d118`. Main 1 commit à frente,
`feat/garimpo-conteudo` 42 à frente. Merge direto conflita em
`sistema/web.py` (verificado com `git merge-tree`).

## Integrado (independente do Garimpo)
- `.github/workflows/testes.yml`: CI Python 3.11 + FFmpeg, execução manual.
- `sistema/web.py`: f-string de reprocessamento compatível com Python 3.11,
  preservando todas as funcionalidades atuais da main.
- `tests/test_fluxo.py`: fixtures de vídeo geradas localmente no CI e
  raiz sem build premium redirecionando para login.

## Descartado (depende do Garimpo, proibido integrar)
- `sistema/garimpo.py`, `tests/test_garimpo.py`, `tests/test_garimpo_cache.py`,
  `GARIMPO.md`, `docs/PROMPT-VALIDACAO-GARIMPO-VPS.md`, rotas e painel do
  Garimpo em `sistema/web.py` e alterações de `PARTE-2.md` sobre o Garimpo.
- Remoção de `sistema/instagram_import.py` e `tests/test_instagram_import.py`
  feita na branch do Garimpo: mantidos como estão na main, sem alteração.
- Nenhum scraping ou download não oficial do Instagram entrou.
  Fluxo permitido segue upload manual e ZIP de exportação oficial
  no Editor em lote.

## Limitações
- 68 binários/assets seguem fora do Git, locais e em produção.
- Sem deploy, sem alteração na VPS, sem merge na main sem autorização.
- PR #1 original permanece aberto em draft, branch antiga preservada.
