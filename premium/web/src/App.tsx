import { useEffect, useRef, useState } from 'react'
import { LayoutDashboard, Sparkles, Layers, Film, Wallet, Clock, CheckCircle2, Loader2, Plus, Play, Download, Copy, Upload, BadgeCheck, Crown, LogOut, Scissors, Type, ArrowDownToLine, Frame, Captions, Wand2, RefreshCw, Trash2, Clapperboard, CirclePlus, Users, UserCog, MessagesSquare, Settings } from 'lucide-react'
import { Button, Card, Switch, Field } from './components/ui'
import { CropBox } from './components/CropBox'
import Pedidos from './pages/Pedidos'
import { lerRota, navegar } from './rota'
import GaleriaSkills, { type NovoPedidoInicial } from './pages/GaleriaSkills'
import { LinhaEstilosInfo, type EstiloInfo } from './components/InfoEstilo'

type Tela='visao'|'videos'|'novo'|'galeria'|'perfis'|'usuarios'|'configuracoes'|'lote'|'recados'|'gerador'
type Estilo=EstiloInfo&{descricao:string;skill:string;padrao:boolean}
type Video={id:string;leva_id:string;leva_nome:string;estilo:string;estilo_nome:string;ideia:string;titulo:string;status:string;detalhe_status:string;duracao_s:number;custo_estimado:number;custo_real:number|null;custo_ia:number|null;versao:number;arquivo_url:string|null;folha_url:string|null;criado_em:string}
type Leva={id:string;nome:string;total_videos:number;criado_em:string}
type Lote={id:string;status:string;detalhe_status:string;criado_em:string;total:number;prontos:number;config:any}
type Preset={id:string;nome:string;config:any}
type Dados={usuario:string;nome?:string;admin?:boolean;levas:Leva[];videos:Video[];estilos:Estilo[];estilos_info?:EstiloInfo[];lotes:Lote[];presets:Preset[]}
const fmt=(n:number|null|undefined)=> n==null?'—':'US$ '+n.toFixed(2).replace('.',',')
const badge=(s:string)=> <span className={`badge ${s==='pronto'?'ok':s==='falhou'?'err':s==='na-fila'||s==='aguardando'?'info':'warn'}`}><span className="dot"/>{s}</span>
async function api(path:string,opt?:RequestInit){const r=await fetch(path,{credentials:'same-origin',...opt});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.erro||('HTTP '+r.status));return d}
const post=(path:string,fd:FormData)=>api(path,{method:'POST',body:fd})

export default function App(){
 const [dados,setDados]=useState<Dados|null>(null);const [carregando,setCarregando]=useState(true);const [tela,setTela]=useState<Tela>(()=>lerRota().tela as Tela);const [sel,setSel]=useState<string>('');const [novoInicial,setNovoInicial]=useState<NovoPedidoInicial|undefined>(undefined);const [novoChave,setNovoChave]=useState(0);const [criacao,setCriacao]=useState<'agente'|'automatico'>(()=>lerRota().criacao||'agente')
 const trocarCriacao=(aba:'agente'|'automatico')=>{setCriacao(aba);navegar({tela:'novo',criacao:aba})}
 // URL é a fonte do lugar: recarregar, colar link e voltar/avançar
 // do navegador caem na mesma tela, pasta ou vídeo.
 const ir=(t:Tela,videoId?:string)=>{setTela(t);navegar(t==='novo'?{tela:t,criacao}:videoId?{tela:t,videoId}:{tela:t})}
 useEffect(()=>{const aoMudar=()=>{const r=lerRota();setTela(r.tela as Tela);if(r.criacao)setCriacao(r.criacao)};addEventListener('popstate',aoMudar);return()=>removeEventListener('popstate',aoMudar)},[])
 const carregar=async()=>{try{const d=await api('/api/dashboard');setDados(d);if(!sel&&d.videos[0])setSel(d.videos[d.videos.length-1].id)}catch{setDados(null)}finally{setCarregando(false)}}
 useEffect(()=>{carregar()},[])
 useEffect(()=>{if(!dados)return;const ativo=dados.videos.some(v=>!['pronto','falhou'].includes(v.status))||dados.lotes.some(l=>l.status==='processando');if(!ativo)return;const t=setInterval(carregar,5000);return()=>clearInterval(t)},[dados])
 if(carregando)return <div className="login"><p>Carregando…</p></div>
 if(!dados)return <Login onEntrar={carregar}/>
 const video=dados.videos.find(v=>v.id===sel)||dados.videos[dados.videos.length-1]
 const abas:{id:Tela;rotulo:string;Icon:any;admin?:boolean}[]=[
  {id:'visao',rotulo:'Visão geral',Icon:LayoutDashboard},
  {id:'videos',rotulo:'Vídeos',Icon:Clapperboard},
  {id:'novo',rotulo:'Novo vídeo',Icon:CirclePlus},
  {id:'galeria',rotulo:'Galeria de skills',Icon:Sparkles},
  {id:'perfis',rotulo:'Perfis e agentes',Icon:Users},
  {id:'usuarios',rotulo:'Usuários',Icon:UserCog,admin:true},
  {id:'configuracoes',rotulo:'Configurações',Icon:Settings,admin:true},
  {id:'lote',rotulo:'Editor em lote',Icon:Layers},
  {id:'recados',rotulo:'Recados',Icon:MessagesSquare},
 ]
 const nav=abas.filter(a=>!a.admin||dados.admin)
 return <div className="shell"><aside className="side"><div className="brand"><div className="mark"><Crown size={20}/></div><div><b>Mordomo</b><span>Sistema de vídeos</span></div></div>
  <nav className="main-nav" aria-label="Abas principais">{nav.map(({id,rotulo,Icon})=><button key={id} className={`navitem ${tela===id||(id==='novo'&&tela==='gerador')?'active':''}`} onClick={()=>{if(id==='novo')setNovoInicial(undefined);ir(id)}} aria-current={tela===id?'page':undefined}><Icon size={19}/><span>{rotulo}</span></button>)}</nav>
  <div className="spacer"/><div className="foot"><div className="rowflex" style={{justifyContent:'space-between'}}><span>{dados.nome||dados.usuario} ({dados.usuario}){dados.admin?' · admin':''}<br/>mordomo.digital</span>
  <Button variant="ghost" size="sm" aria-label="Sair" onClick={async()=>{await post('/api/logout',new FormData());setDados(null)}}><LogOut size={16}/></Button></div>
</div></aside>
  <main className="main">
  {['visao','videos','perfis','usuarios','configuracoes','recados'].includes(tela)&&<Pedidos secao={tela as any} ir={ir}/>}
  {tela==='galeria'&&<GaleriaSkills aoGerar={(inicial)=>{setNovoInicial(inicial);setNovoChave(c=>c+1);setCriacao('agente');setTela('novo');navegar({tela:'novo',criacao:'agente'});window.scrollTo({top:0,behavior:'instant' as ScrollBehavior})}}/>}
  {tela==='novo'&&<div className="criacao">
   {dados.admin&&!novoInicial
    ?<><div className="criacao-abas" role="tablist" aria-label="Jeito de criar o vídeo">
       <button type="button" role="tab" id="aba-agente" aria-selected={criacao==='agente'} aria-controls="painel-agente" tabIndex={criacao==='agente'?0:-1}
        className={criacao==='agente'?'active':''} onClick={()=>trocarCriacao('agente')}
        onKeyDown={e=>{if(e.key==='ArrowRight'){trocarCriacao('automatico');document.getElementById('aba-automatico')?.focus()}}}>
        <strong>Pedido ao agente</strong><span>Com etapas, aprovação e vozes do vídeo</span></button>
       <button type="button" role="tab" id="aba-automatico" aria-selected={criacao==='automatico'} aria-controls="painel-automatico" tabIndex={criacao==='automatico'?0:-1}
        className={criacao==='automatico'?'active':''} onClick={()=>trocarCriacao('automatico')}
        onKeyDown={e=>{if(e.key==='ArrowLeft'){trocarCriacao('agente');document.getElementById('aba-agente')?.focus()}}}>
        <strong>Gerador automático</strong><span>Sem agente: prompt curto, direção automática</span></button>
      </div>
      {criacao==='agente'
       ?<div role="tabpanel" id="painel-agente" aria-labelledby="aba-agente"><Pedidos key={novoChave} secao="novo" ir={ir} inicial={novoInicial}/></div>
       :<div role="tabpanel" id="painel-automatico" aria-labelledby="aba-automatico"><Gerador dados={dados} video={video} setSel={setSel} recarregar={carregar}/></div>}
     </>
    :<Pedidos key={novoChave} secao="novo" ir={ir} inicial={novoInicial}/>}
  </div>}
  {tela==='lote'&&<EditorLote dados={dados} recarregar={carregar}/>}</main>
  <nav className="mobile-nav" aria-label="Abas principais">{nav.map(({id,rotulo,Icon})=><button key={id} className={tela===id?'active':''} onClick={()=>{if(id==='novo')setNovoInicial(undefined);ir(id)}} aria-current={tela===id?'page':undefined}><Icon size={20}/><span>{rotulo.replace(' e agentes','').replace('Visão geral','Início').replace('Editor em lote','Lote')}</span></button>)}</nav>
 </div>
}
function Login({onEntrar}:{onEntrar:()=>void}){
 const [erro,setErro]=useState('')
 return <div className="login"><Card><div className="brand" style={{padding:0,marginBottom:8}}><div className="mark"><Crown size={20}/></div><div><b style={{fontSize:20}}>Mordomo</b><span>Gerador cartoon + editor em lote</span></div></div>
 <p className="sub" style={{marginBottom:22}}>Entre para gerar vídeos por prompt e editar em lote com o canvas da sua marca.</p>
 <form onSubmit={async e=>{e.preventDefault();try{await post('/api/login',new FormData(e.currentTarget));onEntrar()}catch(x:any){setErro(x.message)}}}>
 <Field label="Usuário"><input className="input" name="usuario" autoComplete="username" required/></Field>
 <Field label="Senha"><input className="input" name="senha" type="password" autoComplete="current-password" required/></Field>
 {erro&&<p style={{color:'var(--err)'}}>{erro}</p>}<Button variant="primary" style={{width:'100%',justifyContent:'center'}} type="submit">Entrar</Button></form></Card></div>
}
function Dashboard({dados,ir,abrir,recarregar}:any){
 const prontos=dados.videos.filter((v:Video)=>v.status==='pronto').length
 const gerando=dados.videos.filter((v:Video)=>!['pronto','falhou'].includes(v.status)).length
 const custo=dados.videos.reduce((s:number,v:Video)=>s+(v.custo_ia||0)+(v.custo_real||0),0)
 return <><div className="topbar"><div><h1>Dashboard</h1><p className="sub">{gerando} gerando agora · custo sempre por vídeo · dados reais de produção</p></div>
 <div className="kpi-bar"><Button onClick={()=>ir('lote')}><Layers size={16}/> Editar em lote</Button><Button variant="primary" onClick={()=>ir('gerador')}><Plus size={16}/> Novo vídeo</Button></div></div>
 <div className="grid cols4">
 <Card className="stat"><div className="k">Vídeos prontos <CheckCircle2 size={16}/></div><div className="v">{prontos}</div><div className="d">{dados.videos.length} no total</div></Card>
 <Card className="stat"><div className="k">Gerando agora <Loader2 size={16}/></div><div className="v">{gerando}</div><div className="d">{dados.levas.length} leva(s)</div></Card>
 <Card className="stat"><div className="k">Custo registrado <Wallet size={16}/></div><div className="v mono">{fmt(custo)}</div><div className="d">IA + GPU crédito · bolso US$ 0</div></Card>
 <Card className="stat"><div className="k">Lotes <Clock size={16}/></div><div className="v">{dados.lotes.length}</div><div className="d">{dados.lotes.reduce((s:number,l:Lote)=>s+l.prontos,0)} itens prontos</div></Card></div>
 <Card className="section" style={{marginTop:16}}><h2>Vídeos</h2><p className="hint">Versões anteriores sempre preservadas.</p>
 <table><thead><tr><th>Vídeo</th><th>Status</th><th>Duração alvo</th><th>Custo IA</th><th>GPU crédito</th><th></th></tr></thead><tbody>
 {[...dados.videos].reverse().map((v:Video)=><tr key={v.id}><td><div className="rowflex">{v.folha_url?<img className="thumb" src={v.folha_url} style={{objectFit:'cover'}}/>:<div className="thumb"><Play size={16}/></div>}
 <div><b>{v.titulo||v.ideia}</b><div className="small muted">{v.estilo_nome||v.estilo} · {v.leva_nome} · versão {v.versao} · {v.detalhe_status}</div></div></div></td>
 <td>{badge(v.status)}</td><td className="mono">{v.duracao_s}s</td><td className="mono">{fmt(v.custo_ia)}</td><td className="mono">{fmt(v.custo_real)}</td>
 <td><div className="rowflex" style={{justifyContent:'flex-end'}}><Button size="sm" onClick={()=>abrir(v.id)}>Abrir</Button>
 {v.arquivo_url&&<a className="btn sm" href={v.arquivo_url}><Download size={15}/> Baixar</a>}</div></td></tr>)}
 </tbody></table>{!dados.videos.length&&<p className="muted">Nenhum vídeo ainda.</p>}</Card></>
}
function Gerador({dados,video,setSel,recarregar}:any){
 const estilos:Estilo[]=dados.estilos?.length?dados.estilos:[{id:'rick-bean-head',nome:'Rick bean-head 2D no 3D',descricao:'',skill:'',padrao:true}]
 const [msg,setMsg]=useState('');const [leva,setLeva]=useState(dados.levas[0]?.id||'')
 const [estilo,setEstilo]=useState((estilos.find(e=>e.padrao)||estilos[0]).id)
 const estiloSel=estilos.find(e=>e.id===estilo)||estilos[0]
 useEffect(()=>{if(!leva&&dados.levas[0])setLeva(dados.levas[0].id)},[dados])
 const criar=async(e:any)=>{e.preventDefault();setMsg('Enviando para a fila…');try{let id=leva;if(!id){const d=await post('/api/levas/nova',new FormData());id=d.leva.id}
 const d=await post(`/api/levas/${id}/video`,new FormData(e.currentTarget));setSel(d.video.id);setMsg('Vídeo na fila.');recarregar()}catch(x:any){setMsg(x.message)}}
 return <><div className="topbar"><div><h2 className="criacao-titulo">Gerador cartoon</h2><p className="sub">Prompt curto entra, direção imaginativa sai. Escolha o estilo, cada um é uma skill separada trabalhando junto.</p></div>
 <Button onClick={async()=>{const d=await post('/api/levas/nova',new FormData());setLeva(d.leva.id);recarregar()}}><Plus size={16}/> Nova leva</Button></div>
 <div className="grid cols2" style={{alignItems:'start'}}><Card className="section"><h2>Novo vídeo</h2><p className="hint">Só a ideia é obrigatória.</p>
 <Field label="Leva"><select className="select" value={leva} onChange={e=>setLeva(e.target.value)}>{dados.levas.map((l:Leva)=><option key={l.id} value={l.id}>{l.nome} ({l.total_videos})</option>)}</select></Field>
 <form onSubmit={criar}><Field label="Em qual estilo é para montar?"><select className="select" name="estilo" value={estilo} onChange={e=>setEstilo(e.target.value)}>{estilos.map(e=><option key={e.id} value={e.id}>{e.nome}{e.padrao?' (padrão)':''}</option>)}</select></Field>
 <LinhaEstilosInfo estilos={dados.estilos_info||estilos} selecionado={estilo} aoEscolher={setEstilo}/>
 {estiloSel.descricao&&<p className="small muted" style={{marginTop:6}}>{estiloSel.descricao}</p>}
 <Field label="Ideia do vídeo"><textarea className="textarea" name="ideia" rows={3} required placeholder="Conte a ideia do vídeo em uma frase"/></Field>
 <Field label="Roteiro (opcional)"><textarea className="textarea" name="roteiro" rows={5}/></Field>
 <div className="grid cols2"><Field label="Duração"><select className="select" name="duracao_s" defaultValue="60"><option>30</option><option>45</option><option>60</option><option>90</option></select></Field>
 <Field label="Tom"><input className="input" name="tom" placeholder="curioso e exagerado"/></Field></div>
 <div className="grid cols2"><Field label="Não pode faltar"><input className="input" name="nao_pode_faltar"/></Field><Field label="Evitar"><input className="input" name="evitar"/></Field></div>
 <input type="hidden" name="legenda" value="1"/><Button variant="primary" style={{width:'100%',justifyContent:'center'}} type="submit"><Sparkles size={16}/> Gerar vídeo</Button>
 {msg&&<p className="small muted">{msg}</p>}</form>
 <h2 style={{marginTop:24}}>Vídeos da produção</h2>{[...dados.videos].reverse().map((v:Video)=><p key={v.id}><button className="navitem" onClick={()=>setSel(v.id)}><Film size={16}/> {v.titulo||v.ideia} · {v.estilo_nome||v.estilo} · {v.status}</button></p>)}
 </Card>
 <Card className="section"><h2>{video?(video.titulo||video.ideia):'Nenhum vídeo'}</h2>
 {video?<><p className="hint">Estilo: <b>{video.estilo_nome||video.estilo}</b> · {video.leva_nome} · v{video.versao} · {video.detalhe_status}</p><p>{badge(video.status)}</p>
 {video.arquivo_url?<video controls preload="metadata" src={video.arquivo_url} style={{width:'100%',maxHeight:560,background:'#000',borderRadius:14}}/>:<div className="canvas-preview"><div className="video"><Film size={40}/></div></div>}
 {video.folha_url&&<img src={video.folha_url} style={{width:'100%',marginTop:14,borderRadius:12}}/>}
 <div className="kpi-bar" style={{marginTop:16}}><span className="badge">IA {fmt(video.custo_ia)}</span><span className="badge">GPU {fmt(video.custo_real)} crédito</span><span className="badge ok">Bolso US$ 0</span>
 {video.arquivo_url&&<a className="btn sm" href={video.arquivo_url}><Download size={15}/> Baixar</a>}
 {['pronto','falhou'].includes(video.status)&&<Button size="sm" onClick={async()=>{if(confirm('Reprocessar do zero? A versão atual fica preservada.')){await post(`/api/video/${video.id}/reprocessar`,new FormData());recarregar()}}}><RefreshCw size={15}/> Reprocessar</Button>}
 </div></>:<p className="muted">Crie o primeiro vídeo.</p>}</Card></div></>
}
function Garimpo({recarregar,abrir,irUpload}:any){
 const [perfil,setPerfil]=useState('');const [busca,setBusca]=useState<any>(null);const [sel,setSel]=useState<string[]>([]);const [estado,setEstado]=useState('');const [toast,setToast]=useState('');const [ocupado,setOcupado]=useState(false);const [resumo,setResumo]=useState<{importados:number,falhas:{id:string,erro:string}[]}|null>(null)
 useEffect(()=>{if(!estado)return;setToast(estado);const t=setTimeout(()=>setToast(''),5000);return()=>clearTimeout(t)},[estado])
 const [linksTexto,setLinksTexto]=useState('')
 const importarLinks=async()=>{if(!linksTexto.trim())return;setOcupado(true);setEstado('Baixando vídeos dos links…');setResumo(null);try{const fd=new FormData();fd.append('links',linksTexto);const d=await post('/api/garimpo/links',fd);setResumo({importados:d.importados||0,falhas:d.falhas||[]});setEstado(`${d.importados} vídeo(s) importado(s) dos links.`);await recarregar();if(!d.falhas?.length)abrir(d.lote_id)}catch(x:any){setEstado(x.message)}finally{setOcupado(false)}}
 const buscar=async(e:any)=>{e.preventDefault();setOcupado(true);setEstado('Pesquisando na API oficial da Meta…');setBusca(null);setSel([])
  try{const fd=new FormData();fd.append('perfil',perfil);const d=await post('/api/garimpo/buscar',fd);setBusca(d);setSel(d.videos.filter((v:any)=>v.disponivel).map((v:any)=>v.id));setEstado(`${d.videos.length} vídeo(s) encontrado(s) para @${d.perfil}.`)}
  catch(x:any){setEstado(x.message)}finally{setOcupado(false)}}
 const importar=async()=>{if(!busca||!sel.length)return;setOcupado(true);setEstado('Baixando e importando selecionados…');setResumo(null)
  try{const fd=new FormData();fd.append('perfil',busca.perfil);fd.append('media_ids',sel.join(','));const d=await post('/api/garimpo/importar',fd);
   setResumo({importados:d.importados||0,falhas:d.falhas||[]});
   setEstado(`${d.importados} vídeo(s) importado(s)${d.falhas?.length?` · ${d.falhas.length} falha(s)`:''}.`);await recarregar();if(!d.falhas?.length)abrir(d.lote_id)}
  catch(x:any){setEstado(x.message)}finally{setOcupado(false)}}
 return <Card className="section"><div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:8,flexWrap:'wrap'}}><h2 style={{margin:0}}>Garimpo</h2><Button variant="primary" type="button" onClick={irUpload}><Upload size={15}/> Subir vídeos do PC</Button></div>
 <p className="hint">API oficial da Meta (Business Discovery): só conta profissional pública. Conta pessoal ou privada não aparece; vídeo sem arquivo na API fica indisponível. Sem scraping nem senha.</p>
 <form onSubmit={buscar}><Field label="@perfil ou URL do perfil"><input className="input" value={perfil} onChange={e=>setPerfil(e.target.value)} placeholder="@perfil" required/></Field>
 <Button variant="primary" type="submit" disabled={ocupado} style={{marginTop:12}}>Buscar vídeos</Button></form>
 <div style={{marginTop:14,paddingTop:12,borderTop:'1px solid var(--line)'}}>
  <Field label="Ou cole links do Instagram (1 por linha)"><textarea className="textarea" rows={3} value={linksTexto} onChange={e=>setLinksTexto(e.target.value)} placeholder="https://www.instagram.com/reel/..."/></Field>
  <Button type="button" disabled={ocupado||!linksTexto.trim()} onClick={importarLinks} style={{marginTop:8}}>{ocupado?'Importando…':'Importar links'}</Button>
 </div>
 {estado&&<p className="small muted" role="status">{estado}</p>}
 {busca&&<><h3 style={{marginTop:18}}>Vídeos encontrados</h3>
 <div className="kpi-bar"><Button size="sm" type="button" onClick={()=>setSel(busca.videos.filter((v:any)=>v.disponivel).map((v:any)=>v.id))}>Selecionar todos</Button>
 <Button size="sm" type="button" onClick={()=>setSel([])}>Cancelar seleção</Button></div>
 <div className="grid" style={{marginTop:12,gridTemplateColumns:'repeat(auto-fill, minmax(180px, 1fr))'}}>{busca.videos.map((v:any)=><label key={v.id} className="card" style={{padding:10,display:'block'}}>
  <input type="checkbox" disabled={!v.disponivel} checked={sel.includes(v.id)} onChange={e=>setSel(e.target.checked?[...sel,v.id]:sel.filter(id=>id!==v.id))}/>
  {v.thumbnail_url&&<img src={v.thumbnail_url} alt="" loading="lazy" style={{width:'100%',aspectRatio:'9/16',maxHeight:240,objectFit:'cover',borderRadius:8,margin:'6px 0'}}/>}
  <span className="small muted">{(v.timestamp||'').slice(0,10)} · {v.tipo} · {v.status}</span><br/>
  {(v.caption||'(sem legenda)').split('\n')[0].slice(0,90)}<br/>
  {v.permalink&&<a href={v.permalink} target="_blank" rel="noreferrer">Ver no Instagram</a>}</label>)}</div>
 {!busca.videos.length&&<p className="small muted">Nenhum vídeo encontrado para este perfil.</p>}
 <Button variant="primary" type="button" disabled={ocupado||!sel.length} onClick={importar} style={{marginTop:14}}>{ocupado?'Importando vídeos…':'Importar selecionados'}</Button>
 {resumo&&<div className="card" style={{marginTop:14,padding:12,border:'1px solid var(--line)'}}>
  <p style={{margin:0,fontWeight:600}}>{resumo.importados} vídeo(s) importado(s) com sucesso · {resumo.falhas.length} falha(s)</p>
  {resumo.falhas.length>0&&<ul className="small muted" style={{margin:'8px 0 0 18px',padding:0}}>{resumo.falhas.map((f,idx)=><li key={idx}><b>{f.id}:</b> {f.erro}</li>)}</ul>}
 </div>}</>}
 {toast&&<div role="status" style={{position:'fixed',bottom:20,right:20,zIndex:9999,background:'var(--card,#18181b)',border:'1px solid var(--gold,#e5b84b)',color:'var(--fg,#fff)',padding:'12px 16px',borderRadius:10,boxShadow:'0 8px 24px rgba(0,0,0,0.45)',maxWidth:360,fontSize:14}}>{toast}</div>}
 </Card>
}
function EditorLote({dados,recarregar}:any){
 const [aba,setAba]=useState('Overlay');const [msg,setMsg]=useState('');const [loteId,setLoteId]=useState(dados.lotes[0]?.id||'');const [detalhe,setDetalhe]=useState<any>(null)
 const [nome,setNome]=useState('Acabei de achar');const [arroba,setArroba]=useState('@acabeideachar');const [cor,setCor]=useState('#ffffff');const [corTexto,setCorTexto]=useState('#000000');const [rodape,setRodape]=useState('link na bio!');const [headline,setHeadline]=useState('Não sei como vivia sem isso')
 const ultimoLoteSync=useRef('')
 const [marcaLigada,setMarcaLigada]=useState(true);const [marcaX,setMarcaX]=useState(6);const [marcaY,setMarcaY]=useState(88);const [marcaTamanho,setMarcaTamanho]=useState(34);const [marcaCor,setMarcaCor]=useState('#ffffff');const [marcaFundo,setMarcaFundo]=useState('')
 const [fonte,setFonte]=useState('padrao');const [tituloTamanho,setTituloTamanho]=useState(19);const [espelhar,setEspelhar]=useState(false);const [modoLimpo,setModoLimpo]=useState(false)
 const [zoom,setZoom]=useState(100);const [posX,setPosX]=useState(50);const [posY,setPosY]=useState(50);const [arquivoPreview,setArquivoPreview]=useState('');const [qtdArquivos,setQtdArquivos]=useState(0)
 const [fotoPreview,setFotoPreview]=useState('');const [itemFotosPreview,setItemFotosPreview]=useState<Record<string,string>>({});const [itemFotos,setItemFotos]=useState<Record<string,File>>({})
 const [crops,setCrops]=useState<Record<string,{x:number,y:number,w:number,h:number,aberto?:boolean}>>({})
 const [modoLote,setModoLote]=useState<'todos'|'individual'>('todos');const [itemIdx,setItemIdx]=useState(0)
 const [rascunhos,setRascunhos]=useState<Record<string,{headline?:string,transcricao?:string}>>({})
 const [itemConfigs,setItemConfigs]=useState<Record<string,any>>({})
 const [itemCfgAberto,setItemCfgAberto]=useState<Record<string,boolean>>({})
 const [legendaLigada,setLegendaLigada]=useState(true);const [previewIdx,setPreviewIdx]=useState(0)
 const [tutorial,setTutorial]=useState(false)
 const formRef=useRef<HTMLFormElement>(null);const previaRef=useRef<HTMLDivElement>(null);const marcaRef=useRef<HTMLSpanElement>(null);const arrastoMarca=useRef<{dx:number;dy:number}|null>(null)
 const limitesMarca=()=>{const previa=previaRef.current;const marca=marcaRef.current;if(!previa||!marca)return{x:92,y:94};const r=previa.getBoundingClientRect();return{x:Math.max(2,98-marca.offsetWidth/r.width*100),y:Math.max(2,98-marca.offsetHeight/r.height*100)}}
 const prenderMarca=(x:number,y:number)=>{const lim=limitesMarca();setMarcaX(Math.round(Math.max(2,Math.min(lim.x,x))));setMarcaY(Math.round(Math.max(2,Math.min(lim.y,y))))}
 const posicaoRapidaMarca=(vertical:string,horizontal:string)=>{setMarcaLigada(true);requestAnimationFrame(()=>{const lim=limitesMarca();prenderMarca(horizontal==='esquerda'?4:horizontal==='direita'?lim.x:lim.x/2,vertical==='topo'?4:vertical==='rodape'?Math.min(lim.y,88):lim.y/2)})}
 const posicoesMarca:[string,string,string][]=[['Topo esquerda','topo','esquerda'],['Topo centro','topo','centro'],['Topo direita','topo','direita'],['Meio esquerda','meio','esquerda'],['Meio centro','meio','centro'],['Meio direita','meio','direita'],['Rodapé esquerda','rodape','esquerda'],['Rodapé centro','rodape','centro'],['Rodapé direita','rodape','direita']]
 const abrir=async(id:string)=>{setLoteId(id);if(!id)return;const d=await api(`/api/lotes/${id}`,{cache:'no-store'});setDetalhe(d);const c=d.lote?.config||{}
  if(ultimoLoteSync.current!==id){ultimoLoteSync.current=id
   if(c.nome_perfil!==undefined)setNome(c.nome_perfil);if(c.arroba!==undefined)setArroba(c.arroba);if(c.cor_fundo)setCor(c.cor_fundo);if(c.cor_texto)setCorTexto(c.cor_texto);if(c.rodape!==undefined)setRodape(c.rodape)
   if(c.marca_dagua!==undefined)setMarcaLigada(!!c.marca_dagua&&c.marca_dagua!=='0');if(c.marca_pos_x!==undefined)setMarcaX(+c.marca_pos_x);if(c.marca_pos_y!==undefined)setMarcaY(+c.marca_pos_y)
   if(c.marca_tamanho!==undefined)setMarcaTamanho(+c.marca_tamanho);if(c.marca_cor)setMarcaCor(c.marca_cor);if(c.marca_fundo!==undefined)setMarcaFundo(c.marca_fundo||'')
   if(c.fonte)setFonte(c.fonte);if(c.titulo_tamanho!==undefined)setTituloTamanho(+c.titulo_tamanho)
   if(c.espelhar!==undefined)setEspelhar(!!c.espelhar&&c.espelhar!=='0');if(c.modo_limpo!==undefined)setModoLimpo(!!c.modo_limpo&&c.modo_limpo!=='0')
   if(c.zoom!==undefined)setZoom(+c.zoom);if(c.pos_x!==undefined)setPosX(+c.pos_x);if(c.pos_y!==undefined)setPosY(+c.pos_y)}
  setLegendaLigada(!(c.legenda_sincronizada===false||c.legenda_sincronizada==='0'))
  setCrops(prev=>{const novo={...prev};for(const i of d.itens||[]){const m=String(i.crop_manual||'').match(/^pct:(\d+),(\d+),(\d+),(\d+)$/);if(m&&!novo[i.id])novo[i.id]={x:+m[1],y:+m[2],w:+m[3],h:+m[4]}}return novo})}
 useEffect(()=>{if(loteId)abrir(loteId)},[])
 const emProcessamento=Boolean(loteId&&(detalhe?.lote?.status==='processando'||detalhe?.itens?.some((i:any)=>i.status==='processando')))
 useEffect(()=>{if(!emProcessamento)return;const t=setInterval(()=>{abrir(loteId).then(()=>recarregar()).catch(()=>{})},3000);return()=>clearInterval(t)},[emProcessamento,loteId])
 const abas:[string,any][]=[['Bordas',Scissors],['Título',Type],['Inferior',ArrowDownToLine],['Overlay',Frame],['Legendas',Captions],['Extras',Wand2]]
 const [etapa,setEtapa]=useState<'garimpo'|'upload'|'novo'|'lotes'>('garimpo')
 const abrirLote=(id:string)=>{setEtapa('lotes');setItemIdx(0);abrir(id)}
 const enviar=async(e:any)=>{e.preventDefault();setMsg('Enviando lote…');try{const d=await post('/api/lotes/novo',new FormData(e.currentTarget));setMsg('Lote criado.');await recarregar();abrirLote(d.lote_id)}catch(x:any){setMsg(x.message)}}
 const salvarPreset=async()=>{const nomePreset=prompt('Nome da pré-definição');if(!nomePreset||!formRef.current)return;const fd=new FormData(formRef.current);fd.set('preset_nome',nomePreset);try{await post('/api/presets',fd);recarregar()}catch(x:any){alert(x.message)}}
 return <><div className="topbar"><div><h1>Editor em lote</h1><p className="sub">Separado do gerador: sobe suas fotos ou vídeos, o sistema monta o canvas novo em todos.</p></div>
 <div style={{display:'flex',gap:8,alignItems:'center'}}>
  <Button size="sm" type="button" onClick={()=>setTutorial(t=>!t)}>{tutorial?'Fechar tutorial':'Tutorial'}</Button>
  <span className="badge gold">{dados.lotes.length} lote(s)</span>
 </div></div>
 {tutorial&&<Card className="section" style={{marginBottom:16,border:'1px solid var(--gold,#e5b84b)'}}>
  <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:8}}>
   <h2 style={{margin:0}}>Como usar o Editor em lote</h2>
   <Button size="sm" variant="ghost" type="button" onClick={()=>setTutorial(false)}>Fechar</Button>
  </div>
  <div className="grid cols3" style={{gap:14}}>
   <div>
    <b>1. Garimpo (Instagram)</b>
    <ul className="small muted" style={{margin:'6px 0 0 16px',padding:0,lineHeight:1.5}}>
     <li>Digite o <code>@perfil</code> (ou link do perfil) e clique em <b>Buscar vídeos</b>.</li>
     <li>Os Reels aparecem com status <i>disponível</i>. Use <b>Selecionar todos</b> ou marque só os que quiser.</li>
     <li>Clique em <b>Importar selecionados</b>. Um aviso mostra quantos foram baixados e se algum falhou.</li>
     <li>Se todos derem certo, o lote já abre direto na aba <b>4. Lotes</b>.</li>
    </ul>
   </div>
   <div>
    <b>2. Subir do PC e 3. Montar lote</b>
    <ul className="small muted" style={{margin:'6px 0 0 16px',padding:0,lineHeight:1.5}}>
     <li>Suba fotos/vídeos do PC (até 50 itens) ou um arquivo <b>ZIP</b>.</li>
     <li><b>Bordas:</b> ajuste Zoom %, Posição X/Y e cor/estilo do fundo.</li>
     <li><b>Título e Inferior:</b> defina headlines (1 por linha) e texto padrão do rodapé.</li>
     <li><b>Overlay:</b> configure Nome, @, foto de perfil, logo e arraste o @ direto no <i>Preview do canvas</i>. Você pode salvar até 7 pré-definições.</li>
     <li><b>Legendas e Extras:</b> cole transcrições (separadas por <code>---</code>), canais de destino e velocidade.</li>
    </ul>
   </div>
   <div>
    <b>4. Lotes (Edição e Exportação)</b>
    <ul className="small muted" style={{margin:'6px 0 0 16px',padding:0,lineHeight:1.5}}>
     <li>Use o <b>seletor suspenso</b> no topo para alternar entre seus lotes.</li>
     <li>Escolha <b>Ver todos</b> ou <b>Ver individual</b> (navegue com <i>← Anterior / Próximo →</i>; o que você digitar é salvo automaticamente).</li>
     <li>Clique em <b>Ajustar corte</b> para definir X, Y, Largura e Altura de cada vídeo vendo o resultado no <i>Preview do canvas</i>.</li>
     <li>Edite <b>Headline</b> e <b>Transcrição</b> individuais e clique em <b>Processar todos</b>. Depois baixe cada vídeo ou o <b>ZIP completo</b>.</li>
    </ul>
   </div>
  </div>
  <div style={{marginTop:14,paddingTop:12,borderTop:'1px solid var(--line)'}}>
   <b>O que cada botão faz</b>
   <ul className="small muted" style={{margin:'6px 0 0 16px',padding:0,lineHeight:1.55,columns:2}}>
    <li><b>Buscar vídeos:</b> consulta o perfil no Instagram e lista os Reels disponíveis.</li>
    <li><b>Selecionar todos / Cancelar seleção:</b> marca ou desmarca todos os Reels listados.</li>
    <li><b>Importar selecionados:</b> baixa os Reels marcados e cria o lote automaticamente.</li>
    <li><b>Salvar pré-definição:</b> guarda Nome, @, cor, rodapé e posição da marca para reutilizar.</li>
    <li><b>Enviar lote e detectar bordas:</b> envia os arquivos do PC/ZIP e detecta bordas pretas.</li>
    <li><b>Ver todos / Ver individual:</b> alterna entre lista completa ou um vídeo por vez com setas.</li>
    <li><b>Ajustar corte:</b> abre os sliders de X, Y, Largura e Altura para recortar cada vídeo.</li>
    <li><b>Processar todos:</b> renderiza todos os vídeos do lote com os ajustes aplicados.</li>
    <li><b>Baixar vídeo editado / Baixar ZIP:</b> baixa cada vídeo pronto ou todos juntos em .zip.</li>
   </ul>
  </div>
  <div style={{marginTop:12,paddingTop:12,borderTop:'1px solid var(--line)'}}>
   <b>Como ajustar frames e canvas</b>
   <ul className="small muted" style={{margin:'6px 0 0 16px',padding:0,lineHeight:1.55}}>
    <li><b>Enquadramento geral (aba 2 · Bordas):</b> use <i>Zoom %</i> e <i>Posição Horizontal / Vertical %</i> para aproximar ou centralizar o vídeo no canvas 9:16.</li>
    <li><b>Fundo do canvas:</b> em <i>Cor do fundo</i> escolha a cor que preenche a área quando o recorte for menor que o canvas (o vídeo fica sempre centralizado).</li>
    <li><b>Recorte por vídeo (aba 3 · Lotes):</b> clique em <i>Ajustar corte</i> e mova <i>X, Y, Largura e Altura</i>. O <i>Preview do canvas</i> à direita mostra o recorte ao vivo.</li>
    <li><b>Posição do @:</b> na aba <i>Overlay</i>, use os botões rápidos ou clique e arraste o <code>@</code> diretamente em cima do <i>Preview do canvas</i>.</li>
   </ul>
  </div>
 </Card>}
 <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:12,flexWrap:'wrap',marginBottom:16}}>
  <div className="tabs">
   <button type="button" className="tab" aria-selected={etapa==='garimpo'} onClick={()=>setEtapa('garimpo')}>1. Garimpo (Instagram)</button>
   <button type="button" className="tab" aria-selected={etapa==='upload'} onClick={()=>setEtapa('upload')}>2. Subir do PC</button>
   <button type="button" className="tab" aria-selected={etapa==='novo'} onClick={()=>setEtapa('novo')}>3. Montar lote</button>
   <button type="button" className="tab" aria-selected={etapa==='lotes'} onClick={()=>setEtapa('lotes')}>4. Lotes ({dados.lotes.length})</button>
  </div>
  {dados.lotes.length>0&&<div style={{display:'flex',gap:6,alignItems:'center'}}><select className="select" aria-label="Selecionar lote" value={loteId} onChange={e=>abrirLote(e.target.value)} style={{maxWidth:360}}>
   {dados.lotes.map((l:Lote)=><option key={l.id} value={l.id}>{l.config?.arroba?`${l.config.arroba} · `:''}{new Date(l.criado_em).toLocaleString('pt-BR')} · {l.total} itens · {l.status}</option>)}
  </select>{loteId&&<Button size="sm" variant="ghost" type="button" title="Excluir lote selecionado" onClick={async()=>{if(!confirm('Apagar este lote e seus vídeos?'))return;await post(`/api/lotes/${loteId}/apagar`,new FormData());setLoteId('');setDetalhe(null);recarregar()}}><Trash2 size={14}/></Button>}</div>}
 </div>
 {detalhe?.lote&&<div className="card" style={{padding:'8px 14px',marginBottom:14,border:'1px solid var(--gold,#e5b84b)',display:'flex',justifyContent:'space-between',alignItems:'center'}}>
  <span className="small"><b>Lote ativo:</b> {detalhe.lote.config?.arroba||detalhe.lote.id} · {detalhe.itens?.length||0} item(ns) · {detalhe.lote.status}</span>
 </div>}
 <div className="grid lote-layout"><div className="grid">
 <div style={{display:(etapa==='upload'||etapa==='novo')?'block':'none'}}><form ref={formRef} onSubmit={enviar}><Card className="section"><h2>{etapa==='upload'?'Subir vídeos do PC':'Montar lote'}</h2><p className="hint">Até 50 itens · foto JPG, PNG ou WebP até 20 MB · vídeo MP4, MOV, MKV ou WebM até 500 MB · ou exportação oficial em ZIP</p>
 <div style={{display:etapa==='upload'?'block':'none'}}><Field label="Fotos ou vídeos do computador (pode selecionar vários)"><input className="input" type="file" name="videos" accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm,video/x-matroska,.jpg,.jpeg,.png,.webp,.mp4,.mov,.mkv,.webm,.m4v" multiple onChange={e=>{setQtdArquivos(e.target.files?.length||0);const f=e.target.files?.[0];if(f&&f.type.startsWith('image/'))setArquivoPreview(URL.createObjectURL(f))}}/></Field>
 {qtdArquivos>0&&<p className="small muted" role="status">{qtdArquivos} arquivo(s) selecionado(s) do PC. Eles entram no mesmo lote, com preview do canvas, transcrição, legenda de postagem e ZIP.</p>}<Field label="Exportação oficial em ZIP (opcional)"><input className="input" type="file" name="exportacao_zip" accept=".zip"/></Field>
 </div><div style={{display:etapa==='novo'?'block':'none'}}><p className="hint">Ajuste bordas, título, overlay e legendas. Os arquivos escolhidos na aba Subir do PC continuam valendo.</p><div className="tabs">{abas.map(([n,Icon])=><button type="button" key={n} className="tab" aria-selected={aba===n} onClick={()=>setAba(n)}><span className="rowflex" style={{gap:6}}><Icon size={14}/>{n}</span></button>)}</div>
 <div style={{marginTop:18,display:aba==='Bordas'?'block':'none'}}><Field label={`Zoom ${zoom}%`}><input className="input" type="range" name="zoom" min="50" max="300" value={zoom} onChange={e=>setZoom(+e.target.value)}/></Field>
 <div className="grid cols2"><Field label={`Posição horizontal ${posX}%`}><input className="input" type="range" name="pos_x" min="0" max="100" value={posX} onChange={e=>setPosX(+e.target.value)}/></Field>
 <Field label={`Posição vertical ${posY}%`}><input className="input" type="range" name="pos_y" min="0" max="100" value={posY} onChange={e=>setPosY(+e.target.value)}/></Field></div>
 <Field label="Fundo"><select className="select" name="fundo"><option value="cor">Cor sólida</option><option value="desfocado">Desfocado</option><option value="preencher">Preencher</option><option value="imagem">Imagem enviada</option></select></Field>
 <div className="grid cols2"><Field label="Cor do fundo"><input className="input" type="color" name="cor_fundo" value={cor} onChange={e=>setCor(e.target.value)}/></Field>
 <Field label="Cor do texto"><input className="input" type="color" name="cor_texto" value={corTexto} onChange={e=>setCorTexto(e.target.value)}/></Field></div>
 <input type="hidden" name="remover_bordas" value="1"/></div>
 <div style={{marginTop:18,display:aba==='Título'?'block':'none'}}><Field label="Headlines · 1 linha por foto ou vídeo"><textarea className="textarea" name="headlines" rows={4} value={headline} onChange={e=>setHeadline(e.target.value)}/></Field>
 <Field label="Fonte da headline"><select className="select" name="fonte" value={fonte} onChange={e=>setFonte(e.target.value)}><option value="padrao">Padrão (negrito)</option><option value="leve">Fina (clean)</option></select></Field>
 <Field label={`Tamanho da fonte: ${tituloTamanho}`}><input className="input" type="range" name="titulo_tamanho" min="14" max="48" value={tituloTamanho} onChange={e=>setTituloTamanho(+e.target.value)}/></Field>
 <input type="hidden" name="headline" value="1"/><input type="hidden" name="titulo_pos_x" value="50"/><input type="hidden" name="titulo_pos_y" value="13"/></div>
 <div style={{marginTop:18,display:aba==='Inferior'?'block':'none'}}><Field label="Texto padrão em todos"><input className="input" name="rodape" value={rodape} onChange={e=>setRodape(e.target.value)}/></Field>
 <input type="hidden" name="inferior_tamanho" value="35"/><input type="hidden" name="inferior_pos_x" value="50"/><input type="hidden" name="inferior_pos_y" value="0"/><input type="hidden" name="inferior_contorno" value="1"/></div>
 <div style={{marginTop:18,display:aba==='Overlay'?'block':'none'}}><div className="grid cols2"><Field label="Nome"><input className="input" name="nome_perfil" value={nome} onChange={e=>setNome(e.target.value)}/></Field>
 <Field label="Usuário (@)"><input className="input" name="arroba" value={arroba} onChange={e=>setArroba(e.target.value)}/></Field></div>
 <Field label="Foto de perfil"><input className="input" type="file" name="foto_perfil" accept="image/*" onChange={e=>{const f=e.target.files?.[0];if(f)setFotoPreview(URL.createObjectURL(f))}}/></Field>
 <Field label="Logo própria"><input className="input" type="file" name="logo" accept="image/*"/></Field>
 <input type="hidden" name="perfil" value="1"/><input type="hidden" name="selo" value="1"/>
 <Field label="@ sobre a foto ou o vídeo"><select className="select" name="marca_dagua" value={marcaLigada?'1':'0'} onChange={e=>setMarcaLigada(e.target.value==='1')}><option value="1">Ligado</option><option value="0">Desligado</option></select></Field>
 <p className="small muted">Posição rápida do @. Também dá para arrastar na prévia do canvas; a posição salva na pré-definição e vale para foto e vídeo do lote.</p>
 <div className="posicoes-marca" aria-label="Posição rápida do @">{posicoesMarca.map(([rotulo,vertical,horizontal])=><Button key={rotulo} size="sm" type="button" onClick={()=>posicaoRapidaMarca(vertical,horizontal)}>{rotulo}</Button>)}</div>
 <div className="grid cols2"><Field label={`Posição do @ horizontal ${marcaX}%`}><input className="input" type="range" name="marca_pos_x" min="0" max="96" value={marcaX} onChange={e=>prenderMarca(+e.target.value,marcaY)}/></Field>
 <Field label={`Posição do @ vertical ${marcaY}%`}><input className="input" type="range" name="marca_pos_y" min="0" max="96" value={marcaY} onChange={e=>prenderMarca(marcaX,+e.target.value)}/></Field></div>
 <div className="grid cols2"><Field label={`Tamanho do @ ${marcaTamanho}`}><input className="input" type="range" name="marca_tamanho" min="18" max="72" value={marcaTamanho} onChange={e=>setMarcaTamanho(+e.target.value)}/></Field>
 <Field label="Cor do @"><input className="input" type="color" name="marca_cor" value={marcaCor} onChange={e=>setMarcaCor(e.target.value)}/></Field>
 <Field label="Fundo do @ (opcional)"><div style={{display:'flex',gap:6}}><input className="input" type="color" name="marca_fundo" value={marcaFundo||'#000000'} onChange={e=>setMarcaFundo(e.target.value)}/><Button size="sm" type="button" onClick={()=>setMarcaFundo('')}>Limpar</Button></div></Field></div>
 <p className="small muted">Pré-definições ({dados.presets.length}/7)</p>{dados.presets.map((p:Preset)=><p key={p.id} className="rowflex"><Button size="sm" type="button" onClick={()=>{setNome(p.config.nome_perfil||nome);setArroba(p.config.arroba||arroba);setCor(p.config.cor_fundo||cor);setRodape(p.config.rodape||rodape);if(p.config.marca_dagua!==undefined)setMarcaLigada(!!p.config.marca_dagua);if(p.config.marca_pos_x!==undefined)setMarcaX(+p.config.marca_pos_x);if(p.config.marca_pos_y!==undefined)setMarcaY(+p.config.marca_pos_y);if(p.config.marca_tamanho!==undefined)setMarcaTamanho(+p.config.marca_tamanho);if(p.config.marca_cor)setMarcaCor(p.config.marca_cor)}}>{p.nome}</Button>
 <Button size="sm" variant="ghost" type="button" onClick={async()=>{await post(`/api/presets/${p.id}/apagar`,new FormData());recarregar()}}><Trash2 size={14}/></Button></p>)}
 <Button size="sm" type="button" onClick={salvarPreset}>Salvar pré-definição</Button></div>
 <div style={{marginTop:18,display:aba==='Legendas'?'block':'none'}}><Field label="Transcrições (blocos separados por ---)"><textarea className="textarea" name="transcricoes" rows={5}/></Field>
 <Field label="Legenda sincronizada da transcrição"><select className="select" name="legenda_sincronizada" defaultValue="1"><option value="1">Ligada, queimada no vídeo</option><option value="0">Desligada</option></select></Field>
 <p className="small muted">Ao processar, o sistema transcreve o áudio real localmente, gera a descrição pelo conteúdo e queima a legenda sincronizada.</p></div>
 <div style={{marginTop:18,display:aba==='Extras'?'block':'none'}}><Field label="Canais de destino · Nome | @ | #cor | rodapé | nome"><textarea className="textarea" name="canais_destino" rows={3}/></Field>
 <Field label="Velocidade"><select className="select" name="velocidade"><option value="1.0">Normal</option><option value="1.02">1.02x</option><option value="1.05">1.05x</option></select></Field>
 <Field label="Espelhar vídeo (inverter)"><select className="select" name="espelhar" value={espelhar?'1':'0'} onChange={e=>setEspelhar(e.target.value==='1')}><option value="0">Não</option><option value="1">Sim (inverter horizontalmente)</option></select></Field>
 <Field label="Modo sem canvas (só limpar metadados)"><select className="select" name="modo_limpo" value={modoLimpo?'1':'0'} onChange={e=>setModoLimpo(e.target.value==='1')}><option value="0">Não (montar canvas)</option><option value="1">Sim (só limpar metadados)</option></select></Field>
 <input type="hidden" name="limpar_metadados" value="1"/></div>
 </div><Button variant="primary" type="submit" style={{marginTop:18}}><Upload size={16}/> Enviar lote e detectar bordas</Button>{msg&&<p className="small muted">{msg}</p>}
 </Card></form></div>
 <div style={{display:etapa==='garimpo'?'block':'none'}}><Garimpo recarregar={recarregar} abrir={abrirLote} irUpload={()=>setEtapa('upload')}/></div>
 <div style={{display:etapa==='lotes'?'block':'none'}}><Card className="section">
 {detalhe&&<><div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:8,flexWrap:'wrap'}}>
  <h2 style={{margin:0}}>Lote selecionado</h2>
  <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
   {modoLote==='individual'&&detalhe.itens?.[itemIdx]&&<Button size="sm" type="button" onClick={()=>{const id=detalhe.itens[itemIdx].id;setCrops(c=>({...c,[id]:c[id]?{...c[id],aberto:!c[id].aberto}:{x:10,y:10,w:80,h:80,aberto:true}}))}}>{crops[detalhe.itens[itemIdx].id]?.aberto?'Fechar corte':'Ajustar corte'}</Button>}
   <div className="tabs"><button type="button" className="tab" aria-selected={modoLote==='todos'} onClick={()=>setModoLote('todos')}>Ver todos</button>
   <button type="button" className="tab" aria-selected={modoLote==='individual'} onClick={()=>{setModoLote('individual');setItemIdx(0);setPreviewIdx(0)}}>Ver individual</button></div>
  </div>
 </div>
 <p>{badge(detalhe.lote.status)} <span className="muted">{detalhe.lote.detalhe_status}</span></p>
 {modoLote==='individual'&&detalhe.itens?.length>0&&<div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:10,padding:'6px 10px',border:'1px solid var(--line)',borderRadius:8}}>
  <Button size="sm" type="button" disabled={itemIdx<=0} onClick={()=>{const n=Math.max(0,itemIdx-1);setItemIdx(n);setPreviewIdx(n)}}>← Anterior</Button>
  <span className="small"><b>Vídeo {itemIdx+1} de {detalhe.itens.length}</b></span>
  <Button size="sm" type="button" disabled={itemIdx>=detalhe.itens.length-1} onClick={()=>{const n=Math.min(detalhe.itens.length-1,itemIdx+1);setItemIdx(n);setPreviewIdx(n)}}>Próximo →</Button>
 </div>}
 <form onSubmit={async e=>{e.preventDefault();setMsg('Processando lote…');try{const fd=new FormData(e.currentTarget);Object.entries(itemFotos).forEach(([id,f])=>{if(f)fd.set(`foto_perfil_${id}`,f)});await post(`/api/lotes/${loteId}/processar`,fd);setMsg('Processamento iniciado.');await abrir(loteId);await recarregar()}catch(x:any){setMsg(x.message)}}}>
 {(modoLote==='individual'?detalhe.itens.slice(itemIdx,itemIdx+1):detalhe.itens).map((i:any)=><div key={i.id} style={{borderTop:'1px solid var(--line)',padding:'14px 0'}}><b>{i.ordem}. {i.nome_original}</b> <span className="badge info">{i.tipo_midia==='foto'?'Foto':'Vídeo'}</span> {badge(i.status)}
 {i.antes_url&&(crops[i.id]?.aberto?<div style={{marginTop:10}}><CropBox src={i.antes_url} crop={crops[i.id]} onChange={nc=>setCrops(c=>({...c,[i.id]:{...nc,aberto:true}}))}/></div>:<div style={{position:'relative',display:'inline-block',maxWidth:'100%',marginTop:10,cursor:'pointer'}} title="Clique para ver no Preview ou use Ajustar corte" onClick={()=>setPreviewIdx(detalhe.itens.findIndex((x:any)=>x.id===i.id))}><img src={i.antes_url} style={{maxHeight:360,maxWidth:'100%',width:'auto',borderRadius:10,display:'block'}}/>{crops[i.id]&&<div style={{position:'absolute',left:`${crops[i.id].x}%`,top:`${crops[i.id].y}%`,width:`${crops[i.id].w}%`,height:`${crops[i.id].h}%`,border:'2px solid #fff',boxShadow:'0 0 0 9999px rgba(0,0,0,0.45)',boxSizing:'border-box',pointerEvents:'none'}}/>}</div>)}
 <div style={{marginTop:8,display:'flex',gap:8,flexWrap:'wrap'}}>
  <Button size="sm" type="button" onClick={()=>setCrops(c=>({...c,[i.id]:c[i.id]?{...c[i.id],aberto:!c[i.id].aberto}:{x:10,y:10,w:80,h:80,aberto:true}}))}>{crops[i.id]?.aberto?'Fechar ajuste de corte':'Ajustar corte individual'}</Button>
  <Button size="sm" type="button" onClick={()=>{if(!itemConfigs[i.id]){let parsed={};try{if(i.config_json)parsed=JSON.parse(i.config_json)}catch{};setItemConfigs(p=>({...p,[i.id]:{nome_perfil:nome,arroba,cor_fundo:cor,cor_texto:corTexto,rodape,marca_fundo:marcaFundo,fonte,espelhar,modo_limpo:modoLimpo,zoom,pos_x:posX,pos_y:posY,...parsed}}))}setItemCfgAberto(a=>({...a,[i.id]:!a[i.id]}))}}>{itemCfgAberto[i.id]?'Fechar opções individuais':'Personalizar opções deste vídeo'}</Button>
 </div>
 {itemCfgAberto[i.id]&&itemConfigs[i.id]&&<div className="grid cols2" style={{marginTop:8,padding:10,border:'1px solid var(--line)',borderRadius:8}}>
  <Field label="Nome (individual)"><input className="input" value={itemConfigs[i.id].nome_perfil||''} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],nome_perfil:e.target.value}}))}/></Field>
  <Field label="@ (individual)"><input className="input" value={itemConfigs[i.id].arroba||''} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],arroba:e.target.value}}))}/></Field>
  <Field label="Rodapé (individual)"><input className="input" value={itemConfigs[i.id].rodape||''} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],rodape:e.target.value}}))}/></Field>
  <Field label="Fonte"><select className="select" value={itemConfigs[i.id].fonte||'padrao'} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],fonte:e.target.value}}))}><option value="padrao">Padrão (negrito)</option><option value="leve">Fina (clean)</option></select></Field>
  <Field label={`Tamanho da fonte: ${itemConfigs[i.id].titulo_tamanho||tituloTamanho}`}><input className="input" type="range" min="14" max="48" value={itemConfigs[i.id].titulo_tamanho||tituloTamanho} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],titulo_tamanho:+e.target.value}}))}/></Field>
  <Field label="Cor do fundo"><input className="input" type="color" value={itemConfigs[i.id].cor_fundo||'#ffffff'} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],cor_fundo:e.target.value}}))}/></Field>
  <Field label="Cor do texto"><input className="input" type="color" value={itemConfigs[i.id].cor_texto||'#000000'} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],cor_texto:e.target.value}}))}/></Field>
  <Field label="Espelhar vídeo"><select className="select" value={itemConfigs[i.id].espelhar?'1':'0'} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],espelhar:e.target.value==='1'}}))}><option value="0">Não</option><option value="1">Sim</option></select></Field>
  <Field label="Modo sem canvas"><select className="select" value={itemConfigs[i.id].modo_limpo?'1':'0'} onChange={e=>setItemConfigs(p=>({...p,[i.id]:{...p[i.id],modo_limpo:e.target.value==='1'}}))}><option value="0">Não</option><option value="1">Sim (só metadados)</option></select></Field>
  <Field label="Foto de perfil (individual)"><input className="input" type="file" name={`foto_perfil_${i.id}`} accept="image/*" onChange={e=>{const f=e.target.files?.[0];if(f){setItemFotos(p=>({...p,[i.id]:f}));setItemFotosPreview(p=>({...p,[i.id]:URL.createObjectURL(f)}))}}}/></Field>
 </div>}
 <input type="hidden" name={`config_${i.id}`} value={itemConfigs[i.id]?JSON.stringify(itemConfigs[i.id]):(i.config_json||'')}/>
 {crops[i.id]?.aberto&&<div className="grid cols2" style={{marginTop:8,padding:10,border:'1px solid var(--line)',borderRadius:8}}>
  <Field label={`X: ${crops[i.id].x}%`}><input className="input" type="range" min="0" max="80" value={crops[i.id].x} onChange={e=>setCrops(c=>({...c,[i.id]:{...c[i.id],x:+e.target.value}}))}/></Field>
  <Field label={`Y: ${crops[i.id].y}%`}><input className="input" type="range" min="0" max="80" value={crops[i.id].y} onChange={e=>setCrops(c=>({...c,[i.id]:{...c[i.id],y:+e.target.value}}))}/></Field>
  <Field label={`Largura: ${crops[i.id].w}%`}><input className="input" type="range" min="20" max="100" value={crops[i.id].w} onChange={e=>setCrops(c=>({...c,[i.id]:{...c[i.id],w:+e.target.value}}))}/></Field>
  <Field label={`Altura: ${crops[i.id].h}%`}><input className="input" type="range" min="20" max="100" value={crops[i.id].h} onChange={e=>setCrops(c=>({...c,[i.id]:{...c[i.id],h:+e.target.value}}))}/></Field>
 </div>}
 <Field label="Headline (individual)"><input className="input" name={`headline_${i.id}`} value={rascunhos[i.id]?.headline??i.headline??''} onFocus={()=>setPreviewIdx(detalhe.itens.findIndex((x:any)=>x.id===i.id))} onChange={e=>setRascunhos(r=>({...r,[i.id]:{...r[i.id],headline:e.target.value}}))}/></Field>
 <Field label="Transcrição / Legenda (individual)"><textarea className="textarea" name={`transcricao_${i.id}`} rows={2} value={rascunhos[i.id]?.transcricao??i.transcricao??''} onFocus={()=>setPreviewIdx(detalhe.itens.findIndex((x:any)=>x.id===i.id))} onChange={e=>setRascunhos(r=>({...r,[i.id]:{...r[i.id],transcricao:e.target.value}}))}/></Field>
 <input type="hidden" name={`crop_${i.id}`} value={crops[i.id]?`pct:${crops[i.id].x},${crops[i.id].y},${crops[i.id].w},${crops[i.id].h}`:(i.crop_manual||'')}/>
 <div className="kpi-bar" style={{marginTop:10}}><Button variant="primary" size="sm" type="submit"><Wand2 size={14}/> Processar</Button>{i.final_url&&i.status!=='processando'&&detalhe.lote.status!=='processando'&&<a className="btn sm" href={i.final_url}><Download size={14}/> {i.tipo_midia==='foto'?'Baixar foto editada':'Baixar vídeo editado'}</a>}{(i.status==='processando'||detalhe.lote.status==='processando')&&<span className="badge warn">Processando… aguarde</span>}
 {i.variantes?.map((v:any,n:number)=><span key={n} className="kpi-bar"><a className="btn sm" href={v.url}><Download size={14}/> {v.canal}</a>
 <Button size="sm" type="button" onClick={()=>navigator.clipboard.writeText(v.descricao||'')}><Copy size={14}/> Descrição {v.canal}</Button></span>)}
 {!i.variantes?.length&&i.descricao_post&&<Button size="sm" type="button" onClick={()=>navigator.clipboard.writeText(i.descricao_post)}><Copy size={14}/> Copiar descrição</Button>}</div>
 {i.descricao_post&&<textarea className="textarea" readOnly rows={5} value={i.descricao_post} style={{marginTop:10}}/>}</div>)}
 <Field label="Legenda sincronizada da transcrição"><select className="select" name="legenda_sincronizada" value={legendaLigada?'1':'0'} onChange={e=>setLegendaLigada(e.target.value==='1')}><option value="1">Ligada, queimada no vídeo</option><option value="0">Desligada</option></select></Field>
 <input type="hidden" name="nome_perfil" value={nome}/><input type="hidden" name="arroba" value={arroba}/><input type="hidden" name="cor_fundo" value={cor}/><input type="hidden" name="cor_texto" value={corTexto}/><input type="hidden" name="rodape" value={rodape}/><input type="hidden" name="marca_fundo" value={marcaFundo}/><input type="hidden" name="fonte" value={fonte}/><input type="hidden" name="titulo_tamanho" value={tituloTamanho}/><input type="hidden" name="espelhar" value={espelhar?'1':'0'}/><input type="hidden" name="modo_limpo" value={modoLimpo?'1':'0'}/>
 <input type="hidden" name="marca_dagua" value={marcaLigada?'1':'0'}/><input type="hidden" name="marca_pos_x" value={marcaX}/><input type="hidden" name="marca_pos_y" value={marcaY}/><input type="hidden" name="marca_tamanho" value={marcaTamanho}/><input type="hidden" name="marca_cor" value={marcaCor}/>
 <input type="hidden" name="zoom" value={zoom}/><input type="hidden" name="pos_x" value={posX}/><input type="hidden" name="pos_y" value={posY}/>
 <div className="kpi-bar"><Button variant="primary" type="submit"><Wand2 size={15}/> Processar todos</Button>
 <a className="btn" href={`/editor-lote/${loteId}/zip`}><Download size={15}/> Baixar ZIP</a></div>{msg&&<p className="small muted" role="status" style={{marginTop:8}}>{msg}</p>}</form></>}
 </Card></div></div>
 <Card className="section" style={{position:'sticky',top:16,alignSelf:'start'}}><h2>Preview do canvas</h2><p className="hint">É assim que o vídeo sai. Toda alteração do item selecionado aparece aqui na hora.</p>
 {(()=>{const itens=detalhe?.itens||[];const idx=Math.min(previewIdx,Math.max(0,itens.length-1));const it=modoLote==='individual'?itens[itemIdx]:itens[idx];const src=arquivoPreview||it?.antes_url;const cr=it?crops[it.id]:null
 const headlinePreview=(etapa==='novo'||!it)?headline.split('\n')[0]:(rascunhos[it.id]?.headline??it.headline??'')
 const legendaPreview=legendaLigada&&it?String(rascunhos[it.id]?.transcricao??it.transcricao??'').trim().split(/\s+/).slice(0,9).join(' '):''
 const cfgP=it&&itemConfigs[it.id]?itemConfigs[it.id]:null
 const corFundoP=cfgP?.cor_fundo||cor;const corTextoP=cfgP?.cor_texto||corTexto
 const nomeP=cfgP?.nome_perfil??nome;const arrobaP=cfgP?.arroba??arroba;const rodapeP=cfgP?.rodape??rodape;const fonteP=cfgP?.fonte||fonte
 const espelharP=cfgP?.espelhar!==undefined?!!cfgP.espelhar:espelhar
 const zoomP=cfgP?.zoom!==undefined?+cfgP.zoom:zoom
 const posXP=cfgP?.pos_x!==undefined?+cfgP.pos_x:posX
 const posYP=cfgP?.pos_y!==undefined?+cfgP.pos_y:posY
 const marcaFundoP=cfgP?.marca_fundo!==undefined?cfgP.marca_fundo:marcaFundo
 const fotoAvatar=(it&&itemFotosPreview[it.id])||fotoPreview
 return <div className="canvas-preview" ref={previaRef} style={{background:corFundoP,color:corTextoP,position:'relative',display:'flex',flexDirection:'column',aspectRatio:'9/16'}}><div style={{height:'17%',display:'flex',flexDirection:'column',justifyContent:'center',padding:'4px 12px',boxSizing:'border-box'}}><div className="head" style={{padding:0,margin:0,gap:8}}><div className="avatar" style={{width:'16%',aspectRatio:'1/1',height:'auto',flexShrink:0,overflow:'hidden'}}>{fotoAvatar?<img src={fotoAvatar} alt="" style={{width:'100%',height:'100%',objectFit:'cover'}}/>:(nomeP||'M')[0]}</div><div style={{minWidth:0}}><b style={{fontSize:13}}>{nomeP}</b> <svg viewBox="0 0 24 24" width={14} height={14} style={{verticalAlign:-2,display:'inline-block'}}><path fill="#1d9bf0" d="M22.25 12c0-1.43-.88-2.67-2.19-3.34.46-1.39.2-2.9-.81-3.91s-2.52-1.27-3.91-.81c-.66-1.31-1.91-2.19-3.34-2.19s-2.67.88-3.33 2.19c-1.4-.46-2.91-.2-3.92.81s-1.26 2.52-.8 3.91c-1.31.67-2.2 1.91-2.2 3.34s.89 2.67 2.2 3.34c-.46 1.39-.21 2.9.8 3.91s2.52 1.26 3.91.81c.67 1.31 1.91 2.19 3.34 2.19s2.68-.88 3.34-2.19c1.39.45 2.9.2 3.91-.81s1.27-2.52.81-3.91c1.31-.67 2.19-1.91 2.19-3.34zm-11.71 4.2L6.8 12.46l1.41-1.42 2.26 2.26 4.8-5.23 1.47 1.36-6.2 6.77z"/></svg><div className="small" style={{opacity:.75,fontSize:11}}>{arrobaP}</div></div></div>
 <p style={{margin:'4px 0 0',fontWeight:fonteP==='leve'?400:700,fontSize:Math.round((cfgP?.titulo_tamanho||tituloTamanho)*0.55),lineHeight:1.2,overflow:'hidden'}}>{headlinePreview}</p></div><div className="video" style={{flex:1,overflow:'hidden',background:corFundoP,position:'relative',display:'flex',alignItems:'center',justifyContent:'center'}}>{src?(cr?<div style={{width:'100%',aspectRatio:`${cr.w*9}/${cr.h*16}`,maxHeight:'100%',overflow:'hidden',position:'relative'}}><img src={src} alt="" style={{position:'absolute',width:`${10000/Math.max(1,cr.w)}%`,height:`${10000/Math.max(1,cr.h)}%`,maxWidth:'none',left:`${-cr.x/Math.max(1,cr.w)*100}%`,top:`${-cr.y/Math.max(1,cr.h)*100}%`,transform:espelharP?'scaleX(-1)':undefined}}/></div>:<img src={src} alt="" style={{width:'100%',height:'100%',objectFit:'cover',objectPosition:`${posXP}% ${posYP}%`,transform:`scale(${zoomP/100})${espelharP?' scaleX(-1)':''}`,transformOrigin:'center center'}}/>):<Play size={42}/>}
 {legendaPreview&&<span style={{position:'absolute',left:'6%',right:'6%',bottom:44,textAlign:'center',fontWeight:800,color:'#fff',background:'rgba(0,0,0,.55)',borderRadius:6,padding:'2px 6px',zIndex:2}}>{legendaPreview}</span>}
 <span style={{position:'absolute',bottom:12,left:0,right:0,textAlign:'center',fontWeight:800,color:'#ffffff',textShadow:'0 2px 6px rgba(0,0,0,0.85)',zIndex:2}}>{rodapeP}</span></div>
 {marcaLigada&&arrobaP&&<span ref={marcaRef} className="marca-preview" title="Arraste para posicionar o @" style={{left:`${marcaX}%`,top:`${marcaY}%`,fontSize:Math.max(11,marcaTamanho*0.32),color:marcaCor,backgroundColor:marcaFundoP||'rgba(0,0,0,0.55)'}}
 onPointerDown={e=>{const r=e.currentTarget.getBoundingClientRect();arrastoMarca.current={dx:e.clientX-r.left,dy:e.clientY-r.top};e.currentTarget.setPointerCapture(e.pointerId);e.preventDefault()}}
 onPointerMove={e=>{if(!arrastoMarca.current||!previaRef.current)return;const r=previaRef.current.getBoundingClientRect();prenderMarca((e.clientX-arrastoMarca.current.dx-r.left)/r.width*100,(e.clientY-arrastoMarca.current.dy-r.top)/r.height*100)}}
 onPointerUp={()=>{arrastoMarca.current=null}}>{arrobaP}</span>}
 <div className="foot small" style={{color:'#888'}}>canvas novo montado pelo sistema{it?` · item ${it.ordem} de ${itens.length}`:''}</div></div>})()}
 </Card></div></>
}
