#!/usr/bin/env bash
# Deploy pelo conector: só commit que já está na main do GitHub.
# Backup antes, release nova ao lado, symlink troca, healthcheck e
# rollback automático se não responder. Dados/env/assets preservados.
set -euo pipefail
COMMIT="${1:-}"
case "$COMMIT" in
  *[!0-9a-f]*|"") echo "commit inválido"; exit 1 ;;
esac
[ "${#COMMIT}" = 40 ] || { echo "commit precisa de 40 caracteres"; exit 1; }
REPO="pitarf/mordomo-sistema-videos"
ATUAL_LINK=/opt/novo-sistema-videos-atual
ANTERIOR="$(readlink -f "$ATUAL_LINK")"
RELEASE="/opt/novo-sistema-videos-${COMMIT:0:7}"
ESTADO_DIR=/var/lib/mordomo-conector
mkdir -p "$ESTADO_DIR"

# Commit aprovado = já está no histórico da main (identical ou behind).
STATUS="$(curl -fsSL --max-time 30 \
  "https://api.github.com/repos/$REPO/compare/main...$COMMIT" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status",""))')"
case "$STATUS" in
  identical|behind) ;;
  *) echo "commit não está na main do GitHub (status=$STATUS); deploy recusado"; exit 1 ;;
esac

if [ -f "$RELEASE/.commit" ] && [ "$(cat "$RELEASE/.commit")" = "$COMMIT" ]; then
  echo "release já preparada: $RELEASE"
else
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  curl -fsSL --max-time 300 \
    "https://codeload.github.com/$REPO/tar.gz/$COMMIT" -o "$TMP/codigo.tar.gz"
  mkdir -p "$TMP/codigo"
  tar -xzf "$TMP/codigo.tar.gz" -C "$TMP/codigo" --strip-components=1
  [ -f "$TMP/codigo/sistema/web.py" ] || { echo "pacote sem sistema/web.py"; exit 1; }
  python3 -m compileall -q "$TMP/codigo/sistema" "$TMP/codigo/conector" || {
    echo "sintaxe reprovada; nada foi trocado"; exit 1; }
  # Assets, modelo e build que vivem só na VPS são preservados.
  for caminho in motor/assets modelos; do
    if [ -e "$ANTERIOR/$caminho" ]; then
      mkdir -p "$TMP/codigo/$(dirname "$caminho")"
      rsync -a "$ANTERIOR/$caminho/" "$TMP/codigo/$caminho/" 2>/dev/null || \
        cp -a "$ANTERIOR/$caminho" "$TMP/codigo/$caminho"
    fi
  done
  # dist versionado no commit vence; só preserva o anterior se o
  # pacote não trouxer build (npm pode não existir na VPS).
  if [ ! -f "$TMP/codigo/premium/web/dist/index.html" ] && [ -e "$ANTERIOR/premium/web/dist" ]; then
    mkdir -p "$TMP/codigo/premium/web"
    rsync -a "$ANTERIOR/premium/web/dist/" "$TMP/codigo/premium/web/dist/" 2>/dev/null || cp -a "$ANTERIOR/premium/web/dist" "$TMP/codigo/premium/web/dist"
  fi
  # Frontend: reconstrói se der; se não der, mantém o build preservado
  # e avisa na saída em vez de fingir build novo.
  if command -v npm >/dev/null && [ -f "$TMP/codigo/premium/web/package.json" ]; then
    if (cd "$TMP/codigo/premium/web" && npm ci --ignore-scripts --no-audit --no-fund >/dev/null 2>&1 \
        && npm run build >/dev/null 2>&1); then
      echo "frontend premium reconstruído"
      rm -rf "$TMP/codigo/premium/web/node_modules"
    else
      echo "aviso: build premium não rodou; mantido o build preservado"
    fi
  fi
  echo "$COMMIT" > "$TMP/codigo/.commit"
  rm -rf "$RELEASE.nova"
  mv "$TMP/codigo" "$RELEASE.nova"
  rm -rf "$RELEASE"
  mv "$RELEASE.nova" "$RELEASE"
fi

echo "backup antes do deploy:"
bash "$ANTERIOR/deploy/conector-backup.sh" || bash "$RELEASE/deploy/conector-backup.sh"

# Pacotes Python das skills (moderngl, numpy, Pillow, edge-tts,
# kokoro-onnx, opencv-python-headless, faster-whisper) no venv
# persistente do serviço, com prova de import. Se falhar, para aqui
# e a release atual continua no ar.
bash "$RELEASE/deploy/instalar-pacotes-python.sh" "$RELEASE"

printf '{"atual":"%s","anterior":"%s","commit":"%s"}\n' \
  "$RELEASE" "$ANTERIOR" "$COMMIT" > "$ESTADO_DIR/deploy.json"
ln -sfn "$RELEASE" "$ATUAL_LINK"
systemctl restart novo-sistema-videos.service
for i in 1 2 3 4 5 6 7 8 9 10; do
  CODIGO="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8765/ || echo 000)"
  case "$CODIGO" in 200|301|302|303|307|308) break ;; esac
  sleep 2
done
case "$CODIGO" in
  200|301|302|303|307|308) ;;
  *)
    echo "não respondeu ($CODIGO); rollback automático para $ANTERIOR"
    ln -sfn "$ANTERIOR" "$ATUAL_LINK"
    systemctl restart novo-sistema-videos.service
    exit 1 ;;
esac
echo "deploy ok commit=$COMMIT release=$RELEASE anterior=$ANTERIOR http=$CODIGO"
