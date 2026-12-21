import { useEffect, useRef, useState } from 'react'
import { Info, X } from 'lucide-react'

export type InstrucoesEstilo = {
  resumo?: string
  mandar?: string[]
  exemplo_bom?: string
  exemplo_ruim?: string
  agente?: string[]
  aprovacao?: string
  custo?: string
  dicas?: string[]
  exemplo_prompt?: string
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

export function BotaoInfoEstilo({ estilo, aoUsarExemplo }: {
  estilo?: EstiloInfo | null
  aoUsarExemplo?: (estilo: EstiloInfo, exemplo: string) => void
}) {
  const [aberto, setAberto] = useState(false)
  const [copiado, setCopiado] = useState(false)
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
              <Lista titulo="O que mandar" itens={ins.mandar} />
              {ins.exemplo_bom && (
                <section className="info-estilo-secao exemplo-bom">
                  <h3>Exemplo bom</h3>
                  <p>{ins.exemplo_bom}</p>
                </section>
              )}
              {ins.exemplo_prompt && (
                <section className="info-estilo-secao exemplo-prompt">
                  <h3>Prompt de referência (copiar e adaptar)</h3>
                  <p>Exemplo megadetalhado de pedido neste estilo. Troque
                    o tema e os beats pelos do seu vídeo; o prompt do
                    pedido é quem manda.</p>
                  <div className="info-estilo-acoes">
                    <button type="button" className="info-estilo-acao"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(
                            ins.exemplo_prompt!)
                          setCopiado(true)
                        } catch { setCopiado(false) }
                      }}>{copiado ? 'Copiado' : 'Copiar exemplo'}</button>
                    {aoUsarExemplo && (
                      <button type="button" className="info-estilo-acao"
                        onClick={() => {
                          setAberto(false)
                          aoUsarExemplo(estilo, ins.exemplo_prompt!)
                        }}>Usar como base no formulário</button>
                    )}
                  </div>
                  <pre className="info-estilo-prompt">
                    {ins.exemplo_prompt}</pre>
                </section>
              )}
              {ins.exemplo_ruim && (
                <section className="info-estilo-secao exemplo-ruim">
                  <h3>Exemplo que rende mal</h3>
                  <p>{ins.exemplo_ruim}</p>
                </section>
              )}
              <Lista titulo="O que o agente faz" itens={ins.agente} />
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
              <Lista titulo="Dicas para o melhor resultado" itens={ins.dicas} />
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
  aoUsarExemplo,
}: {
  estilos: EstiloInfo[]
  selecionado?: string
  aoEscolher?: (id: string) => void
  aoUsarExemplo?: (estilo: EstiloInfo, exemplo: string) => void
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
          <BotaoInfoEstilo estilo={e} aoUsarExemplo={aoUsarExemplo} />
        </span>
      ))}
    </div>
  )
}
