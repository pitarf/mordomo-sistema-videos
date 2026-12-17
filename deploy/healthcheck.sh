#!/usr/bin/env bash
# Painel respondendo? 200 ou redirecionamento para login contam como ok.
set -u
PORTA="${PORTA:-8765}"
CODIGO="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://127.0.0.1:$PORTA/" || echo 000)"
case "$CODIGO" in
  200|301|302|303|307|308) echo "ok ($CODIGO)"; exit 0 ;;
  *) echo "falhou ($CODIGO)"; exit 1 ;;
esac
