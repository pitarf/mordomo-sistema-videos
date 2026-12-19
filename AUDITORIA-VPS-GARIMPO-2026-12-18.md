# Auditoria VPS Mordomo e Garimpo, 2026-12-18

Custo: US$ 0. Sem merge, sem deploy, sem alteração em produção.

## Infraestrutura: BLOQUEADO na conferência direta
- SSH daqui resetou ou estourou timeout nas 14 tentativas, no proxy de saída, antes de autenticar. Mesmo túnel intermitente já diagnosticado hoje. Não foi possível conferir SO, CPU, memória, disco e logs por dentro nesta rodada.
- Evidência anterior de hoje, conferência por dentro às 14h: serviço e Caddy ativos, disco 30%, memória folgada, sem fail2ban, sem rate limit, raiz local 200. Publicações posteriores com serviço ativo e raiz 200.
- HTTPS daqui para mordomo.digital caiu vazio em cerca de 10s nas 2 tentativas, padrão do túnel, não prova de servidor fora.

## Git: FALHOU divergência, PENDENTE DE AUTORIZAÇÃO para sincronizar
- GitHub main: 429d118. Branch feat/garimpo-conteudo: 65d637d.
- Workspace local main: 1549dbc, com muitos arquivos modificados e novos não commitados, porque produção evoluiu por publicação direta com backup na VPS.
- Produção está à frente do GitHub e sem o Garimpo. Branch feat está atrás da produção atual. Merge direto sobrescreveria ou conflitaria com estilos, perfis, pixel art, sociedade simulada, foto ou vídeo, posição do @, modal de info, botão Eu autorizo e etapas corrigidas.
- Não sobrescrevi alteração local, não fiz merge do PR 1, não alterei branch principal.

## Garimpo: BLOQUEADO por regra, testes PASSOU no clone
- Clone isolado da branch em /tmp: sistema/garimpo.py com 328 linhas, testes 18 do garimpo OK, suíte completa 66 testes OK, sintaxe OK.
- O módulo acessa HTML público do Instagram sem cookie, sem API privada e sem contornar bloqueio, e baixa mídia do CDN para importar no editor em lote.
- Pela regra vigente de Rafael, raspagem e download não oficial de Instagram estão recusados. Caminhos aceitos: upload em massa e exportação oficial da conta em ZIP, já existentes no editor em lote.
- Logo, validar extração e download ao vivo e publicar o Garimpo fica BLOQUEADO até decisão nova explícita de Rafael mudando essa regra. Não testei contra Instagram ao vivo.

## Testes
- Garimpo e cache: 18 OK. Suíte da branch: 66 OK. Produção: não testada por dentro nesta rodada pelo túnel.

## Correções
- Nenhuma em produção. Nenhum commit criado. Correção necessária antes de qualquer deploy: rebase da feat sobre produção atual em ambiente seguro, resolver conflitos, rodar suíte atual completa, backup confirmado e autorização explícita de Rafael.

## Plano aguardando autorização
1. Rafael decide se muda a regra do Instagram ou se Garimpo fica fora.
2. Se mudar: sincronizar GitHub com produção, rebase da feat, testes, backup, deploy com rollback.
3. Se não mudar: fechar PR sem merge e manter upload e exportação oficial.
