#!/usr/bin/env bash
# Instala os pacotes Python das skills de vídeo no venv do serviço e
# prova importando cada um. Roda no deploy pelo conector, antes da
# troca da release: se falhar, o deploy para e a versão atual fica.
# Uso: bash deploy/instalar-pacotes-python.sh [pasta-do-codigo]
set -euo pipefail
CODIGO="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
VENV="${VENV_SKILLS:-/var/lib/novo-sistema-videos/venv-skills}"
REQ="$CODIGO/requirements-skills.txt"
[ -f "$REQ" ] || { echo "requirements-skills.txt não encontrado em $CODIGO"; exit 1; }

echo "==> Pacotes Python das skills em $VENV"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -r "$REQ"

echo "==> Prova de import no venv do serviço"
"$VENV/bin/python" - <<'PY'
import importlib
for nome in ("moderngl", "numpy", "PIL", "edge_tts", "kokoro_onnx",
             "cv2", "faster_whisper"):
    modulo = importlib.import_module(nome)
    print(f"import ok: {nome} {getattr(modulo, '__version__', '')}".strip())
PY
ffmpeg -version | head -1
echo "pacotes python ok venv=$VENV"
