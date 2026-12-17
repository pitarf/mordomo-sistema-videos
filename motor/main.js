// Motor genérico dirigido pelo plano de cenas (contrato do painel).
// Boneco 2D cartoon (rig próprio das provas V4-V7) dentro de cenário 3D
// com objetos acabados construídos como peças completas (casa com porta,
// janela com caixilho e telhado; carro com roda, vidro e farol; cone com
// base e faixa refletiva; relógio com ponteiros etc.). Ser vivo é 2D.
// Render determinístico: tudo é função de t. window.renderFrame(t).
import * as THREE from "three";
import { drawCharacter, CITIZEN, CITIZEN2, SCIENTIST, TOURIST, CHAR_W, CHAR_H } from "./characters.js";

console.log("[motor] plano");
const plano = await (await fetch("/plano.json")).json();
const beats = plano.beats;
export const DURATION = plano.duracao_s;
window.DURATION = DURATION;

const W = 720, H = 1280;
const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true });
renderer.setSize(W, H);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
document.body.appendChild(renderer.domElement);
const overlay = document.createElement("canvas"); overlay.width = W; overlay.height = H;
const octx = overlay.getContext("2d");

console.log("[motor] cena");
const scene = new THREE.Scene();
const textoTodo = (plano.ideia + " " + (plano.cenario || "") + " " +
  beats.map(b => b.frase + " " + b.objeto_heroi).join(" ")).toLowerCase();
const noite = /noite|lua|estrela|espaço|espaco|astronauta/.test(textoTodo);
const praia = /praia|mar\b|oceano|ilha|barco|navio/.test(textoTodo);
const campo = /campo|fazenda|floresta|reserva|árvore|arvore|plantação/.test(textoTodo);
scene.fog = new THREE.Fog(noite ? 0x16233f : 0xcfe4ee, 30, 95);

// céu em gradiente com sol/lua
const skyU = {
  uTop: { value: new THREE.Color(noite ? 0x0b1633 : 0x2e7cd6) },
  uMid: { value: new THREE.Color(noite ? 0x1d3468 : 0x8ec9e8) },
  uBot: { value: new THREE.Color(noite ? 0x3a4a7a : 0xf6e3bb) },
};
scene.add(new THREE.Mesh(new THREE.SphereGeometry(170, 24, 16), new THREE.ShaderMaterial({
  uniforms: skyU, side: THREE.BackSide, depthWrite: false, fog: false,
  vertexShader: "varying vec3 vP; void main(){ vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }",
  fragmentShader: `uniform vec3 uTop; uniform vec3 uMid; uniform vec3 uBot; varying vec3 vP;
    void main(){ float h=normalize(vP).y;
      vec3 c = h>0.08 ? mix(uMid,uTop,smoothstep(0.08,0.6,h)) : mix(uBot,uMid,smoothstep(-0.1,0.08,h));
      gl_FragColor=vec4(c,1.0); }`,
})));

const camera = new THREE.PerspectiveCamera(55, W / H, 0.05, 320);
scene.add(new THREE.HemisphereLight(noite ? 0x8fb4ff : 0xcfe8ff, 0x8a6a42, noite ? 0.55 : 0.85));
const sun = new THREE.DirectionalLight(noite ? 0xbdd4ff : 0xfff2dc, noite ? 1.5 : 2.6);
sun.position.set(9, 14, 7); sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -18, right: 18, top: 18, bottom: -18 });
sun.shadow.bias = -0.0002; sun.shadow.normalBias = 0.04; sun.shadow.radius = 4;
scene.add(sun, sun.target);
const rim = new THREE.DirectionalLight(0xffc98a, 0.7); rim.position.set(-8, 5, -9); scene.add(rim);

const M = (c, r = 0.85, extra = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: r, ...extra });
function box(w, h, d, mat, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
}
function cyl(rt, rb, h, mat, x = 0, y = 0, z = 0, seg = 24) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat);
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
}
function canvasTex(w, h, draw) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  draw(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
const seedRand = s => { let x = (s * 2654435761) >>> 0; return () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0; return x / 4294967296; }; };

// ---------- chão texturizado ----------
const groundTex = canvasTex(512, 512, (g, w, h) => {
  const rnd = seedRand(7);
  g.fillStyle = praia ? "#e8d29a" : campo ? "#5d9c46" : "#4b4f57"; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 9000; i++) {
    g.fillStyle = `rgba(${praia ? "190,160,90" : campo ? "40,110,40" : "20,22,26"},${0.12 + rnd() * 0.25})`;
    g.fillRect(rnd() * w, rnd() * h, 2 + rnd() * 4, 2 + rnd() * 4);
  }
  if (!praia && !campo) { // faixa da rua
    g.fillStyle = "#f5c542"; for (let x = 0; x < w; x += 86) g.fillRect(x, h / 2 - 5, 46, 10);
  }
});
groundTex.wrapS = groundTex.wrapT = THREE.RepeatWrapping; groundTex.repeat.set(6, 6);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(90, 90),
  new THREE.MeshStandardMaterial({ map: groundTex, roughness: 0.95 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
if (praia) { // mar atrás, com brilho
  const sea = new THREE.Mesh(new THREE.PlaneGeometry(160, 46),
    M(0x1d7fb8, 0.25, { metalness: 0.35 }));
  sea.rotation.x = -Math.PI / 2; sea.position.set(0, 0.02, -34); scene.add(sea);
}

// ---------- peças acabadas ----------
function casa(wall, roof) {
  const g = new THREE.Group();
  g.add(box(4.4, 3.1, 3.6, M(wall), 0, 1.55, 0));
  const telhado = new THREE.Mesh(new THREE.ConeGeometry(3.6, 1.9, 4), M(roof, 0.9));
  telhado.position.y = 4.05; telhado.rotation.y = Math.PI / 4; telhado.scale.set(1.18, 1, 0.98);
  telhado.castShadow = true; g.add(telhado);
  const porta = box(0.92, 1.95, 0.1, M(0x6b4423, 0.7), -1.1, 0.98, 1.83); g.add(porta);
  const mac = new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 10), M(0xd9a514, 0.35, { metalness: 0.8 }));
  mac.position.set(-0.78, 0.98, 1.92); g.add(mac);
  for (const dx of [0.75, 1.65]) for (const dy of [1.15, 2.35]) {
    g.add(box(0.78, 0.86, 0.08, M(0xf2ead8), dx, dy, 1.82));
    g.add(box(0.64, 0.72, 0.1, M(noite ? 0xffc96b : 0x9fd4ef, 0.15,
      noite ? { emissive: 0xff9d2e, emissiveIntensity: 0.85 } : { metalness: 0.4 }), dx, dy, 1.83));
    g.add(box(0.05, 0.72, 0.11, M(0xf2ead8), dx, dy, 1.84));
  }
  g.add(box(4.7, 0.22, 3.9, M(0x9a938a), 0, 0.11, 0)); // base
  return g;
}
function predio(cor, alt, janelas) {
  const g = new THREE.Group();
  g.add(box(4.6, alt, 4, M(cor), 0, alt / 2, 0));
  g.add(box(4.9, 0.35, 4.3, M(0x555b63), 0, alt + 0.17, 0));
  const rnd = seedRand(alt * 13 | 0);
  for (let f = 0; f < Math.floor(alt / 1.7); f++) for (let c = 0; c < 3; c++) {
    const acesa = noite && rnd() > 0.45;
    g.add(box(0.85, 1.05, 0.07, M(acesa ? 0xffc96b : 0x87b8d4, 0.18,
      acesa ? { emissive: 0xff9d2e, emissiveIntensity: 0.9 } : { metalness: 0.45 }),
      -1.4 + c * 1.4, 1.3 + f * 1.7, 2.02));
  }
  return g;
}
function arvore(s = 1) {
  const g = new THREE.Group();
  const tronco = cyl(0.13, 0.24, 1.9, M(0x6b4a2f, 0.95), 0, 0.95, 0, 10); g.add(tronco);
  const rnd = seedRand((s * 977) | 0);
  for (let i = 0; i < 6; i++) {
    const copa = new THREE.Mesh(new THREE.IcosahedronGeometry(0.85 + rnd() * 0.55, 1),
      M([0x3f8f3a, 0x4da344, 0x357a33][i % 3], 0.95, { flatShading: true }));
    copa.position.set((rnd() - 0.5) * 1.5, 2.3 + rnd() * 1.2, (rnd() - 0.5) * 1.5);
    copa.castShadow = true; g.add(copa);
  }
  g.scale.setScalar(s); return g;
}
function poste() {
  const g = new THREE.Group();
  g.add(cyl(0.06, 0.09, 4.6, M(0x3c4148, 0.6, { metalness: 0.5 }), 0, 2.3, 0, 12));
  g.add(box(1.1, 0.09, 0.09, M(0x3c4148), 0.45, 4.55, 0));
  const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.17, 16, 12),
    M(0xffe2a8, 0.3, { emissive: 0xffb84d, emissiveIntensity: noite ? 2.2 : 0.25 }));
  lamp.position.set(0.95, 4.42, 0); g.add(lamp);
  if (noite) { const p = new THREE.PointLight(0xffb84d, 14, 11); p.position.copy(lamp.position); g.add(p); }
  return g;
}
function carro(cor) {
  const g = new THREE.Group();
  const corpo = box(3.5, 0.78, 1.65, M(cor, 0.32, { metalness: 0.55 }), 0, 0.72, 0); g.add(corpo);
  g.add(box(1.9, 0.68, 1.5, M(0x22303c, 0.12, { metalness: 0.6 }), -0.15, 1.42, 0));
  g.add(box(2.0, 0.1, 1.56, M(cor, 0.32, { metalness: 0.55 }), -0.15, 1.8, 0));
  for (const [x, z] of [[-1.15, 0.83], [1.15, 0.83], [-1.15, -0.83], [1.15, -0.83]]) {
    const roda = cyl(0.4, 0.4, 0.24, M(0x181a1d, 0.9), x, 0.4, z, 24);
    roda.rotation.x = Math.PI / 2; g.add(roda);
    const calota = cyl(0.19, 0.19, 0.26, M(0xc9ced4, 0.3, { metalness: 0.8 }), x, 0.4, z, 18);
    calota.rotation.x = Math.PI / 2; g.add(calota);
  }
  for (const z of [-0.55, 0.55]) {
    const farol = new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 10),
      M(0xfff3c4, 0.2, { emissive: 0xffdf8a, emissiveIntensity: noite ? 2.4 : 0.5 }));
    farol.position.set(1.76, 0.82, z); g.add(farol);
    g.add(box(0.06, 0.2, 0.34, M(0xc0272d, 0.3, { emissive: 0x7a0f14, emissiveIntensity: 0.6 }), -1.76, 0.82, z));
  }
  return g;
}
function coneTransito() {
  const g = new THREE.Group();
  g.add(box(0.85, 0.09, 0.85, M(0xd95f1e, 0.8), 0, 0.045, 0));
  const corpo = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.4, 1.05, 26), M(0xf26d21, 0.65));
  corpo.position.y = 0.62; corpo.castShadow = true; g.add(corpo);
  const faixa = new THREE.Mesh(new THREE.CylinderGeometry(0.225, 0.3, 0.26, 26),
    M(0xf4f6f8, 0.35, { emissive: 0x888888, emissiveIntensity: 0.25 }));
  faixa.position.y = 0.68; g.add(faixa);
  const topo = new THREE.Mesh(new THREE.SphereGeometry(0.1, 14, 10), M(0xf26d21, 0.65));
  topo.position.y = 1.15; g.add(topo);
  return g;
}
function placa(texto, sub) {
  const tex = canvasTex(640, 420, (g, w, h) => {
    g.fillStyle = "#fdf6e3"; g.fillRect(0, 0, w, h);
    g.strokeStyle = "#8a2be2"; g.lineWidth = 14; g.strokeRect(10, 10, w - 20, h - 20);
    g.fillStyle = "#1d1d2b"; g.textAlign = "center";
    g.font = "900 58px DejaVu Sans, sans-serif";
    const palavras = texto.toUpperCase().split(" "); let linha = "", y = 120;
    for (const p of palavras) {
      if ((linha + " " + p).length > 16) { g.fillText(linha, w / 2, y); y += 66; linha = p; }
      else linha = (linha + " " + p).trim();
    }
    g.fillText(linha, w / 2, y);
    g.fillStyle = "#c0272d"; g.font = "700 40px DejaVu Sans, sans-serif";
    g.fillText(sub || "", w / 2, h - 52);
  });
  const g = new THREE.Group();
  g.add(box(2.5, 1.65, 0.09, new THREE.MeshStandardMaterial({ map: tex, roughness: 0.7 }), 0, 1.55, 0));
  g.add(cyl(0.05, 0.05, 1.5, M(0x6b4a2f), -0.9, 0.4, -0.08, 10));
  g.add(cyl(0.05, 0.05, 1.5, M(0x6b4a2f), 0.9, 0.4, -0.08, 10));
  return g;
}

console.log("[motor] cenario");
// cenário em camadas
const mundo = new THREE.Group(); scene.add(mundo);
{
  const rnd = seedRand(42);
  // fundo distante: morros
  for (let i = 0; i < 7; i++) {
    const morro = new THREE.Mesh(new THREE.ConeGeometry(16 + rnd() * 12, 9 + rnd() * 7, 7),
      M(noite ? 0x24365e : 0x6f9e7a, 1, { flatShading: true }));
    morro.position.set(-55 + i * 18, 2.5, -52 - rnd() * 14); mundo.add(morro);
  }
  if (campo || praia) {
    for (let i = 0; i < 14; i++) {
      const a = arvore(0.9 + rnd() * 1.1);
      a.position.set(-20 + rnd() * 40, 0, -9 - rnd() * 16); mundo.add(a);
    }
    const c1 = casa(0xf3e2c2, 0xb3543a); c1.position.set(-8.5, 0, -11); c1.rotation.y = 0.35; mundo.add(c1);
    const c2 = casa(0xdcebf5, 0x5a6b7a); c2.position.set(9.5, 0, -13); c2.rotation.y = -0.3; mundo.add(c2);
  } else {
    const cores = [0xc9d4de, 0xe8d9b8, 0xb8c8d8, 0xf0e0cc, 0xaFC2d4];
    for (let i = 0; i < 8; i++) {
      const p = predio(cores[i % cores.length], 7 + rnd() * 9);
      p.position.set(-24 + i * 6.8, 0, -16 - rnd() * 7); mundo.add(p);
    }
    const c1 = casa(0xf3e2c2, 0xb3543a); c1.position.set(-9, 0, -9.5); c1.rotation.y = 0.3; mundo.add(c1);
    const c2 = casa(0xf6d9d9, 0x7a4a5a); c2.position.set(10, 0, -10.5); c2.rotation.y = -0.35; mundo.add(c2);
    for (const x of [-6.5, 6.5]) { const a = arvore(1.15); a.position.set(x, 0, -6.5); mundo.add(a); }
    const car = carro(0xc0272d); car.position.set(-5.6, 0, -4.6); car.rotation.y = 0.12; mundo.add(car);
    const car2 = carro(0x2e6fb7); car2.position.set(7.2, 0, -7.5); car2.rotation.y = -0.2; mundo.add(car2);
  }
  for (const x of [-4.6, 4.8]) { const p = poste(); p.position.set(x, 0, -3.4); mundo.add(p); }
  const cone = coneTransito(); cone.position.set(2.9, 0, 2.6); cone.scale.setScalar(1.25); mundo.add(cone);
  const cone2 = coneTransito(); cone2.position.set(-3.4, 0, 1.4); mundo.add(cone2);
  // nuvens / estrelas
  if (noite) {
    const geo = new THREE.BufferGeometry(); const pos = [];
    for (let i = 0; i < 500; i++) pos.push((rnd() - 0.5) * 240, 18 + rnd() * 70, -60 - rnd() * 60);
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.55, fog: false })));
    const lua = new THREE.Mesh(new THREE.SphereGeometry(4.2, 32, 24),
      M(0xf4ecd8, 0.9, { emissive: 0xd8cba0, emissiveIntensity: 0.55 }));
    lua.position.set(17, 21, -55); scene.add(lua);
  } else {
    for (let i = 0; i < 9; i++) {
      const nuvem = new THREE.Group();
      for (let j = 0; j < 4; j++) {
        const b = new THREE.Mesh(new THREE.SphereGeometry(1.4 + rnd() * 1.4, 14, 10),
          M(0xffffff, 1, { emissive: 0xffffff, emissiveIntensity: 0.35 }));
        b.position.set(j * 1.7 - 2.5, rnd() * 0.6, 0); b.scale.y = 0.55; nuvem.add(b);
      }
      nuvem.position.set(-34 + rnd() * 68, 13 + rnd() * 8, -38 - rnd() * 18); mundo.add(nuvem);
    }
  }
}

// ---------- objetos-herói ----------
function heroiRelogio() {
  const g = new THREE.Group();
  const aro = new THREE.Mesh(new THREE.TorusGeometry(1.05, 0.16, 16, 40),
    M(0xd9a514, 0.3, { metalness: 0.85 })); aro.castShadow = true; g.add(aro);
  const mostrador = cyl(1.02, 1.02, 0.12, M(0xfdf8ec, 0.5), 0, 0, -0.02, 40);
  mostrador.rotation.x = Math.PI / 2; g.add(mostrador);
  for (let i = 0; i < 12; i++) {
    const a = i / 12 * Math.PI * 2;
    g.add(box(0.07, i % 3 ? 0.16 : 0.26, 0.05, M(0x22242a),
      Math.sin(a) * 0.84, Math.cos(a) * 0.84, 0.07)).children;
    g.children[g.children.length - 1].rotation.z = -a;
  }
  const hora = box(0.1, 0.55, 0.05, M(0x22242a), 0, 0.2, 0.1); hora.name = "hora"; g.add(hora);
  const min = box(0.07, 0.85, 0.05, M(0xc0272d), 0, 0.32, 0.12); min.name = "min"; g.add(min);
  const pino = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 10), M(0xd9a514, 0.3, { metalness: 0.85 }));
  pino.position.z = 0.14; g.add(pino);
  g.userData.tick = t => {
    hora.rotation.z = -t * 0.5; hora.position.set(Math.sin(t * 0.5) * 0.2, Math.cos(t * 0.5) * 0.2, 0.1);
    min.rotation.z = -t * 2.4; min.position.set(Math.sin(t * 2.4) * 0.32, Math.cos(t * 2.4) * 0.32, 0.12);
  };
  return g;
}
function heroiCelular() {
  const g = new THREE.Group();
  g.add(box(1.05, 2.1, 0.13, M(0x1c1e24, 0.35, { metalness: 0.6 })));
  const tela = canvasTex(256, 512, (c, w, h) => {
    const grad = c.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "#2e7cd6"); grad.addColorStop(1, "#7a2ea0");
    c.fillStyle = grad; c.fillRect(0, 0, w, h);
    c.fillStyle = "#fff"; c.textAlign = "center"; c.font = "900 74px DejaVu Sans";
    c.fillText("09:41", w / 2, 130); c.font = "700 30px DejaVu Sans"; c.fillText("terça-feira", w / 2, 178);
    const cores = ["#f2b705", "#2e9e4f", "#c0272d", "#fff"];
    for (let i = 0; i < 8; i++) {
      c.fillStyle = cores[i % 4];
      c.beginPath(); c.roundRect(28 + (i % 4) * 54, 300 + Math.floor(i / 4) * 74, 42, 42, 10); c.fill();
    }
  });
  const telaMesh = new THREE.Mesh(new THREE.PlaneGeometry(0.94, 1.98),
    new THREE.MeshStandardMaterial({ map: tela, emissive: 0xffffff, emissiveMap: tela, emissiveIntensity: 0.55 }));
  telaMesh.position.z = 0.075; g.add(telaMesh);
  return g;
}
function heroiChave() {
  const g = new THREE.Group(); const ouro = M(0xd9a514, 0.28, { metalness: 0.9 });
  const argola = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.13, 16, 36), ouro);
  argola.position.y = 0.85; argola.castShadow = true; g.add(argola);
  g.add(cyl(0.11, 0.11, 1.7, ouro, 0, -0.35, 0, 16));
  g.add(box(0.5, 0.16, 0.14, ouro, 0.28, -0.95, 0));
  g.add(box(0.38, 0.16, 0.14, ouro, 0.22, -1.22, 0));
  g.rotation.z = 0.5; return g;
}
function heroiMoeda() {
  const g = new THREE.Group();
  const moeda = cyl(1.05, 1.05, 0.16, M(0xf2b705, 0.25, { metalness: 0.9 }), 0, 0, 0, 44);
  moeda.rotation.x = Math.PI / 2; g.add(moeda);
  const face = canvasTex(320, 320, (c, w, h) => {
    c.fillStyle = "#f7c948"; c.beginPath(); c.arc(160, 160, 158, 0, 7); c.fill();
    c.strokeStyle = "#b97f06"; c.lineWidth = 12; c.beginPath(); c.arc(160, 160, 138, 0, 7); c.stroke();
    c.fillStyle = "#8a5d04"; c.textAlign = "center"; c.font = "900 170px DejaVu Sans";
    c.fillText("R$", 160, 222);
  });
  const f = new THREE.Mesh(new THREE.CircleGeometry(1.0, 44),
    new THREE.MeshStandardMaterial({ map: face, roughness: 0.35, metalness: 0.5 }));
  f.position.z = 0.09; g.add(f);
  g.userData.tick = t => { g.rotation.y = Math.sin(t * 2.2) * 0.55; };
  return g;
}
function heroiLivro() {
  const g = new THREE.Group();
  g.add(box(1.5, 2.05, 0.34, M(0x7a2ea0, 0.6)));
  g.add(box(1.38, 1.92, 0.36, M(0xfdf6e3, 0.9), 0.07, 0, 0.01));
  g.add(box(1.5, 2.05, 0.06, M(0x8e3bb8, 0.55), 0, 0, 0.2));
  const capa = canvasTex(300, 410, (c, w, h) => {
    c.fillStyle = "#8e3bb8"; c.fillRect(0, 0, w, h);
    c.strokeStyle = "#f2b705"; c.lineWidth = 8; c.strokeRect(16, 16, w - 32, h - 32);
    c.fillStyle = "#fff"; c.textAlign = "center"; c.font = "900 52px DejaVu Sans";
    c.fillText("O GRANDE", w / 2, 130); c.fillText("SEGREDO", w / 2, 195);
    c.font = "700 30px DejaVu Sans"; c.fillStyle = "#f2b705"; c.fillText("capítulo 1", w / 2, 330);
  });
  const cm = new THREE.Mesh(new THREE.PlaneGeometry(1.44, 1.98),
    new THREE.MeshStandardMaterial({ map: capa, roughness: 0.6 }));
  cm.position.z = 0.24; g.add(cm);
  return g;
}
function heroiFoguete() {
  const g = new THREE.Group();
  const corpo = cyl(0.55, 0.62, 2.3, M(0xe8ecf0, 0.35, { metalness: 0.4 }), 0, 0.3, 0, 28); g.add(corpo);
  const bico = new THREE.Mesh(new THREE.ConeGeometry(0.55, 1.05, 28), M(0xc0272d, 0.45));
  bico.position.y = 1.98; bico.castShadow = true; g.add(bico);
  const janela = cyl(0.27, 0.27, 0.1, M(0x9fd4ef, 0.15, { metalness: 0.5 }), 0, 0.85, 0.56, 24);
  janela.rotation.x = Math.PI / 2; g.add(janela);
  for (let i = 0; i < 3; i++) {
    const a = i / 3 * Math.PI * 2 + 0.5;
    const aleta = box(0.08, 0.95, 0.62, M(0xc0272d, 0.5), Math.sin(a) * 0.72, -0.85, Math.cos(a) * 0.72);
    aleta.rotation.y = a; g.add(aleta);
  }
  const chama = new THREE.Mesh(new THREE.ConeGeometry(0.42, 1.25, 20),
    M(0xff8c2e, 0.6, { emissive: 0xff6a00, emissiveIntensity: 2.0, transparent: true, opacity: 0.92 }));
  chama.rotation.x = Math.PI; chama.position.y = -1.55; g.add(chama);
  g.userData.tick = t => { chama.scale.set(1, 0.85 + Math.sin(t * 17) * 0.22, 1); };
  return g;
}
function heroiLua() {
  const tex = canvasTex(512, 256, (c, w, h) => {
    c.fillStyle = "#e8e2d2"; c.fillRect(0, 0, w, h);
    const rnd = seedRand(9);
    for (let i = 0; i < 90; i++) {
      const r = 4 + rnd() * 26, x = rnd() * w, y = rnd() * h;
      c.fillStyle = "rgba(150,142,124,0.75)"; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
      c.fillStyle = "rgba(245,240,226,0.8)"; c.beginPath(); c.arc(x - r * 0.25, y - r * 0.25, r * 0.72, 0, 7); c.fill();
    }
  });
  const g = new THREE.Group();
  const lua = new THREE.Mesh(new THREE.SphereGeometry(1.35, 40, 28),
    new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, emissive: 0xcfc4a4, emissiveIntensity: 0.22 }));
  lua.castShadow = true; g.add(lua);
  g.userData.tick = t => { lua.rotation.y = t * 0.14; };
  return g;
}
function heroiGlobo() {
  const tex = canvasTex(512, 256, (c, w, h) => {
    c.fillStyle = "#2e7cd6"; c.fillRect(0, 0, w, h);
    c.fillStyle = "#3f9e4d";
    const blob = (x, y, r) => { c.beginPath(); c.ellipse(x, y, r, r * 0.72, 0.4, 0, 7); c.fill(); };
    blob(120, 80, 62); blob(150, 165, 40); blob(300, 70, 74); blob(320, 150, 46); blob(430, 185, 38); blob(455, 80, 34);
    c.fillStyle = "rgba(255,255,255,0.85)"; c.fillRect(0, 0, w, 16); c.fillRect(0, h - 16, w, 16);
  });
  const g = new THREE.Group();
  const terra = new THREE.Mesh(new THREE.SphereGeometry(1.3, 40, 28),
    new THREE.MeshStandardMaterial({ map: tex, roughness: 0.6 }));
  terra.castShadow = true; g.add(terra);
  g.userData.tick = t => { terra.rotation.y = t * 0.35; };
  return g;
}
function heroiMesa() {
  const g = new THREE.Group(); const madeira = M(0x8a5a34, 0.75);
  g.add(box(2.6, 0.14, 1.35, madeira, 0, 1.02, 0));
  for (const [x, z] of [[-1.15, -0.52], [1.15, -0.52], [-1.15, 0.52], [1.15, 0.52]])
    g.add(box(0.13, 1.0, 0.13, madeira, x, 0.5, z));
  const xicara = cyl(0.17, 0.13, 0.24, M(0xc0272d, 0.4), -0.7, 1.21, 0.1, 20); g.add(xicara);
  const cafe = cyl(0.145, 0.145, 0.03, M(0x3a2412, 0.3), -0.7, 1.32, 0.1, 20); g.add(cafe);
  const livro = heroiLivro(); livro.scale.setScalar(0.42); livro.position.set(0.55, 1.32, 0);
  livro.rotation.set(-Math.PI / 2 + 0.25, 0, 0.4); g.add(livro);
  return g;
}
const HEROIS = [
  [/relógio|relogio|tempo|hora|minuto|segundo|atras/, heroiRelogio],
  [/celular|telefone|mensagem|notificação|app|tela/, heroiCelular],
  [/chave|porta|tranca|segredo|abrir/, heroiChave],
  [/dinheiro|moeda|real|preço|preco|pagar|comprar|loteria|rico/, heroiMoeda],
  [/livro|história|historia|ler|página|capítulo/, heroiLivro],
  [/foguete|espaço|espaco|astronauta|nave|planeta/, heroiFoguete],
  [/lua/, heroiLua],
  [/terra|mundo|globo|planeta|país|pais/, heroiGlobo],
  [/mesa|café|cafe|cozinha/, heroiMesa],
  [/carro|trânsito|transito|rua|dirigir/, () => carro(0xe8871e)],
  [/cone/, () => { const c = coneTransito(); c.scale.setScalar(2.1); return c; }],
  [/árvore|arvore|floresta|natureza/, () => arvore(1.7)],
  [/casa|lar|quarto|morar/, () => casa(0xf3e2c2, 0xb3543a)],
];
function heroiPara(beat, i) {
  const texto = (beat.objeto_heroi + " " + beat.frase).toLowerCase();
  for (const [re, fn] of HEROIS) if (re.test(texto)) return fn();
  return [heroiRelogio, heroiCelular, heroiMoeda, heroiLivro, heroiChave, heroiGlobo][i % 6]();
}
console.log("[motor] herois");
const herois = beats.map((b, i) => {
  const h = heroiPara(b, i);
  h.visible = false; scene.add(h); return h;
});
const placaBeat = beats.map((b, i) => {
  if (i % 3 !== 2) return null;
  const palavras = b.frase.replace(/[.,!?]/g, "").split(" ");
  const p = placa(palavras.slice(0, 4).join(" "), "atenção!");
  p.position.set(-2.15, 0, -2.6); p.scale.setScalar(0.82); p.rotation.y = 0.38; p.visible = false;
  scene.add(p); return p;
});

// ---------- bonecos 2D ----------
function makeChar(design) {
  const canvas = document.createElement("canvas");
  canvas.width = CHAR_W * 0.75; canvas.height = CHAR_H * 0.75;
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace;
  const PW = 1.55, PH = PW * CHAR_H / CHAR_W;
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(PW, PH),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.04, side: THREE.DoubleSide }));
  const shadow = new THREE.Mesh(new THREE.CircleGeometry(0.52, 24),
    new THREE.MeshBasicMaterial({ color: 0x10131c, transparent: true, opacity: 0.34, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.02; shadow.scale.set(1.35, 0.8, 1);
  scene.add(plane, shadow);
  return { design, canvas, ctx: canvas.getContext("2d"), tex, plane, shadow, PW, PH };
}
console.log("[motor] bonecos");
const protagonista = makeChar(/cientista|laboratório/.test(textoTodo) ? SCIENTIST : CITIZEN);
const coadjuvante = makeChar(TOURIST);

// gato 2D cartoon detalhado (ser vivo nunca é 3D)
function desenhaGato(t) {
  const c = document.createElement("canvas"); c.width = 420; c.height = 360;
  const g = c.getContext("2d"); const ink = "#241a12";
  g.lineWidth = 11; g.strokeStyle = ink; g.lineJoin = "round";
  const rabo = Math.sin(t * 3.2) * 26;
  g.beginPath(); g.moveTo(330, 285);
  g.quadraticCurveTo(405, 250 + rabo, 388, 150 + rabo);
  g.lineWidth = 34; g.strokeStyle = "#e8871e"; g.stroke();
  g.lineWidth = 11; g.strokeStyle = ink;
  g.fillStyle = "#f49a2e";
  g.beginPath(); g.ellipse(215, 268, 118, 76, 0, 0, 7); g.fill(); g.stroke();
  g.fillStyle = "#fdf3e3";
  g.beginPath(); g.ellipse(200, 292, 66, 48, 0, 0, 7); g.fill();
  for (const [x, y] of [[150, 330], [275, 330]]) {
    g.fillStyle = "#f49a2e"; g.beginPath(); g.ellipse(x, y, 34, 17, 0, 0, 7); g.fill(); g.stroke();
  }
  for (const dx of [-58, 58]) { // orelhas
    g.fillStyle = "#f49a2e"; g.beginPath();
    g.moveTo(150 + dx, 108); g.lineTo(122 + dx, 26); g.lineTo(196 + dx, 70); g.closePath(); g.fill(); g.stroke();
    g.fillStyle = "#f2a7b8"; g.beginPath();
    g.moveTo(152 + dx, 92); g.lineTo(140 + dx, 48); g.lineTo(178 + dx, 72); g.closePath(); g.fill();
  }
  g.fillStyle = "#f49a2e";
  g.beginPath(); g.ellipse(150, 150, 104, 92, 0, 0, 7); g.fill(); g.stroke();
  g.strokeStyle = "#c96a10"; g.lineWidth = 9;
  for (const dx of [-38, 0, 38]) { g.beginPath(); g.moveTo(150 + dx, 66); g.lineTo(150 + dx, 96); g.stroke(); }
  g.fillStyle = "#fff";
  for (const dx of [-40, 40]) { g.beginPath(); g.ellipse(150 + dx, 142, 25, 31, 0, 0, 7); g.fill(); }
  g.fillStyle = ink;
  const olhar = Math.sin(t * 1.4) * 7;
  for (const dx of [-40, 40]) { g.beginPath(); g.ellipse(150 + dx + olhar, 146, 10, 17, 0, 0, 7); g.fill(); }
  g.fillStyle = "#e86a8a"; g.beginPath();
  g.moveTo(138, 178); g.lineTo(162, 178); g.lineTo(150, 192); g.closePath(); g.fill();
  g.strokeStyle = ink; g.lineWidth = 6;
  g.beginPath(); g.arc(138, 194, 13, 0.15, Math.PI * 0.95); g.stroke();
  g.beginPath(); g.arc(162, 194, 13, Math.PI * 0.05, Math.PI * 0.85); g.stroke();
  g.lineWidth = 4;
  for (const s of [-1, 1]) for (let i = 0; i < 3; i++) {
    g.beginPath(); g.moveTo(150 + s * 62, 176 + i * 13);
    g.lineTo(150 + s * 118, 164 + i * 17); g.stroke();
  }
  return c;
}
const gatoCanvas = document.createElement("canvas"); gatoCanvas.width = 420; gatoCanvas.height = 360;
const gatoTex = new THREE.CanvasTexture(gatoCanvas); gatoTex.colorSpace = THREE.SRGBColorSpace;
const gato = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.29),
  new THREE.MeshBasicMaterial({ map: gatoTex, transparent: true, alphaTest: 0.04, side: THREE.DoubleSide }));
gato.visible = /gato/.test(textoTodo); scene.add(gato);

// expressões: vetor de parâmetros por nome, com variação por beat
const FACES = {
  "neutro": { lid: 0.92, smile: 0.15, mouthW: 30 },
  "curioso": { browH: 0.55, browAsym: -14, lid: 1.05, white: 0.35, oMouth: 0.35, mouthW: 26 },
  "preocupado": { browH: 0.3, browIn: -16, lid: 0.95, white: 0.45, smile: -0.5, tremble: 0.5 },
  "assustado": { browH: 0.95, lid: 1.22, white: 1, pupil: 0.62, oMouth: 0.8, mouthW: 24 },
  "aliviado": { browH: 0.3, lid: 0.78, smile: 0.8, mouthW: 38, open: 0.22 },
  "pensando": { browH: -0.25, browIn: 9, browAsym: 12, lid: 0.62, mouthW: 24 },
  "surpreso": { browH: 1, lid: 1.18, white: 0.8, pupil: 0.7, oMouth: 1, mouthW: 26 },
  "triste": { browH: 0.25, browIn: -18, lid: 0.66, smile: -0.88, tear: 0.7 },
  "feliz": { browH: 0.45, lid: 0.72, smile: 1, mouthW: 42, open: 0.55 },
  "determinado": { browH: -0.6, browIn: 16, lid: 0.85, smile: -0.12, mouthW: 34 },
  "cansado": { browH: -0.3, lid: 0.46, smile: -0.45, mouthW: 30 },
  "desconfiado": { browH: -0.2, browAsym: -20, lid: 0.58, white: 0.18, mouthW: 27 },
  "olho-fechado-dor": { lid: 0.08, squeeze: 1, smile: -0.7, teeth: 0.8, vein: 0.7 },
  "boca-aberta-choque": { browH: 0.9, lid: 1.2, white: 0.95, open: 0.95, mouthW: 34 },
  "sorriso-torto": { browAsym: 16, lid: 0.8, smile: 0.65, mouthW: 36 },
  "sobrancelha-levantada": { browH: 0.65, browAsym: -22, lid: 0.95, white: 0.3, mouthW: 28 },
};
const FACE_BASE = { browH: 0, browIn: 0, browOut: 0, browAsym: 0, lid: 1, white: 0, pupil: 1,
  yellow: 0, gazeX: 0.55, gazeY: -0.25, mouthW: 34, smile: 0.25, open: 0, oMouth: 0,
  teeth: 0, tremble: 0, sweat: 0, squeeze: 0, vein: 0, tear: 0 };
function faceDoBeat(beat, i, t) {
  const f = { ...FACE_BASE, ...(FACES[beat.expressao] || FACES.neutro) };
  f.browAsym += ((i * 37) % 13) - 6;             // nunca o mesmo carimbo
  f.mouthW += ((i * 17) % 7) - 3;
  f.gazeX = 0.45 + Math.sin(t * 0.9 + i) * 0.18; // olhar no objeto herói
  f.gazeY = -0.3 + Math.cos(t * 0.7 + i * 2) * 0.14;
  if (beat.expressao === "assustado" && i % 4 === 0) f.sweat = 1; // suor só ocasional
  return f;
}

const clamp01 = v => Math.min(1, Math.max(0, v));
const suave = v => { v = clamp01(v); return v * v * (3 - 2 * v); };
function beatEm(t) {
  let i = beats.findIndex(b => t >= b.inicio_s && t < b.fim_s);
  if (i < 0) i = t < beats[0].inicio_s ? 0 : beats.length - 1;
  const b = beats[i];
  return { i, b, u: clamp01((t - b.inicio_s) / Math.max(0.01, b.fim_s - b.inicio_s)) };
}

function legenda(t, beat) {
  const palavras = beat.frase.split(/\s+/).filter(Boolean);
  const u = clamp01((t - beat.inicio_s) / Math.max(0.01, beat.fim_s - beat.inicio_s));
  const idx = Math.min(palavras.length - 1, Math.floor(u * palavras.length));
  const janela = palavras.slice(Math.max(0, idx - 1), idx + 2);
  octx.textAlign = "center"; octx.font = "900 50px DejaVu Sans, sans-serif";
  const larguras = janela.map(p => octx.measureText(p + " ").width);
  let x = W / 2 - larguras.reduce((a, b) => a + b, 0) / 2;
  const y = H * 0.855;
  janela.forEach((p, k) => {
    const atual = Math.max(0, idx - 1) + k === idx;
    octx.lineWidth = 10; octx.strokeStyle = "rgba(10,10,18,0.92)";
    octx.strokeText(p, x + larguras[k] / 2, y);
    octx.fillStyle = atual ? "#f2b705" : "#ffffff";
    octx.fillText(p, x + larguras[k] / 2, y);
    x += larguras[k];
  });
  if (t < 2.6 && plano.titulo) { // título de abertura
    octx.font = "900 46px DejaVu Sans, sans-serif";
    const linhas = []; let linha = "";
    for (const p of plano.titulo.split(" ")) {
      if ((linha + " " + p).length > 20) { linhas.push(linha); linha = p; } else linha = (linha + " " + p).trim();
    }
    linhas.push(linha);
    linhas.slice(0, 3).forEach((l, k) => {
      octx.lineWidth = 11; octx.strokeStyle = "rgba(10,10,18,0.92)";
      octx.strokeText(l, W / 2, 128 + k * 56);
      octx.fillStyle = "#ffffff"; octx.fillText(l, W / 2, 128 + k * 56);
    });
  }
}

window.renderFrame = (t, formato = "jpeg") => {
  const { i, b, u } = beatEm(t);
  const entrada = suave((t - b.inicio_s) / 0.5);       // transição de entrada
  const lado = i % 2 ? 1 : -1;

  // objeto herói gigante em primeiro plano, interagindo
  herois.forEach((h, k) => { h.visible = k === i; });
  placaBeat.forEach((p, k) => { if (p) p.visible = k === i; });
  const heroi = herois[i];
  let hx = 1.3 * -lado, hy = 1.5 + Math.sin(t * 2.1 + i) * 0.09, hz = 0.2, hEscala = 0.84;
  if (b.transicao === "objeto-gigante-tampa-tela") hEscala *= 0.4 + entrada * 0.6 + (u > 0.85 ? (u - 0.85) * 3.2 : 0);
  if (b.transicao === "objeto-jogado-revela-cena") hx += (1 - entrada) * 5.5 * -lado;
  if (b.transicao === "close-documento-empurrado") { hz += (1 - entrada) * 2.6; hEscala *= 0.7 + entrada * 0.3; }
  heroi.position.set(hx, hy, hz);
  heroi.scale.setScalar(hEscala * (1 + Math.sin(u * Math.PI) * 0.07));
  heroi.rotation.y = Math.sin(t * 0.8 + i * 1.7) * 0.22;
  if (heroi.userData.tick) heroi.userData.tick(t);

  // protagonista: pé plantado, braço no objeto, expressão do beat
  const px = 1.12 * lado, pz = 0.9;
  const andando = i % 3 === 1;
  const bob = andando ? Math.abs(Math.sin(t * 6.4)) * 0.07 : Math.sin(t * 2.3 + i) * 0.018;
  const pose = {
    t, view: 0.28 * -lado, headView: 0.42 * -lado, headTilt: Math.sin(t * 1.7 + i) * 4,
    lean: 5 * -lado + Math.sin(t * 2 + i) * 2, squash: Math.sin(t * 3.1 + i) * 0.02,
    armR: [478, 430 + Math.sin(t * 2.6 + i) * 26],   // mão apontando/segurando o herói
    armL: [168, 700 + Math.sin(t * 2.2 + i * 2) * 30],
    grip: i % 2 === 0, walkPhase: t * 6.4, walkAmp: andando ? 1 : 0,
    blink: (t % 3.4) > 3.28 ? 1 : 0, mouth: 0.35 + Math.abs(Math.sin(t * 9)) * 0.4,
    face: faceDoBeat(b, i, t), rimColor: noite ? "#9fd0ff" : "#ffd9a0",
  };
  if (lado > 0) { const tmp = pose.armR; pose.armR = [CHAR_W - pose.armL[0], pose.armL[1]];
    pose.armL = [CHAR_W - tmp[0], tmp[1]]; }
  protagonista.ctx.setTransform(0.75, 0, 0, 0.75, 0, 0);
  drawCharacter(protagonista.ctx, protagonista.design, pose);
  protagonista.tex.needsUpdate = true;
  protagonista.plane.position.set(px, protagonista.PH / 2 - 0.07 + bob, pz);
  protagonista.shadow.position.set(px - 0.18, 0.02, pz - 0.1);

  // coadjuvante em beats alternados, reagindo
  const mostraCoadj = i % 2 === 1;
  coadjuvante.plane.visible = mostraCoadj; coadjuvante.shadow.visible = mostraCoadj;
  if (mostraCoadj) {
    const cx = 2.6 * lado, cz = -1.6;
    const pose2 = { ...pose, view: 0.15 * -lado, headView: 0.3 * -lado, lean: -3 * lado,
      armR: [430, 360 + Math.sin(t * 4.2) * 40], armL: [190, 680],
      walkAmp: 0, face: faceDoBeat({ expressao: ["surpreso", "feliz", "curioso", "aliviado"][i % 4] }, i + 5, t) };
    coadjuvante.ctx.setTransform(0.75, 0, 0, 0.75, 0, 0);
    drawCharacter(coadjuvante.ctx, coadjuvante.design, pose2);
    coadjuvante.tex.needsUpdate = true;
    coadjuvante.plane.position.set(cx, coadjuvante.PH / 2 - 0.07 + Math.abs(Math.sin(t * 5)) * 0.04, cz);
    coadjuvante.plane.scale.setScalar(0.82);
    coadjuvante.shadow.position.set(cx - 0.15, 0.02, cz - 0.08);
  }
  if (gato.visible) {
    const gc = desenhaGato(t);
    gatoCanvas.getContext("2d").drawImage(gc, 0, 0);
    gatoTex.needsUpdate = true;
    gato.position.set(0.15 * lado, 0.72 + Math.abs(Math.sin(t * 4.6)) * 0.05, 1.7);
  }

  // câmera por beat + transição dirigida (nunca repete em sequência: plano garante)
  let camX = Math.sin(u * Math.PI * 0.7 + i) * 0.85, camY = 1.85, camZ = 7.6 - u * 0.9;
  let alvoX = 0, alvoY = 1.55;
  switch (b.camera) {
    case "macro-objeto": camX = hx * 0.45; camY = 1.9; camZ = 6.0 - u * 0.7; alvoX = hx * 0.8; alvoY = 1.6; break;
    case "plano-aberto-baixo": camY = 1.05; camZ = 9.6 - u * 1.1; alvoY = 1.9; break;
    case "close-rosto": camX = px * 0.6; camY = 2.2; camZ = 5.4 - u * 0.6; alvoX = px; alvoY = 2.25; break;
    case "orbita-lenta": camX = Math.sin(u * 1.15 + i * 2.1) * 3.1; camZ = 6.9; break;
    case "primeiro-plano-desfocado": camX = -lado * 1.4; camZ = 6.4 - u * 0.8; break;
    case "camera-baixa-inclinada": camY = 0.85; camZ = 7.2; alvoY = 2.1; break;
    case "revelacao-subindo": camY = 1.1 + u * 2.3; camZ = 8.8 - u * 1.6; alvoY = 1.7; break;
    default: break;
  }
  if (b.transicao === "zoom-no-olho" && u > 0.78) { // entra no rosto e sai na cena seguinte
    const k = suave((u - 0.78) / 0.22);
    camX += (px - camX) * k; camY += (2.45 - camY) * k; camZ += (2.1 - camZ) * k;
    alvoX = px; alvoY = 2.4;
  }
  if (b.transicao === "chicote-segue-objeto") camX += (1 - entrada) * 3.4 * lado;
  if (b.transicao === "mergulho-ceu-chao") camY += (1 - entrada) * 4.6;
  if (b.transicao === "subida-chao-ceu") camY -= (1 - entrada) * 1.1;
  if (b.transicao === "giro-ao-redor-do-boneco") camX += Math.sin(entrada * Math.PI) * 2.6 * lado;
  if (b.transicao === "camera-atravessa-janela" || b.transicao === "camera-atravessa-porta")
    camZ += (1 - entrada) * 3.2;
  camera.position.set(camX, camY, camZ);
  camera.lookAt(alvoX, alvoY, 0);
  // billboard dos bonecos
  for (const ch of [protagonista, coadjuvante])
    ch.plane.rotation.y = Math.atan2(camera.position.x - ch.plane.position.x,
                                     camera.position.z - ch.plane.position.z);
  gato.rotation.y = Math.atan2(camera.position.x - gato.position.x,
                               camera.position.z - gato.position.z);

  renderer.render(scene, camera);
  octx.drawImage(renderer.domElement, 0, 0);
  legenda(t, b);
  return overlay.toDataURL(formato === "png" ? "image/png" : "image/jpeg", 0.88);
};
console.log("[motor] pronto");
window.ready = true;
