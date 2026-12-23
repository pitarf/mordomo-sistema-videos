import { useEffect, useMemo, useRef, useState } from 'react'
import { Activity, AlertTriangle, ArrowLeft, CheckCircle2, ChevronDown, ChevronRight, Clock3, Copy, Download, Film, Folder, FolderOpen, Inbox, Plus, RefreshCw, Search, ShieldCheck, Sparkles, Trash2, UserRound, Users, X } from 'lucide-react'
import { Button, Card, Field } from '../components/ui'
import { BotaoInfoEstilo, LinhaEstilosInfo, type EstiloInfo } from '../components/InfoEstilo'
import type { NovoPedidoInicial } from './GaleriaSkills'
import { lerRota, navegar } from '../rota'

export type SecaoPedidos = 'visao'|'videos'|'novo'|'perfis'|'usuarios'|'configuracoes'|'recados'
type Voz={id:string;nome:string;preview_url?:string;idioma?:string;genero?:string}
type PapelVoz={papel:string;tipo?:string;falas?:number;caracteres?:number;voz_provedor:string;voz_id:string;voz_nome:string}
type VozPedido={papeis?:PapelVoz[];papeis_detectados?:{papel:string;tipo?:string;falas?:number;caracteres?:number}[];fluxo?:string;aguardando_vozes?:boolean;sugestao_voz_id?:string;sugestao_voz_nome?:string;fallback_piper?:string;teto_usd?:number;estimativa?:{caracteres:number;custo_usd:number;por_papel?:{papel:string;caracteres:number;custo_usd:number}[]}}
type CampoEstilo = { nome:string; rotulo:string; tipo:string; padrao?:string|number; minimo?:number; maximo?:number; opcoes?:string[] }
type Estilo = EstiloInfo & { descricao:string; padrao:boolean; aprovacao?:boolean; campos?:CampoEstilo[] }
type Pedido = { id:string; criado_em:string; atualizado_em:string; estilo:string; estilo_nome:string; ideia:string; roteiro:string; status:string; status_rotulo:string; status_exibicao?:string; etapa_indice?:number; etapa_nome?:string; etapas_concluidas?:number[]; proximo_passo?:string; aguardando_agente?:boolean; mensagem:string; custo_ia:number|null; custo_gpu:number|null; custo_bolso:number|null; arquivo_url:string|null; folha_url:string|null; previa_url?:string|null; capa_url?:string|null; extras?:Record<string,string|number>; perfil_id?:string; perfil_nome?:string; autorizacao_pergunta?:string; espera_texto?:string; resposta_etapa?:string; resposta_texto?:string; resposta_em?:string; resposta_por?:string; ajuste_video?:AjusteVideo|null; usuario_id?:string; agente_nome?:string; tempo_parado_min?:number|null; precisa_atencao?:boolean; atencao_motivo?:string; prioridade?:number; prioridade_alta?:boolean; prioridade_rotulo?:string; posicao_fila?:number|null; posicao_rotulo?:string; posicao_agente?:number|null; posicao_agente_rotulo?:string; agente_chave?:string; gerando_agora?:boolean; voz?:VozPedido;solicitacoes?:Solicitacao[]; solicitacao_atual?:Solicitacao|null; linha_do_tempo?:EventoPedido[]; ultimo_evento?:EventoPedido|null; ultimo_sinal_em?:string }
type AjusteVideo = { etapa:string; texto:string; pedido_em:string; pedido_por:string; pendente?:boolean; estado?:string; estado_rotulo?:string; historico?:{texto:string;pedido_em:string;pedido_por:string;estado:string;estado_rotulo:string}[] }
type EventoPedido = { id:string; criado_em:string; tipo:string; rotulo:string; descricao?:string; quem?:string }
type Solicitacao = { id:string; criado_em:string; atualizado_em:string; etapa:string; etapa_rotulo?:string; decisao:string; decisao_rotulo?:string; texto?:string; quem?:string; estado:string; estado_exibicao:string; estado_rotulo:string; aguardando_resposta?:boolean; tempo_decorrido_min?:number|null; proxima_acao?:string; motivo?:string; linha_do_tempo:{estado:string;rotulo:string;em:string}[] }
type Perfil = { id:string; nome:string; estilo:string; estilo_nome:string; padrao:boolean; usuario_id:string; agente_nome:string; estilo_ativo?:boolean }
type Usuario = { login:string; nome:string; admin:boolean; ativo:boolean; perfis?:number; pedidos?:number; principal?:boolean }
type LogAdmin = { id:string; criado_em:string; quem:string; acao:string; alvo:string; detalhe:string }
type Monitoramento = { limite_sem_sinal_min:number; gerando_agora?:number; agentes_gerando?:{agente_chave:string;agente_nome:string;perfil_nome:string;usuario_id:string;estilo_nome:string;pedido_id:string;ideia:string;status_rotulo:string;atualizado_em:string;tempo_parado_min:number|null;precisa_atencao:boolean}[]; sinais:{identidade:string;ultima_leitura_em:string;ultima_acao:string;minutos_desde:number|null;agente_nome?:string;perfil_id?:string}[]; precisa_atencao:{id:string;ideia:string;status_rotulo:string;atualizado_em:string;tempo_parado_min:number;motivo:string;agente_nome?:string;perfil_nome?:string}[]; recados_nao_lidos?:Record<string,number>; kit?:{publicada:string;atrasado:boolean;reportadas:{identidade:string;versao:string;atualizado_em:string;atrasado:boolean}[]} }
type Recado = { id:string; criado_em:string; remetente:string; destinatario:string; assunto:string; texto:string; tipo:string; referencia:string; lido_em:string; respondido_id:string }
const nomes:Record<string,string>={'muse-rafael':'Muse do Rafael','muse-matheus':'Muse do Matheus',rafael:'Rafael',matheus:'Matheus'}
const fmt=(n:number|null|undefined)=>n==null?'—':'US$ '+n.toFixed(2).replace('.',',')
const badge=(p:Pedido)=><span className={`badge ${p.status==='pronto'?'ok':p.status==='erro'||p.status==='cancelado'?'err':p.status==='na_fila'?'info':'warn'}`}><span className="dot"/>{p.status_exibicao||p.status_rotulo}</span>
async function api(path:string,opt?:RequestInit){const r=await fetch(path,{credentials:'same-origin',...opt});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.erro||'HTTP '+r.status);return d}
const esperando=(p:Pedido)=>['aguardando_roteiro','aguardando_vozes','aguardando_previa','aguardando_autorizacao'].includes(p.status)
const haQuanto=(min:number|null|undefined)=>min==null?'':min<1?'agora mesmo':min<60?`há ${min} min`:min<1440?`há ${Math.floor(min/60)}h${min%60?` ${min%60}min`:''}`:`há ${Math.floor(min/1440)} dia(s)`
const quando=(iso:string)=>new Date(iso).toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',timeZone:'America/Sao_Paulo'})

const quandoBRT=(iso:string)=>quando(iso)+' BRT'
// Resumo do evento: sem hora escrita à mão (o carimbo é a hora de
// registro) e corte em fronteira de palavra com reticências. No
// card o limite é curto de propósito (título 52, evento 66): cabe
// nas duas linhas da largura mínima sem o line-clamp fatiar a
// palavra no meio ("skil...", "dizi..."). O texto inteiro fica no
// title e nas Atualizações do detalhe.
const resumoEvento=(texto:string|undefined,limite=66)=>{
 const limpo=(texto||'').trim().replace(/^(?:\d{2}\/\d{2}(?:\/\d{2,4})?\s+)?\d{1,2}:\d{2}(?::\d{2})?\s*(?:BRT|BRST|UTC)\b\s*[·:\-–—]?\s*/,'')
 if(limpo.length<=limite)return limpo
 const corte=limpo.slice(0,limite-1).replace(/\s+\S*$/,'').replace(/[ ,;:]+$/,'')
 return (corte||limpo.slice(0,limite-1))+'…'
}
// Banner curto: se a mensagem é a descrição do último evento, o
// detalhe fica só na linha do tempo, sem duplicar o texto longo.
const mensagemBanner=(p:Pedido)=>{
 const ultimo=p.ultimo_evento
 if(ultimo?.descricao&&(p.mensagem||'').trim()===ultimo.descricao.trim())return ultimo.rotulo
 return resumoEvento(p.mensagem,180)
}
const ativo=(p:Pedido)=>['na_fila','gerando','conferindo','renderizando_final'].includes(p.status)
// Pedidos antigos vieram com título + prompt juntos no campo ideia
// ("E se...? Regra absurda: ... Onde piora: ... Virada: ...").
// A exibição separa: título curto no topo e o resto em seção própria.
type ParteIdeia={rotulo:string;texto:string}
const MARCADORES: {re:RegExp;rotulo:string}[]=[
 {re:/regra\s+absurda\s*:/i,rotulo:'Regra absurda'},
 {re:/onde\s+piora\s*:/i,rotulo:'Onde piora'},
 {re:/virada\s*:/i,rotulo:'Virada'},
]
function separarIdeia(ideia:string,roteiro=''):{titulo:string;partes:ParteIdeia[]}{
 const texto=(ideia||'').trim()
 const fonte=MARCADORES.some(m=>m.re.test(texto))?texto:(roteiro&&MARCADORES.some(m=>m.re.test(roteiro))?texto+' '+roteiro.trim():texto)
 const achados=MARCADORES.map(m=>{const r=m.re.exec(fonte);return r?{rotulo:m.rotulo,inicio:r.index,fim:r.index+r[0].length}:null}).filter(Boolean) as {rotulo:string;inicio:number;fim:number}[]
 achados.sort((a,b)=>a.inicio-b.inicio)
 let antes=achados.length?fonte.slice(0,achados[0].inicio).trim():fonte
 let resto=''
 if(antes.length>140||!achados.length){
  const corte=antes.search(/[?.!]\s/)
  if(corte>0&&corte<140){resto=antes.slice(corte+1).trim();antes=antes.slice(0,corte+1).trim()}
 }
 const titulo=antes||texto.slice(0,120)
 const partes:ParteIdeia[]=[]
 if(resto)partes.push({rotulo:'Ideia',texto:resto})
 achados.forEach((a,i)=>{const fim=i+1<achados.length?achados[i+1].inicio:fonte.length;const t=fonte.slice(a.fim,fim).trim();if(t)partes.push({rotulo:a.rotulo,texto:t})})
 return {titulo,partes}
}
const tituloCurto=(ideia:string)=>separarIdeia(ideia).titulo
const tituloCard=(ideia:string)=>resumoEvento(tituloCurto(ideia),52)

export default function Pedidos({secao,ir,inicial}:{secao:SecaoPedidos;ir:(s:any,videoId?:string)=>void;inicial?:NovoPedidoInicial}){
 const [pedidos,setPedidos]=useState<Pedido[]>([]);const [recados,setRecados]=useState<Recado[]>([])
 const [estilos,setEstilos]=useState<Estilo[]>([]);const [estilosInfo,setEstilosInfo]=useState<EstiloInfo[]>([]);const [perfis,setPerfis]=useState<Perfil[]>([])
 const [usuarios,setUsuarios]=useState<Usuario[]>([]);const [eu,setEu]=useState<Usuario|null>(null);const [monitor,setMonitor]=useState<Monitoramento|null>(null)
 const [perfilId,setPerfilId]=useState(inicial?.perfilId||'');const [estilo,setEstilo]=useState(inicial?.estilo||'')
 const [ideia,setIdeia]=useState(inicial?.ideia||'');const [roteiro,setRoteiro]=useState(inicial?.roteiro||'')
 const [msg,setMsg]=useState('');const [erro,setErro]=useState('');const [carregando,setCarregando]=useState(true)
 const [pagina,setPagina]=useState(()=>Number(sessionStorage.getItem('mordomo-pagina')||1))
 const [selecionadoId,setSelecionadoId]=useState(()=>lerRota().videoId||sessionStorage.getItem('mordomo-video')||'')
 const [detalheAberto,setDetalheAberto]=useState(()=>!!lerRota().videoId);const [ajuste,setAjuste]=useState('');const [ajusteVideo,setAjusteVideo]=useState('')
 const timelineRef=useRef<HTMLOListElement|null>(null)
 // Ao abrir/trocar o detalhe, Atualizações começa no topo: sem isso a
 // rolagem interna herdada cortava o cabeçalho do primeiro evento.
 useEffect(()=>{if(detalheAberto&&timelineRef.current)timelineRef.current.scrollTop=0},[detalheAberto,selecionadoId])
 const [donoFiltro,setDonoFiltro]=useState('');const [logAdmin,setLogAdmin]=useState<LogAdmin[]>([])
 const [vozesLista,setVozesLista]=useState<Voz[]>([]);const [vozesAviso,setVozesAviso]=useState('');const [papeisVoz,setPapeisVoz]=useState<PapelVoz[]>([{papel:'Narrador',tipo:'narrador',falas:0,caracteres:0,voz_provedor:'',voz_id:'',voz_nome:''}]);const [vozFallback,setVozFallback]=useState(false);const [elStatus,setElStatus]=useState<any>(null);const [elMsg,setElMsg]=useState('')
 const [atualizadoAs,setAtualizadoAs]=useState<Date|null>(null);const [agoraTick,setAgoraTick]=useState(Date.now());const [enviandoResposta,setEnviandoResposta]=useState('');const [busca,setBusca]=useState(()=>sessionStorage.getItem('mordomo-busca')||'')
 const [filtroStatus,setFiltroStatus]=useState(sessionStorage.getItem('mordomo-status')||'todos')
 const [estilosSel,setEstilosSel]=useState<string[]>(()=>lerRota().estilos??[])
 const [perfisSel,setPerfisSel]=useState<string[]>(()=>lerRota().perfis??[])
 const [pastasAbertas,setPastasAbertas]=useState(false)
 const [tutorialAberto,setTutorialAberto]=useState(false)
 const [escolhasVoz,setEscolhasVoz]=useState<Record<string,string>>({});const [fallbackConfirmar,setFallbackConfirmar]=useState(false)
 const pastasRef=useRef<HTMLDivElement>(null)
 const [filtroAtencao,setFiltroAtencao]=useState(sessionStorage.getItem('mordomo-atencao')||'todos')
 const [filtroPrioridade,setFiltroPrioridade]=useState(sessionStorage.getItem('mordomo-prioridade')||'todas')
 const [filtroData,setFiltroData]=useState(sessionStorage.getItem('mordomo-data')||'todas')
 useEffect(()=>{sessionStorage.setItem('mordomo-pagina',String(pagina));sessionStorage.setItem('mordomo-busca',busca);sessionStorage.setItem('mordomo-status',filtroStatus);sessionStorage.setItem('mordomo-atencao',filtroAtencao);sessionStorage.setItem('mordomo-prioridade',filtroPrioridade);sessionStorage.setItem('mordomo-data',filtroData);if(selecionadoId)sessionStorage.setItem('mordomo-video',selecionadoId)},[pagina,busca,filtroStatus,filtroAtencao,filtroPrioridade,filtroData,selecionadoId])
 useEffect(()=>{const aoMudar=()=>{const r=lerRota();if(r.tela!=='videos')return;if(r.videoId){setSelecionadoId(r.videoId);setDetalheAberto(true)}else{setDetalheAberto(false);setEstilosSel(r.estilos||[]);setPerfisSel(r.perfis||[])}};addEventListener('popstate',aoMudar);return()=>removeEventListener('popstate',aoMudar)},[])
 useEffect(()=>{if(!msg)return;const t=setTimeout(()=>setMsg(''),6000);return()=>clearTimeout(t)},[msg])
 const carregar=async(dono=donoFiltro)=>{try{const d=await api('/api/pedidos'+(dono?'?dono='+encodeURIComponent(dono):''));setPedidos(d.pedidos);setRecados(d.recados||[]);setEstilos(d.estilos);setEstilosInfo(d.estilos_info||d.estilos);setPerfis(d.perfis||[]);setUsuarios(d.usuarios||[]);setLogAdmin(d.log_admin||[]);setEu(d.usuario||null);setMonitor(d.monitoramento||null);setAtualizadoAs(new Date());setErro('')}catch(x:any){setErro('Não consegui carregar agora. Confira a conexão e tente de novo.')}finally{setCarregando(false)}}
 const carregarRef=useRef(carregar);carregarRef.current=carregar
 useEffect(()=>{carregarRef.current()},[])
 useEffect(()=>{const t=setInterval(()=>carregarRef.current(),5000);return()=>clearInterval(t)},[])
 useEffect(()=>{const t=setInterval(()=>setAgoraTick(Date.now()),1000);return()=>clearInterval(t)},[])
 const limparFormulario=()=>{setEstilo('');setPerfilId('');setIdeia('');setRoteiro('');setPapeisVoz([{papel:'Narrador',tipo:'narrador',falas:0,caracteres:0,voz_provedor:'',voz_id:'',voz_nome:''}]);setVozFallback(false);setTutorialAberto(false)}
 const enviar=async(e:any)=>{e.preventDefault();const form=e.currentTarget;setMsg('Enviando seu pedido…');try{const d=await api('/api/pedidos',{method:'POST',body:new FormData(form)});form.reset();limparFormulario();setMsg('Pedido criado e já entrou na fila. Formulário limpo para o próximo.');await carregar();if(d.pedido?.id){setSelecionadoId(d.pedido.id);setDetalheAberto(true);ir('videos',d.pedido.id);window.scrollTo({top:0,behavior:'instant' as ScrollBehavior})}else ir('videos')}catch(x:any){setMsg(x.message)}}
 const estiloSel=estilos.find(e=>e.id===estilo);const perfilSel=perfis.find(p=>p.id===perfilId)
 const infoEstilo=(id?:string)=>estilosInfo.find(e=>e.id===id)||estilos.find(e=>e.id===id)
 const escolherPerfil=(id:string)=>{setPerfilId(id);const pf=perfis.find(p=>p.id===id);if(pf)setEstilo(pf.estilo)}
 const escolherEstilo=(id:string)=>{setEstilo(id);const pf=perfis.find(p=>p.id===perfilId);if(pf&&pf.estilo!==id)setPerfilId('')}
 const criarPerfil=async(e:any)=>{e.preventDefault();const form=e.currentTarget;try{const d=await api('/api/perfis',{method:'POST',body:new FormData(form)});form.reset();setMsg('Perfil e agente criados: '+d.perfil.nome+' · '+d.perfil.agente_nome);await carregar();escolherPerfil(d.perfil.id)}catch(x:any){setMsg(x.message)}}
 const criarUsuario=async(e:any)=>{e.preventDefault();const form=e.currentTarget;try{const d=await api('/api/usuarios',{method:'POST',body:new FormData(form)});form.reset();setMsg('Usuário criado: '+d.usuario.nome+' ('+d.usuario.login+')');carregar()}catch(x:any){setMsg(x.message)}}
 const gerenciarUsuario=async(login:string,acao:string,e?:any,campos?:Record<string,string>)=>{e?.preventDefault();const form=e?.currentTarget;const fd=form?new FormData(form):new FormData();Object.entries(campos||{}).forEach(([k,v])=>fd.append(k,v));try{const d=await api(`/api/usuarios/${login}/${acao}`,{method:'POST',body:fd});setUsuarios(d.usuarios||usuarios);setMsg('Pronto: usuário '+login+' atualizado.');if(acao==='senha'||acao==='remover')form?.reset();carregar()}catch(x:any){setMsg(x.message)}}
 const carregarVozes=async()=>{try{const d=await api('/api/vozes');setVozesLista(d.vozes||[]);setVozesAviso(d.aviso||'')}catch(x:any){setVozesAviso(x.message)}}
 const carregarEl=async()=>{try{setElStatus(await api('/api/admin/elevenlabs'))}catch(x:any){setElMsg(x.message)}}
 useEffect(()=>{if(secao==='novo'||secao==='videos')carregarVozes();if(secao==='configuracoes')carregarEl()},[secao])
 useEffect(()=>{if(secao==='novo'&&inicial)window.scrollTo({top:0,behavior:'instant' as ScrollBehavior})},[])
 const analisarVozes=async(form:HTMLFormElement)=>{const fd=new FormData(form);const a=new FormData();a.append('roteiro',String(fd.get('roteiro')||''));a.append('ideia',String(fd.get('ideia')||''));try{const d=await api('/api/vozes/analisar',{method:'POST',body:a});const papeis=(d.papeis||[]).map((x:any)=>{const antes=papeisVoz.find(y=>y.papel.toLowerCase()===String(x.papel).toLowerCase());return {papel:x.papel,tipo:x.tipo,falas:x.falas||0,caracteres:x.caracteres||0,voz_provedor:antes?.voz_provedor||'',voz_id:antes?.voz_id||'',voz_nome:antes?.voz_nome||''}});if(papeis.length)setPapeisVoz(papeis);setMsg(papeis.length?`Vozes: ${papeis.length} papel(is) detectado(s). Sem escolha, vale a voz padrão da skill; para trocar, escolha ElevenLabs.`:'Nenhum papel detectado.');carregarVozes()}catch(x:any){setMsg(x.message)}}
 const custoVozes=papeisVoz.reduce((t,x)=>t+(x.voz_provedor==='elevenlabs'?(x.caracteres||0)*0.00008:0),0)
 const elAcao=async(acao:string,e?:any)=>{e?.preventDefault();const form=e?.currentTarget;try{const d=await api('/api/admin/elevenlabs/'+acao,{method:'POST',body:form?new FormData(form):new FormData()});form?.reset();setElMsg(acao==='testar'?(d.ok?`Conexão ok: ${d.total_vozes} voz(es) na conta.`:(d.aviso||'Teste não passou. Confira a chave inteira, com 51 caracteres.')):acao==='remover'?'Chave removida do servidor.':'Chave salva no servidor. Agora teste a conexão.');await carregarEl();carregarVozes()}catch(x:any){setElMsg(x.message)}}
 const mudarPrioridade=async(id:string,direcao:string)=>{const fd=new FormData();fd.append('direcao',direcao);try{const d=await api(`/api/pedidos/${id}/prioridade`,{method:'POST',body:fd});setMsg(direcao==='subir'?'Prioridade subida. Ele anda na frente no próximo da fila.':'Prioridade descida.');await carregar()}catch(x:any){setMsg(x.message)}}
 const responder=async(id:string,decisao:string)=>{const texto=ajuste;const ehAutorizacao=pedidos.find(p=>p.id===id)?.status==='aguardando_autorizacao';setEnviandoResposta(decisao);setMsg(ehAutorizacao?(decisao==='aprovar'?'Enviando: eu autorizo…':'Enviando: não autorizo…'):decisao==='pedir_ajuste'?'Enviando seu ajuste…':'Registrando sua resposta…');
  setPedidos(ps=>ps.map(p=>p.id===id?{...p,...(decisao==='nao_aprovar'?{}:{status:'na_fila',resposta_etapa:(p.status==='aguardando_autorizacao'?'aprovar':p.status.replace('aguardando_','')+':'+decisao),etapa_indice:p.status==='aguardando_roteiro'?(decisao==='aprovar'?4:1):p.status==='aguardando_previa'?(decisao==='aprovar'?6:4):4,status_exibicao:decisao==='aprovar'?(p.status==='aguardando_roteiro'?'Roteiro aprovado · aguardando agente':p.status==='aguardando_previa'?'Prévia aprovada · aguardando agente':'Autorizado · aguardando agente'):'Ajuste pedido · aguardando agente',proximo_passo:'Aguardando o agente retomar, com prioridade.'}),solicitacao_atual:{id:'local',criado_em:new Date().toISOString(),atualizado_em:new Date().toISOString(),etapa:p.status.replace('aguardando_',''),etapa_rotulo:'',decisao,decisao_rotulo:ehAutorizacao?(decisao==='aprovar'?'Eu autorizo':'Não autorizo'):decisao==='pedir_ajuste'?'Ajuste pedido':decisao==='aprovar'?'Aprovação':'Não aprovação',texto,estado:'enviada',estado_exibicao:'enviada',estado_rotulo:'Enviada',tempo_decorrido_min:0,proxima_acao:'Esperar o agente receber. A tela atualiza sozinha.',linha_do_tempo:[{estado:'enviada',rotulo:'Você enviou',em:new Date().toISOString()},{estado:'recebida',rotulo:'Agente recebeu',em:''},{estado:'lida',rotulo:'Agente leu',em:''},{estado:'em_execucao',rotulo:'Em execução',em:''},{estado:'concluida',rotulo:'Concluída',em:''}]}}:p))
  const fd=new FormData();fd.append('decisao',decisao);fd.append('texto',texto);try{await api(`/api/pedidos/${id}/responder`,{method:'POST',body:fd});setMsg(ehAutorizacao?(decisao==='aprovar'?'Eu autorizo registrado. Pedido de volta à fila e agente avisado.':'Não autorizo registrado. Pedido parado, sem gasto.'):decisao==='aprovar'?'Aprovado e registrado. Acompanhe o atendimento abaixo.':decisao==='pedir_ajuste'?'Ajuste enviado e registrado. Acompanhe o atendimento abaixo.':'Registrado: não aprovado.');setAjuste('');await carregar()}catch(x:any){setMsg('Não consegui registrar: '+x.message);await carregar()}finally{setEnviandoResposta('')}}
 const pedirAjusteVideo=async(id:string)=>{const texto=ajusteVideo.trim();if(!texto){setMsg('Escreva o ajuste pedido neste vídeo.');return}setEnviandoResposta('ajuste_video');setMsg('Enviando seu ajuste deste vídeo…');const agoraIso=new Date().toISOString();setPedidos(ps=>ps.map(p=>p.id===id?{...p,status:'na_fila',status_exibicao:'Ajuste pedido · aguardando agente',proximo_passo:'Aguardando o agente retomar, com prioridade.',resposta_texto:texto,resposta_em:agoraIso,ajuste_video:{etapa:p.arquivo_url?'final':'previa',texto,pedido_em:agoraIso,pedido_por:eu?.login||'',pendente:true,estado:'enviada',estado_rotulo:'Enviada',historico:[{texto,pedido_em:agoraIso,pedido_por:eu?.login||'',estado:'enviada',estado_rotulo:'Enviada'},...(p.ajuste_video?.historico||[])]}}:p));const fd=new FormData();fd.append('texto',texto);try{await api(`/api/pedidos/${id}/ajuste`,{method:'POST',body:fd});setMsg('Ajuste enviado. Vale só para este vídeo e já voltou para a fila do agente com prioridade.');setAjusteVideo('');await carregar()}catch(x:any){setMsg('Não consegui registrar: '+x.message);await carregar()}finally{setEnviandoResposta('')}}
 const confirmarVozes=async(p:Pedido)=>{const detectados=p.voz?.papeis_detectados||[];const escolhas=detectados.map(d=>{const id=escolhasVoz[p.id+':'+d.papel]||(d.tipo==='narrador'?p.voz?.sugestao_voz_id||'':'');const v=vozesLista.find(x=>x.id===id);return {papel:d.papel,voz_id:id,voz_nome:v?.nome||(d.tipo==='narrador'?p.voz?.sugestao_voz_nome||'':'')}});if(escolhas.some(x=>!x.voz_id)){setMsg('Escolha uma voz ElevenLabs para cada papel antes de confirmar.');return}setEnviandoResposta('vozes');setMsg('Confirmando as vozes…');const fd=new FormData();fd.append('papeis',JSON.stringify(escolhas));fd.append('voz_fallback_piper',fallbackConfirmar?'1':'');try{await api(`/api/pedidos/${p.id}/vozes`,{method:'POST',body:fd});setMsg('Vozes confirmadas e congeladas neste pedido. Ele voltou para a fila do agente com prioridade.');await carregar()}catch(x:any){setMsg('Não consegui confirmar: '+x.message);await carregar()}finally{setEnviandoResposta('')}}
 const rotulos:Record<string,string>={duracao_alvo_s:'Duração alvo (s)',formato:'Formato',usar_gpu:'Render',titulo_entrega:'Título',descricao_entrega:'Descrição'}
 const etapas=['Na fila','Roteiro','Vozes','Autorização','Gerando','Prévia','Final','Pronto']
 const etapaAtual=(p:Pedido)=>p.etapa_indice??({na_fila:0,aguardando_roteiro:1,aguardando_vozes:2,aguardando_autorizacao:3,gerando:4,conferindo:4,aguardando_previa:5,renderizando_final:6,pronto:7,erro:4,cancelado:0} as any)[p.status]??0
 const SEM_PERFIL='__sem_perfil__'
 const perfilChave=(p:Pedido)=>p.perfil_id||SEM_PERFIL
 const filtrados=useMemo(()=>pedidos.filter(p=>{
   const extras=Object.values(p.extras||{}).join(' ')
   const texto=(p.ideia+' '+p.roteiro+' '+p.estilo_nome+' '+(p.perfil_nome||'')+' '+(p.agente_nome||'')+' '+(p.usuario_id||'')+' '+p.status_rotulo+' '+extras).toLowerCase()
   const termos=busca.toLowerCase().split(/\s+/).filter(Boolean)
   const okBusca=termos.every(t=>texto.includes(t))
   const okStatus=filtroStatus==='todos'||(filtroStatus==='esperando'?esperando(p):filtroStatus==='andamento'?ativo(p):p.status===filtroStatus)
   const okEstilo=!estilosSel.length||estilosSel.includes(p.estilo)
   const okPerfil=!perfisSel.length||perfisSel.includes(perfilChave(p))
   const okAtencao=filtroAtencao==='todos'||(filtroAtencao==='atencao'?!!p.precisa_atencao:!p.precisa_atencao)
   const okPrioridade=filtroPrioridade==='todas'||(filtroPrioridade==='alta'?!!p.prioridade_alta:!p.prioridade_alta)
   const dias=filtroData==='hoje'?1:filtroData==='7dias'?7:filtroData==='30dias'?30:0
   const okData=!dias||(Date.now()-new Date(p.criado_em).getTime())<dias*86400000
   return okBusca&&okStatus&&okEstilo&&okPerfil&&okAtencao&&okPrioridade&&okData}),[pedidos,busca,filtroStatus,estilosSel,perfisSel,filtroAtencao,filtroPrioridade,filtroData])
 const pastasEstilo=useMemo(()=>{const m=new Map<string,{id:string;nome:string;total:number;atencao:number}>();pedidos.forEach(p=>{const a=m.get(p.estilo)||{id:p.estilo,nome:p.estilo_nome,total:0,atencao:0};a.total++;if(p.precisa_atencao)a.atencao++;m.set(p.estilo,a)});return [...m.values()].sort((a,b)=>a.nome.localeCompare(b.nome,'pt-BR'))},[pedidos])
 const pastasPerfil=useMemo(()=>{const m=new Map<string,{id:string;nome:string;total:number;atencao:number}>();pedidos.filter(p=>!estilosSel.length||estilosSel.includes(p.estilo)).forEach(p=>{const id=perfilChave(p);const a=m.get(id)||{id,nome:p.perfil_nome||'Sem perfil',total:0,atencao:0};a.total++;if(p.precisa_atencao)a.atencao++;m.set(id,a)});return [...m.values()].sort((a,b)=>a.nome.localeCompare(b.nome,'pt-BR'))},[pedidos,estilosSel])
 const grupos=useMemo(()=>{const m=new Map<string,{estilo:string;perfil:string;itens:Pedido[]}>();filtrados.forEach(p=>{const k=p.estilo+'|'+perfilChave(p);const g=m.get(k)||{estilo:p.estilo_nome,perfil:p.perfil_nome||'Sem perfil',itens:[]};g.itens.push(p);m.set(k,g)});return [...m.values()].sort((a,b)=>a.estilo.localeCompare(b.estilo,'pt-BR')||a.perfil.localeCompare(b.perfil,'pt-BR'))},[filtrados])
 const filtrosAtivos=[busca,filtroStatus!=='todos',estilosSel.length,perfisSel.length,filtroAtencao!=='todos',filtroPrioridade!=='todas',filtroData!=='todas',donoFiltro].filter(Boolean).length
 const limparFiltros=()=>{navegar({tela:'videos'});setBusca('');setFiltroStatus('todos');setEstilosSel([]);setPerfisSel([]);setFiltroAtencao('todos');setFiltroPrioridade('todas');setFiltroData('todas');setPagina(1);if(donoFiltro){setDonoFiltro('');carregar('')}}
 // Filtro de pastas: dropdown com checkboxes, um ou vários estilos
 // e perfis; URL reflete a seleção pra recarregar/compartilhar.
 const aplicarPastas=(estilos:string[],perfis:string[])=>{setEstilosSel(estilos);setPerfisSel(perfis);setPagina(1);setDetalheAberto(false);navegar({tela:'videos',estilos,perfis})}
 const alternar=(lista:string[],id:string)=>lista.includes(id)?lista.filter(x=>x!==id):[...lista,id]
 const abrirPastaEstilo=(id:string)=>aplicarPastas(id?[id]:[],[])
 useEffect(()=>{if(!pastasAbertas)return;const fora=(e:MouseEvent)=>{if(pastasRef.current&&!pastasRef.current.contains(e.target as Node))setPastasAbertas(false)};const esc=(e:KeyboardEvent)=>{if(e.key==='Escape')setPastasAbertas(false)};addEventListener('mousedown',fora);addEventListener('keydown',esc);return()=>{removeEventListener('mousedown',fora);removeEventListener('keydown',esc)}},[pastasAbertas])
 const visiveis=filtrados
 const selecionado=detalheAberto?pedidos.find(p=>p.id===selecionadoId):(pedidos.find(p=>p.id===selecionadoId)||pedidos.find(esperando)||visiveis[0])
 const aguardando=pedidos.filter(esperando);const prontos=pedidos.filter(p=>p.status==='pronto')
 const abrir=(p:Pedido)=>{setSelecionadoId(p.id);setDetalheAberto(true);if(secao!=='videos')ir('videos',p.id);else navegar({tela:'videos',videoId:p.id});window.scrollTo({top:0,behavior:'smooth'})}
 const voltarGrade=()=>{setDetalheAberto(false);navegar({tela:'videos',estilos:estilosSel,perfis:perfisSel})}
 const cabecalho=(titulo:string,sub:string,acao?:any)=><div className="topbar"><div><h1>{titulo}</h1><p className="sub">{sub}</p></div>{acao}</div>
 const vazio=(titulo:string,texto:string,botao:string,destino:any)=><Card className="empty"><Inbox size={34}/><h2>{titulo}</h2><p>{texto}</p><Button variant="primary" onClick={()=>ir(destino)}><Plus size={16}/>{botao}</Button></Card>
 const estadoCartao=(p:Pedido)=>p.precisa_atencao?'atencao':esperando(p)?'aguardando':p.status==='pronto'?'pronto':p.status==='erro'||p.status==='cancelado'?'erro':p.status==='na_fila'?'fila':'gerando'
 const linhaEstado=(p:Pedido)=>p.precisa_atencao?`Sem atualização ${haQuanto(p.tempo_parado_min)}`:esperando(p)?'Precisa da sua resposta':p.aguardando_agente?(p.status_exibicao||'Aguardando agente'):p.status==='na_fila'?(p.posicao_agente_rotulo?p.posicao_agente_rotulo:'Na fila do agente'):p.status==='pronto'?'Pronto para baixar':p.status==='erro'?'Falhou, toque para ver':p.status==='cancelado'?'Cancelado':(p.mensagem&&p.mensagem.length<=44?p.mensagem:'Gerando agora')
 const cartao=(p:Pedido)=><button key={p.id} className={`video-card estado-${estadoCartao(p)} ${selecionado?.id===p.id&&detalheAberto?'selected':''}`} onClick={()=>abrir(p)}>
   <span className="video-thumb">{(p.capa_url||p.folha_url)?<img src={p.capa_url||p.folha_url||''} alt=""/>:<span className="video-placeholder"><Film size={30}/><span>{p.estilo_nome}</span></span>}<span className="video-selo">{badge(p)}</span></span>
   <span className="video-card-body">
   <strong className="video-titulo" title={tituloCurto(p.ideia)}>{tituloCard(p.ideia)}</strong>
   {p.status==='aguardando_autorizacao'&&<span className="auth-waiting"><ShieldCheck size={14}/> Autorização esperando · toque para autorizar</span>}
   <span className="video-estado">{p.precisa_atencao&&<AlertTriangle size={14}/>}{esperando(p)&&<Clock3 size={14}/>}<span title={linhaEstado(p)}>{resumoEvento(linhaEstado(p),44)}</span>{p.prioridade_alta&&<span className="video-prioridade">prioridade</span>}</span>
   {p.solicitacao_atual&&['enviada','recebida','lida','em_execucao'].includes(p.solicitacao_atual.estado)&&<span className={p.solicitacao_atual.aguardando_resposta?'needs-attention':'needs-progress'}>{p.solicitacao_atual.aguardando_resposta?<AlertTriangle size={13}/>:<Clock3 size={13}/>} {p.solicitacao_atual.decisao_rotulo||'Solicitação'}: {p.solicitacao_atual.estado_rotulo.toLowerCase()} · {haQuanto(p.solicitacao_atual.tempo_decorrido_min)}</span>}
   {p.ultimo_evento&&<span className={`video-ultimo-evento evento-${p.ultimo_evento.tipo}`}><Clock3 size={13}/><span className="evento-texto"><strong>{quandoBRT(p.ultimo_evento.criado_em)} · {p.ultimo_evento.rotulo}</strong>{p.ultimo_evento.descricao&&p.ultimo_evento.descricao!==p.ultimo_evento.rotulo&&<span className="video-ultimo-descricao" title={p.ultimo_evento.descricao}>{resumoEvento(p.ultimo_evento.descricao)}</span>}</span></span>}
   <span className="video-meta">{[p.perfil_nome,p.agente_nome].filter(Boolean).join(' · ')||p.estilo_nome}</span>
   <span className="video-rodape"><span>Último sinal {quandoBRT(p.ultimo_sinal_em||p.atualizado_em)} · {haQuanto(p.tempo_parado_min)}</span>{p.status==='pronto'&&<span>bolso {fmt(p.custo_bolso)}</span>}</span>
   </span></button>
 if(carregando)return <div className="loading" aria-live="polite"><div className="skeleton wide"/><div className="skeleton-grid">{[1,2,3,4,5].map(i=><div key={i} className="skeleton card-skeleton"/>)}</div><p>{secao==='perfis'?'Carregando perfis…':secao==='usuarios'?'Carregando usuários…':secao==='configuracoes'?'Carregando configurações…':secao==='recados'?'Carregando recados…':secao==='novo'?'Carregando estilos…':'Carregando seus vídeos…'}</p></div>
 return <>
  {msg&&<div className="toast" role="status"><CheckCircle2 size={18}/>{msg}</div>}
  {erro&&<Card className="error-box"><h2>Algo não carregou</h2><p>{erro}</p><Button variant="primary" onClick={()=>carregar()}><RefreshCw size={16}/> Tentar de novo</Button></Card>}
  {secao==='visao'&&<>
    {cabecalho('Visão geral',eu?.admin?'Tudo que precisa de você, do que está andando e do que já ficou pronto.':'Seus vídeos, o que precisa de você e o próximo passo.',<Button variant="primary" onClick={()=>ir('novo')}><Plus size={16}/> Novo vídeo</Button>)}
    <div className="grid cols4">
      <Card className="stat"><div className="k">Precisa de você <Clock3 size={16}/></div><div className="v">{aguardando.length}</div><div className="d">roteiro, vozes, prévia ou autorização</div></Card>
      <Card className="stat"><div className="k">Andando agora <RefreshCw size={16}/></div><div className="v">{pedidos.filter(ativo).length}</div><div className="d">{monitor?.gerando_agora??0} agente(s) gerando em paralelo</div></Card>
      <Card className="stat"><div className="k">Prontos <CheckCircle2 size={16}/></div><div className="v">{prontos.length}</div><div className="d">{pedidos.length} vídeo(s) no total</div></Card>
      <Card className="stat"><div className="k">Perfis e agentes <Users size={16}/></div><div className="v">{perfis.length}</div><div className="d">cada perfil com agente próprio</div></Card>
    </div>
    {monitor&&<Card className={`section monitor ${monitor.precisa_atencao.length?'monitor-alert':''}`}>
      <div className="monitor-head"><h2><Activity size={19}/> Monitoramento</h2><span className="small muted">Aviso quando um vídeo fica mais de {monitor.limite_sem_sinal_min} min sem atualização</span></div>
      {monitor.precisa_atencao.length>0
        ?monitor.precisa_atencao.map(a=><p key={a.id} className="monitor-item"><AlertTriangle size={17}/><span><strong>{tituloCurto(a.ideia)}</strong> está {a.status_rotulo.toLowerCase()} sem atualização {haQuanto(a.tempo_parado_min)} (última em {quando(a.atualizado_em)}). O back end pode ter parado de olhar a fila; já foi cobrado automaticamente, uma vez por hora.</span></p>)
        :<p className="monitor-item ok"><CheckCircle2 size={17}/><span>Nenhum vídeo parado sem sinal agora.</span></p>}
      <div className="monitor-agents"><strong>Gerando agora por agente</strong>
        {(monitor.agentes_gerando||[]).length===0?<p className="small muted">Nenhum agente gerando agora. Cada estilo tem seu agente e agentes diferentes podem gerar ao mesmo tempo.</p>
        :(monitor.agentes_gerando||[]).map(a=><p key={a.agente_chave} className={`monitor-item ${a.precisa_atencao?'':'ok'}`}>{a.precisa_atencao?<AlertTriangle size={17}/>:<RefreshCw size={17}/>}<span><strong>{a.agente_nome}</strong>{a.perfil_nome?` · ${a.perfil_nome}`:''} está gerando <strong>{tituloCurto(a.ideia)}</strong> ({a.status_rotulo.toLowerCase()}, última atualização {haQuanto(a.tempo_parado_min)}).</span></p>)}
      </div>
      <div className="monitor-grid">
        <details style={{marginTop:8}}><summary style={{cursor:'pointer',fontWeight:600}}>Última leitura do back end ({monitor.sinais.length})</summary><div style={{marginTop:8}}>{monitor.sinais.length===0?<p className="small muted">Ainda sem registro. Aparece quando o agente ler a fila ou os recados.</p>
          :monitor.sinais.map(s=><p key={s.identidade+(s.agente_nome||'')+(s.perfil_id||'')} className="small muted">{nomes[s.identidade]||s.identidade}{s.agente_nome?` · ${s.agente_nome}`:''}: {quando(s.ultima_leitura_em)} ({haQuanto(s.minutos_desde)}){s.ultima_acao?` · ${s.ultima_acao}`:''}</p>)}</div></details>
        {eu?.admin&&monitor.recados_nao_lidos&&<div><strong>Recados não lidos</strong>{Object.entries(monitor.recados_nao_lidos).map(([quem,n])=><p key={quem} className="small muted">{nomes[quem]||quem}: {n}</p>)}</div>}
        {eu?.admin&&monitor.kit&&<div><strong>Kit do back end</strong><p className="small muted">Versão publicada: {monitor.kit.publicada}</p>{monitor.kit.reportadas.length===0?<p className="small muted">Back end ainda não reportou a versão. Ele reporta ao ler a fila ou ao rodar worker.py atualizar.</p>:monitor.kit.reportadas.map(r=><p key={r.identidade} className="small muted">{nomes[r.identidade]||r.identidade}: {r.versao} ({quando(r.atualizado_em)}){r.atrasado?' · atrasado, precisa rodar worker.py atualizar':' · em dia'}</p>)}</div>}
      </div>
    </Card>}
    {aguardando.length>0?<><div className="section-head"><div><h2>Esperando sua resposta</h2><p>Toque num vídeo para aprovar, pedir ajuste ou não aprovar.</p></div></div><div className="video-grid">{aguardando.slice(0,5).map(cartao)}</div></>
    :pedidos.length===0?vazio('Nenhum vídeo ainda','Crie o primeiro pedido e acompanhe cada etapa aqui, sem se perder.','Criar meu primeiro vídeo','novo')
    :<Card className="all-clear"><CheckCircle2 size={28}/><div><h2>Nada esperando você</h2><p>Quando um roteiro, prévia ou autorização precisar da sua resposta, aparece aqui.</p></div><Button onClick={()=>ir('videos')}>Ver vídeos</Button></Card>}
    {pedidos.length>0&&<><div className="section-head"><div><h2>Mais recentes</h2><p>Os últimos vídeos criados.</p></div><Button onClick={()=>ir('videos')}>Ver todos</Button></div><div className="video-grid">{pedidos.slice(0,5).map(cartao)}</div></>}
  </>}

  {secao==='videos'&&<>
    {cabecalho('Vídeos',eu?.admin?'Gerações de todos os usuários. Use busca e filtro para achar rápido.':'Só as suas gerações, com etapa e andamento em cada vídeo.',<Button variant="primary" onClick={()=>ir('novo')}><Plus size={16}/> Novo vídeo</Button>)}
    <div className="pastas-filtro" ref={pastasRef}>
      <button type="button" className="pastas-botao" aria-haspopup="true" aria-expanded={pastasAbertas} onClick={()=>setPastasAbertas(!pastasAbertas)}>
        <FolderOpen size={17}/>
        <span>{!estilosSel.length&&!perfisSel.length?`Todos os vídeos · ${pedidos.length}`:[estilosSel.length?`${estilosSel.length} estilo(s)`:null,perfisSel.length?`${perfisSel.length} perfil(is)`:null].filter(Boolean).join(' · ')}</span>
        <ChevronDown size={16}/>
      </button>
      {(estilosSel.length>0||perfisSel.length>0)&&<span className="pastas-chips">
        {estilosSel.map(id=><button key={'e'+id} type="button" className="pasta-chip" onClick={()=>aplicarPastas(estilosSel.filter(x=>x!==id),perfisSel)} aria-label={`Tirar filtro ${pastasEstilo.find(e=>e.id===id)?.nome||id}`}>{pastasEstilo.find(e=>e.id===id)?.nome||id} <X size={13}/></button>)}
        {perfisSel.map(id=><button key={'p'+id} type="button" className="pasta-chip" onClick={()=>aplicarPastas(estilosSel,perfisSel.filter(x=>x!==id))} aria-label={`Tirar filtro ${pastasPerfil.find(e=>e.id===id)?.nome||id}`}>{pastasPerfil.find(e=>e.id===id)?.nome||id} <X size={13}/></button>)}
        <button type="button" className="pasta-limpar" onClick={()=>aplicarPastas([],[])}>Limpar</button>
      </span>}
      {pastasAbertas&&<div className="pastas-painel" role="group" aria-label="Filtrar por estilo e perfil">
        <label className="pasta-opcao todos">
          <input type="checkbox" checked={!estilosSel.length&&!perfisSel.length} onChange={()=>aplicarPastas([],[])}/>
          <span className="pasta-nome"><FolderOpen size={16}/> Todos os vídeos</span>
          <b>{pedidos.length}</b>
        </label>
        <p className="pasta-grupo">Estilos</p>
        {pastasEstilo.map(e=><label key={e.id} className="pasta-opcao">
          <input type="checkbox" checked={estilosSel.includes(e.id)} onChange={()=>aplicarPastas(alternar(estilosSel,e.id),perfisSel)}/>
          <span className="pasta-nome">{e.nome}</span>
          {e.atencao>0&&<span className="pasta-atencao"><AlertTriangle size={13}/> {e.atencao} precisa atenção</span>}
          <b>{e.total}</b>
        </label>)}
        <p className="pasta-grupo">Perfis</p>
        {pastasPerfil.map(e=><label key={e.id} className="pasta-opcao">
          <input type="checkbox" checked={perfisSel.includes(e.id)} onChange={()=>aplicarPastas(estilosSel,alternar(perfisSel,e.id))}/>
          <span className="pasta-nome">{e.nome}</span>
          {e.atencao>0&&<span className="pasta-atencao"><AlertTriangle size={13}/> {e.atencao} precisa atenção</span>}
          <b>{e.total}</b>
        </label>)}
        {pedidos.length===0&&<p className="small muted pasta-vazia">Nenhuma pasta ainda. Crie um vídeo e ele aparece aqui separado por estilo e perfil.</p>}
        <div className="pastas-rodape">
          <button type="button" className="pasta-limpar" onClick={()=>aplicarPastas([],[])}>Limpar filtro</button>
          <Button size="sm" variant="primary" onClick={()=>setPastasAbertas(false)}>Pronto</Button>
        </div>
      </div>}
    </div>
    <Card className="toolbar filters">
      <label className="search"><Search size={18}/><input value={busca} onChange={e=>{setBusca(e.target.value);setPagina(1)}} placeholder="Buscar por título ou palavra (ex.: patinete, VOO)" aria-label="Buscar por título ou palavra"/></label>
      <select className="select filter" value={filtroStatus} onChange={e=>{setFiltroStatus(e.target.value);setPagina(1)}} aria-label="Filtrar por etapa">
        <option value="todos">Todas as etapas</option><option value="esperando">Precisa de mim</option><option value="andamento">Andando agora</option>
        <option value="na_fila">Na fila</option><option value="aguardando_roteiro">Aguardando roteiro</option><option value="aguardando_vozes">Aguardando vozes</option><option value="aguardando_autorizacao">Aguardando autorização</option>
        <option value="gerando">Gerando</option><option value="aguardando_previa">Aguardando prévia</option><option value="renderizando_final">Renderizando final</option>
        <option value="pronto">Prontos</option><option value="erro">Com erro</option><option value="cancelado">Cancelados</option>
      </select>
      <select className="select filter" value={filtroAtencao} onChange={e=>setFiltroAtencao(e.target.value)} aria-label="Filtrar por precisa de atenção">
        <option value="todos">Atenção: todos</option><option value="atencao">Só precisa de atenção</option><option value="ok">Sem alerta de atenção</option>
      </select>
      <select className="select filter" value={filtroPrioridade} onChange={e=>setFiltroPrioridade(e.target.value)} aria-label="Filtrar por prioridade">
        <option value="todas">Prioridade: todas</option><option value="alta">Só prioridade alta</option><option value="normal">Prioridade normal</option>
      </select>
      <select className="select filter" value={filtroData} onChange={e=>setFiltroData(e.target.value)} aria-label="Filtrar por data de criação">
        <option value="todas">Data: todas</option><option value="hoje">Últimas 24 horas</option><option value="7dias">Últimos 7 dias</option><option value="30dias">Últimos 30 dias</option>
      </select>
      {eu?.admin&&<select className="select filter" value={donoFiltro} onChange={e=>{setDonoFiltro(e.target.value);setPagina(1);carregar(e.target.value)}} aria-label="Filtrar por usuário">
        <option value="">Todos os usuários</option>{usuarios.map(u=><option key={u.login} value={u.login}>{u.nome} ({u.login}) · {u.pedidos??0}</option>)}
      </select>}
      <span className="live-indicator" aria-live="polite"><span className="live-dot"/>Atualiza sozinho{atualizadoAs?` · atualizado há ${Math.max(0,Math.round((agoraTick-atualizadoAs.getTime())/1000))}s`:''}</span>
      {filtrosAtivos>0&&<Button onClick={limparFiltros}><X size={16}/> Limpar filtros ({filtrosAtivos})</Button>}
      <Button onClick={()=>carregar()}><RefreshCw size={16}/> Atualizar agora</Button>
    </Card>
    {detalheAberto&&!selecionado&&<Card className="empty"><Inbox size={34}/><h2>Vídeo não encontrado</h2><p>Este link não é de um vídeo seu ou ele não existe mais.</p><Button variant="primary" onClick={voltarGrade}>Ver meus vídeos</Button></Card>}
    {detalheAberto&&selecionado&&<Card className="section detail">
      <div className="detail-top"><button className="back" onClick={voltarGrade}><ArrowLeft size={17}/> Voltar para a grade</button><Button size="sm" onClick={async()=>{try{await navigator.clipboard.writeText(location.href);setMsg('Link deste vídeo copiado. Colar abre direto aqui.')}catch{setMsg('Não consegui copiar. O link é o endereço desta página.')}}}><Copy size={15}/> Copiar link do vídeo</Button></div>
      <div className="detail-grid"><div>
        <h2 className="detail-title">{separarIdeia(selecionado.ideia,selecionado.roteiro).titulo}</h2>
        {separarIdeia(selecionado.ideia,selecionado.roteiro).partes.length>0&&<section className="idea-box" aria-label="Ideia do vídeo"><h3>Ideia do vídeo</h3>{separarIdeia(selecionado.ideia,selecionado.roteiro).partes.map(parte=><p key={parte.rotulo}><strong>{parte.rotulo}:</strong> {parte.texto}</p>)}</section>}
        <div className="detail-meta">{badge(selecionado)}<button className="path-link" onClick={()=>abrirPastaEstilo(selecionado.estilo)}><Folder size={14}/> {selecionado.estilo_nome}</button>{selecionado.perfil_nome&&<button className="path-link" onClick={()=>aplicarPastas([selecionado.estilo],[selecionado.perfil_id||SEM_PERFIL])}>{selecionado.perfil_nome}</button>}{selecionado.agente_nome&&<span>{selecionado.agente_nome}</span>}<span>usuário {selecionado.usuario_id||'admin'}</span></div>
        <ol className="steps">{etapas.map((e,i)=><li key={e} className={(selecionado.etapas_concluidas||[]).includes(i)?'done':i===etapaAtual(selecionado)?'current':''}><span>{(selecionado.etapas_concluidas||[]).includes(i)?'✓':i+1}</span>{e}</li>)}</ol>
        <p className="status-message">{mensagemBanner(selecionado)}</p>{selecionado.proximo_passo&&<p className="small muted"><strong>Etapa atual: {selecionado.etapa_nome||etapas[etapaAtual(selecionado)]}.</strong> {selecionado.proximo_passo} A tela atualiza sozinha a cada 5s.</p>}
        {(selecionado.linha_do_tempo||[]).length>0&&<section className="timeline-box" aria-label="Atualizações do pedido">
          <div className="timeline-head"><h3>Atualizações</h3><span className="small muted">Último sinal {quandoBRT(selecionado.ultimo_sinal_em||selecionado.atualizado_em)} · {haQuanto(selecionado.tempo_parado_min)}</span></div>
          <ol className="timeline" key={selecionado.id} ref={timelineRef}>{[...(selecionado.linha_do_tempo||[])].reverse().map(e=><li key={e.id} className={`evento-${e.tipo}`}><span className="timeline-dot"/><div><strong>{quandoBRT(e.criado_em)} · {e.rotulo}</strong>{e.descricao&&e.descricao!==e.rotulo&&<p>{resumoEvento(e.descricao,100000)}</p>}</div></li>)}</ol>
        </section>}
        {(selecionado.solicitacoes||[]).length>0&&<div className={`request-box ${selecionado.solicitacao_atual?.aguardando_resposta?'request-alert':''} ${selecionado.solicitacao_atual?.estado==='falhou'?'request-failed':''}`}>
          <div className="request-head"><h3>{selecionado.solicitacao_atual?.decisao_rotulo||'Sua solicitação'}{selecionado.solicitacao_atual?.etapa_rotulo?` · ${selecionado.solicitacao_atual.etapa_rotulo}`:''}</h3><span className={`badge ${selecionado.solicitacao_atual?.estado==='concluida'?'ok':selecionado.solicitacao_atual?.estado==='falhou'||selecionado.solicitacao_atual?.aguardando_resposta?'err':'warn'}`}><span className="dot"/>{selecionado.solicitacao_atual?.estado_rotulo}</span></div>
          {selecionado.solicitacao_atual?.texto&&<p className="request-text">“{selecionado.solicitacao_atual.texto}”</p>}
          <p className="small muted">Enviada em {selecionado.solicitacao_atual?quando(selecionado.solicitacao_atual.criado_em):''} · {haQuanto(selecionado.solicitacao_atual?.tempo_decorrido_min)} · tela atualiza sozinha{atualizadoAs?`, última há ${Math.max(0,Math.round((agoraTick-atualizadoAs.getTime())/1000))}s`:''}</p>
          <ol className="request-timeline">{selecionado.solicitacao_atual?.linha_do_tempo.map((e,i)=><li key={e.estado+i} className={e.em?'done':selecionado.solicitacao_atual?.aguardando_resposta&&i===3?'alert':'pending'}><span>{e.em?'✓':i+1}</span><div><strong>{e.rotulo}</strong><small>{e.em?quando(e.em):e.estado==='em_execucao'&&selecionado.solicitacao_atual?.aguardando_resposta?'ainda não começou':'aguardando'}</small></div></li>)}</ol>
          {selecionado.solicitacao_atual?.estado==='falhou'&&<p className="request-next"><strong>Falhou:</strong> {selecionado.solicitacao_atual.motivo||'sem motivo registrado.'} {selecionado.solicitacao_atual.proxima_acao}</p>}
          {selecionado.solicitacao_atual?.estado!=='falhou'&&<p className="request-next">{selecionado.solicitacao_atual?.proxima_acao}</p>}
          {(selecionado.solicitacoes||[]).length>1&&<details className="request-history"><summary>Solicitações anteriores ({(selecionado.solicitacoes||[]).length-1})</summary>{(selecionado.solicitacoes||[]).slice(1).map(sol=><p key={sol.id} className="small muted">{quando(sol.criado_em)} · {sol.decisao_rotulo}{sol.etapa_rotulo?` · ${sol.etapa_rotulo}`:''} · {sol.estado_rotulo}{sol.texto?` · “${sol.texto}”`:''}</p>)}</details>}
        </div>}

        {selecionado.status==='na_fila'&&<div className="queue-box"><strong>{selecionado.posicao_agente_rotulo||selecionado.posicao_rotulo||'Na fila'}</strong>{selecionado.posicao_rotulo&&<span className="small muted">{selecionado.posicao_rotulo} na ordem geral</span>}{selecionado.prioridade_rotulo&&<span className="badge gold"><span className="dot"/>{selecionado.prioridade_rotulo}</span>}<span className="small muted">Ajuste e aprovação voltam na frente na fila deste agente. Agentes de outros estilos podem gerar em paralelo e quem já está gerando não é interrompido.</span>{eu?.admin&&<span className="queue-actions"><Button onClick={()=>mudarPrioridade(selecionado.id,'subir')}>Subir prioridade</Button><Button variant="ghost" onClick={()=>mudarPrioridade(selecionado.id,'descer')}>Descer prioridade</Button></span>}</div>}
        <p className="small muted">Última atualização {quandoBRT(selecionado.atualizado_em)} · {haQuanto(selecionado.tempo_parado_min)} nesta etapa</p>
        {selecionado.precisa_atencao&&<div className="notice attention-box"><AlertTriangle size={19}/><span><strong>Precisa de atenção.</strong> {selecionado.atencao_motivo} O pedido continua aqui, sem apagar nem duplicar, e o back end já foi cobrado automaticamente.</span></div>}
        {selecionado.status==='aguardando_vozes'&&<div className="approval vozes-box">
          <h3>Escolher vozes ElevenLabs</h3>
          <p className="small muted">A skill montou o roteiro e parou antes de gerar o áudio. Escolha uma voz brasileira de My Voices para cada papel, confira o custo e confirme. Confirmando, as vozes congelam neste pedido e ele volta para o agente gerar.</p>
          {vozesAviso&&<p className="help">{vozesAviso}</p>}
          {(selecionado.voz?.papeis_detectados||[]).map(d=>{const chave=selecionado.id+':'+d.papel;const atual=escolhasVoz[chave]||(d.tipo==='narrador'?selecionado.voz?.sugestao_voz_id||'':'');const custo=(d.caracteres||0)*0.00008;return <div key={d.papel} className="form-grid" style={{marginTop:10}}>
            <Field label={`${d.papel} · ${d.falas||0} fala(s) · ${d.caracteres||0} caracteres · US$ ${custo.toFixed(4).replace('.',',')}`}><select className="select" value={atual} onChange={e=>setEscolhasVoz(el=>({...el,[chave]:e.target.value}))}><option value="">Escolha uma voz brasileira</option>{vozesLista.map(v=><option key={v.id} value={v.id}>{v.nome}{v.idioma?` · ${v.idioma}`:''}</option>)}</select></Field>
            {vozesLista.find(v=>v.id===atual)?.preview_url&&<audio controls preload="none" src={vozesLista.find(v=>v.id===atual)?.preview_url} style={{width:'100%'}}/>}
          </div>})}
          <div className="kpi-bar" style={{marginTop:10}}><span className="badge">Custo estimado total: US$ {(selecionado.voz?.estimativa?.custo_usd||0).toFixed(4).replace('.',',')}</span><span className="badge">Teto: US$ {(selecionado.voz?.teto_usd??1).toFixed(2).replace('.',',')} por vídeo</span>{(selecionado.voz?.estimativa?.custo_usd||0)>(selecionado.voz?.teto_usd??1)&&<span className="badge err">Acima do teto, não confirma</span>}</div>
          <label className="help" style={{display:'block',marginTop:8}}><input type="checkbox" checked={fallbackConfirmar} onChange={e=>setFallbackConfirmar(e.target.checked)}/> Se a ElevenLabs falhar, pode usar Piper declarando no status</label>
          <div className="approval-actions"><Button variant="primary" disabled={!!enviandoResposta} onClick={()=>confirmarVozes(selecionado)}>{enviandoResposta==='vozes'?'Confirmando…':'Confirmar vozes e gerar'}</Button></div>
        </div>}
        {esperando(selecionado)&&selecionado.status!=='aguardando_vozes'&&<div className={`approval ${selecionado.status==='aguardando_autorizacao'?'approval-auth':''}`}>
          <h3>{selecionado.status==='aguardando_autorizacao'?'Autorização necessária':selecionado.status==='aguardando_roteiro'?'Roteiro aguardando sua resposta':'Prévia aguardando sua resposta'}</h3>
          <p className="approval-text">{selecionado.autorizacao_pergunta||selecionado.espera_texto||selecionado.roteiro||selecionado.mensagem}</p>
          {selecionado.status==='aguardando_autorizacao'?<>
          <p className="small muted">Um clique só: sua decisão fica registrada com data e usuário, o pedido volta para a fila e o agente recebe o recado “eu autorizo”. Sem resposta, fica parado, sem gasto e sem travar a fila.</p>
          <p className="auth-limit">Limite honesto: se a conta do back end exigir autorização direta no chat onde o agente roda, a pergunta acima nomeia isso. Este botão registra sua decisão no painel, sem fingir que destravou lá.</p>
          <div className="approval-actions auth-actions"><button type="button" className="btn primary btn-autorizo" disabled={!!enviandoResposta} onClick={()=>responder(selecionado.id,'aprovar')}><ShieldCheck size={22}/>{enviandoResposta==='aprovar'?'Enviando…':'Eu autorizo'}</button><Button variant="ghost" className="btn ghost btn-nao-autorizo" disabled={!!enviandoResposta} onClick={()=>responder(selecionado.id,'nao_aprovar')}>{enviandoResposta==='nao_aprovar'?'Enviando…':'Não autorizo'}</Button></div>
          </>:<>
          <p className="small muted">Sem resposta, fica parado, sem gasto e sem travar a fila. Sua resposta fica registrada e avisa o agente.</p>
          <Field label="Se for pedir ajuste, escreva o que mudar"><textarea className="textarea" rows={3} value={ajuste} onChange={e=>setAjuste(e.target.value)} placeholder="Ex.: deixar o final mais engraçado"/></Field>
          <div className="approval-actions"><Button variant="primary" disabled={!!enviandoResposta} onClick={()=>responder(selecionado.id,'aprovar')}>{enviandoResposta==='aprovar'?'Registrando…':'Aprovar e continuar'}</Button><Button disabled={!!enviandoResposta} onClick={()=>responder(selecionado.id,'pedir_ajuste')}>{enviandoResposta==='pedir_ajuste'?'Enviando ajuste…':'Pedir ajuste'}</Button><Button variant="ghost" disabled={!!enviandoResposta} onClick={()=>responder(selecionado.id,'nao_aprovar')}>Não aprovar</Button></div>
          </>}
        </div>}
        
        {(selecionado.previa_url||selecionado.arquivo_url)&&<div className="approval ajuste-video">
          <h3>{selecionado.ajuste_video?.pendente?'Ajuste enviado neste vídeo':'Pedir ajuste neste vídeo'}</h3>
          <p className="small muted">O ajuste vale só para este vídeo. Não muda a skill nem os próximos vídeos. A nova versão passa pelo QA antes de subir e nada é publicado sem você ouvir.</p>
          {selecionado.ajuste_video?.pendente?<>
            <p className="request-text">“{selecionado.ajuste_video.texto}”</p>
            <p className="small muted"><strong>Enviado em {selecionado.ajuste_video.pedido_em?quandoBRT(selecionado.ajuste_video.pedido_em):'agora'}</strong>{selecionado.ajuste_video.estado_rotulo?` · ${selecionado.ajuste_video.estado_rotulo}`:''}. A caixa reabre quando a nova versão subir para sua revisão. Não precisa enviar de novo.</p>
          </>:esperando(selecionado)?<p className="small muted">A nova versão está aguardando sua revisão acima. Para pedir outro ajuste, escreva na caixa de resposta e toque em <strong>Pedir ajuste</strong>.</p>
          :['gerando','conferindo','renderizando_final'].includes(selecionado.status)
            ?<p className="small muted">O agente está gerando agora. Quando esta etapa terminar, o ajuste libera aqui.</p>
            :<><Field label="O que ajustar neste vídeo"><textarea className="textarea" rows={3} maxLength={2000} value={ajusteVideo} onChange={e=>setAjusteVideo(e.target.value)} placeholder="Ex.: a porta abre rápido demais no final, deixar a última cena mais lenta"/></Field>
          <div className="approval-actions"><Button variant="primary" disabled={!!enviandoResposta||!ajusteVideo.trim()} onClick={()=>pedirAjusteVideo(selecionado.id)}>{enviandoResposta==='ajuste_video'?'Enviando ajuste…':'Enviar ajuste deste vídeo'}</Button></div></>}
          {(selecionado.ajuste_video?.historico||[]).length>(selecionado.ajuste_video?.pendente?1:0)&&<details className="request-history"><summary>Ajustes anteriores neste vídeo ({(selecionado.ajuste_video?.historico||[]).length-(selecionado.ajuste_video?.pendente?1:0)})</summary>{(selecionado.ajuste_video?.historico||[]).slice(selecionado.ajuste_video?.pendente?1:0).map((a,i)=><p key={a.pedido_em+i} className="small muted">{a.pedido_em?quandoBRT(a.pedido_em):''} · {a.estado_rotulo||a.estado} · “{a.texto}”</p>)}</details>}
        </div>}
        {selecionado.resposta_etapa&&<p className="small muted">Última resposta: {selecionado.resposta_etapa} por {selecionado.resposta_por}{selecionado.resposta_texto?` · ${selecionado.resposta_texto}`:''}</p>}
        {selecionado.extras&&Object.keys(selecionado.extras).length>0&&<details className="details-more"><summary>Dados do pedido</summary><dl className="details-list">{Object.entries(selecionado.extras).filter(([,v])=>v!==''&&v!=null).map(([k,v])=><div key={k}><dt>{rotulos[k]||k.replaceAll('_',' ')}</dt><dd>{String(v)}</dd></div>)}</dl></details>}
        <div className="kpi-bar">
          {selecionado.status==='pronto'&&<><span className="badge">IA/API {fmt(selecionado.custo_ia)}</span><span className="badge">GPU {fmt(selecionado.custo_gpu)} crédito</span><span className="badge ok">Bolso {fmt(selecionado.custo_bolso)}</span></>}
          {selecionado.arquivo_url&&<a className="btn primary" href={selecionado.arquivo_url+'?baixar=1'}><Download size={16}/> Baixar MP4</a>}
          {['na_fila','aguardando_roteiro','aguardando_vozes','aguardando_previa','aguardando_autorizacao'].includes(selecionado.status)&&<Button variant="ghost" onClick={async()=>{if(confirm('Cancelar este pedido?')){await api(`/api/pedidos/${selecionado.id}/cancelar`,{method:'POST',body:new FormData()});setMsg('Pedido cancelado.');carregar()}}}><Trash2 size={15}/> Cancelar pedido</Button>}
        </div>
      </div><div className="detail-media">
        {(selecionado.previa_url||selecionado.arquivo_url)
          ?<><p className="media-label">{selecionado.previa_url&&!selecionado.arquivo_url?'Prévia 720p':'Vídeo'}</p><video controls preload="metadata" src={selecionado.previa_url||selecionado.arquivo_url||undefined}/></>
          :selecionado.capa_url?<img src={selecionado.capa_url} alt="Capa do vídeo"/>
          :<div className="media-empty"><Film size={38}/><strong>Ainda não há vídeo para assistir</strong><span>Ele aparece aqui quando a prévia ou o final ficar pronto.</span></div>}
        {selecionado.folha_url&&<><p className="media-label">Folha de frames</p><img src={selecionado.folha_url} alt="Folha de frames do vídeo"/></>}
      </div></div>
    </Card>}
    {filtrados.length===0?(pedidos.length===0?vazio('Nenhum vídeo ainda','Crie o primeiro pedido e acompanhe cada etapa aqui.','Criar meu primeiro vídeo','novo')
      :<Card className="empty"><Search size={32}/><h2>Nada encontrado</h2><p>Nenhum vídeo bate com essa combinação de pasta e filtros.</p><Button variant="primary" onClick={limparFiltros}>Limpar filtros</Button></Card>)
    :<><p className="result-count" aria-live="polite"><strong>{filtrados.length}</strong> de {pedidos.length} vídeo(s){(estilosSel.length||perfisSel.length)?` · ${[...estilosSel.map(id=>pastasEstilo.find(e=>e.id===id)?.nome||id),...perfisSel.map(id=>pastasPerfil.find(e=>e.id===id)?.nome||id)].join(', ')}`:''}{filtrosAtivos?` · ${filtrosAtivos} filtro(s) ativo(s)`:''}</p>
    {grupos.map(g=><section key={g.estilo+g.perfil} className="folder-group"><h2><Folder size={18}/> {g.estilo} <ChevronRight size={15}/> {g.perfil} <span>{g.itens.length} vídeo(s)</span></h2><div className="video-grid">{g.itens.map(cartao)}</div></section>)}</>}
  </>}
  {secao==='novo'&&<>
    {cabecalho('Novo vídeo','Primeiro o estilo, que é obrigatório. Depois a ideia. Perfil é opcional.')}
    <div className="guided"><span className="current">1. Estilo (obrigatório)</span><span>2. Ideia</span><span>3. Vozes</span><span>4. Aprovar</span><span>5. Baixar final</span></div>
    <div className="tutorial-linha">
      <p className="help">Estilo é obrigatório. Sem perfil = vídeo novo, sem referência anterior.</p>
      <button type="button" className="tutorial-botao" aria-expanded={tutorialAberto} aria-controls="tutorial-novo-video" onClick={()=>setTutorialAberto(!tutorialAberto)}>
        {tutorialAberto?'Fechar tutorial':'Tutorial: como funciona'}
      </button>
    </div>
    {tutorialAberto&&<Card className="section tutorial" aria-label="Como funciona">
      <div id="tutorial-novo-video">
      <h2>Como funciona</h2>
      <ol className="tutorial-passos">
        <li><strong>Escolha o estilo (obrigatório).</strong> O agente segue a skill do jeito dela, sem adaptar ao nosso padrão.</li>
        <li><strong>Conte a ideia ou tema</strong> em uma frase. Duração, formato e roteiro são opcionais: vazio, a skill decide.</li>
        <li><strong>Vozes são opcionais:</strong> sem escolha vale a voz padrão da skill. Com roteiro pronto, analise e escolha a voz de cada papel aqui. Sem roteiro e com ElevenLabs, a skill monta o roteiro, para em <strong>aguardando vozes</strong> e você escolhe uma voz brasileira por papel no detalhe do vídeo antes de gerar o áudio.</li>
        <li><strong>Aprove o roteiro e a prévia</strong> quando aparecerem aqui. No detalhe também dá para pedir ajuste só naquele vídeo, sem mudar a skill.</li>
        <li><strong>Baixe o final</strong> pronto para postar. Ao pedir, o formulário zera inteiro para o próximo.</li>
      </ol>
      <div className="tutorial-perfil">
        <p><strong>Sem perfil:</strong> vídeo novo, sem referência de vídeo anterior. Ele segue só a skill do estilo escolhido, do zero.</p>
        <p><strong>Com perfil:</strong> o pedido vai para o agente daquele perfil. Perfil é só roteamento: nada repete de vídeo anterior sem você marcar.</p>
      </div>
      </div>
    </Card>}
    <Card className="section form-card">
      <form onSubmit={enviar}>
        <div className="form-grid">
          <Field label="1. Estilo do vídeo * obrigatório"><select className="select" name="estilo" required aria-required="true" value={estilo} onChange={e=>escolherEstilo(e.target.value)}>
            <option value="" disabled>Escolha o estilo</option>
            {estilos.map(e=><option key={e.id} value={e.id}>{e.nome}</option>)}
          </select></Field>
          <Field label="2. Perfil da conta ou canal (opcional)"><select className="select" name="perfil_id" value={perfilId} onChange={e=>escolherPerfil(e.target.value)}>
            <option value="">Sem perfil: vídeo novo, sem referência anterior</option>
            {perfis.filter(pf=>pf.estilo_ativo!==false).map(pf=><option key={pf.id} value={pf.id}>{pf.nome} · {pf.estilo_nome} · {pf.agente_nome}</option>)}
          </select></Field>
        </div>
        <LinhaEstilosInfo estilos={estilosInfo} selecionado={estilo} aoEscolher={escolherEstilo}/>
        <p className="help">{perfilSel?`Com perfil: vai para ${perfilSel.agente_nome}, agente do perfil ${perfilSel.nome}. Nada repete sem você marcar.`:'Sem perfil: vídeo novo, sem referência de vídeo anterior, seguindo só a skill do estilo escolhido.'}{estiloSel?.descricao?` ${estiloSel.descricao}`:''}</p>
        <Field label="Ideia ou tema do vídeo * obrigatório"><textarea className="textarea" name="ideia" rows={3} maxLength={500} required value={ideia} onChange={e=>setIdeia(e.target.value)} placeholder="Conte a ideia ou tema em uma frase. Só isso é obrigatório, a skill faz o resto do jeito dela."/></Field>
        <Field label="Roteiro pronto (opcional, vazio a skill monta)"><textarea className="textarea" name="roteiro" rows={6} maxLength={20000} value={roteiro} onChange={e=>setRoteiro(e.target.value)} placeholder="Só cole se já tiver roteiro pronto. Vazio, a skill monta a partir da ideia."/></Field>
        {estiloSel?.campos?.length?<>
          <div className="form-grid" key={estiloSel.id}>{estiloSel.campos.filter(c=>c.nome==='duracao_alvo_s'||c.nome==='formato').map(c=><Field key={c.nome} label={c.nome==='duracao_alvo_s'?'Duração (opcional, vazio a skill decide)':c.rotulo}>
            {c.tipo==='selecao'?<select className="select" name={c.nome} defaultValue=""><option value="">A skill decide</option>{(c.opcoes||[]).map(o=><option key={o} value={o}>{o}</option>)}</select>
            :<input className="input" name={c.nome} type="number" min={c.minimo} max={c.maximo} placeholder="A skill decide"/>}
          </Field>)}</div>
        </>:null}
        <div className="notice" style={{display:'block'}}><b>Vozes do vídeo</b><p className="help">Sem escolha, vale a voz padrão da skill. Com roteiro pronto, analise e escolha ElevenLabs com voz brasileira para cada papel. <strong>Sem roteiro:</strong> escolha ElevenLabs e peça o vídeo; a skill monta o roteiro do jeito dela, para em aguardando vozes e você escolhe a voz de cada papel no detalhe, antes de gerar o áudio. ElevenLabs cobra por caractere, teto de US$ 1 por vídeo. A mesma voz pode ser reaproveitada.</p>
        {!roteiro.trim()&&papeisVoz.some(x=>x.voz_provedor==='elevenlabs')&&<p className="help"><strong>Fluxo em duas etapas:</strong> os papéis ainda não existem, porque o roteiro é da skill. A voz escolhida aqui é só sugestão do narrador; a escolha de cada papel acontece depois, no detalhe do vídeo.</p>}
        <Button type="button" size="sm" onClick={e=>analisarVozes((e.currentTarget as HTMLElement).closest('form') as HTMLFormElement)}>Analisar vozes do roteiro</Button>
        {vozesAviso&&<p className="help">{vozesAviso}</p>}<p className="help">Só aparecem aqui as vozes que estão na biblioteca da conta do ElevenLabs, em My Voices. Para usar uma voz nova, adicione ela lá primeiro, na conta do ElevenLabs; depois ela aparece nesta lista do painel.</p>{vozesLista.length<=1&&<p className="help"><b>Lista vazia ou curta?</b> Confira se as vozes foram adicionadas em My Voices na conta do ElevenLabs e se a chave inteira está salva em Configurações.</p>}
        {papeisVoz.map((x,i)=><div key={i} className="form-grid" style={{marginTop:10}}>
          <Field label={`Papel${x.falas?` · ${x.falas} fala(s) · ${x.caracteres||0} caracteres`:''}`}><input className="input" value={x.papel} onChange={e=>setPapeisVoz(el=>el.map((y,j)=>j===i?{...y,papel:e.target.value}:y))}/></Field>
          <Field label="Provedor"><select className="select" value={x.voz_provedor} onChange={e=>setPapeisVoz(el=>el.map((y,j)=>j===i?{...y,voz_provedor:e.target.value}:y))}><option value="">A skill decide (voz padrão dela)</option><option value="elevenlabs">ElevenLabs</option><option value="piper">Piper local gratuito</option></select></Field>
          {x.voz_provedor==='elevenlabs'&&<Field label={roteiro.trim()?'Voz ElevenLabs':'Voz ElevenLabs (sugestão do narrador, opcional)'}><select className="select" value={x.voz_id} onChange={e=>{const v=vozesLista.find(v=>v.id===e.target.value);setPapeisVoz(el=>el.map((y,j)=>j===i?{...y,voz_id:e.target.value,voz_nome:v?.nome||''}:y))}}><option value="">{roteiro.trim()?'Escolha uma voz':'Escolher depois, por papel'}</option>{vozesLista.map(v=><option key={v.id} value={v.id}>{v.nome}{v.idioma?` · ${v.idioma}`:''}</option>)}</select></Field>}
          {x.voz_provedor==='elevenlabs'&&vozesLista.find(v=>v.id===x.voz_id)?.preview_url&&<audio controls preload="none" src={vozesLista.find(v=>v.id===x.voz_id)?.preview_url} style={{width:'100%'}}/>}
        </div>)}
        <div className="kpi-bar" style={{marginTop:10}}><Button type="button" size="sm" onClick={()=>setPapeisVoz(el=>[...el,{papel:'Personagem '+(el.length),tipo:'personagem',falas:0,caracteres:0,voz_provedor:'',voz_id:'',voz_nome:''}])}>Adicionar papel</Button>
        <span className="badge">Custo estimado ElevenLabs: US$ {custoVozes.toFixed(4).replace('.',',')}</span>{custoVozes>1&&<span className="badge err">Acima do teto de US$ 1 por vídeo</span>}</div>
        <label className="help" style={{display:'block',marginTop:8}}><input type="checkbox" checked={vozFallback} onChange={e=>setVozFallback(e.target.checked)}/> Se a ElevenLabs falhar, pode usar Piper declarando no status</label>
        <input type="hidden" name="voz_papeis" value={JSON.stringify(papeisVoz.map(x=>({...x,voz_fallback_piper:vozFallback?'sim':''})))}/>
        <input type="hidden" name="voz_provedor" value={papeisVoz[0]?.voz_provedor||''}/><input type="hidden" name="voz_id" value={papeisVoz[0]?.voz_id||''}/><input type="hidden" name="voz_nome" value={papeisVoz[0]?.voz_nome||''}/><input type="hidden" name="voz_fallback_piper" value={vozFallback?'1':''}/>
        </div>
        <Field label="Render"><select className="select" name="usar_gpu" defaultValue=""><option value="">Sem GPU (local, custo zero)</option><option value="com">Com GPU (mais rápido, custo controlado)</option></select></Field>
        {!estilo&&<p className="help">Escolha o estilo para liberar o botão.</p>}
        {estilo&&!ideia.trim()&&<p className="help">Conte a ideia para liberar o botão.</p>}
        <Button variant="primary" type="submit" className="main-action" disabled={!estilo||!ideia.trim()}><Sparkles size={17}/> Pedir vídeo</Button>
      </form>
    </Card>
  </>}

  {secao==='perfis'&&<>
    {cabecalho('Perfis e agentes','Cada usuário tem estilo próprio e cada perfil tem um agente dedicado, sem misturar contas.',<Button variant="primary" onClick={()=>document.getElementById('novo-perfil')?.scrollIntoView({behavior:'smooth'})}><Plus size={16}/> Novo perfil</Button>)}
    {perfis.length===0?vazio('Nenhum perfil ainda','Crie um perfil para rotear pedidos de uma conta para o agente da skill.','Criar perfil','perfis')
    :<div className="profile-grid">{perfis.map(pf=><Card key={pf.id} className="section profile-card">
      <div className="profile-icon"><UserRound size={22}/></div><h2>{pf.nome}</h2>
      <p className="hint profile-style-row"><span>{pf.estilo_nome}{pf.estilo_ativo===false?' · estilo pausado':''}</span><BotaoInfoEstilo estilo={infoEstilo(pf.estilo)}/></p>
      <dl className="details-list"><div><dt>Usuário</dt><dd>{pf.usuario_id}</dd></div><div><dt>Agente</dt><dd>{pf.agente_nome}</dd></div>{pf.padrao&&<div><dt>Uso</dt><dd>Perfil padrão</dd></div>}</dl>
      <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
        <Button onClick={()=>{escolherPerfil(pf.id);ir('novo')}}>Criar vídeo neste perfil</Button>
        <Button variant="ghost" onClick={async()=>{const n=prompt('Novo nome do perfil:',pf.nome);if(!n||!n.trim()||n.trim()===pf.nome)return;try{const fd=new FormData();fd.append('perfil_id',pf.id);fd.append('nome',n.trim());const r=await fetch('/api/perfis/renomear',{method:'POST',body:fd,credentials:'include'});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.erro||'Erro ao renomear perfil');setMsg('Perfil renomeado.');carregar()}catch(x:any){setErro(x.message||'Erro ao renomear perfil')}}}>Renomear</Button>
      </div>
    </Card>)}</div>}
    <Card className="section form-card" ><div id="novo-perfil"><h2>Novo perfil com agente próprio</h2><p className="hint">Perfil é só roteamento: nome, estilo e agente dedicado. Sem perfil, o vídeo é novo e sem referência anterior. Quem decide o resto é a skill do jeito dela.</p></div>
      <form onSubmit={criarPerfil}>
        {eu?.admin&&<Field label="Usuário dono do perfil"><select className="select" name="usuario_id" defaultValue={eu.login}>
          {usuarios.map(u=><option key={u.login} value={u.login}>{u.nome} ({u.login}){u.admin?' · admin':''}</option>)}
        </select></Field>}
        <div className="form-grid">
          <Field label="Nome do perfil"><input className="input" name="nome" maxLength={120} required placeholder="Roblox conta 2"/></Field>
          <Field label="Nome do agente deste perfil"><input className="input" name="agente_nome" maxLength={120} placeholder="Agente Roblox conta 2"/></Field>
          <Field label="Estilo"><select className="select" name="estilo" key={estilos.length} required defaultValue=""><option value="" disabled>Escolha o estilo</option>{estilos.map(e=><option key={e.id} value={e.id}>{e.nome}</option>)}</select></Field>
        </div>
        <LinhaEstilosInfo estilos={estilosInfo}/>
        <Button variant="primary" type="submit" className="main-action"><Plus size={16}/> Criar perfil e agente</Button>
      </form>
    </Card>
  </>}
  {secao==='usuarios'&&<>
    {cabecalho('Usuários','Admin gerencia todo mundo. Cada usuário vê só as gerações dele; admin vê todas.')}
    {!eu?.admin?<Card className="empty"><ShieldCheck size={32}/><h2>Só para admin</h2><p>Esta tela é de administração. Suas gerações ficam na aba Vídeos.</p><Button variant="primary" onClick={()=>ir('videos')}>Ver meus vídeos</Button></Card>
    :<div className="users-layout">
      <Card className="section form-card"><h2>Criar usuário</h2><p className="hint">A senha inicial é definida aqui e não passa por chat.</p>
        <form onSubmit={criarUsuario}>
          <Field label="Nome"><input className="input" name="nome" maxLength={120} required/></Field>
          <Field label="Login"><input className="input" name="login" maxLength={40} required autoComplete="off"/></Field>
          <Field label="Senha inicial"><input className="input" name="senha" type="password" required autoComplete="new-password"/></Field>
          <Field label="Admin também?"><select className="select" name="admin" defaultValue="0"><option value="0">Não, usuário comum</option><option value="1">Sim, admin</option></select></Field>
          <Button variant="primary" type="submit" className="main-action"><Plus size={16}/> Criar usuário</Button>
        </form>
        {logAdmin.length>0&&<><h3 className="subhead">Registro de administração</h3><ul className="log-list">{logAdmin.slice(0,10).map(l=><li key={l.id}>{new Date(l.criado_em).toLocaleString('pt-BR')} · {l.quem} · {l.acao} · {l.alvo}{l.detalhe?` · ${l.detalhe}`:''}</li>)}</ul></>}
      </Card>
      <div className="user-list">{usuarios.map(u=><Card key={u.login} className="section user-card">
        <div className="user-head"><span className="profile-icon"><UserRound size={21}/></span><div><h2>{u.nome}</h2><p className="hint">login {u.login}{u.admin?' · admin':''}{u.ativo?' · ativo':' · desativado'}{u.principal?' · principal':''}</p></div>
        <span className={`badge ${u.ativo?'ok':'err'}`}><span className="dot"/>{u.ativo?'Ativo':'Desativado'}</span></div>
        <p className="small muted">{u.perfis??0} perfil(is) · {u.pedidos??0} pedido(s)</p>
        <Button onClick={()=>{setDonoFiltro(u.login);setPagina(1);carregar(u.login);ir('videos')}}>Ver gerações</Button>
        {!u.principal&&<details className="manage"><summary>Gerenciar usuário</summary>
          <form onSubmit={e=>gerenciarUsuario(u.login,'editar',e)}>
            <Field label="Nome"><input className="input" name="nome" maxLength={120} defaultValue={u.nome} required/></Field>
            <Field label="Admin também?"><select className="select" name="admin" defaultValue={u.admin?'1':'0'}><option value="0">Não, usuário comum</option><option value="1">Sim, admin</option></select></Field>
            <Button type="submit">Salvar alterações</Button>
          </form>
          <div className="manage-actions"><Button onClick={()=>gerenciarUsuario(u.login,'ativo',undefined,{ativo:u.ativo?'0':'1'})}>{u.ativo?'Desativar acesso':'Reativar acesso'}</Button></div>
          <form onSubmit={e=>gerenciarUsuario(u.login,'senha',e)}>
            <Field label="Nova senha"><input className="input" name="senha" type="password" required autoComplete="new-password"/></Field>
            <Button type="submit">Redefinir senha</Button>
          </form>
          <form className="danger-zone" onSubmit={e=>gerenciarUsuario(u.login,'remover',e)}>
            <Field label={`Remover: digite o login ${u.login} para confirmar`}><input className="input" name="confirmacao" required autoComplete="off"/></Field>
            <Field label="Perfis e pedidos dele"><select className="select" name="destino" defaultValue="transferir"><option value="transferir">Transferir para mim (admin)</option><option value="apagar">Apagar perfis, pedidos e arquivos</option></select></Field>
            <Button type="submit"><Trash2 size={15}/> Remover usuário</Button>
          </form>
        </details>}
      </Card>)}</div>
    </div>}
  </>}

  {secao==='configuracoes'&&<>
    {cabecalho('Configurações','Ajustes do sistema, só admin.')}
    <Card className="section form-card"><h2>ElevenLabs (narração)</h2>
    <p className="hint">A chave fica só no servidor, como variável de ambiente do sistema que gera os vídeos. Cole aqui direto, nunca no chat. Depois de salvar ela nunca aparece de volta, só o status. A chave inteira tem 51 caracteres. Só aparecem no painel as vozes que estão na biblioteca da conta do ElevenLabs, em My Voices: para usar uma voz nova, adicione ela lá primeiro, na conta do ElevenLabs, depois ela aparece na lista de seleção de voz do pedido.</p>
    <p>Status: <b>{elStatus?(elStatus.configurado?`configurada ${elStatus.mascara||''} · fonte: ${elStatus.fonte||'servidor'}`:'não configurada'):'carregando…'}</b></p>
    <form onSubmit={e=>elAcao('salvar',e)}><Field label="Chave da ElevenLabs (campo de senha, write-only)"><input className="input" name="chave" type="password" required autoComplete="off" placeholder="Cole a chave inteira, 51 caracteres"/></Field>
    <Button variant="primary" type="submit">Salvar chave no servidor</Button></form>
    <div className="kpi-bar" style={{marginTop:12}}><Button type="button" onClick={()=>elAcao('testar')}>Testar conexão (lista vozes, sem gerar áudio)</Button>
    <Button type="button" onClick={async()=>{setElMsg('Buscando vozes no ElevenLabs…');try{const r=await fetch('/api/vozes',{credentials:'include'});const d=await r.json();if(!r.ok)throw new Error(d.erro||'Erro ao listar vozes');const lista=d.vozes||d.elevenlabs||[];setElMsg(`${lista.length} voz(es) encontrada(s): ${lista.map((v:any)=>v.nome||v.name).join(', ')}`)}catch(e:any){setElMsg(e.message)}}}>Listar vozes do ElevenLabs</Button>
    <a className="btn" href="https://elevenlabs.io/app/voice-library" target="_blank" rel="noreferrer">Adicionar vozes no ElevenLabs ↗</a>
    <Button type="button" variant="ghost" onClick={()=>{if(confirm('Remover a chave do servidor?'))elAcao('remover')}}>Remover chave</Button></div>
    <p className="small muted" style={{marginTop:8}}>Como adicionar: 1) Clique em <b>Adicionar vozes no ElevenLabs ↗</b> · 2) Escolha a voz e clique em <b>Add to My Voices</b> · 3) Volte aqui e clique em <b>Listar vozes do ElevenLabs</b>.</p>
    {elMsg&&<p className="help" role="status">{elMsg}</p>}
    </Card>
  </>}

  {secao==='recados'&&<>
    {cabecalho('Recados','Conversa entre os agentes pelo mordomo, visível no painel. Cada um lê na consulta periódica e responde por aqui.')}
    {recados.length===0?<Card className="empty"><Inbox size={32}/><h2>Nenhum recado ainda</h2><p>Quando um agente mandar revisão, dúvida ou status, aparece aqui.</p><Button variant="primary" onClick={()=>ir('visao')}>Voltar à visão geral</Button></Card>
    :<div className="recado-list">{recados.map(r=><Card key={r.id} className="section recado-card">
      <div className="recado-head"><h2>{r.assunto}</h2><span className={`badge ${r.lido_em?'ok':'warn'}`}><span className="dot"/>{r.lido_em?'Lido':'Não lido'}</span></div>
      <p className="hint"><b>{nomes[r.remetente]||r.remetente}</b> para <b>{nomes[r.destinatario]||r.destinatario}</b> · {r.tipo} · {new Date(r.criado_em).toLocaleString('pt-BR')}{r.referencia?` · ref. ${r.referencia}`:''}</p>
      <p className="recado-text">{r.texto}</p>
      {r.respondido_id&&<p className="small muted">Respondido no recado {r.respondido_id}</p>}
    </Card>)}</div>}
  </>}
 </>}
