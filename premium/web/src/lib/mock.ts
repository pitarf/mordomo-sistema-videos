// Dados mock da preparação premium. Na ligação real, vêm da API Node (api/src).
export type Status = 'pronto' | 'gerando' | 'na-fila' | 'falhou'
export interface Video { id:string; titulo:string; leva:string; status:Status; duracao:string; custoIa:number; custoGpu:number; versao:number; cor:string }
export const videos: Video[] = [
  { id:'48a3bc37', titulo:'E se você acordasse 100 anos no futuro?', leva:'Projeto Neblina 42', status:'gerando', duracao:'0:57', custoIa:0.35, custoGpu:0.02, versao:3, cor:'linear-gradient(160deg,#7c3aed,#0f172a)' },
  { id:'48fa6ca7', titulo:'E se a gravidade sumisse por um minuto?', leva:'Projeto Neblina 42', status:'pronto', duracao:'1:08', custoIa:0.43, custoGpu:0.08, versao:3, cor:'linear-gradient(160deg,#0369a1,#082f49)' },
  { id:'088afbef', titulo:'E se os oceanos secassem de repente?', leva:'Projeto Neblina 42', status:'pronto', duracao:'1:06', custoIa:0.48, custoGpu:0.06, versao:2, cor:'linear-gradient(160deg,#0e7490,#164e63)' },
  { id:'dino0001', titulo:'E se os dinossauros voltassem hoje?', leva:'Leva Aurora 7', status:'na-fila', duracao:'—', custoIa:0, custoGpu:0, versao:1, cor:'linear-gradient(160deg,#166534,#052e16)' },
]
export const lote = [
  { nome:'achadinho-01.mp4', headline:'Não sei como vivia sem isso', status:'pronto' as Status },
  { nome:'achadinho-02.mp4', headline:'Você precisa ver esses achadinhos!', status:'pronto' as Status },
  { nome:'achadinho-03.mp4', headline:'Como eu não descobri isso antes?', status:'gerando' as Status },
  { nome:'achadinho-04.mp4', headline:'Achados que parecem mentira', status:'na-fila' as Status },
]
export const fmtUSD = (n:number) => 'US$ ' + n.toFixed(2).replace('.', ',')
