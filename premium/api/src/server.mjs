// API Node do Mordomo premium — esqueleto funcional.
// Sem DATABASE_URL roda em modo mock (memória), para o front ser demonstrável.
// Com DATABASE_URL usa PostgreSQL via `pg` (instalar: npm i). Fila/worker: ver ARQUITETURA-PREMIUM.md.
import { createServer } from 'node:http'
import { randomUUID, scryptSync, timingSafeEqual, createHmac } from 'node:crypto'

const PORT = Number(process.env.PORT || 3333)
const TETOS = { ia: Number(process.env.TETO_IA_USD || 2), gpu: Number(process.env.TETO_GPU_CREDITO_USD || 1), bolso: 0 }

let pool = null
if (process.env.DATABASE_URL) {
  const { default: pg } = await import('pg')
  pool = new pg.Pool({ connectionString: process.env.DATABASE_URL })
}
const mock = {
  levas: [{ id: 'leva-1', nome: 'Projeto Neblina 42', criada_em: new Date().toISOString() }],
  videos: [{ id: '48a3bc37', leva_id: 'leva-1', titulo: 'E se você acordasse 100 anos no futuro?', status: 'gerando', custo_ia_usd: 0.35, custo_gpu_credito_usd: 0.02, custo_bolso_usd: 0 }],
  lotes: [], presets: [{ id: 'p1', nome: 'Perfil principal', nome_perfil: 'Acabei de achar', arroba: '@acabeideachar' }],
}
const sessoes = new Map() // token -> usuario_id (produção: tabela sessoes + cookie httpOnly assinado)

const json = (res, status, body) => { res.writeHead(status, { 'content-type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(body)) }
const corpo = req => new Promise(ok => { let d = ''; req.on('data', c => d += c); req.on('end', () => ok(d ? JSON.parse(d) : {})) })
const autenticado = req => sessoes.has((req.headers.cookie || '').match(/sessao=([\w-]+)/)?.[1])

// senha: scrypt com sal, nunca texto puro. Usuário seed vem da migração (ver doc).
export const hashSenha = (senha, sal = randomUUID()) => `${sal}:${scryptSync(senha, sal, 64).toString('hex')}`
export const confereSenha = (senha, guardado) => {
  const [sal, hex] = guardado.split(':'); const a = scryptSync(senha, sal, 64); const b = Buffer.from(hex, 'hex')
  return a.length === b.length && timingSafeEqual(a, b)
}
export const assina = (valor, segredo) => createHmac('sha256', segredo).update(valor).digest('hex')

const rotas = [
  ['GET', /^\/api\/saude$/, async () => ({ ok: true, banco: pool ? 'postgres' : 'mock', tetos: TETOS })],
  ['POST', /^\/api\/login$/, async (req, res) => {
    const { usuario, senha } = await corpo(req)
    // produção: SELECT em usuarios + confereSenha. Mock aceita admin/qualquer p/ demonstração local.
    if (usuario !== 'admin' || !senha) return json(res, 401, { erro: 'credenciais inválidas' })
    const token = randomUUID(); sessoes.set(token, usuario)
    res.setHeader('set-cookie', `sessao=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=604800`)
    return { ok: true, usuario }
  }],
  ['POST', /^\/api\/logout$/, async (req, res) => { res.setHeader('set-cookie', 'sessao=; HttpOnly; Path=/; Max-Age=0'); return { ok: true } }],
  ['GET', /^\/api\/dashboard$/, async () => ({
    prontos: 128, gerando: 1, tempo_medio_min: 6,
    custo_leva: mock.videos.reduce((s, v) => s + v.custo_ia_usd + v.custo_gpu_credito_usd, 0),
  })],
  // Gerador cartoon
  ['GET', /^\/api\/levas$/, async () => mock.levas],
  ['POST', /^\/api\/levas$/, async req => { const b = await corpo(req); const l = { id: randomUUID(), nome: b.nome || 'Nova leva' }; mock.levas.push(l); return l }],
  ['GET', /^\/api\/videos$/, async () => mock.videos],
  ['POST', /^\/api\/videos$/, async req => {
    const b = await corpo(req)
    if (!b.ideia) return { erro: 'ideia é obrigatória', _status: 422 }
    const v = { id: randomUUID().slice(0, 8), leva_id: b.leva_id, titulo: b.titulo || b.ideia, status: 'na-fila',
      custo_ia_usd: 0, custo_gpu_credito_usd: 0, custo_bolso_usd: 0, tetos: TETOS }
    mock.videos.push(v) // produção: INSERT + enfileira job tipo 'gerar-video'
    return v
  }],
  ['POST', /^\/api\/videos\/([\w-]+)\/reprocessar$/, async (req, res, m) => ({ ok: true, video: m[1], status: 'na-fila', versao_anterior_preservada: true })],
  ['POST', /^\/api\/videos\/([\w-]+)\/trecho$/, async (req, res, m) => ({ ok: true, video: m[1], ...(await corpo(req)) })],
  // Editor em lote (parte 2, separado do gerador)
  ['GET', /^\/api\/lotes$/, async () => mock.lotes],
  ['POST', /^\/api\/lotes$/, async req => { const b = await corpo(req); const l = { id: randomUUID(), status: 'recebendo', config: b }; mock.lotes.push(l); return l }],
  ['POST', /^\/api\/lotes\/([\w-]+)\/processar$/, async (req, res, m) => ({ ok: true, lote: m[1], status: 'processando' })],
  ['GET', /^\/api\/overlay-presets$/, async () => mock.presets],
  ['POST', /^\/api\/overlay-presets$/, async req => {
    if (mock.presets.length >= 7) return { erro: 'máximo de 7 pré-definições', _status: 422 }
    const p = { id: randomUUID(), ...(await corpo(req)) }; mock.presets.push(p); return p
  }],
]

createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x')
  const rota = rotas.find(([m, re]) => m === req.method && re.test(url.pathname))
  if (!rota) return json(res, 404, { erro: 'rota não encontrada' })
  const publica = ['/api/saude', '/api/login'].includes(url.pathname)
  if (!publica && !autenticado(req)) return json(res, 401, { erro: 'não autenticado' })
  try {
    const out = await rota[2](req, res, url.pathname.match(rota[1]))
    if (!res.writableEnded) json(res, out?._status || 200, out)
  } catch (e) { json(res, 500, { erro: String(e.message || e) }) }
}).listen(PORT, () => console.log(`mordomo-api em http://127.0.0.1:${PORT} (${pool ? 'postgres' : 'mock'})`))
