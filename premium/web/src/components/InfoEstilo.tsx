import { useEffect, useRef, useState } from 'react'
import { Info, X } from 'lucide-react'

export type InstrucoesEstilo = {
  resumo?: string
  mandar?: string[]
  aprovacao?: string
  custo?: string
}

export type EstiloInfo = {
  id: string
  nome: string
  descricao?: string
  ativo?: boolean
  skill?: string
  instrucoes?: InstrucoesEstilo
}

const Lista = ({ titulo, itens }: { titulo: string; itens?: string[] }) =>
  itens?.length ? (
    <section className="info-estilo-secao">
      <h3>{titulo}</h3>
      <ul>
        {itens.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  ) : null

export function BotaoInfoEstilo({ estilo }: { estilo?: EstiloInfo | null }) {
  const [aberto, setAberto] = useState(false)
  const fecharRef = useRef<HTMLButtonElement>(null)
  const abrirRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!aberto) return
    fecharRef.current?.focus()
    const tecla = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setAberto(false)
    }
    document.addEventListener('keydown', tecla)
    return () => {
      document.removeEventListener('keydown', tecla)
      abrirRef.current?.focus()
    }
  }, [aberto])

  if (!estilo) return null
  const ins = estilo.instrucoes || {}
  const tituloId = `info-estilo-${estilo.id}`

  return (
    <>
      <button
        ref={abrirRef}
        type="button"
        className="info-estilo-btn"
        aria-label={`Como preparar um pedido no estilo ${estilo.nome}`}
        title={`Como preparar um pedido no estilo ${estilo.nome}`}
        onClick={() => setAberto(true)}
      >
        <Info size={17} aria-hidden="true" />
      </button>
      {aberto && (
        <div
          className="info-estilo-fundo"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setAberto(false)
          }}
        >
          <div
            className="info-estilo-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby={tituloId}
          >
            <div className="info-estilo-topo">
              <div>
                <h2 id={tituloId}>{estilo.nome}</h2>
                {estilo.ativo === false && (
                  <span className="badge warn">
                    <span className="dot" />
                    estilo pausado
                  </span>
                )}
              </div>
              <button
                ref={fecharRef}
                type="button"
                className="info-estilo-fechar"
                aria-label="Fechar instruções"
                onClick={() => setAberto(false)}
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <div className="info-estilo-corpo">
              {ins.resumo && <p className="info-estilo-resumo">{ins.resumo}</p>}
              {estilo.skill && <p className="help">Skill: {estilo.skill}</p>}
              <Lista titulo="Como pedir" itens={ins.mandar} />
              {ins.aprovacao && (
                <section className="info-estilo-secao">
                  <h3>Aprovação</h3>
                  <p>{ins.aprovacao}</p>
                </section>
              )}
              {ins.custo && (
                <section className="info-estilo-secao">
                  <h3>Custo esperado</h3>
                  <p>{ins.custo}</p>
                </section>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

export function LinhaEstilosInfo({
  estilos,
  selecionado,
  aoEscolher,
}: {
  estilos: EstiloInfo[]
  selecionado?: string
  aoEscolher?: (id: string) => void
}) {
  if (!estilos.length) return null
  return (
    <div className="estilos-info-linha" aria-label="Estilos e instruções">
      {estilos.map((e) => (
        <span
          key={e.id}
          className={`estilo-info-chip ${selecionado === e.id ? 'selected' : ''} ${e.ativo === false ? 'pausado' : ''}`}
        >
          {aoEscolher && e.ativo !== false ? (
            <button type="button" onClick={() => aoEscolher(e.id)}>
              {e.nome}
            </button>
          ) : (
            <span>
              {e.nome}
              {e.ativo === false ? ' (pausado)' : ''}
            </span>
          )}
          <BotaoInfoEstilo estilo={e} />
        </span>
      ))}
    </div>
  )
}
