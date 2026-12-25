import React, {useRef} from 'react';

type Crop = {x: number; y: number; w: number; h: number};

/**
 * Caixa de recorte interativa (arrastar para mover e puxar cantos para redimensionar)
 * operando em porcentagens (0..100) sobre a imagem de prévia.
 */
export function CropBox({
  src,
  crop,
  onChange,
}: {
  src: string;
  crop: Crop;
  onChange: (c: Crop) => void;
}) {
  const boxRef = useRef<HTMLDivElement>(null);
  const dragRef = useRef<{
    modo: 'move' | 'nw' | 'ne' | 'sw' | 'se';
    startX: number;
    startY: number;
    orig: Crop;
  } | null>(null);

  const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));

  const onDown = (modo: 'move' | 'nw' | 'ne' | 'sw' | 'se', e: React.PointerEvent) => {
    e.stopPropagation();
    e.preventDefault();
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    dragRef.current = {modo, startX: e.clientX, startY: e.clientY, orig: {...crop}};
  };

  const onMove = (e: React.PointerEvent) => {
    if (!dragRef.current || !boxRef.current) return;
    const r = boxRef.current.getBoundingClientRect();
    const dx = ((e.clientX - dragRef.current.startX) / r.width) * 100;
    const dy = ((e.clientY - dragRef.current.startY) / r.height) * 100;
    const o = dragRef.current.orig;
    let {x, y, w, h} = o;

    if (dragRef.current.modo === 'move') {
      x = clamp(o.x + dx, 0, 100 - o.w);
      y = clamp(o.y + dy, 0, 100 - o.h);
    } else if (dragRef.current.modo === 'se') {
      w = clamp(o.w + dx, 15, 100 - o.x);
      h = clamp(o.h + dy, 15, 100 - o.y);
    } else if (dragRef.current.modo === 'nw') {
      const nx = clamp(o.x + dx, 0, o.x + o.w - 15);
      const ny = clamp(o.y + dy, 0, o.y + o.h - 15);
      w = o.w + (o.x - nx);
      h = o.h + (o.y - ny);
      x = nx;
      y = ny;
    } else if (dragRef.current.modo === 'ne') {
      const ny = clamp(o.y + dy, 0, o.y + o.h - 15);
      w = clamp(o.w + dx, 15, 100 - o.x);
      h = o.h + (o.y - ny);
      y = ny;
    } else if (dragRef.current.modo === 'sw') {
      const nx = clamp(o.x + dx, 0, o.x + o.w - 15);
      w = o.w + (o.x - nx);
      h = clamp(o.h + dy, 15, 100 - o.y);
      x = nx;
    }

    onChange({
      x: Math.round(x),
      y: Math.round(y),
      w: Math.round(w),
      h: Math.round(h),
    });
  };

  const onUp = () => {
    dragRef.current = null;
  };

  const handleStyle = (pos: React.CSSProperties): React.CSSProperties => ({
    position: 'absolute',
    width: 14,
    height: 14,
    background: '#fff',
    border: '2px solid #e5b84b',
    borderRadius: 3,
    ...pos,
  });

  return (
    <div
      ref={boxRef}
      onPointerMove={onMove}
      onPointerUp={onUp}
      style={{
        position: 'relative',
        display: 'inline-block',
        maxWidth: '100%',
        overflow: 'hidden',
        borderRadius: 10,
        userSelect: 'none',
        touchAction: 'none',
      }}
    >
      <img src={src} alt="" style={{maxHeight: 360, maxWidth: '100%', width: 'auto', display: 'block'}} />
      <div
        onPointerDown={(e) => onDown('move', e)}
        style={{
          position: 'absolute',
          left: `${crop.x}%`,
          top: `${crop.y}%`,
          width: `${crop.w}%`,
          height: `${crop.h}%`,
          border: '2px solid #fff',
          boxShadow: '0 0 0 9999px rgba(0, 0, 0, 0.58)',
          cursor: 'move',
          boxSizing: 'border-box',
        }}
      >
        {/* Grade 3x3 */}
        <div style={{position: 'absolute', inset: 0, display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gridTemplateRows: '1fr 1fr 1fr', pointerEvents: 'none'}}>
          {Array.from({length: 9}).map((_, idx) => (
            <div key={idx} style={{border: '1px solid rgba(255,255,255,0.22)'}} />
          ))}
        </div>
        <div onPointerDown={(e) => onDown('nw', e)} style={handleStyle({top: -7, left: -7, cursor: 'nwse-resize'})} />
        <div onPointerDown={(e) => onDown('ne', e)} style={handleStyle({top: -7, right: -7, cursor: 'nesw-resize'})} />
        <div onPointerDown={(e) => onDown('sw', e)} style={handleStyle({bottom: -7, left: -7, cursor: 'nesw-resize'})} />
        <div onPointerDown={(e) => onDown('se', e)} style={handleStyle({bottom: -7, right: -7, cursor: 'nwse-resize'})} />
      </div>
    </div>
  );
}
