// Rota por caminho limpo: /videos/<id>, /novo/agente, /galeria.
// A URL reflete onde a pessoa está, recarregar mantém o lugar e o
// link abre direto no item. Link antigo com # continua abrindo:
// o hash vira caminho limpo na hora, sem recarregar.
export type Rota = {
  tela: string
  criacao?: 'agente' | 'automatico'
  videoId?: string
  pastaEstilo?: string
  pastaPerfil?: string
  estilos?: string[]
  perfis?: string[]
}

const TELAS = ['visao', 'videos', 'novo', 'galeria', 'perfis',
  'usuarios', 'configuracoes', 'lote', 'recados']

// Converte link antigo #/videos/<id> para /videos/<id> uma vez,
// antes de qualquer leitura de rota.
export function limparHashAntigo() {
  if (!location.hash.startsWith('#/')) return
  const limpo = location.hash.slice(1)
  history.replaceState(null, '', limpo)
}
limparHashAntigo()

export function lerRota(
  caminhoCompleto = location.pathname + location.search): Rota {
  const [caminho, consulta = ''] = caminhoCompleto
    .replace(/^#?\/?/, '').split('?')
  const partes = caminho.split('/').filter(Boolean).map(decodeURIComponent)
  const params = new URLSearchParams(consulta)
  const lista = (nome: string) =>
    (params.get(nome) || '').split(',').filter(Boolean)
  const [tela, a, b, c] = partes
  if (!tela || !TELAS.includes(tela)) return { tela: 'visao' }
  if (tela === 'novo') {
    return { tela, criacao: a === 'automatico' ? 'automatico' : 'agente' }
  }
  if (tela === 'videos') {
    if (a === 'pasta') {
      // Link antigo de pasta: vira filtro de um estilo/perfil.
      return { tela, pastaEstilo: b || '', pastaPerfil: c || '',
        estilos: b ? [b] : [], perfis: c ? [c] : [] }
    }
    if (a) return { tela, videoId: a }
    return { tela, estilos: lista('estilos'), perfis: lista('perfis') }
  }
  return { tela }
}

export function caminhoDaRota(r: Rota): string {
  if (r.tela === 'novo') return '/novo/' + (r.criacao || 'agente')
  if (r.tela === 'videos' && r.videoId) {
    return '/videos/' + encodeURIComponent(r.videoId)
  }
  if (r.tela === 'videos' && (r.estilos?.length || r.perfis?.length)) {
    const params = new URLSearchParams()
    if (r.estilos?.length) params.set('estilos', r.estilos.join(','))
    if (r.perfis?.length) params.set('perfis', r.perfis.join(','))
    return '/videos?' + params.toString()
  }
  if (r.tela === 'videos' && r.pastaEstilo) {
    return '/videos/pasta/' + encodeURIComponent(r.pastaEstilo) +
      (r.pastaPerfil ? '/' + encodeURIComponent(r.pastaPerfil) : '')
  }
  return '/' + r.tela
}

// Navegar empilha no histórico: voltar/avançar do navegador anda
// entre vídeo, pasta e telas. pushState não dispara popstate,
// então avisamos quem escuta para reler a rota.
export function navegar(r: Rota) {
  const caminho = caminhoDaRota(r)
  if (location.pathname + location.search !== caminho) {
    history.pushState(null, '', caminho)
    dispatchEvent(new PopStateEvent('popstate'))
  }
}
