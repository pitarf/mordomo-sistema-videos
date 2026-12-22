// Relay próprio do Mordomo (função Vercel, plano gratuito).
// Caminho reserva quando o direto conta Muse -> mordomo.digital cai:
// a rede da Vercel alcança a VPS por fora do túnel das contas.
// Segurança: só rotas permitidas da fila/recados/comandos, token do worker
// exigido e repassado para o painel validar (nunca guardado nem logado aqui),
// limite de tamanho e de ritmo por IP, nada de shell nem rota livre.
const BASE = "https://mordomo.digital";
const ROTAS_POST = [
  /^\/api\/fila-agente\/resumo$/,
  /^\/api\/worker\/aguardar$/,
  /^\/api\/worker\/claim$/,
  /^\/api\/worker\/recados$/,
  /^\/api\/worker\/recados\/listar$/,
  /^\/api\/worker\/recados\/[a-z0-9]+\/(responder|ler)$/,
  /^\/api\/worker\/grade$/,
  /^\/api\/worker\/vozes\/listar$/,
  /^\/api\/worker\/kit\/versao$/,
  /^\/api\/worker\/comandos$/,
  /^\/api\/worker\/comandos\/listar$/,
  /^\/api\/worker\/pedidos\/[a-z0-9]+\/(status|erro|solicitacao|evento|voz|vozes-papeis)$/,
];
const ROTAS_GET = [/^\/api\/worker\/kit\/manifest$/, /^\/api\/fila-agente\/resumo$/];
const MAX_BYTES = 256 * 1024;
const JANELA_MS = 60 * 1000;
const MAX_POR_JANELA = 120;
const ritmo = new Map();

function permitido(ip) {
  const agora = Date.now();
  const lista = (ritmo.get(ip) || []).filter((t) => agora - t < JANELA_MS);
  if (lista.length >= MAX_POR_JANELA) return false;
  lista.push(agora);
  ritmo.set(ip, lista);
  return true;
}

module.exports = async (req, res) => {
  const ip = String(req.headers["x-forwarded-for"] || "sem-ip").split(",")[0].trim();
  if (!permitido(ip)) return res.status(429).json({ erro: "ritmo alto demais, tente já já" });

  // Prova de alcance Vercel -> VPS, sem segredo.
  if (req.method === "GET" && req.query && req.query.ping) {
    try {
      const r = await fetch(BASE + "/", { signal: AbortSignal.timeout(10000) });
      return res.status(200).json({ relay: "ok", mordomo_status: r.status });
    } catch (e) {
      return res.status(502).json({ relay: "ok", mordomo_status: null, erro: "VPS não respondeu ao relay" });
    }
  }

  const token = req.headers["x-worker-token"] || "";
  const identidade = String(req.headers["x-mordomo-identidade"] || "").slice(0, 60);
  if (!token || token.length < 16) return res.status(401).json({ erro: "token do worker ausente" });

  let corpo = req.body;
  if (typeof corpo === "string") { try { corpo = JSON.parse(corpo); } catch { corpo = null; } }
  if (!corpo || typeof corpo.caminho !== "string") return res.status(400).json({ erro: "caminho ausente" });
  const caminho = corpo.caminho;
  const metodo = corpo.metodo === "GET" ? "GET" : "POST";
  const rotas = metodo === "GET" ? ROTAS_GET : ROTAS_POST;
  if (!rotas.some((re) => re.test(caminho))) return res.status(403).json({ erro: "rota fora da lista permitida do relay" });

  const dados = corpo.dados && typeof corpo.dados === "object" ? corpo.dados : {};
  const form = new URLSearchParams();
  for (const [k, v] of Object.entries(dados)) form.set(k, String(v));
  if (form.toString().length > MAX_BYTES) return res.status(413).json({ erro: "pedido grande demais para o relay" });

  try {
    const r = await fetch(BASE + caminho, {
      method: metodo,
      headers: {
        "X-Worker-Token": token,
        "X-Mordomo-Identidade": identidade,
        "X-Mordomo-Caminho": "relay",
        ...(metodo === "POST" ? { "Content-Type": "application/x-www-form-urlencoded" } : {}),
      },
      body: metodo === "POST" ? form.toString() : undefined,
      signal: AbortSignal.timeout(40000),
    });
    const texto = await r.text();
    res.status(r.status).setHeader("Content-Type", r.headers.get("content-type") || "application/json");
    return res.send(texto);
  } catch (e) {
    return res.status(502).json({ erro: "relay não alcançou o mordomo agora; a fila guarda e tenta de novo" });
  }
};
