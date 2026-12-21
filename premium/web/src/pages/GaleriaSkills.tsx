import { useCallback, useEffect, useRef, useState } from 'react'
import { Clapperboard, Copy, Play, Sparkles, Upload } from 'lucide-react'
import { Button, Card } from '../components/ui'
import type { EstiloInfo } from '../components/InfoEstilo'

export type SkillGaleria = EstiloInfo & {
  tem_previa?: boolean
  previa_url?: string | null
  previa_origem?: string
}

export type PerfilGaleria = {
  id: string
  nome: string
  estilo: string
  padrao?: boolean
  estilo_ativo?: boolean
}

export type NovoPedidoInicial = {
  estilo: string
  perfilId?: string
  ideia?: string
  roteiro?: string
}

async function api(path: string) {
  const r = await fetch(path, { credentials: 'same-origin' })
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(d.erro || 'HTTP ' + r.status)
  return d
}

const ideiaDoExemplo = (exemplo: string) => {
  const linha = exemplo.split('\n').find((l) =>
    /^(IDEIA(\/T[IÍ]TULO)?|T[IÍ]TULO)\s*:/i.test(l.trim()))
  return linha ? linha.replace(/^[^:]+:\s*/, '').trim().slice(0, 500) : ''
}

export default function GaleriaSkills({ aoGerar }: {
  aoGerar: (inicial: NovoPedidoInicial) => void
}) {
  const [skills, setSkills] = useState<SkillGaleria[]>([])
  const [perfis, setPerfis] = useState<PerfilGaleria[]>([])
  const [admin, setAdmin] = useState(false)
  const [aberta, setAberta] = useState<string>('')
  const [erro, setErro] = useState('')
  const [copiado, setCopiado] = useState(false)
  const [origem, setOrigem] = useState(
    'Vídeo gerado na instalação da skill')
  const [enviando, setEnviando] = useState(false)
  const arquivoRef = useRef<HTMLInputElement>(null)
  const detalheRef = useRef<HTMLDivElement>(null)

  const carregar = useCallback(async () => {
    try {
      const d = await api('/api/galeria-skills')
      setSkills(d.skills || [])
      setPerfis(d.perfis || [])
      setAdmin(Boolean(d.admin))
      setErro('')
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Não consegui carregar a galeria')
    }
  }, [])

  useEffect(() => { carregar() }, [carregar])

  const detalhe = skills.find((s) => s.id === aberta) || null
  const ins = detalhe?.instrucoes || {}

  const perfilDaSkill = (estiloId: string) =>
    [...perfis]
      .sort((a, b) => Number(b.padrao || false) - Number(a.padrao || false))
      .find((p) => p.estilo === estiloId && p.estilo_ativo !== false)

  const gerar = (skill: SkillGaleria, exemplo?: string) => {
    if (skill.ativo === false) return
    aoGerar({
      estilo: skill.id,
      perfilId: perfilDaSkill(skill.id)?.id || '',
      ideia: exemplo ? ideiaDoExemplo(exemplo) : '',
      roteiro: exemplo || '',
    })
  }

  const abrir = (id: string) => {
    setAberta(id)
    setCopiado(false)
    requestAnimationFrame(() =>
      detalheRef.current?.scrollIntoView({ behavior: 'smooth' }))
  }

  const enviarPrevia = async () => {
    const arquivo = arquivoRef.current?.files?.[0]
    if (!detalhe || !arquivo) {
      setErro('Escolha o vídeo de instalação (MP4) para enviar.')
      return
    }
    setEnviando(true)
    try {
      const corpo = new FormData()
      corpo.append('video', arquivo)
      corpo.append('origem', origem)
      const r = await fetch(
        `/api/admin/galeria-skills/${detalhe.id}/previa`,
        { method: 'POST', body: corpo, credentials: 'same-origin' })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(d.erro || 'Falha ao enviar a prévia')
      await carregar()
      setErro('')
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Falha ao enviar a prévia')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="galeria-skills">
      <div className="page-head">
        <div>
          <h1>Galeria de skills</h1>
          <p>Cada skill com o vídeo gerado na instalação como prévia, o
            que ela é, como fazer o vídeo, instruções e prompt de
            referência. Gerar nessa skill já abre o pedido com o estilo
            e o perfil escolhidos.</p>
        </div>
      </div>
      {erro && <Card className="galeria-erro">{erro}</Card>}
      <div className="galeria-grade">
        {skills.map((s) => (
          <Card key={s.id}
            className={`galeria-card ${aberta === s.id ? 'selected' : ''}`}>
            {s.tem_previa && s.previa_url ? (
              <video className="galeria-previa" controls preload="metadata"
                playsInline src={s.previa_url} />
            ) : (
              <div className="galeria-sem-previa">
                <Clapperboard size={34} aria-hidden="true" />
                <strong>Aguardando vídeo de instalação</strong>
                <span>A prévia oficial desta skill ainda não foi
                  registrada.</span>
              </div>
            )}
            <h2>{s.nome}</h2>
            <p>{s.descricao}</p>
            {s.tem_previa && s.previa_origem && (
              <small className="galeria-origem">
                Prévia: {s.previa_origem}</small>
            )}
            {s.ativo === false && (
              <span className="badge warn"><span className="dot" />
                estilo pausado</span>
            )}
            <div className="galeria-acoes">
              <Button variant="ghost" onClick={() => abrir(s.id)}>
                Ver skill</Button>
              <Button disabled={s.ativo === false}
                onClick={() => gerar(s)}>
                <Sparkles size={16} aria-hidden="true" />
                Gerar nessa skill</Button>
            </div>
          </Card>
        ))}
      </div>

      {detalhe && (
        <Card className="galeria-detalhe">
          <div ref={detalheRef} />
          <div className="galeria-detalhe-topo">
            <div>
              <h2>{detalhe.nome}</h2>
              <p>{detalhe.descricao}</p>
              {detalhe.skill && (
                <small>Skill: {detalhe.skill}</small>)}
            </div>
            <Button disabled={detalhe.ativo === false}
              onClick={() => gerar(detalhe)}>
              <Play size={16} aria-hidden="true" />
              Gerar nessa skill</Button>
          </div>
          {detalhe.ativo === false && (
            <p className="galeria-pausado"><strong>Estilo pausado.</strong>
              {' '}Sem gerar enquanto estiver pausado.</p>
          )}
          <div className="galeria-detalhe-grade">
            <div>
              {detalhe.tem_previa && detalhe.previa_url ? (
                <>
                  <video className="galeria-player" controls
                    preload="metadata" playsInline
                    src={detalhe.previa_url} />
                  <p className="galeria-origem">
                    Prévia oficial da skill: {detalhe.previa_origem}</p>
                </>
              ) : (
                <div className="galeria-sem-previa grande">
                  <Clapperboard size={40} aria-hidden="true" />
                  <strong>Aguardando vídeo de instalação</strong>
                  <span>Quando o vídeo gerado na instalação desta skill
                    for registrado, ele aparece aqui como prévia
                    oficial.</span>
                </div>
              )}
              {admin && (
                <div className="galeria-upload">
                  <h3>Registrar prévia da skill (admin)</h3>
                  <label>Vídeo de instalação (MP4)
                    <input ref={arquivoRef} type="file"
                      accept="video/mp4,.mp4" /></label>
                  <label>Origem do vídeo
                    <input value={origem}
                      onChange={(e) => setOrigem(e.target.value)}
                      maxLength={300} /></label>
                  <Button variant="ghost" disabled={enviando}
                    onClick={enviarPrevia}>
                    <Upload size={16} aria-hidden="true" />
                    {enviando ? 'Enviando…' : 'Enviar prévia'}</Button>
                </div>
              )}
            </div>
            <div className="galeria-textos">
              <section>
                <h3>O que é a skill</h3>
                <p>{ins.resumo || detalhe.descricao}</p>
              </section>
              <section>
                <h3>Como fazer o vídeo</h3>
                <ol>{(ins.mandar || []).map((x) =>
                  <li key={x}>{x}</li>)}</ol>
              </section>
              <section>
                <h3>O que o agente faz</h3>
                <ul>{(ins.agente || []).map((x) =>
                  <li key={x}>{x}</li>)}</ul>
              </section>
              <section>
                <h3>Instruções e dicas</h3>
                <ul>{(ins.dicas || []).map((x) =>
                  <li key={x}>{x}</li>)}</ul>
                {ins.aprovacao && <p>{ins.aprovacao}</p>}
                {ins.custo && <p>{ins.custo}</p>}
              </section>
              {ins.exemplo_prompt && (
                <section>
                  <h3>Prompt de referência (copiar e adaptar)</h3>
                  <div className="galeria-acoes">
                    <Button variant="ghost" onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(
                          ins.exemplo_prompt!)
                        setCopiado(true)
                      } catch { setCopiado(false) }
                    }}>
                      <Copy size={16} aria-hidden="true" />
                      {copiado ? 'Copiado' : 'Copiar exemplo'}</Button>
                    <Button variant="ghost"
                      disabled={detalhe.ativo === false}
                      onClick={() => gerar(detalhe, ins.exemplo_prompt)}>
                      Usar como base no formulário</Button>
                  </div>
                  <pre className="info-estilo-prompt">
                    {ins.exemplo_prompt}</pre>
                </section>
              )}
            </div>
          </div>
        </Card>
      )}
    </div>
  )
}
