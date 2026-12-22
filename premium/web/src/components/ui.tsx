import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from 'react'
import type { Status } from '../lib/mock'

// className extra soma às classes base, nunca substitui: substituir
// apagava btn/primary e o botão principal ficava branco com texto claro.
export const Button = ({ variant='', size='', className='', ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?:string; size?:string }) =>
  <button className={`btn ${variant} ${size} ${className}`.trim()} {...p} />

export const Card = ({ className='', style, children }: { className?:string; style?:CSSProperties; children:ReactNode }) =>
  <div className={`card ${className}`} style={style}>{children}</div>

const rotulo: Record<Status,[string,string]> = {
  pronto:['ok','Pronto'], gerando:['warn','Gerando'], 'na-fila':['info','Na fila'], falhou:['err','Falhou'],
}
export const StatusBadge = ({ status }: { status:Status }) => {
  const [cls, txt] = rotulo[status]
  return <span className={`badge ${cls}`}><span className="dot" />{txt}</span>
}

export const Switch = ({ checked, onChange, label }: { checked:boolean; onChange:(v:boolean)=>void; label:string }) =>
  <button type="button" role="switch" aria-checked={checked} aria-label={label} className="switch" onClick={() => onChange(!checked)} />

export const Field = ({ label, children }: { label:string; children:ReactNode }) =>
  <label className="field"><span className="label">{label}</span>{children}</label>
