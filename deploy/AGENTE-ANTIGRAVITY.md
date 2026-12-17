# Agente Antigravity + skill na VPS (mordomo.digital)

Objetivo: painel/fila chama o agente `agy` headless, que usa a skill
cartoon-3d-short do dono (Matheus) para produzir o vídeo. IA sai da cota
da assinatura Google AI; GPU segue Modal T4; tetos do sistema mantidos.

## Instalação na VPS (como usuário do serviço, não root)

```bash
# backup antes de mexer em produção
tar czf /root/backup-codigo-antes-agente-$(date +%F).tgz -C /opt novo-sistema-videos

curl -fsSL https://antigravity.google/cli/install.sh | bash
~/.local/bin/agy --version   # conferido: 1.5.32 em 2026-12-16
```

Skill do dono fora do repositório, chave protegida:

```bash
mkdir -p ~/.claude/skills
# copiar a pasta cartoon-3d-short do dono para ~/.claude/skills/
chmod 600 ~/.claude/skills/cartoon-3d-short/chave.txt
```

## Login Google (passo humano, uma vez)

```bash
GEMINI_FORCE_FILE_STORAGE=true TZ=UTC ~/.local/bin/agy login
```

Sem navegador na VPS, o `agy` imprime uma URL de autorização. Rafael ou
Matheus abre a URL em qualquer aparelho, entra com a conta Google do
plano (Google AI Pro/Ultra) e cola o código de volta no terminal.
Nenhuma senha passa pelo chat. `GEMINI_FORCE_FILE_STORAGE` evita o loop
de keyring em Linux headless. Conferir com `agy usage`.

## Ligar no sistema

No `/etc/novo-sistema-videos.env`:

```
RENDER_MODO=agente
AGY_BIN=/home/<usuario-servico>/.local/bin/agy
SKILL_CARTOON_DIR=/home/<usuario-servico>/.claude/skills/cartoon-3d-short
AGENTE_TIMEOUT_S=5400
```

Subir `sistema/agente.py` e `sistema/worker.py`, reiniciar o serviço,
conferir HTTPS/login e reprocessar um vídeo de teste pelo painel.
Status, tempo de parede e custo GPU por vídeo ficam registrados como nos
outros modos; custo de IA registrado como cota da assinatura (US$ 0 por
token). Rollback: voltar `RENDER_MODO=modal` e reiniciar, ou restaurar
o tar de backup. Dados e versões anteriores não são tocados.
