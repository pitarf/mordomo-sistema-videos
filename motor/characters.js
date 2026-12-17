// Episodio 01 Dinossauros - rig herdado da V2 do Oeste:
// cabeca menor, tronco maior/longo, membros sao LINHAS QUE DOBRAM
// (curva continua suave, sem cotovelo/joelho pontudo nem junta marcada),
// coldre de couro com costura/ferramentaria e cabo xadrez, bandoleira
// de balas, expressoes exageradas (panico, olhos brilhando), suor voando
// e chamas de velocidade atras do corpo. Objetos-heroi (revolver,
// canecas, celular) sao 3D de verdade em set.js/main.js; o desenho
// canvas aqui e so fallback.
// Base V4: rig do boneco refeito (falhas da V3 apontadas pelo Rafael:
// cabeca deformada no perfil, cabelo como tampa, tronco desalinhado,
// bracos/pernas tortos, personagem fundido com outro/cenario).
//
// Principios da V4:
// - Cabeca branca oval ENORME com forma quase constante ao girar
//   (Rx 202 frente -> 184 perfil, Ry 196 sempre): nao estica nem achata.
// - Cabelo/chapeu e peca no topo (franja/varredura, aba), nao tampa.
// - Tronco feijao alinhado sob a cabeca em toda vista (centros a <=10px).
// - Bracos/pernas pretos finos e longos com IK anatomico, mao/pes
//   legiveis, pe plantado no chao, membro distante visivel no escuro
//   (contorno claro fino, sem virar listra branca).
// - pose.inBag: dormindo no saco = so cabeca+chapeu saindo da abertura
//   (como na referencia), sem corpo desenhado sobre o saco.
// - Andar/flutuar vem de fase continua (walkPhase/kickPhase): passada
//   articulada com joelho, pe que levanta no balanco e planta no apoio.
// - Cabeca gira com vista propria (headView): lidera a virada do corpo,
//   sem descolar do tronco; lean gira no quadril e a cabeca compensa.
export const CHAR_W = 640, CHAR_H = 1024;
const INK = "#17110d";
const GROUND = 978;
const HIP_Y = 712;
const clamp01 = v => Math.min(1, Math.max(0, v));

function line(ctx, x1, y1, x2, y2, w, color) {
  ctx.strokeStyle = color; ctx.lineWidth = w; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
}
// Curva suave de membro: quadratica que passa perto do "cotovelo/joelho"
// calculado, mas sem canto: a linha DOBRA como nos prints.
function limbCurve(ctx, sx, sy, ex, ey, hx, hy, w, color, u0 = 0, u1 = 1) {
  const cx = 2 * ex - (sx + hx) / 2, cy = 2 * ey - (sy + hy) / 2;
  const pt = u => [
    (1 - u) * (1 - u) * sx + 2 * (1 - u) * u * cx + u * u * hx,
    (1 - u) * (1 - u) * sy + 2 * (1 - u) * u * cy + u * u * hy];
  ctx.strokeStyle = color; ctx.lineWidth = w; ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  const steps = 14;
  for (let i = 0; i <= steps; i++) {
    const [x, y] = pt(u0 + (u1 - u0) * i / steps);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.stroke();
  return pt;
}
function ik(sx, sy, tx, ty, side) {
  const l1 = 152, l2 = 152;
  let dx = tx - sx, dy = ty - sy;
  let d = Math.hypot(dx, dy), max = l1 + l2 - 8;
  if (d > max) { dx *= max / d; dy *= max / d; d = max; tx = sx + dx; ty = sy + dy; }
  if (d < 56) { tx = sx + side * 52; ty = sy + 44; dx = tx - sx; dy = ty - sy; d = Math.hypot(dx, dy); }
  const a = Math.acos(Math.min(1, Math.max(-1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d || 1))));
  const base = Math.atan2(dy, dx);
  let best = null;
  for (const bend of [-1, 1]) {
    const ang = base + bend * a;
    const ex = sx + Math.cos(ang) * l1, ey = sy + Math.sin(ang) * l1;
    let score = ey * 0.85 + side * (ex - 320) * 0.55;
    if (ey < sy - 6) score -= (sy - ey) * 1.15;
    if (side * (ex - 320) < -26) score -= 170;
    if (!best || score > best.score) best = { ex, ey, hx: tx, hy: ty, score };
  }
  return best;
}

export function drawCharacter(ctx, design, pose) {
  ctx.clearRect(0, 0, CHAR_W, CHAR_H);
  const view = pose.view || 0;
  const f = Math.cos(view), s = Math.sin(view);
  const af = Math.abs(f);
  const front = Math.max(0, f), back = Math.max(0, -f);
  const profile = 1 - af;
  const hv = pose.headView !== undefined ? pose.headView : view;
  const hf = Math.cos(hv), hs = Math.sin(hv);
  const haf = Math.abs(hf);
  const hFront = Math.max(0, hf), hBack = Math.max(0, -hf);
  const hProfile = 1 - haf;

  const squash = pose.squash || 0;
  const lean = (pose.lean || 0) * Math.PI / 180;
  const headRx = 170 - 20 * hProfile;
  const headRy = 160;
  const headCx = 320 + hs * 12 * hProfile;
  const headCy = 248 + squash * 26;
  const torsoW = 110 - 30 * profile;
  const torsoCx = 320 + s * 8 * profile;
  const torsoTop = 398 + squash * 20, torsoBot = 718;
  const shoulderY = 452 + squash * 16;
  const shL = [torsoCx - torsoW * 0.80, shoulderY];
  const shR = [torsoCx + torsoW * 0.80, shoulderY];
  if (profile > 0.5) { shL[0] = torsoCx - 20; shR[0] = torsoCx + 24; }

  const projArm = (target) => {
    const downness = clamp01((target[1] - 630) / 190);
    const factor = 1 - profile * downness * 0.52;
    return [320 + (target[0] - 320) * factor + s * profile * 22 * (1 - downness),
            target[1]];
  };

  const drawArm = (sh, target, side, far) => {
    const [tx, ty] = projArm(target);
    const { ex, ey, hx, hy } = ik(sh[0], sh[1], tx, ty, side);
    const ink = far ? "#2e2620" : INK;
    const halo = far ? "rgba(255,246,230,0.30)" : "rgba(255,246,230,0.42)";
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 24 : 27, halo);
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 17 : 20, ink);
    // manga curta sobre o comeco da curva (ombro), sem junta marcada
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 34 : 40, ink, 0, 0.30);
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 25 : 31,
      far ? design.topDark : design.top, 0, 0.30);
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 23 : 27, ink, 0.84, 0.97);
    limbCurve(ctx, sh[0], sh[1], ex, ey, hx, hy, far ? 15 : 19,
      far ? design.topDark : design.top, 0.84, 0.97);
    const ang = Math.atan2(hy - ey, hx - ex);
    ctx.fillStyle = ink;
    ctx.beginPath();
    ctx.ellipse(hx, hy, far ? 19 : 23, far ? 16 : 19, ang, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(hx + Math.cos(ang + 2.2) * 13, hy + Math.sin(ang + 2.2) * 13,
            far ? 7 : 8.5, 0, Math.PI * 2);
    ctx.fill();
    if (pose.grip && !far) {
      ctx.strokeStyle = ink; ctx.lineWidth = 7.5;
      for (let i = -1; i <= 1; i++) {
        ctx.beginPath();
        ctx.arc(hx + i * 10, hy - 5, 9.5, Math.PI * 0.95, Math.PI * 1.95);
        ctx.stroke();
      }
    }
    return [hx, hy];
  };

  const drawLeg = (sd) => {
    const hipX = torsoCx + sd * 34 * (0.38 + 0.62 * af);
    const amp = pose.walkAmp || 0;
    const ph = (pose.walkPhase || 0) + (sd > 0 ? 0 : Math.PI);
    const kick = pose.kickPhase || 0;
    const floatAmp = pose.floatAmp || 0;
    let footX = 320 + sd * 60 * (0.25 + 0.75 * af) + s * profile * sd * 22;
    let footY = GROUND - 14;
    let lift = 0;
    if (amp > 0.02) {
      const stride = Math.sin(ph), swing = Math.max(0, Math.cos(ph));
      lift = swing * amp;
      const profX = 320 + s * stride * 82 * amp + sd * 13;
      const frontX = 320 + sd * 58 + stride * 12 * amp;
      footX = frontX * (1 - profile) + profX * profile;
      footY = GROUND - 14 - lift * 48;
    }
    if (floatAmp > 0.02) {
      const kp = kick + (sd > 0 ? 0 : Math.PI);
      footX = 320 - s * (40 + Math.sin(kp) * 54) * floatAmp
            + sd * 26 * (1 - floatAmp) + sd * 24;
      footY = GROUND - 14 - (64 + Math.cos(kp) * 34) * floatAmp;
      lift = floatAmp;
    }
    const far = profile > 0.4 && ((s >= 0) === (sd < 0));
    const kneeX = (hipX + footX) / 2
      + s * profile * (10 + lift * 30)
      + sd * (1 - profile) * 7;
    const kneeY = (HIP_Y + footY) / 2 + 4 - lift * 12;
    const ink = far ? "#2e2620" : INK;
    const halo = far ? "rgba(255,246,230,0.30)" : "rgba(255,246,230,0.42)";
    limbCurve(ctx, hipX, HIP_Y, kneeX, kneeY, footX, footY, far ? 24 : 27, halo);
    limbCurve(ctx, hipX, HIP_Y, kneeX, kneeY, footX, footY, far ? 17 : 20, ink);
    const toeDir = profile > 0.4 ? Math.sign(s || 1) : sd * 0.55;
    const toeDown = floatAmp > 0.02 ? 0.5 : lift * 0.35;
    // pe simples: a propria linha vira pra frente, como nos prints
    ctx.save();
    ctx.translate(footX, footY + 8);
    ctx.rotate(toeDir * toeDown * 0.5);
    ctx.strokeStyle = far ? "#2e2620" : (design.boot || INK);
    ctx.lineWidth = far ? 17 : 20; ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(-toeDir * 6, -4);
    ctx.quadraticCurveTo(toeDir * 16, 2, toeDir * 40, 2);
    ctx.stroke();
    ctx.restore();
  };

  ctx.save();
  ctx.translate(320, HIP_Y); ctx.rotate(lean); ctx.translate(-320, -HIP_Y);

  let handL = null, handR = null;
  if (pose.flames > 0.02 && !pose.inBag) {
    // chamas de velocidade atras do corpo inteiro (saque rapido)
    const tt = pose.t || 0, amp = pose.flames;
    ctx.save();
    ctx.globalAlpha = 0.92 * amp;
    for (let i = 0; i < 7; i++) {
      const fx0 = torsoCx + (i - 3) * 52;
      const fh = (430 + Math.sin(tt * 31 + i * 2.4) * 70 + (i % 3) * 60) * amp;
      const sway = Math.sin(tt * 23 + i * 1.7) * 26;
      const grad = ctx.createLinearGradient(0, torsoBot + 190, 0, torsoBot + 190 - fh);
      grad.addColorStop(0, "rgba(255,110,20,0.95)");
      grad.addColorStop(0.55, "rgba(255,180,40,0.92)");
      grad.addColorStop(1, "rgba(255,240,170,0.95)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(fx0 - 44, torsoBot + 200);
      ctx.quadraticCurveTo(fx0 - 52, torsoBot + 200 - fh * 0.55, fx0 + sway, torsoBot + 200 - fh);
      ctx.quadraticCurveTo(fx0 + 52, torsoBot + 200 - fh * 0.55, fx0 + 44, torsoBot + 200);
      ctx.quadraticCurveTo(fx0, torsoBot + 150, fx0 - 44, torsoBot + 200);
      ctx.fill();
    }
    ctx.restore();
  }
  if (!pose.inBag) {
    const farIsLeft = s >= 0;
    if (farIsLeft) handL = drawArm(shL, pose.armL || [150, 800], -1, profile > 0.35);
    else handR = drawArm(shR, pose.armR || [490, 800], 1, profile > 0.35);
    const farLeg = (s >= 0) ? -1 : 1;
    drawLeg(farLeg); drawLeg(-farLeg);

    ctx.strokeStyle = INK; ctx.lineWidth = 12; ctx.lineJoin = "round";
    ctx.fillStyle = design.top;
    ctx.shadowColor = "rgba(0,0,0,0.45)"; ctx.shadowBlur = 15;
    ctx.shadowOffsetX = 7; ctx.shadowOffsetY = 9;
    ctx.beginPath();
    ctx.moveTo(torsoCx - torsoW * 0.86, torsoTop + 26);
    ctx.quadraticCurveTo(torsoCx, torsoTop - 16, torsoCx + torsoW * 0.86, torsoTop + 26);
    ctx.quadraticCurveTo(torsoCx + torsoW * 1.04, torsoTop + 140, torsoCx + torsoW * 0.94, torsoBot - 34);
    ctx.quadraticCurveTo(torsoCx, torsoBot + 16, torsoCx - torsoW * 0.94, torsoBot - 34);
    ctx.quadraticCurveTo(torsoCx - torsoW * 1.04, torsoTop + 140, torsoCx - torsoW * 0.86, torsoTop + 26);
    ctx.closePath(); ctx.fill();
    ctx.shadowColor = "transparent"; ctx.shadowBlur = 0;
    ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 0;
    ctx.stroke();
    ctx.save(); ctx.clip();
    // V7 cel com volume: sombra dura de um lado, luz do outro,
    // rim quente na borda e oclusao embaixo (figurino ganha corpo)
    const tg = ctx.createLinearGradient(torsoCx - torsoW, 0, torsoCx + torsoW, 0);
    tg.addColorStop(0, "rgba(18,16,52,0.34)");
    tg.addColorStop(0.38, "rgba(18,16,52,0.10)");
    tg.addColorStop(0.58, "rgba(255,255,255,0)");
    tg.addColorStop(0.86, "rgba(255,244,214,0.20)");
    tg.addColorStop(1, "rgba(255,226,170,0.34)");
    ctx.fillStyle = tg;
    ctx.fillRect(torsoCx - torsoW * 1.2, torsoTop - 20, torsoW * 2.4, torsoBot - torsoTop + 50);
    const ao = ctx.createLinearGradient(0, torsoBot - 120, 0, torsoBot + 20);
    ao.addColorStop(0, "rgba(10,8,30,0)"); ao.addColorStop(1, "rgba(10,8,30,0.30)");
    ctx.fillStyle = ao;
    ctx.fillRect(torsoCx - torsoW * 1.2, torsoBot - 120, torsoW * 2.4, 140);
    ctx.strokeStyle = pose.rimColor || "rgba(255,216,150,0.78)";
    ctx.lineWidth = 10; ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(torsoCx + torsoW * 0.80, torsoTop + 34);
    ctx.quadraticCurveTo(torsoCx + torsoW * 1.0, torsoTop + 150,
                         torsoCx + torsoW * 0.90, torsoBot - 44);
    ctx.stroke();
    ctx.strokeStyle = "rgba(30,34,80,0.35)"; ctx.lineWidth = 17;
    ctx.beginPath();
    ctx.moveTo(torsoCx - torsoW * 0.82, torsoTop + 40);
    ctx.quadraticCurveTo(torsoCx - torsoW * 1.0, torsoTop + 150,
                         torsoCx - torsoW * 0.90, torsoBot - 48);
    ctx.stroke();
    ctx.restore();

    const chestX = torsoCx + s * torsoW * 0.30 * profile;
    if (back > 0.45) {
      ctx.strokeStyle = design.topDark; ctx.lineWidth = 24;
      ctx.beginPath();
      ctx.moveTo(torsoCx - torsoW * 0.72, torsoTop + 34);
      ctx.lineTo(torsoCx + torsoW * 0.72, torsoBot - 62);
      ctx.stroke();
      ctx.fillStyle = design.patch || "#f5b921";
      ctx.strokeStyle = INK; ctx.lineWidth = 7;
      ctx.beginPath(); ctx.arc(torsoCx, torsoTop + 96, 20, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    } else if (profile > 0.55) {
      ctx.strokeStyle = design.topDark; ctx.lineWidth = 9;
      ctx.beginPath();
      ctx.moveTo(chestX + Math.sign(s || 1) * torsoW * 0.42, torsoTop + 30);
      ctx.quadraticCurveTo(chestX + Math.sign(s || 1) * torsoW * 0.52,
        torsoTop + 130, chestX + Math.sign(s || 1) * torsoW * 0.40, torsoBot - 46);
      ctx.stroke();
      ctx.fillStyle = design.patch || "#f5b921";
      ctx.strokeStyle = INK; ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(torsoCx - Math.sign(s || 1) * torsoW * 0.18, torsoTop + 74, 15, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    } else {
      ctx.fillStyle = design.shirt;
      ctx.strokeStyle = INK; ctx.lineWidth = 8;
      ctx.beginPath();
      const sw2 = design.coat ? 52 : 26;
      ctx.moveTo(chestX - sw2, torsoTop + 8);
      ctx.lineTo(chestX + sw2, torsoTop + 8);
      ctx.lineTo(chestX, torsoTop + (design.coat ? 150 : 92));
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = design.topDark; ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(chestX, torsoTop + (design.coat ? 150 : 92)); ctx.lineTo(chestX, torsoBot - 44);
      ctx.stroke();
      ctx.fillStyle = design.patch || "#f5b921";
      ctx.strokeStyle = INK; ctx.lineWidth = 6;
      ctx.beginPath(); ctx.arc(torsoCx - torsoW * 0.48, torsoTop + 82, 16, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#fff";
      ctx.beginPath(); ctx.arc(torsoCx - torsoW * 0.48, torsoTop + 78, 5.5, 0, Math.PI * 2); ctx.fill();
      if (front > 0.4 && design.card) {
        ctx.fillStyle = "#fff8ea"; ctx.strokeStyle = INK; ctx.lineWidth = 6;
        ctx.fillRect(torsoCx + torsoW * 0.34, torsoTop + 66, 38, 48);
        ctx.strokeRect(torsoCx + torsoW * 0.34, torsoTop + 66, 38, 48);
        ctx.fillStyle = design.accent;
        ctx.beginPath(); ctx.arc(torsoCx + torsoW * 0.34 + 19, torsoTop + 84, 9, 0, Math.PI * 2); ctx.fill();
        ctx.fillRect(torsoCx + torsoW * 0.34 + 7, torsoTop + 100, 24, 5);
      }
    }
    ctx.fillStyle = design.belt; ctx.strokeStyle = INK; ctx.lineWidth = 8;
    ctx.fillRect(torsoCx - torsoW * 0.95, torsoBot - 46, torsoW * 1.9, 34);
    ctx.strokeRect(torsoCx - torsoW * 0.95, torsoBot - 46, torsoW * 1.9, 34);
    // V6 figurino detalhado: bolso, costura, brilho e acessorio por papel
    if (front > 0.25 || profile > 0.5) {
      ctx.save();
      ctx.beginPath(); ctx.ellipse(torsoCx, (torsoTop + torsoBot) / 2,
        torsoW * 1.02, (torsoBot - torsoTop) / 2, 0, 0, Math.PI * 2); ctx.clip();
      // brilho desenhado no tecido
      const shine = ctx.createLinearGradient(torsoCx - torsoW, torsoTop, torsoCx + torsoW * 0.4, torsoBot);
      shine.addColorStop(0, "rgba(255,255,255,0.20)"); shine.addColorStop(0.4, "rgba(255,255,255,0)");
      ctx.fillStyle = shine; ctx.fillRect(torsoCx - torsoW, torsoTop, torsoW * 2, torsoBot - torsoTop);
      const kind = design.kind || "";
      ctx.lineWidth = 5;
      if (kind === "soldier") { // camuflagem + bolsos de carga + divisa
        ctx.fillStyle = "rgba(38,54,28,0.55)";
        for (const [ox, oy, r] of [[-58, 70, 26], [34, 96, 30], [-18, 168, 24], [62, 196, 22], [-66, 222, 20]]) {
          ctx.beginPath(); ctx.ellipse(torsoCx + ox, torsoTop + oy, r, r * 0.6, 0.5, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = design.topDark; ctx.strokeStyle = INK;
        for (const sd of [-1, 1]) {
          ctx.fillRect(torsoCx + sd * torsoW * 0.52 - 26, torsoBot - 128, 52, 44);
          ctx.strokeRect(torsoCx + sd * torsoW * 0.52 - 26, torsoBot - 128, 52, 44);
          ctx.beginPath(); ctx.moveTo(torsoCx + sd * torsoW * 0.52 - 26, torsoBot - 112);
          ctx.lineTo(torsoCx + sd * torsoW * 0.52 + 26, torsoBot - 112); ctx.stroke();
        }
        ctx.fillStyle = "#f5b921"; ctx.font = "900 30px sans-serif"; ctx.textAlign = "center";
        ctx.fillText("★", torsoCx + torsoW * 0.5, torsoTop + 62);
      } else if (kind === "scientist") { // jaleco: bolsos, caneta, cracha
        ctx.strokeStyle = "rgba(23,17,13,0.65)";
        for (const sd of [-1, 1]) {
          ctx.strokeRect(torsoCx + sd * torsoW * 0.5 - 30, torsoBot - 138, 60, 58);
          ctx.beginPath(); ctx.moveTo(torsoCx + sd * torsoW * 0.5 - 30, torsoBot - 118);
          ctx.lineTo(torsoCx + sd * torsoW * 0.5 + 30, torsoBot - 118); ctx.stroke();
        }
        ctx.fillStyle = "#c0392b"; ctx.fillRect(torsoCx - torsoW * 0.5 - 16, torsoBot - 158, 9, 34);
        ctx.fillStyle = "#2e6fb7"; ctx.fillRect(torsoCx - torsoW * 0.5 + 2, torsoBot - 152, 9, 28);
        ctx.fillStyle = "#fff8ea"; ctx.strokeStyle = INK;
        ctx.fillRect(torsoCx + torsoW * 0.34, torsoTop + 118, 42, 54);
        ctx.strokeRect(torsoCx + torsoW * 0.34, torsoTop + 118, 42, 54);
        ctx.fillStyle = "#1f8a8a"; ctx.beginPath();
        ctx.arc(torsoCx + torsoW * 0.34 + 21, torsoTop + 138, 10, 0, Math.PI * 2); ctx.fill();
        ctx.fillRect(torsoCx + torsoW * 0.34 + 8, torsoTop + 156, 26, 6);
        ctx.fillStyle = "#333a44";
        for (let i = 0; i < 3; i++) { ctx.beginPath();
          ctx.arc(chestX + 20, torsoTop + 130 + i * 44, 6, 0, Math.PI * 2); ctx.fill(); }
      } else if (kind === "farmer") { // xadrez + jardineira
        ctx.strokeStyle = "rgba(255,246,220,0.5)"; ctx.lineWidth = 7;
        for (let i = -3; i <= 3; i++) {
          ctx.beginPath(); ctx.moveTo(torsoCx + i * 34, torsoTop + 30);
          ctx.lineTo(torsoCx + i * 34, torsoBot - 40); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(torsoCx - torsoW, torsoTop + 80 + i * 42);
          ctx.lineTo(torsoCx + torsoW, torsoTop + 80 + i * 42); ctx.stroke();
        }
        ctx.fillStyle = "#2e5e8a"; ctx.strokeStyle = INK; ctx.lineWidth = 6;
        ctx.fillRect(torsoCx - torsoW * 0.55, torsoTop + 148, torsoW * 1.1, torsoBot - torsoTop - 190);
        ctx.strokeRect(torsoCx - torsoW * 0.55, torsoTop + 148, torsoW * 1.1, torsoBot - torsoTop - 190);
        for (const sd of [-1, 1]) {
          ctx.fillRect(torsoCx + sd * torsoW * 0.42 - 13, torsoTop + 58, 26, 96);
          ctx.strokeRect(torsoCx + sd * torsoW * 0.42 - 13, torsoTop + 58, 26, 96);
          ctx.fillStyle = "#f5b921"; ctx.beginPath();
          ctx.arc(torsoCx + sd * torsoW * 0.42, torsoTop + 162, 9, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#2e5e8a";
        }
        ctx.strokeStyle = INK; ctx.strokeRect(torsoCx - 34, torsoTop + 196, 68, 56);
      } else if (kind === "tourist") { // camisa florida + alca da camera
        const cols = ["#e85d8a", "#ffffff", "#2e6fb7", "#f2b705"];
        for (let i = 0; i < 16; i++) {
          const fx3 = torsoCx - torsoW * 0.8 + (i % 4) * torsoW * 0.52;
          const fy3 = torsoTop + 66 + Math.floor(i / 4) * 62;
          ctx.fillStyle = cols[i % 4];
          for (let pt = 0; pt < 5; pt++) {
            ctx.beginPath();
            ctx.ellipse(fx3 + Math.cos(pt * 1.257) * 10, fy3 + Math.sin(pt * 1.257) * 10, 8, 8, 0, 0, Math.PI * 2);
            ctx.fill();
          }
          ctx.fillStyle = "#ffd23e"; ctx.beginPath(); ctx.arc(fx3, fy3, 6, 0, Math.PI * 2); ctx.fill();
        }
        ctx.strokeStyle = INK; ctx.lineWidth = 10;
        ctx.beginPath(); ctx.moveTo(torsoCx - torsoW * 0.62, torsoTop + 44);
        ctx.lineTo(torsoCx + torsoW * 0.5, torsoBot - 92); ctx.stroke();
      } else if (kind === "operator") { // colete com bolsos + radio
        ctx.fillStyle = "rgba(242,183,5,0.85)";
        ctx.fillRect(torsoCx - torsoW, torsoTop + 128, torsoW * 2, 20);
        ctx.fillRect(torsoCx - torsoW, torsoTop + 196, torsoW * 2, 20);
        ctx.fillStyle = "#14181f"; ctx.strokeStyle = INK; ctx.lineWidth = 5;
        ctx.fillRect(torsoCx + torsoW * 0.42, torsoTop + 76, 34, 52);
        ctx.strokeRect(torsoCx + torsoW * 0.42, torsoTop + 76, 34, 52);
        ctx.beginPath(); ctx.moveTo(torsoCx + torsoW * 0.42 + 26, torsoTop + 76);
        ctx.lineTo(torsoCx + torsoW * 0.42 + 34, torsoTop + 30); ctx.stroke();
        ctx.fillStyle = "#e84a1e"; ctx.beginPath();
        ctx.arc(torsoCx + torsoW * 0.42 + 17, torsoTop + 92, 6, 0, Math.PI * 2); ctx.fill();
      } else if (kind === "kid") { // listras
        ctx.fillStyle = "rgba(255,255,255,0.75)";
        for (let i = 0; i < 4; i++)
          ctx.fillRect(torsoCx - torsoW, torsoTop + 92 + i * 56, torsoW * 2, 20);
      } else { // cidadao: ziper + bolso
        ctx.strokeStyle = "rgba(23,17,13,0.6)"; ctx.lineWidth = 6; ctx.setLineDash([9, 7]);
        ctx.beginPath(); ctx.moveTo(chestX, torsoTop + 96); ctx.lineTo(chestX, torsoBot - 46); ctx.stroke();
        ctx.setLineDash([]);
        ctx.strokeRect(torsoCx - torsoW * 0.72, torsoBot - 132, 52, 46);
      }
      ctx.restore();
    }
    if (design.holster) { // cartucheira: balas no cinto
      for (let i = -4; i <= 4; i++) {
        if (Math.abs(i) < 1) continue;
        const bx = torsoCx + i * torsoW * 0.20;
        const bg = ctx.createLinearGradient(bx - 6, 0, bx + 6, 0);
        bg.addColorStop(0, "#8a5a1f"); bg.addColorStop(0.5, "#f5d76e");
        bg.addColorStop(1, "#a8732a");
        ctx.fillStyle = bg;
        ctx.beginPath(); ctx.roundRect(bx - 6, torsoBot - 42, 12, 24, 4); ctx.fill();
      }
    }
    if (front > 0.25 || profile > 0.5) {
      // fivela grande dourada com relevo (macro do coldre)
      const buckX = profile > 0.5 ? torsoCx + Math.sign(s || 1) * torsoW * 0.55 : chestX;
      const grad = ctx.createRadialGradient(buckX - 10, torsoBot - 38, 4, buckX, torsoBot - 29, 34);
      grad.addColorStop(0, "#ffe9a0"); grad.addColorStop(0.6, "#e8b93d");
      grad.addColorStop(1, "#9a7414");
      ctx.fillStyle = grad; ctx.strokeStyle = INK; ctx.lineWidth = 7;
      ctx.beginPath(); ctx.ellipse(buckX, torsoBot - 29, 30, 24, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
      ctx.strokeStyle = "rgba(90,60,10,0.85)"; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.ellipse(buckX, torsoBot - 29, 17, 12, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = "#fff3c4";
      ctx.beginPath(); ctx.arc(buckX - 11, torsoBot - 40, 5, 0, Math.PI * 2); ctx.fill();
    }
    if (design.bandolier && back <= 0.45) {
      // bandoleira de balas cruzando o peito (print do pistoleiro de vermelho)
      ctx.save();
      ctx.translate(chestX, torsoTop + 92); ctx.rotate(0.62);
      ctx.fillStyle = "#3a2a16"; ctx.fillRect(-torsoW * 1.05, -17, torsoW * 2.1, 34);
      for (let i = -5; i <= 5; i++) {
        const bx = i * torsoW * 0.185;
        const bg = ctx.createLinearGradient(bx - 7, 0, bx + 7, 0);
        bg.addColorStop(0, "#8a5a1f"); bg.addColorStop(0.45, "#f5d76e");
        bg.addColorStop(1, "#a8732a");
        ctx.fillStyle = bg;
        ctx.beginPath(); ctx.roundRect(bx - 7, -13, 14, 26, 5); ctx.fill();
        ctx.fillStyle = "#c96a2e";
        ctx.beginPath(); ctx.moveTo(bx - 6, -13); ctx.lineTo(bx + 6, -13);
        ctx.lineTo(bx, -24); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }
    if (design.fringe) { // poncho: faixa decorada + franjas no barrado
      ctx.fillStyle = design.accent;
      ctx.fillRect(torsoCx - torsoW * 0.94, torsoBot - 96, torsoW * 1.88, 16);
      ctx.fillStyle = "#f5d76e";
      for (let i = -4; i <= 4; i++) {
        ctx.beginPath();
        ctx.moveTo(torsoCx + i * torsoW * 0.2 - 9, torsoBot - 96);
        ctx.lineTo(torsoCx + i * torsoW * 0.2 + 9, torsoBot - 96);
        ctx.lineTo(torsoCx + i * torsoW * 0.2, torsoBot - 80);
        ctx.closePath(); ctx.fill();
      }
      ctx.strokeStyle = design.topDark; ctx.lineWidth = 7;
      for (let i = -7; i <= 7; i++) {
        const fx2 = torsoCx + i * torsoW * 0.125;
        ctx.beginPath(); ctx.moveTo(fx2, torsoBot - 6);
        ctx.lineTo(fx2 + (i % 2 ? 4 : -4), torsoBot + 34); ctx.stroke();
      }
    }
    if (design.holster) { // coldre de couro de verdade: costura, ferramenta, fivela, cabo xadrez
      const hx2 = torsoCx + (profile > 0.5 ? Math.sign(s || 1) * torsoW * 0.78 : torsoW * 1.10);
      ctx.save(); ctx.translate(hx2, torsoBot - 30); ctx.rotate(0.13); ctx.scale(0.92, 0.92);
      // tira de suspensao ate o cinto
      ctx.fillStyle = "#5c3a1c"; ctx.strokeStyle = INK; ctx.lineWidth = 7;
      ctx.beginPath(); ctx.roundRect(-16, -78, 34, 52, 8); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#c9a227";
      ctx.beginPath(); ctx.roundRect(-11, -62, 24, 17, 4); ctx.fill(); ctx.stroke();
      if (pose.propR !== "gun" && pose.propL !== "gun") {
        // cabo xadrez (madreperola) saindo do coldre + cao/tambor
        ctx.save(); ctx.translate(4, -58); ctx.rotate(0.42);
        const gripGrad = ctx.createLinearGradient(-20, 0, 20, 0);
        gripGrad.addColorStop(0, "#cfc4ae"); gripGrad.addColorStop(0.5, "#fffaf0");
        gripGrad.addColorStop(1, "#b8ab90");
        ctx.fillStyle = gripGrad; ctx.strokeStyle = INK; ctx.lineWidth = 8;
        ctx.beginPath();
        ctx.moveTo(-19, 26); ctx.quadraticCurveTo(-24, -34, -6, -52);
        ctx.quadraticCurveTo(16, -58, 20, -30);
        ctx.quadraticCurveTo(22, 8, 14, 28); ctx.closePath();
        ctx.fill(); ctx.stroke();
        ctx.save(); ctx.clip();
        ctx.strokeStyle = "rgba(70,58,40,0.55)"; ctx.lineWidth = 3;
        for (let i = -5; i <= 5; i++) {
          ctx.beginPath(); ctx.moveTo(i * 11 - 26, 32); ctx.lineTo(i * 11 + 22, -58); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(i * 11 + 22, 32); ctx.lineTo(i * 11 - 26, -58); ctx.stroke();
        }
        ctx.restore();
        ctx.fillStyle = "#2b2f36";
        ctx.beginPath(); ctx.arc(1, -8, 7, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#d8dde3";
        ctx.beginPath(); ctx.arc(-1, -10, 2.6, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
        // tambor escuro atras do cabo
        ctx.fillStyle = "#23262e"; ctx.strokeStyle = INK; ctx.lineWidth = 7;
        ctx.beginPath(); ctx.ellipse(-16, -44, 17, 24, 0.35, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.strokeStyle = "rgba(200,215,235,0.7)"; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(-21, -52, 9, Math.PI * 0.9, Math.PI * 1.7); ctx.stroke();
      }
      // corpo do coldre com couro trabalhado
      const leather = ctx.createLinearGradient(-36, 0, 38, 0);
      leather.addColorStop(0, "#4e3013"); leather.addColorStop(0.45, "#8a5a2b");
      leather.addColorStop(0.75, "#6e4520"); leather.addColorStop(1, "#3f2710");
      ctx.fillStyle = leather; ctx.strokeStyle = INK; ctx.lineWidth = 9;
      ctx.beginPath();
      ctx.moveTo(-36, -42); ctx.lineTo(38, -42); ctx.lineTo(27, 96);
      ctx.quadraticCurveTo(14, 128, -6, 124);
      ctx.quadraticCurveTo(-27, 118, -30, 88); ctx.closePath();
      ctx.fill(); ctx.stroke();
      // boca reforcada + correia com fivela
      ctx.fillStyle = "#5c3a1c";
      ctx.beginPath(); ctx.roundRect(-38, -48, 78, 30, 9); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#7a4e24";
      ctx.beginPath(); ctx.roundRect(-37, 6, 76, 24, 7); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#c9a227";
      ctx.beginPath(); ctx.roundRect(-13, 9, 27, 18, 4); ctx.fill(); ctx.stroke();
      // costura pespontada clara nas bordas
      ctx.strokeStyle = "#f2e3c6"; ctx.lineWidth = 5; ctx.setLineDash([11, 9]);
      ctx.beginPath();
      ctx.moveTo(-27, -34); ctx.lineTo(-21, 86);
      ctx.quadraticCurveTo(-14, 112, 2, 114);
      ctx.quadraticCurveTo(18, 110, 21, 88); ctx.lineTo(29, -34);
      ctx.stroke();
      ctx.setLineDash([]);
      // ferramenta: circulos gravados no couro
      ctx.strokeStyle = "rgba(46,28,10,0.75)"; ctx.lineWidth = 5;
      for (const [cx3, cy3, r3] of [[0, 52, 15], [-8, 84, 11], [12, 82, 9]]) {
        ctx.beginPath(); ctx.arc(cx3, cy3, r3, 0, Math.PI * 2); ctx.stroke();
        ctx.beginPath(); ctx.arc(cx3, cy3, r3 * 0.45, 0, Math.PI * 2); ctx.stroke();
      }
      // cordao de amarrar na perna
      ctx.strokeStyle = INK; ctx.lineWidth = 6; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(6, 122);
      ctx.quadraticCurveTo(26, 140, 18, 162); ctx.stroke();
      ctx.restore();
    }
  }
  ctx.restore();

  ctx.save();
  ctx.translate(headCx, torsoTop);
  ctx.rotate(lean * 0.55 + (pose.headTilt || 0) * Math.PI / 180);
  ctx.translate(-headCx, -torsoTop);

  if (hBack <= 0.55 && hProfile < 0.8) {
    ctx.fillStyle = "#fffdf6"; ctx.strokeStyle = INK; ctx.lineWidth = 8;
    for (const sd of [-1, 1]) {
      if (hProfile > 0.45 && sd === Math.sign(hs || 1)) continue;
      ctx.beginPath();
      ctx.ellipse(headCx + sd * headRx * 0.99, headCy + 34, 14, 22, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    }
  }
  ctx.fillStyle = "#fffdf6"; ctx.strokeStyle = INK; ctx.lineWidth = 17;
  ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 16;
  ctx.shadowOffsetX = 8; ctx.shadowOffsetY = 10;
  ctx.beginPath();
  ctx.ellipse(headCx, headCy, headRx, headRy, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.shadowColor = "transparent"; ctx.shadowBlur = 0;
  ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 0;
  ctx.stroke();
  ctx.save(); ctx.clip();
  const hg = ctx.createRadialGradient(
    headCx - headRx * 0.35, headCy - headRy * 0.45, 40,
    headCx, headCy, headRx * 1.3);
  hg.addColorStop(0, "rgba(255,255,255,0)");
  hg.addColorStop(0.62, "rgba(120,90,60,0.05)");
  hg.addColorStop(0.88, "rgba(96,72,110,0.16)");
  hg.addColorStop(1, "rgba(70,54,96,0.28)");
  ctx.fillStyle = hg;
  ctx.fillRect(headCx - headRx, headCy - headRy, headRx * 2, headRy * 2);
  // V7 rim de luz na bochecha/testa + sombra cel do lado oposto
  ctx.strokeStyle = pose.rimColor || "rgba(255,216,150,0.78)";
  ctx.lineWidth = 11; ctx.lineCap = "round";
  ctx.beginPath();
  ctx.ellipse(headCx, headCy, headRx - 9, headRy - 9, 0, -1.15, 0.42);
  ctx.stroke();
  ctx.strokeStyle = "rgba(52,56,110,0.30)"; ctx.lineWidth = 20;
  ctx.beginPath();
  ctx.ellipse(headCx, headCy, headRx - 12, headRy - 12, 0, Math.PI * 0.62, Math.PI * 1.22);
  ctx.stroke();
  // oclusao sob o queixo (cabeca assenta no tronco)
  const chin = ctx.createLinearGradient(0, headCy + headRy * 0.55, 0, headCy + headRy);
  chin.addColorStop(0, "rgba(80,58,40,0)"); chin.addColorStop(1, "rgba(80,58,40,0.22)");
  ctx.fillStyle = chin;
  ctx.fillRect(headCx - headRx, headCy + headRy * 0.55, headRx * 2, headRy * 0.45);
  ctx.restore();

  ctx.strokeStyle = INK; ctx.lineWidth = 11; ctx.lineJoin = "round";
  const hairSweep = (color) => {
    const fx = headCx + hs * headRx * 0.16 * hProfile;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(headCx - headRx * 0.99, headCy - headRy * 0.44);
    ctx.quadraticCurveTo(headCx - headRx * 0.92, headCy - headRy * 0.98,
      fx - headRx * 0.18, headCy - headRy * 1.0);
    ctx.quadraticCurveTo(fx + headRx * 0.72, headCy - headRy * 1.02,
      headCx + headRx * 0.99, headCy - headRy * 0.46);
    ctx.quadraticCurveTo(fx + headRx * 0.58, headCy - headRy * 0.64,
      fx + headRx * 0.30, headCy - headRy * 0.52);
    ctx.quadraticCurveTo(fx + headRx * 0.02, headCy - headRy * 0.70,
      fx - headRx * 0.34, headCy - headRy * 0.56);
    ctx.quadraticCurveTo(headCx - headRx * 0.72, headCy - headRy * 0.68,
      headCx - headRx * 0.99, headCy - headRy * 0.44);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  };
  if (pose.noHat) {
    hairSweep(design.hair);
  } else if (design.hat === "hair") {
    hairSweep(design.hair);
  } else if (design.hat === "navhat") {
    ctx.fillStyle = design.hair;
    ctx.beginPath();
    ctx.ellipse(headCx, headCy - headRy * 0.62, headRx * 1.10, 26, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(headCx, headCy - headRy * 0.62, headRx * 0.66, headRy * 0.46, 0, Math.PI, Math.PI * 2);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = design.accent;
    ctx.fillRect(headCx - headRx * 0.66, headCy - headRy * 0.74, headRx * 1.32, 22);
    ctx.strokeRect(headCx - headRx * 0.66, headCy - headRy * 0.74, headRx * 1.32, 22);
    ctx.fillStyle = "#f5b921";
    ctx.beginPath();
    ctx.arc(headCx + hs * headRx * 0.3 * hProfile, headCy - headRy * 0.74 + 11, 11, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
  } else if (design.hat === "headset") {
    hairSweep(design.hair);
    ctx.strokeStyle = INK; ctx.lineWidth = 17;
    ctx.beginPath();
    ctx.ellipse(headCx, headCy - 6, headRx * 1.01, headRy * 1.01, 0, Math.PI * 1.10, Math.PI * 1.90);
    ctx.stroke();
    if (hBack <= 0.55) {
      ctx.fillStyle = "#2b3440"; ctx.strokeStyle = INK; ctx.lineWidth = 8;
      for (const sd of [-1, 1]) {
        if (hProfile > 0.55 && sd !== Math.sign(hs || 1)) continue;
        ctx.beginPath();
        ctx.ellipse(headCx + sd * headRx * 0.99, headCy + 10, 24, 42, 0, 0, Math.PI * 2);
        ctx.fill(); ctx.stroke();
      }
      const micSide = hProfile > 0.3 ? Math.sign(hs || 1) : 1;
      ctx.strokeStyle = INK; ctx.lineWidth = 10;
      ctx.beginPath();
      ctx.moveTo(headCx + micSide * headRx * 0.99, headCy + 46);
      ctx.quadraticCurveTo(headCx + micSide * headRx * 0.82, headCy + 116,
        headCx + micSide * 58, headCy + 122);
      ctx.stroke();
      ctx.fillStyle = INK;
      ctx.beginPath();
      ctx.ellipse(headCx + micSide * 48, headCy + 122, 16, 11, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (design.hat === "cowboy") {
    const hc = design.hatColor || "#8a5a2b";
    // copa com vinco, peca no topo da cabeca
    ctx.fillStyle = hc;
    ctx.beginPath();
    ctx.moveTo(headCx - headRx * 0.56, headCy - headRy * 0.58);
    ctx.quadraticCurveTo(headCx - headRx * 0.54, headCy - headRy * 1.14, headCx - headRx * 0.16, headCy - headRy * 1.10);
    ctx.quadraticCurveTo(headCx, headCy - headRy * 0.98, headCx + headRx * 0.16, headCy - headRy * 1.10);
    ctx.quadraticCurveTo(headCx + headRx * 0.54, headCy - headRy * 1.14, headCx + headRx * 0.56, headCy - headRy * 0.58);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = design.accent; // faixa
    ctx.fillRect(headCx - headRx * 0.56, headCy - headRy * 0.72, headRx * 1.12, 24);
    ctx.strokeRect(headCx - headRx * 0.56, headCy - headRy * 0.72, headRx * 1.12, 24);
    // aba larga com laterais levantadas
    ctx.fillStyle = hc;
    ctx.beginPath();
    ctx.moveTo(headCx - headRx * 1.10, headCy - headRy * 0.78);
    ctx.quadraticCurveTo(headCx - headRx * 0.96, headCy - headRy * 0.42, headCx - headRx * 0.45, headCy - headRy * 0.50);
    ctx.quadraticCurveTo(headCx, headCy - headRy * 0.42, headCx + headRx * 0.45, headCy - headRy * 0.50);
    ctx.quadraticCurveTo(headCx + headRx * 0.96, headCy - headRy * 0.42, headCx + headRx * 1.10, headCy - headRy * 0.78);
    ctx.quadraticCurveTo(headCx + headRx * 0.95, headCy - headRy * 0.58, headCx, headCy - headRy * 0.60);
    ctx.quadraticCurveTo(headCx - headRx * 0.95, headCy - headRy * 0.58, headCx - headRx * 1.10, headCy - headRy * 0.78);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  } else if (design.hat === "visor") {
    hairSweep(design.hair);
    ctx.save(); ctx.translate(headCx, headCy - headRy * 0.66); ctx.rotate(-0.06);
    ctx.fillStyle = "#1e7a4c"; ctx.strokeStyle = INK; ctx.lineWidth = 9;
    ctx.beginPath(); ctx.ellipse(0, 10, headRx * 0.86, 34, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#14532d"; ctx.fillRect(-headRx * 0.62, -26, headRx * 1.24, 30);
    ctx.strokeRect(-headRx * 0.62, -26, headRx * 1.24, 30);
    ctx.restore();
  } else {
    ctx.fillStyle = design.hair;
    ctx.beginPath();
    ctx.ellipse(headCx, headCy - headRy * 0.58, headRx * 0.92, headRy * 0.52, 0, Math.PI * 1.02, Math.PI * 1.98);
    ctx.quadraticCurveTo(headCx, headCy - headRy * 0.78, headCx - headRx * 0.90, headCy - headRy * 0.60);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    if (hBack > 0.45) {
      ctx.strokeStyle = design.accent; ctx.lineWidth = 15;
      ctx.beginPath();
      ctx.moveTo(headCx - headRx * 0.52, headCy - headRy * 0.56);
      ctx.quadraticCurveTo(headCx, headCy - headRy * 0.34, headCx + headRx * 0.52, headCy - headRy * 0.56);
      ctx.stroke();
    } else {
      const brimDir = hProfile > 0.3 ? Math.sign(hs || 1) : 1;
      ctx.fillStyle = design.accent;
      ctx.beginPath();
      ctx.ellipse(headCx + brimDir * headRx * (0.10 + 0.66 * hProfile),
        headCy - headRy * 0.60, 104 * (0.88 + 0.34 * hProfile), 15,
        brimDir * 0.08 * hProfile, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#f5b921";
      ctx.beginPath();
      ctx.arc(headCx + hs * headRx * 0.2 * hProfile, headCy - headRy * 0.88, 13, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    }
  }

  if (hBack <= 0.55) {
    // V6: rosto parametrizado (expressions.js). pose.face e o vetor
    // interpolado do beat; sem ele, cai num neutro (legado removido:
    // nada de carimbo panic/grit fixo por segmento).
    const F = pose.face || { browH:0,browIn:0,browOut:0,browAsym:0,lid:1,
      white:0,pupil:1,yellow:0,gazeX:0,gazeY:0,mouthW:34,smile:0.25,
      open:0,oMouth:0,teeth:0,tremble:0,sweat:0 };
    const blink = pose.blink || 0;
    const tt = pose.t || 0;
    const look = F.gazeX * 13 * hFront;
    const faceX = headCx + hs * headRx * 0.40 * hProfile + look;
    const eyeSpread = 63 * (0.28 + 0.72 * hFront);
    const eyeY = headCy + 10 + F.gazeY * 13;
    ctx.strokeStyle = INK; ctx.fillStyle = INK; ctx.lineCap = "round";
    // sobrancelhas: altura + angulo interno/externo + assimetria
    const browY = headCy - 56 - F.browH * 17;
    ctx.lineWidth = 15;
    for (const sd of [-1, 1]) {
      if (hProfile > 0.58 && sd !== Math.sign(hs || 1)) continue;
      const bx = faceX + sd * eyeSpread;
      const asym = sd > 0 ? F.browAsym : 0;
      ctx.beginPath();
      ctx.moveTo(bx - sd * 34, browY + F.browIn + asym);
      ctx.quadraticCurveTo(bx, browY - 17 + (F.browIn + F.browOut) / 2 + asym,
        bx + sd * 34, browY + F.browOut + asym);
      ctx.stroke();
    }
    // olhos: branco, palpebra, pupila e olhar interpolados; piscada
    // fecha a palpebra de verdade em qualquer variante
    const lid = Math.max(0.04, F.lid * (1 - blink * 0.94));
    for (const sd of [-1, 1]) {
      if (hProfile > 0.58 && sd !== Math.sign(hs || 1)) continue;
      const ex = faceX + sd * eyeSpread;
      if ((F.squeeze || 0) > 0.3) { // olho > < de esforco/dor
        ctx.strokeStyle = INK; ctx.lineWidth = 13; ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(ex - sd * 26, eyeY - 20); ctx.lineTo(ex + sd * 20, eyeY);
        ctx.lineTo(ex - sd * 26, eyeY + 20); ctx.stroke();
        continue;
      }
      const white = Math.min(1, Math.max(0, F.white));
      const rx = 10.5 + white * 19.5;
      const ry = Math.max(2.5, (19 + white * 15) * lid);
      if (white > 0.03) {
        ctx.fillStyle = "#fffdf4"; ctx.strokeStyle = INK; ctx.lineWidth = 7;
        ctx.beginPath(); ctx.ellipse(ex, eyeY, rx, ry, 0, 0, Math.PI * 2);
        ctx.fill(); ctx.stroke();
        if (F.yellow > 0.03) { // anel amarelo: so panicoUnico, 1x
          ctx.save(); ctx.globalAlpha = Math.min(1, F.yellow);
          ctx.strokeStyle = "#e8b93d"; ctx.lineWidth = 9;
          ctx.beginPath(); ctx.ellipse(ex, eyeY, rx * 0.66, ry * 0.66, 0, 0, Math.PI * 2);
          ctx.stroke(); ctx.restore();
        }
        ctx.fillStyle = INK;
        const pr = (4.5 + white * 4.5) * F.pupil;
        ctx.beginPath();
        ctx.ellipse(ex + F.gazeX * rx * 0.38, eyeY + F.gazeY * ry * 0.34,
          pr, pr * 1.25, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(255,255,255,0.9)";
        ctx.beginPath();
        ctx.arc(ex + F.gazeX * rx * 0.38 - pr * 0.3,
          eyeY + F.gazeY * ry * 0.34 - pr * 0.45, Math.max(1.4, pr * 0.28), 0, Math.PI * 2);
        ctx.fill();
      } else {
        // olho-ponto classico, altura segue palpebra/olhar
        ctx.fillStyle = INK;
        ctx.beginPath();
        ctx.ellipse(ex + F.gazeX * 5, eyeY + F.gazeY * 6, rx, ry, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      if (lid < 0.62) { // linha da palpebra meia-fechada/cansada
        ctx.strokeStyle = INK; ctx.lineWidth = 9;
        ctx.beginPath();
        ctx.moveTo(ex - rx - 3, eyeY - ry - 2);
        ctx.quadraticCurveTo(ex, eyeY - ry + 9, ex + rx + 3, eyeY - ry - 2);
        ctx.stroke();
      }
    }
    // boca: camadas com peso (arco / aberta / O / dente cerrado),
    // tremor e fala somados; transicao entre variantes e suave
    const my = headCy + 84;
    const talk = pose.mouth || 0;
    const openW = Math.min(1, F.open + talk * 0.55);
    const oW = Math.min(1, F.oMouth) * (1 - openW * 0.6);
    const teethW = Math.min(1, F.teeth);
    const arcW = Math.max(0, 1 - openW - oW - teethW);
    const trem = F.tremble * Math.sin(tt * 26 + (pose.phase || 0) * 20) * 3.2;
    ctx.lineWidth = 11; ctx.strokeStyle = INK;
    if (arcW > 0.03) {
      ctx.save(); ctx.globalAlpha = arcW;
      ctx.beginPath();
      const w = F.mouthW, curve = F.smile * 24;
      if (F.tremble > 0.25) { // boca ondulada tremendo
        ctx.moveTo(faceX - w, my + 8 + trem);
        ctx.quadraticCurveTo(faceX - w * 0.45, my + 8 - curve * 0.4 - 7 - trem,
          faceX - w * 0.1, my + 10 - curve * 0.35 + trem);
        ctx.quadraticCurveTo(faceX + w * 0.35, my + 12 - curve * 0.3 - trem,
          faceX + w, my + 8 - curve * 0.55 + trem);
      } else {
        ctx.moveTo(faceX - w, my + 6 - curve * 0.45);
        ctx.quadraticCurveTo(faceX, my + 6 + curve, faceX + w, my + 6 - curve * 0.45);
      }
      ctx.stroke(); ctx.restore();
    }
    if (openW > 0.03) {
      ctx.save(); ctx.globalAlpha = Math.min(1, openW + 0.25);
      ctx.fillStyle = "#5e1f16"; ctx.lineWidth = 9;
      const rw = F.mouthW * (0.72 + openW * 0.3), rh = 7 + openW * 30;
      ctx.beginPath(); ctx.ellipse(faceX, my + 8 + rh * 0.35, rw, rh, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
      if (F.smile > 0.35) { // lingua no riso
        ctx.fillStyle = "#e77a9b";
        ctx.beginPath(); ctx.ellipse(faceX, my + 8 + rh * 0.95, rw * 0.55, rh * 0.42, 0, 0, Math.PI);
        ctx.fill();
      }
      ctx.fillStyle = "#fff"; // dentes de cima
      ctx.beginPath(); ctx.ellipse(faceX, my + 8 - rh * 0.55, rw * 0.82, rh * 0.34, 0, 0, Math.PI);
      ctx.fill();
      ctx.restore();
    }
    if (oW > 0.03) {
      ctx.save(); ctx.globalAlpha = Math.min(1, oW + 0.2);
      ctx.fillStyle = "#5e1f16"; ctx.lineWidth = 9;
      const r = 10 + oW * 9;
      ctx.beginPath(); ctx.ellipse(faceX + trem * 0.4, my + 10, r * 0.8, r, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke(); ctx.restore();
    }
    if (teethW > 0.03) { // dente cerrado: so panicoUnico, 1x
      ctx.save(); ctx.globalAlpha = teethW;
      ctx.fillStyle = "#fff"; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.roundRect(faceX - 40 + trem * 0.5, my - 6, 80, 34, 10);
      ctx.fill(); ctx.stroke();
      ctx.lineWidth = 6; ctx.beginPath();
      ctx.moveTo(faceX - 40 + trem * 0.5, my + 11); ctx.lineTo(faceX + 40 + trem * 0.5, my + 11);
      for (const dx of [-20, 0, 20]) {
        ctx.moveTo(faceX + dx + trem * 0.5, my - 6);
        ctx.lineTo(faceX + dx + trem * 0.5, my + 28);
      }
      ctx.stroke(); ctx.restore();
    }
    if ((F.vein || 0) > 0.3) { // marca de veia na testa (esforco)
      ctx.strokeStyle = "#c0392b"; ctx.lineWidth = 8; ctx.lineCap = "round";
      const vx = faceX + eyeSpread * 0.55, vy = headCy - 92;
      ctx.beginPath();
      ctx.moveTo(vx - 16, vy - 16); ctx.quadraticCurveTo(vx, vy - 4, vx + 16, vy - 16);
      ctx.moveTo(vx - 16, vy + 16); ctx.quadraticCurveTo(vx, vy + 4, vx + 16, vy + 16);
      ctx.moveTo(vx, vy - 18); ctx.lineTo(vx, vy + 18); ctx.stroke();
    }
    if ((F.tear || 0) > 0.3) { // lagrima voando da bochecha
      for (const sd of [-1, 1]) {
        const ph2 = (tt * 1.4 + (sd > 0 ? 0.5 : 0)) % 1;
        const tx2 = faceX + sd * (eyeSpread + 34 + ph2 * 55);
        const ty2 = eyeY + 34 + ph2 * 62;
        ctx.save(); ctx.translate(tx2, ty2); ctx.rotate(sd * 0.6);
        ctx.globalAlpha = (1 - ph2 * 0.5) * Math.min(1, F.tear);
        ctx.fillStyle = "#8fdcff"; ctx.strokeStyle = INK; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.moveTo(0, -20);
        ctx.quadraticCurveTo(14, 6, 9, 16); ctx.quadraticCurveTo(0, 24, -9, 16);
        ctx.quadraticCurveTo(-14, 6, 0, -20); ctx.fill(); ctx.stroke();
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    }
    if (design.mustache && hBack <= 0.55) {
      ctx.fillStyle = design.mustache; ctx.strokeStyle = INK; ctx.lineWidth = 7;
      for (const sd of [-1, 1]) {
        ctx.beginPath();
        ctx.moveTo(faceX, my - 26);
        ctx.quadraticCurveTo(faceX + sd * 54, my - 44, faceX + sd * 74, my - 10);
        ctx.quadraticCurveTo(faceX + sd * 40, my - 4, faceX, my - 10);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }
    }
    if (design.straw && hBack <= 0.55) {
      ctx.strokeStyle = "#d9b45b"; ctx.lineWidth = 15;
      ctx.beginPath(); ctx.moveTo(faceX + 30, my + 16);
      ctx.lineTo(faceX + 128, my - 38); ctx.stroke();
      ctx.strokeStyle = INK; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(faceX + 30, my + 21);
      ctx.lineTo(faceX + 128, my - 31); ctx.stroke();
    }
    if (design.glasses) {
      ctx.strokeStyle = INK; ctx.lineWidth = 8;
      for (const sd of [-1, 1]) {
        if (hProfile > 0.58 && sd !== Math.sign(hs || 1)) continue;
        ctx.beginPath(); ctx.arc(faceX + sd * eyeSpread, eyeY, 41, 0, Math.PI * 2); ctx.stroke();
      }
      if (hProfile <= 0.58) {
        ctx.beginPath();
        ctx.moveTo(faceX - eyeSpread + 41, eyeY - 6);
        ctx.lineTo(faceX + eyeSpread - 41, eyeY - 6);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(faceX + Math.sign(hs || 1) * 38, eyeY - 8);
        ctx.lineTo(headCx - Math.sign(hs || 1) * headRx * 0.55, eyeY - 18);
        ctx.stroke();
      }
    }
    if (F.sweat > 0.05) {
      // gotas de suor VOANDO ao redor da cabeca, animadas
      const tt = pose.t || 0;
      const n = F.sweat > 1 ? 7 : 4;
      for (let i = 0; i < n; i++) {
        const ph = (tt * 1.7 + i / n) % 1;
        const side = i % 2 ? 1 : -1;
        const sx = headCx + side * (headRx * 0.82 + ph * 105);
        const sy = headCy - headRy * 0.08 + ph * ph * 170 - Math.sin(ph * Math.PI) * 46
          + (i % 3) * 34;
        const sc = 1.15 - ph * 0.45;
        ctx.save();
        ctx.translate(sx, sy); ctx.rotate(side * (0.5 + ph * 0.7)); ctx.scale(sc, sc);
        ctx.globalAlpha = 1 - ph * 0.35;
        ctx.fillStyle = "#8fdcff"; ctx.strokeStyle = INK; ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.moveTo(0, -30);
        ctx.quadraticCurveTo(20, 8, 13, 24);
        ctx.quadraticCurveTo(0, 36, -13, 24);
        ctx.quadraticCurveTo(-20, 8, 0, -30);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = "rgba(255,255,255,0.85)";
        ctx.beginPath(); ctx.ellipse(-5, 12, 4.5, 8, 0.4, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    }
    if (hProfile > 0.42) {
      const dir = Math.sign(hs || 1);
      ctx.strokeStyle = INK; ctx.lineWidth = 9;
      ctx.beginPath();
      ctx.arc(headCx + dir * headRx * 0.93, headCy + 44, 17,
        dir > 0 ? -Math.PI * 0.42 : Math.PI * 0.58,
        dir > 0 ? Math.PI * 0.42 : Math.PI * 1.42);
      ctx.stroke();
    }
  }
  ctx.restore();

  if (!pose.inBag) {
    ctx.save();
    ctx.translate(320, HIP_Y); ctx.rotate(lean); ctx.translate(-320, -HIP_Y);
    if (s >= 0) handR = drawArm(shR, pose.armR || [490, 800], 1, false);
    else handL = drawArm(shL, pose.armL || [150, 800], -1, false);
    // objeto na mao de verdade: desenhado na posicao exata da mao
    const drawGun = (hx, hy, ang) => {
      ctx.save(); ctx.translate(hx, hy); ctx.rotate(ang); ctx.scale(1.5, 1.5);
      ctx.fillStyle = "#3a2a16"; ctx.strokeStyle = INK; ctx.lineWidth = 8;
      ctx.beginPath(); ctx.ellipse(-6, 26, 17, 34, 0.28, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#9aa3ad";
      ctx.fillRect(-16, -22, 118, 30); ctx.strokeRect(-16, -22, 118, 30);
      ctx.fillStyle = "#6b7480"; ctx.fillRect(66, -22, 36, 30); ctx.strokeRect(66, -22, 36, 30);
      ctx.fillStyle = "#2b2f36"; ctx.beginPath(); ctx.arc(96, -7, 8, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#7d8794";
      ctx.beginPath(); ctx.arc(6, 2, 25, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#454d57";
      for (let i = 0; i < 6; i++) {
        ctx.beginPath();
        ctx.arc(6 + Math.cos(i * 1.047) * 14, 2 + Math.sin(i * 1.047) * 14, 5.5, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.strokeStyle = INK; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.moveTo(88, -22); ctx.lineTo(88, -36); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-14, -22); ctx.quadraticCurveTo(-34, -34, -30, -8); ctx.stroke();
      ctx.restore();
    };
    const drawMug = (hx, hy) => {
      ctx.save(); ctx.translate(hx, hy);
      ctx.fillStyle = "#d98a1f"; ctx.strokeStyle = INK; ctx.lineWidth = 8;
      ctx.beginPath(); ctx.roundRect(-30, -34, 60, 76, 8); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = INK; ctx.lineWidth = 10;
      ctx.beginPath(); ctx.arc(40, 2, 22, -1.2, 1.2); ctx.stroke();
      ctx.fillStyle = "#fff6e0"; ctx.lineWidth = 7;
      for (const [fx3, fy3, fr] of [[-20, -38, 17], [2, -48, 21], [24, -38, 16]]) {
        ctx.beginPath(); ctx.arc(fx3, fy3, fr, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
      ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.fillRect(-20, -24, 12, 56);
      ctx.restore();
    };
    const drawPhone = (hx, hy) => {
      ctx.save(); ctx.translate(hx, hy); ctx.rotate(-0.18); ctx.scale(1.35, 1.35);
      ctx.fillStyle = "#14181f"; ctx.strokeStyle = INK; ctx.lineWidth = 8;
      ctx.beginPath(); ctx.roundRect(-34, -64, 68, 128, 13); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#9fd8ff"; ctx.fillRect(-26, -54, 52, 104);
      ctx.fillStyle = "#2e6fb7"; ctx.fillRect(-26, -54, 52, 18);
      ctx.fillStyle = "#fff";
      for (let i = 0; i < 3; i++) ctx.fillRect(-18, -26 + i * 24, 36 - i * 7, 9);
      ctx.restore();
    };
    const prop = (kind, hand, side) => {
      if (!kind || !hand) return;
      if (kind === "gun") drawGun(hand[0], hand[1], pose.gunAngle !== undefined ? pose.gunAngle : (side > 0 ? -0.12 : Math.PI + 0.12));
      else if (kind === "mug") drawMug(hand[0], hand[1]);
      else if (kind === "phone") drawPhone(hand[0], hand[1]);
    };
    if (!pose.hero3d) {
      prop(pose.propL, handL, -1);
      prop(pose.propR, handR, 1);
    }
    ctx.restore();
  }
  return { handL, handR };
}

export const NEWGUY = { hat: "hair", hair: "#8a5a2b", top: "#f2b705", topDark: "#c99304", shirt: "#fff3d6", accent: "#2e6fb7", belt: "#3a2a16", patch: "#2e6fb7", boot: "#5c3d1e" };
export const CAPTAIN = { hat: "cap", hair: "#22304a", top: "#c0392b", topDark: "#96281b", shirt: "#f2f0e6", accent: "#22304a", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a" };
export const NAVIGATOR = { hat: "navhat", hair: "#6e4520", top: "#7d3c98", topDark: "#5e2c74", shirt: "#f5eef8", accent: "#4a235a", belt: "#2b1a12", glasses: true, patch: "#9fd0ff", boot: "#3a2a4a" };
export const CONTROLLER = { hat: "headset", hair: "#1d1d22", top: "#eef1f4", topDark: "#c9d2da", shirt: "#dfe7ee", accent: "#c0392b", belt: "#333a44", patch: "#c0392b", boot: "#22282f" };
export const OPERATOR = { hat: "hair", hair: "#4a2f1a", top: "#2e6fb7", topDark: "#20507f", shirt: "#eaf2fa", accent: "#f2b705", belt: "#2b1a12", patch: "#f5b921", boot: "#22304a" };

export const EDDIE = { hat: "cowboy", hatColor: "#c9a35c", hair: "#6e4520", top: "#7a4a26", topDark: "#5c3517", shirt: "#1f8a8a", accent: "#3a2a16", belt: "#3a2a16", patch: "#c9a35c", boot: "#4a2f1a", coat: true, holster: true, mustache: "#4a2f1a", straw: true };
export const RED = { hat: "cowboy", hatColor: "#1d1d22", hair: "#1d1d22", top: "#c0272d", topDark: "#8f1d22", shirt: "#f2e3c6", accent: "#7a161c", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", fringe: true, holster: true, bandolier: true };
export const BEERGUY = { hat: "hair", hair: "#6b6f76", top: "#2e9e4f", topDark: "#1f7a3a", shirt: "#f2ecd8", accent: "#8a5a2b", belt: "#3a2a16", patch: "#f5b921", boot: "#4a2f1a" };
export const RIDER1 = { hat: "cowboy", hatColor: "#1d1d22", hair: "#1d1d22", top: "#e85d8a", topDark: "#c23a68", shirt: "#f5eef8", accent: "#2b1a12", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", holster: true };
export const RIDER2 = { hat: "cowboy", hatColor: "#c9a35c", hair: "#4a2f1a", top: "#2e6fb7", topDark: "#20507f", shirt: "#f2b705", accent: "#3a2a16", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", holster: true };
export const RIDER3 = { hat: "cowboy", hatColor: "#3a2a16", hair: "#1d1d22", top: "#e8871e", topDark: "#c96a10", shirt: "#fff3d6", accent: "#2b1a12", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", holster: true };
export const POKER1 = { hat: "cowboy", hatColor: "#6e4520", hair: "#4a2f1a", top: "#7d3c98", topDark: "#5e2c74", shirt: "#f5eef8", accent: "#3a2a16", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", glasses: true };
export const POKER2 = { hat: "cowboy", hatColor: "#3a2a16", hair: "#1d1d22", top: "#d9a514", topDark: "#b0820e", shirt: "#fff3d6", accent: "#7a4a26", belt: "#2b1a12", patch: "#c0272d", boot: "#33241a", mustache: "#1d1d22" };
export const TELEGRAFISTA = { hat: "visor", hair: "#1d1d22", top: "#c0272d", topDark: "#8f1d22", shirt: "#f2e3c6", accent: "#1e7a4c", belt: "#2b1a12", patch: "#f5b921", boot: "#33241a", glasses: true };

// Designs do episodio 01 dinossauros (mesmo rig, figurinos novos)
export const CITIZEN = { kind: "citizen", hat: "hair", hair: "#2b2118", top: "#2e6fb7", topDark: "#20507f", shirt: "#eaf2fa", accent: "#f2b705", belt: "#2b1a12", patch: "#f5b921", boot: "#22304a" };
export const CITIZEN2 = { kind: "citizen", hat: "hair", hair: "#8a5a2b", top: "#e85d8a", topDark: "#c23a68", shirt: "#fff3d6", accent: "#2e6fb7", belt: "#2b1a12", patch: "#ffffff", boot: "#4a2f1a" };
export const SOLDIER = { kind: "soldier", hat: "cap", hair: "#3a4a2a", top: "#4a6b35", topDark: "#36512a", shirt: "#6b7f4a", accent: "#2e4020", belt: "#2b1a12", patch: "#f5b921", boot: "#22282f" };
export const SCIENTIST = { kind: "scientist", hat: "hair", hair: "#6b6f76", top: "#eef1f4", topDark: "#c9d2da", shirt: "#1f8a8a", accent: "#c0392b", belt: "#333a44", patch: "#1f8a8a", boot: "#22282f", glasses: true };
export const FARMER = { kind: "farmer", hat: "cowboy", hatColor: "#d9b96a", hair: "#4a2f1a", top: "#2e9e4f", topDark: "#1f7a3a", shirt: "#f2ecd8", accent: "#8a5a2b", belt: "#3a2a16", patch: "#f5b921", boot: "#4a2f1a" };
export const OPERATOR_D = { kind: "operator", hat: "headset", hair: "#1d1d22", top: "#22304a", topDark: "#182238", shirt: "#9fd0ff", accent: "#f2b705", belt: "#333a44", patch: "#f5b921", boot: "#22282f" };
export const TOURIST = { kind: "tourist", hat: "cap", hair: "#c0392b", top: "#f2b705", topDark: "#c99304", shirt: "#ffffff", accent: "#c0392b", belt: "#2b1a12", patch: "#2e6fb7", boot: "#5c3d1e" };
export const TOURIST2 = { kind: "tourist", hat: "hair", hair: "#1d1d22", top: "#1f8a8a", topDark: "#14665f", shirt: "#fff3d6", accent: "#f2b705", belt: "#2b1a12", patch: "#ffffff", boot: "#33241a" };
export const KID = { kind: "kid", hat: "cap", hair: "#8a5a2b", top: "#e8871e", topDark: "#c96a10", shirt: "#ffffff", accent: "#2e6fb7", belt: "#2b1a12", patch: "#ffffff", boot: "#22304a" };
