// Rota por hash: a URL reflete onde a pessoa está (tela, pasta ou
// vídeo aberto), recarregar mantém o lugar e o link abre direto no
// item. Sem hash, o painel abre na visão geral como antes.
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

export function lerRota(hash = location.hash): Rota {
  const [caminho, consulta = ''] = hash.replace(/^#\/?/, '').split('?')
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

export function hashDaRota(r: Rota): string {
  if (r.tela === 'novo') return '#/novo/' + (r.criacao || 'agente')
  if (r.tela === 'videos' && r.videoId) {
    return '#/videos/' + encodeURIComponent(r.videoId)
  }
  if (r.tela === 'videos' && (r.estilos?.length || r.perfis?.length)) {
    const params = new URLSearchParams()
    if (r.estilos?.length) params.set('estilos', r.estilos.join(','))
    if (r.perfis?.length) params.set('perfis', r.perfis.join(','))
    return '#/videos?' + params.toString()
  }
  if (r.tela === 'videos' && r.pastaEstilo) {
    return '#/videos/pasta/' + encodeURIComponent(r.pastaEstilo) +
      (r.pastaPerfil ? '/' + encodeURIComponent(r.pastaPerfil) : '')
  }
  return '#/' + r.tela
}

// Navegar empilha no histórico: voltar/avançar do navegador anda
// entre vídeo, pasta e telas. pushState não dispara hashchange,
// então quem navega também atualiza o próprio estado.
export function navegar(r: Rota) {
  const hash = hashDaRota(r)
  if (location.hash !== hash) history.pushState(null, '', hash)
}
