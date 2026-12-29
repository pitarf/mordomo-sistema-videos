import React from 'react';
import {AbsoluteFill, OffthreadVideo} from 'remotion';

export const LoteVideo = ({
  videoUrl,
  fotoUrl,
  headline = '',
  cfg = {},
  cropPct = null,
}) => {
  const corFundo = cfg.cor_fundo || '#000000';
  const corTexto = cfg.cor_texto || '#ffffff';
  const nome = cfg.nome_perfil || '';
  const arroba = cfg.arroba || '';
  const rodape = cfg.rodape || '';
  const fontePeso = cfg.fonte === 'leve' ? 400 : 700;
  const tamTit = Math.max(24, Math.round((cfg.titulo_tamanho || 19) * 1080 / 640));
  const selo = cfg.selo !== false && cfg.selo !== 0 && cfg.selo !== '0';
  const espelhar = !!cfg.espelhar;

  const cr = cropPct;
  const videoStyle = cr
    ? {
        position: 'absolute',
        width: `${10000 / Math.max(1, cr.w)}%`,
        height: `${10000 / Math.max(1, cr.h)}%`,
        maxWidth: 'none',
        left: `${(-cr.x / Math.max(1, cr.w)) * 100}%`,
        top: `${(-cr.y / Math.max(1, cr.h)) * 100}%`,
        transform: espelhar ? 'scaleX(-1)' : undefined,
      }
    : {
        width: '100%',
        height: '100%',
        objectFit: 'cover',
        transform: espelhar ? 'scaleX(-1)' : undefined,
      };

  return (
    <AbsoluteFill style={{backgroundColor: corFundo, color: corTexto, fontFamily: '"Liberation Sans", "Noto Color Emoji", "DejaVu Sans", Arial, sans-serif'}}>
      {/* Cabeçalho */}
      <div style={{minHeight: '17%', padding: '64px 48px 20px', boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'flex-start'}}>
        {(nome || arroba) && (
          <div style={{display: 'flex', alignItems: 'center', gap: 24}}>
            <div style={{width: 110, height: 110, borderRadius: '50%', overflow: 'hidden', flexShrink: 0, background: 'linear-gradient(135deg,#f97316,#ea580c)', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
              {fotoUrl ? (
                <img src={fotoUrl} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              ) : (
                <span style={{color: '#fff', fontSize: 64, fontWeight: 700}}>{(nome || arroba || 'M').replace('@', '').slice(0, 1).toUpperCase()}</span>
              )}
            </div>
            <div>
              <div style={{fontSize: 44, fontWeight: 700, lineHeight: 1.15, display: 'flex', alignItems: 'center', gap: 10}}>
                <span>{nome}</span>
                {selo && (
                  <svg viewBox="0 0 24 24" width={40} height={40} style={{flexShrink: 0}}>
                    <path fill="#1d9bf0" d="M22.25 12c0-1.43-.88-2.67-2.19-3.34.46-1.39.2-2.9-.81-3.91s-2.52-1.27-3.91-.81c-.66-1.31-1.91-2.19-3.34-2.19s-2.67.88-3.33 2.19c-1.4-.46-2.91-.2-3.92.81s-1.26 2.52-.8 3.91c-1.31.67-2.2 1.91-2.2 3.34s.89 2.67 2.2 3.34c-.46 1.39-.21 2.9.8 3.91s2.52 1.26 3.91.81c.67 1.31 1.91 2.19 3.34 2.19s2.68-.88 3.34-2.19c1.39.45 2.9.2 3.91-.81s1.27-2.52.81-3.91c1.31-.67 2.19-1.91 2.19-3.34zm-11.71 4.2L6.8 12.46l1.41-1.42 2.26 2.26 4.8-5.23 1.47 1.36-6.2 6.77z" />
                  </svg>
                )}
              </div>
              <div style={{fontSize: 34, opacity: 0.75}}>{arroba}</div>
            </div>
          </div>
        )}
        {headline && (
          <div style={{marginTop: 18, width: '100%', textAlign: 'left', fontSize: tamTit, fontWeight: fontePeso, lineHeight: 1.25}}>
            {headline}
          </div>
        )}
      </div>

      {/* Área do vídeo centralizada */}
      <div style={{flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', position: 'relative'}}>
        {cr ? (
          <div style={{width: '100%', aspectRatio: `${cr.w * 9}/${cr.h * 16}`, maxHeight: '100%', overflow: 'hidden', position: 'relative'}}>
            <OffthreadVideo src={videoUrl} style={videoStyle} />
          </div>
        ) : (
          <OffthreadVideo src={videoUrl} style={videoStyle} />
        )}
      </div>

      {/* Rodapé */}
      {rodape && (
        <div style={{position: 'absolute', bottom: 48, left: 0, right: 0, textAlign: 'center', fontSize: 44, fontWeight: 800, color: cfg.inferior_cor || '#ffffff', textShadow: '0 4px 12px rgba(0,0,0,0.85)'}}>
          {rodape}
        </div>
      )}

      {/* Marca d'água @ */}
      {cfg.marca_dagua && arroba && (
        <div style={{
          position: 'absolute',
          left: `${cfg.marca_pos_x ?? 6}%`,
          top: `${cfg.marca_pos_y ?? 88}%`,
          transform: (cfg.marca_pos_x ?? 6) > 50 ? 'translateX(-100%)' : undefined,
          fontSize: Math.max(24, Math.round(((cfg.marca_tamanho || 34) * 1080) / 620)),
          fontWeight: 700,
          color: cfg.marca_cor || '#ffffff',
          backgroundColor: cfg.marca_fundo || 'rgba(0,0,0,0.55)',
          padding: '8px 18px',
          borderRadius: 12,
        }}>
          {arroba}
        </div>
      )}
    </AbsoluteFill>
  );
};
