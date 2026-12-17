# Subir na VPS, passo a passo

Pacote pronto. Nada foi contratado nem publicado. Custo até aqui: zero.

## O que o Rafael precisa fornecer

1. **VPS Ubuntu comum** (22.04 ou 24.04, 2 vCPU / 4 GB sobra; quem renderiza
   é a GPU temporária na Modal, não a VPS). Provedor a escolher.
2. **Acesso SSH** à VPS (IP, usuário e chave ou senha).
3. **Domínio ou subdomínio** apontando para o IP da VPS
   (ex.: `videos.mordomo.digital`, registro A). Sem domínio o painel sobe
   só local na VPS; o HTTPS do Caddy precisa do domínio.
4. **Senha do painel**, escolhida por você. Ela vira hash na VPS e não
   fica escrita em lugar nenhum.

## O que roda sozinho

Na VPS, com a pasta copiada para lá:

```bash
# 1. gerar o hash da senha (pede a senha, imprime PAINEL_SENHA_HASH=...)
cd ~/novo-sistema-videos && python3 -m sistema.auth

# 2. instalar tudo (idempotente: pode rodar de novo)
sudo DOMINIO=videos.mordomo.digital PAINEL_SENHA_HASH='pbkdf2$...' bash deploy/install.sh
```

O `install.sh` faz, nesta ordem:

- Instala python3, ffmpeg, sqlite3, rsync, ufw e Caddy.
- Cria usuário de sistema sem login e as pastas:
  código em `/opt/novo-sistema-videos`, dados em
  `/var/lib/novo-sistema-videos/dados`, backups em
  `/var/backups/novo-sistema-videos`.
- Cria `/etc/novo-sistema-videos.env` (permissão 600, segredo gerado na
  hora) se ainda não existir. Modelo em `deploy/env.example`.
- Sobe o painel como serviço systemd (reinicia sozinho se cair, sobe no
  boot), escutando só em `127.0.0.1:8765`.
- Configura o Caddy com o domínio e HTTPS automático.
- Firewall: libera só SSH, 80 e 443. A porta do painel não fica exposta.
- Liga o backup diário às 03:30 (banco consistente + arquivos, últimos 14).
- Roda o healthcheck no fim.

## Dia a dia

```bash
systemctl status novo-sistema-videos        # está de pé?
journalctl -u novo-sistema-videos -f        # logs do painel
bash /opt/novo-sistema-videos/deploy/healthcheck.sh
sudo bash /opt/novo-sistema-videos/deploy/backup.sh   # backup na hora
```

Atualizar: copie a versão nova para outra pasta na VPS e rode
`sudo bash <pasta-nova>/deploy/update.sh`. Ele faz backup, guarda a versão
atual, troca o código, reinicia e confere. Se não responder:
`sudo bash /opt/novo-sistema-videos/deploy/rollback.sh`.
Dados nunca são tocados na atualização nem no rollback.

## O que falta para subir de verdade

- Contratar a VPS e apontar o domínio (decisão e custo do Rafael).
- Copiar a pasta para a VPS e rodar os dois comandos acima.
- Render na Modal segue desligado (`MODAL_ATIVADO=0`) até a ligação do
  render terminar e o limite de gasto estar definido. Ligar é trocar a
  variável e reiniciar o serviço.
- Backup hoje fica na própria VPS. Para segurança de verdade, depois vale
  copiar os backups para fora (outro servidor ou nuvem).
