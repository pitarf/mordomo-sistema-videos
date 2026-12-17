#!/usr/bin/env python3
"""Worker Modal T4 do motor genérico, dirigido pelo plano de cenas.

Uso (perfil rafael-teste-gpu já autenticado):
    MODAL_PROFILE=rafael-teste-gpu <venv>/bin/modal run motor/modal_app.py \
        --plano caminho/plano.json --modo stills|completo --saida resultado.tar.gz

Travas: timeout 15 min, retries=0, 1 container, aborta se cair para
SwiftShader/llvmpipe. Devolve tarball com stills ou vídeo sem áudio
(720x1280) + folha de frames + result.json + log. Áudio é muxado local.
Custo típico medido: centavos de crédito por chamada, US$ 0 do bolso.
"""
import io
import json
import os
import subprocess
import tarfile
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent          # motor/
ROOT = HERE.parent                              # novo-sistema-videos/
PROVA = Path(os.environ.get("PASTA_PROVA", str(HERE)))
TIMEOUT_S = 15 * 60

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "curl", "ca-certificates", "gnupg", "ffmpeg",
        "libgl1", "libegl1", "libvulkan1", "libgbm1", "libdrm2",
        "libxkbcommon0", "libnss3", "libatk1.0-0", "libatk-bridge2.0-0",
        "libcups2", "libasound2", "libxcomposite1", "libxdamage1",
        "libxfixes3", "libxrandr2", "libpango-1.0-0", "libcairo2",
        "fonts-dejavu-core",
    )
    .run_commands(
        "curl -fsSL https://deb.nodesource.com/setup_20.x | bash -",
        "apt-get install -y --no-install-recommends nodejs",
        "rm -rf /var/lib/apt/lists/*",
        "node --version && npm --version",
    )
    .uv_pip_install("pillow")
    .add_local_file(str(PROVA / "package.json"), "/app/package.json", copy=True)
    .add_local_file(str(PROVA / "package-lock.json"), "/app/package-lock.json", copy=True)
    .run_commands(
        "cd /app && npm ci --omit=dev",
        "npx -y @puppeteer/browsers install chrome@stable --path /opt/browsers",
        "ln -s \"$(find /opt/browsers -name chrome -type f | head -1)\" /usr/bin/chromium",
        "chromium --version",
    )
    .env({
        "NVIDIA_VISIBLE_DEVICES": "all",
        "NVIDIA_DRIVER_CAPABILITIES": "graphics,utility,compute",
        "PROJECT_ROOT": "/app",
        "OUT_DIR": "/tmp/out-motor",
        "PLANO_PATH": "/tmp/plano.json",
        "CHROME_PATH": "/usr/bin/chromium",
    })
    .add_local_dir(str(HERE), "/app/motor")
)

app = modal.App("novo-sistema-videos-motor", image=image)

SHEET_PY = """
import glob, sys
from PIL import Image, ImageDraw
padrao, destino, passo = sys.argv[1], sys.argv[2], int(sys.argv[3])
files = sorted(glob.glob(padrao))[::passo][:24]
cols, w, h = 6, 270, 480
rows = max(1, (len(files) + cols - 1) // cols)
img = Image.new('RGB', (cols * w, rows * (h + 26)), (18, 18, 18))
d = ImageDraw.Draw(img)
for i, f in enumerate(files):
    x, y = (i % cols) * w, (i // cols) * (h + 26)
    img.paste(Image.open(f).convert('RGB').resize((w, h)), (x, y + 26))
    d.text((x + 8, y + 6), f.rsplit('/', 1)[-1], fill=(255, 255, 0))
img.save(destino, quality=84)
print('sheet ok', len(files))
"""


def _run(cmd, timeout_s, env=None):
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, timeout=timeout_s, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, env=env)
        return proc.returncode, proc.stdout, round(time.time() - t0, 1)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return 124, out + f"\nTIMEOUT apos {timeout_s}s\n", round(time.time() - t0, 1)


def _impl(plano_json: str, modo: str) -> dict:
    out_dir = Path("/tmp/out-motor")
    out_dir.mkdir(parents=True, exist_ok=True)
    Path("/tmp/plano.json").write_text(plano_json)
    logs = []
    code, log, secs = _run(["nvidia-smi", "-L"], 60)
    logs.append(f"== nvidia-smi (codigo {code}, {secs}s) ==\n{log}")
    env = dict(os.environ, MODO=modo)
    code, log, secs = _run(["node", "/app/motor/render.mjs"], TIMEOUT_S - 360, env)
    logs.append(f"== render {modo} (codigo {code}, {secs}s) ==\n{log}")
    status = "ok" if code == 0 else f"falha_codigo_{code}"
    if code == 0 and modo == "completo":
        code_e, log_e, secs_e = _run(
            ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30",
             "-i", str(out_dir / "frames" / "f%04d.jpg"),
             "-vf", "scale=720:1280", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-crf", "20", "-preset", "medium", "-r", "30",
             "-movflags", "+faststart", str(out_dir / "video-sem-audio.mp4")], 360)
        logs.append(f"== encode (codigo {code_e}, {secs_e}s) ==\n{log_e}")
        if code_e != 0:
            status = "encode_falha"
        code_s, log_s, _ = _run(
            ["python3", "-c", SHEET_PY, str(out_dir / "frames" / "f*.jpg"),
             str(out_dir / "folha.jpg"), "45"], 120)
        logs.append(f"== sheet (codigo {code_s}) ==\n{log_s}")
    if code == 0 and modo == "stills":
        code_s, log_s, _ = _run(
            ["python3", "-c", SHEET_PY, str(out_dir / "stills" / "beat-*.jpg"),
             str(out_dir / "folha-stills.jpg"), "1"], 120)
        _run(["python3", "-c", SHEET_PY,
              str(out_dir / "stills" / "seq-*.jpg"),
              str(out_dir / "folha-sequencia.jpg"), "1"], 120)
        logs.append(f"== sheet stills (codigo {code_s}) ==\n{log_s}")
    (out_dir / "log-modal.txt").write_text("\n".join(logs))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for nome in ["video-sem-audio.mp4", "folha.jpg", "folha-stills.jpg", "folha-sequencia.jpg",
                     "result.json", "log-modal.txt"]:
            p = out_dir / nome
            if p.exists():
                tar.add(p, arcname=nome)
        stills = out_dir / "stills"
        if stills.exists():
            for p in sorted(stills.glob("*.jpg")):
                tar.add(p, arcname=f"stills/{p.name}")
    result = {}
    if (out_dir / "result.json").exists():
        result = json.loads((out_dir / "result.json").read_text())
    return {"status": status, "result": result,
            "log_tail": "\n".join(logs)[-3500:], "tarball": buf.getvalue()}


@app.function(gpu="T4", cpu=2.0, memory=8192, timeout=TIMEOUT_S,
              retries=0, max_containers=1, scaledown_window=2)
def render_t4(plano_json: str, modo: str) -> dict:
    return _impl(plano_json, modo)


@app.local_entrypoint()
def main(plano: str = "plano.json", modo: str = "stills",
         saida: str = "resultado-modal.tar.gz"):
    plano_json = Path(plano).read_text()
    print(f"Subindo render do motor genérico na Modal T4, modo {modo} "
          f"(teto 15 min, sem retry).")
    t0 = time.time()
    res = render_t4.remote(plano_json, modo)
    parede = round(time.time() - t0, 1)
    out_path = Path(saida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(res["tarball"])
    r = res["result"]
    print(f"status: {res['status']}  parede: {parede}s")
    print(f"GL_RENDERER: {r.get('gl', {}).get('renderer')}")
    print(f"frames: {r.get('frames')}  render: {r.get('render_total_ms')}ms")
    print(f"tarball: {out_path} ({len(res['tarball']) // 1024} KiB)")
    meta = {"status": res["status"], "parede_s": parede, "result": r}
    out_path.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    print("--- fim do log remoto ---")
    print(res["log_tail"])
    if res["status"] != "ok":
        raise SystemExit("Render nao fechou ok; ver log no tarball.")
