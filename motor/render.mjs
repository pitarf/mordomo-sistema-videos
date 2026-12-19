#!/usr/bin/env node
// Render do motor genérico na GPU. Aborta se cair para software.
// Env: PROJECT_ROOT (raiz com motor/ e node_modules/), PLANO_PATH,
// OUT_DIR, MODO=stills|completo, CHROME_PATH.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.PROJECT_ROOT || path.dirname(HERE);
const OUT = process.env.OUT_DIR || path.join(ROOT, "out-render");
const MODO = process.env.MODO || "completo";
const PLANO = process.env.PLANO_PATH || path.join(ROOT, "plano.json");
const FPS = 30;
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
  ".json": "application/json", ".jpg": "image/jpeg", ".png": "image/png",
  ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".bin": "application/octet-stream" };
const plano = JSON.parse(fs.readFileSync(PLANO, "utf8"));

const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url.split("?")[0]);
  if (url === "/plano.json") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify(plano));
  }
  const file = path.join(ROOT, url === "/" ? "motor/index.html" : url);
  if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.writeHead(404); return res.end("not found");
  }
  res.writeHead(200, { "Content-Type": MIME[path.extname(file)] || "application/octet-stream" });
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/chromium",
  headless: true,
  args: process.env.PERMITIR_SOFTWARE === "1"
    ? ["--no-sandbox", "--disable-dev-shm-usage", "--mute-audio",
       "--use-gl=angle", "--use-angle=swiftshader"]
    : ["--no-sandbox", "--disable-dev-shm-usage", "--mute-audio",
       "--enable-gpu-rasterization", "--ignore-gpu-blocklist",
       "--enable-webgl", "--disable-software-rasterizer",
       "--use-gl=angle", "--use-angle=gl-egl"],
});
const page = await browser.newPage();
let erroPagina = "";
page.on("pageerror", e => { erroPagina = e.message; console.error("[pageerror]", e.message); });
page.on("console", m => console.log("[console]", m.type(), m.text()));
page.on("error", e => console.error("[page crash]", e.message));
await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: "networkidle0", timeout: 120000 });
try {
  await page.waitForFunction("window.ready === true", { timeout: 60000 });
} catch (e) {
  console.error("FALHA: cena não ficou pronta.", erroPagina || e.message);
  await browser.close(); server.close(); process.exit(3);
}
const duration = await page.evaluate("window.DURATION");

const gl = await page.evaluate(() => {
  const c = document.createElement("canvas");
  const ctx = c.getContext("webgl2") || c.getContext("webgl");
  if (!ctx) return { error: "sem contexto WebGL" };
  const ext = ctx.getExtension("WEBGL_debug_renderer_info");
  return {
    vendor: ext ? ctx.getParameter(ext.UNMASKED_VENDOR_WEBGL) : ctx.getParameter(ctx.VENDOR),
    renderer: ext ? ctx.getParameter(ext.UNMASKED_RENDERER_WEBGL) : ctx.getParameter(ctx.RENDERER),
  };
});
console.log("GL_RENDERER:", gl.renderer);
const software = /swiftshader|llvmpipe|software|angle \(google/i.test(`${gl.vendor} ${gl.renderer}`);
if ((software || gl.error) && process.env.PERMITIR_SOFTWARE !== "1") {
  await browser.close(); server.close();
  console.error("FALHA: WebGL caiu para software. Render invalido, abortando.");
  process.exit(2);
}

fs.mkdirSync(path.join(OUT, MODO === "stills" ? "stills" : "frames"), { recursive: true });
const t0 = Date.now();
let tempos = [];
if (MODO === "stills") {
  // still no meio de cada beat + tira de movimento em sequência
  // (início/meio/fim em resolução cheia): distorção progressiva e
  // transição só aparecem em sequência, miniatura não basta.
  for (const [i, b] of plano.beats.entries()) {
    const dur = Math.max(0.1, b.fim_s - b.inicio_s);
    const pontos = [b.inicio_s + dur * 0.12, (b.inicio_s + b.fim_s) / 2,
                    b.fim_s - dur * 0.08];
    for (const [k, t] of pontos.entries()) {
      const dataUrl = await page.evaluate(([tt, f]) => window.renderFrame(tt, f), [t, "jpeg"]);
      const nome = k === 1 ? `beat-${String(i).padStart(2, "0")}.jpg`
                           : `seq-${String(i).padStart(2, "0")}-${k}.jpg`;
      fs.writeFileSync(path.join(OUT, "stills", nome),
        Buffer.from(dataUrl.split(",")[1], "base64"));
      tempos.push(t);
    }
  }
} else {
  const total = Math.round(FPS * duration);
  for (const tt of [0.5, duration / 2]) // warmup shaders
    await page.evaluate(([t, f]) => window.renderFrame(t, f), [tt, "jpeg"]);
  const perFrame = [];
  for (let i = 0; i < total; i++) {
    const s = Date.now();
    const dataUrl = await page.evaluate(([tt, f]) => window.renderFrame(tt, f), [i / FPS, "jpeg"]);
    fs.writeFileSync(path.join(OUT, "frames", `f${String(i).padStart(4, "0")}.jpg`),
      Buffer.from(dataUrl.split(",")[1], "base64"));
    perFrame.push(Date.now() - s);
    if ((i + 1) % 300 === 0) console.log(i + 1, "/", total);
  }
  tempos = perFrame;
}
const beatsQuebrados = await page.evaluate("window.__beatsQuebrados || []");
const renderMs = Date.now() - t0;
await browser.close(); server.close();
const result = {
  gl, software_fallback: software, modo: MODO, duration_s: duration, fps: FPS,
  frames: MODO === "stills" ? plano.beats.length : Math.round(FPS * duration),
  render_total_ms: renderMs,
  media_ms: MODO === "stills" ? null : Math.round(tempos.reduce((a, b) => a + b, 0) / tempos.length),
  beats_quebrados: beatsQuebrados,
};
fs.writeFileSync(path.join(OUT, "result.json"), JSON.stringify(result, null, 2));
console.log(JSON.stringify(result, null, 2));
