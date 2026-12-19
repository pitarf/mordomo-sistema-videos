// Kit de cena do diretor IA: peças acabadas reutilizáveis + boneco/bichos 2D.
// O código gerado pela IA roda só no Chromium isolado do worker Modal,
// usando apenas este kit. Ser vivo é 2D cartoon; objeto é peça completa
// (mesa é mesa, carro é carro), nunca primitiva solta sugerindo objeto.
// Convenção: origem no chão, centro da peça. Palco visível com câmera
// padrão (z=7.6): x entre -2.2 e 2.2, y entre 0 e 3.9, z entre -8 e 2.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { drawCharacter, CITIZEN, CITIZEN2, SCIENTIST, TOURIST, TOURIST2,
  SOLDIER, FARMER, KID, EDDIE, CAPTAIN, OPERATOR } from "./characters.js";

export const FIGURINOS = { cidadao: CITIZEN, cidada: CITIZEN2, cientista: SCIENTIST,
  turista: TOURIST, turista2: TOURIST2, soldado: SOLDIER, fazendeiro: FARMER,
  crianca: KID, pistoleiro: EDDIE, capitao: CAPTAIN, operador: OPERATOR };


// Biblioteca de assets 3D prontos (motor/assets/catalogo.json): modelo
// real com licença registrada, carregado uma vez antes das cenas.
// kit.asset(nome, altura?) clona normalizado: origem no chão, centro
// em x/z, altura alvo em unidades de cena. Sem rede externa: os
// arquivos vão junto no pacote do motor para o worker Modal.
const _assets = new Map();
export let ASSETS_CATALOGO = [];
export async function carregarAssets() {
  if (_assets.size) return ASSETS_CATALOGO;
  try {
    const resp = await fetch("/motor/assets/catalogo.json");
    const dados = await resp.json();
    ASSETS_CATALOGO = dados.assets || [];
  } catch (e) { ASSETS_CATALOGO = []; return ASSETS_CATALOGO; }
  const loader = new GLTFLoader();
  await Promise.all(ASSETS_CATALOGO.map(async a => {
    try {
      const gltf = await loader.loadAsync("/motor/assets/" + a.arquivo);
      _assets.set(a.nome, { cena: gltf.scene, animacoes: gltf.animations || [],
                            altura: a.tamanho_padrao || a.altura_padrao || 1.5 });
    } catch (e) { console.error("[asset] falhou", a.nome, e.message); }
  }));
  return ASSETS_CATALOGO;
}
export function assetDisponivel(nome) { return _assets.has(nome); }
function clonarAsset(nome, altura) {
  const base = _assets.get(nome);
  if (!base) return null;
  const obj = base.cena.clone(true);
  obj.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  const caixa = new THREE.Box3().setFromObject(obj);
  const tam = caixa.getSize(new THREE.Vector3());
  const centro = caixa.getCenter(new THREE.Vector3());
  const alvo = altura || base.altura;
  const maior = Math.max(tam.x, tam.y, tam.z);
  const esc = maior > 0.001 ? alvo / maior : 1;
  const g = new THREE.Group();
  obj.position.set(-centro.x, -caixa.min.y, -centro.z);
  const miolo = new THREE.Group(); miolo.add(obj); miolo.scale.setScalar(esc);
  g.add(miolo);
  g.userData.asset = nome;
  g.userData.tamanho = [tam.x * esc, tam.y * esc, tam.z * esc];
  if (base.animacoes.length) {
    const mixer = new THREE.AnimationMixer(obj);
    const acao = mixer.clipAction(base.animacoes[0]); acao.play();
    const dur = base.animacoes[0].duration || 1;
    g.userData.atualizar = t => { mixer.setTime(t % dur); };
  }
  return g;
}

export function criarKit(scene, camera) {
  // Textura pintada compartilhada (skill cartoon-audio-short): manchas e
  // costuras escuras suaves sobre a cor, para a peça não ler como plástico
  // liso de primitiva. Multiplica a cor do material.
  let _texPintada = null;
  function texPintada() {
    if (_texPintada) return _texPintada;
    const c = document.createElement("canvas"); c.width = c.height = 256;
    const g = c.getContext("2d");
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, 256, 256);
    let x = 1234567;
    const rnd = () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0;
      return x / 4294967296; };
    for (let i = 0; i < 260; i++) {
      g.fillStyle = `rgba(${90 + rnd() * 60},${70 + rnd() * 50},${50 + rnd() * 40},${0.05 + rnd() * 0.10})`;
      g.beginPath();
      g.ellipse(rnd() * 256, rnd() * 256, 6 + rnd() * 30, 4 + rnd() * 18,
                rnd() * 3.2, 0, 7);
      g.fill();
    }
    g.strokeStyle = "rgba(40,30,25,0.16)"; g.lineWidth = 2;
    for (let i = 0; i < 7; i++) {
      g.beginPath(); g.moveTo(rnd() * 256, 0);
      g.bezierCurveTo(rnd() * 256, 85, rnd() * 256, 170, rnd() * 256, 256);
      g.stroke();
    }
    _texPintada = new THREE.CanvasTexture(c);
    _texPintada.colorSpace = THREE.SRGBColorSpace;
    _texPintada.wrapS = _texPintada.wrapT = THREE.RepeatWrapping;
    _texPintada.anisotropy = 4;
    return _texPintada;
  }
  const M = (c, r = 0.85, extra = {}) =>
    new THREE.MeshStandardMaterial({ color: c, roughness: r,
      ...(extra.map || extra.transparent ? {} : { map: texPintada() }),
      ...extra });
  // Easing vivo: antecipação -> impacto -> acomodação (nada linear).
  const clamp01 = v => Math.min(1, Math.max(0, v));
  const suave = v => { v = clamp01(v);
    return v * v * v * (v * (v * 6 - 15) + 10); };  // smootherstep
  const antecipa = v => { v = clamp01(v);
    return v < 0.25 ? -0.18 * Math.sin(v / 0.25 * Math.PI / 2)
                    : suave((v - 0.25) / 0.75) * 1.0; };
  const impacto = v => { v = clamp01(v);
    return 1 + 2.2 * Math.pow(v - 1, 3) + 1.2 * Math.pow(v - 1, 2); };
  const mola = v => { v = clamp01(v);
    return 1 - Math.exp(-5.5 * v) * Math.cos(11 * v); };
  const box = (w, h, d, mat, x = 0, y = 0, z = 0) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
    m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
  };
  const cyl = (rt, rb, h, mat, x = 0, y = 0, z = 0, seg = 24) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat);
    m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
  };
  const sph = (r, mat, x = 0, y = 0, z = 0) => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 28, 20), mat);
    m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
  };
  const cone = (r, h, mat, x = 0, y = 0, z = 0, seg = 26) => {
    const m = new THREE.Mesh(new THREE.ConeGeometry(r, h, seg), mat);
    m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
  };
  const torus = (r, t, mat, x = 0, y = 0, z = 0) => {
    const m = new THREE.Mesh(new THREE.TorusGeometry(r, t, 14, 36), mat);
    m.position.set(x, y, z); m.castShadow = true; return m;
  };
  function canvasTex(w, h, draw) {
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    draw(c.getContext("2d"), w, h);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
  }
  const seedRand = s => { let x = (s * 2654435761) >>> 0;
    return () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0; return x / 4294967296; }; };
  const grupo = (...filhos) => { const g = new THREE.Group(); filhos.forEach(f => f && g.add(f)); return g; };
  const em = (obj, x, y, z, esc = 1, rotY = 0) => {
    obj.position.set(x, y, z); obj.scale.setScalar(esc); obj.rotation.y = rotY; return obj;
  };

  // ---------- chão e ambientes ----------
  function chao(cor = 0x8a7a5c, tipo = "terra") {
    const tex = canvasTex(512, 512, (g, w, h) => {
      const rnd = seedRand(cor % 997);
      g.fillStyle = "#" + cor.toString(16).padStart(6, "0"); g.fillRect(0, 0, w, h);
      for (let i = 0; i < 7000; i++) {
        g.fillStyle = `rgba(${tipo === "grama" ? "30,90,30" : tipo === "areia" ? "190,160,90" :
          tipo === "asfalto" ? "15,16,20" : tipo === "madeira" ? "90,55,25" :
          tipo === "gelo" ? "200,225,245" : "60,45,30"},${0.1 + rnd() * 0.25})`;
        g.fillRect(rnd() * w, rnd() * h, 2 + rnd() * 5, 2 + rnd() * 5);
      }
      if (tipo === "asfalto") { g.fillStyle = "#f5c542";
        for (let x = 0; x < w; x += 90) g.fillRect(x, h / 2 - 5, 48, 10); }
      if (tipo === "madeira") { g.strokeStyle = "rgba(70,40,18,0.55)"; g.lineWidth = 4;
        for (let y = 0; y <= h; y += 64) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); } }
      if (tipo === "rachado") { g.strokeStyle = "rgba(70,50,30,0.8)"; g.lineWidth = 3;
        for (let i = 0; i < 46; i++) { let x = rnd() * w, y = rnd() * h; g.beginPath(); g.moveTo(x, y);
          for (let j = 0; j < 5; j++) { x += (rnd() - 0.5) * 90; y += (rnd() - 0.5) * 90; g.lineTo(x, y); } g.stroke(); } }
      if (tipo === "azulejo") { g.strokeStyle = "rgba(120,130,140,0.6)"; g.lineWidth = 3;
        for (let i = 0; i <= w; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke();
          g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); } }
    });
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(5, 5);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(80, 80),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95 }));
    m.rotation.x = -Math.PI / 2; m.receiveShadow = true; return m;
  }
  function agua(cor = 0x1d7fb8, largura = 80, prof = 30) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(largura, prof),
      M(cor, 0.18, { metalness: 0.35, transparent: true, opacity: 0.92 }));
    m.rotation.x = -Math.PI / 2; m.receiveShadow = true;
    m.userData.atualizar = t => { m.position.y = 0.03 + Math.sin(t * 1.6) * 0.02; };
    return m;
  }
  function nuvem(esc = 1) {
    const g = new THREE.Group(); const rnd = seedRand(esc * 771 | 0);
    for (let j = 0; j < 5; j++) {
      const b = sph(0.8 + rnd() * 0.8, M(0xffffff, 1, { emissive: 0xffffff, emissiveIntensity: 0.32 }),
        j * 0.95 - 1.9, rnd() * 0.35, 0);
      b.scale.y = 0.55; b.castShadow = false; g.add(b);
    }
    g.scale.setScalar(esc); return g;
  }
  function montanha(cor = 0x6f9e7a, alt = 8) {
    const g = new THREE.Group();
    const m = cone(alt * 1.15, alt, M(cor, 1, { flatShading: true }), 0, alt / 2 - 0.4, 0, 8);
    const neve = cone(alt * 0.34, alt * 0.3, M(0xf4f8fc, 0.9, { flatShading: true }), 0, alt * 0.86, 0, 8);
    g.add(m, neve); return g;
  }
  function arvore(esc = 1, corCopa = 0x3f8f3a) {
    const g = new THREE.Group();
    g.add(cyl(0.13, 0.26, 2.0, M(0x6b4a2f, 0.95), 0, 1.0, 0, 10));
    const rnd = seedRand(esc * 977 | 0);
    for (let i = 0; i < 7; i++) {
      const copa = new THREE.Mesh(new THREE.IcosahedronGeometry(0.8 + rnd() * 0.55, 1),
        M([corCopa, 0x4da344, 0x357a33][i % 3], 0.95, { flatShading: true }));
      copa.position.set((rnd() - 0.5) * 1.6, 2.5 + rnd() * 1.3, (rnd() - 0.5) * 1.6);
      copa.castShadow = true; g.add(copa);
    }
    g.scale.setScalar(esc); return g;
  }
  function pinheiro(esc = 1) {
    const g = new THREE.Group();
    g.add(cyl(0.12, 0.2, 1.1, M(0x5a3d24, 0.95), 0, 0.55, 0, 10));
    [[1.25, 1.9, 1.7], [0.95, 1.6, 2.7], [0.62, 1.3, 3.6]].forEach(([r, h, y]) =>
      g.add(cone(r, h, M(0x2c6e3e, 0.95, { flatShading: true }), 0, y, 0, 12)));
    g.scale.setScalar(esc); return g;
  }
  function poste(ligado = false) {
    const g = new THREE.Group();
    g.add(cyl(0.06, 0.09, 4.6, M(0x3c4148, 0.6, { metalness: 0.5 }), 0, 2.3, 0, 12));
    g.add(box(1.1, 0.09, 0.09, M(0x3c4148), 0.45, 4.55, 0));
    g.add(sph(0.17, M(0xffe2a8, 0.3, { emissive: 0xffb84d, emissiveIntensity: ligado ? 2.4 : 0.25 }), 0.95, 4.42, 0));
    if (ligado) { const p = new THREE.PointLight(0xffb84d, 16, 12); p.position.set(0.95, 4.4, 0); g.add(p); }
    return g;
  }
  function casa(corParede = 0xf3e2c2, corTelhado = 0xb3543a, janelaAcesa = false) {
    const g = new THREE.Group();
    g.add(box(4.4, 3.1, 3.6, M(corParede), 0, 1.55, 0));
    const telhado = cone(3.6, 1.9, M(corTelhado, 0.9), 0, 4.05, 0, 4);
    telhado.rotation.y = Math.PI / 4; telhado.scale.set(1.18, 1, 0.98); g.add(telhado);
    g.add(box(0.92, 1.95, 0.1, M(0x6b4423, 0.7), -1.1, 0.98, 1.83));
    g.add(sph(0.07, M(0xd9a514, 0.35, { metalness: 0.8 }), -0.78, 0.98, 1.92));
    for (const dx of [0.75, 1.65]) for (const dy of [1.15, 2.35]) {
      g.add(box(0.78, 0.86, 0.08, M(0xf2ead8), dx, dy, 1.82));
      g.add(box(0.64, 0.72, 0.1, M(janelaAcesa ? 0xffc96b : 0x9fd4ef, 0.15,
        janelaAcesa ? { emissive: 0xff9d2e, emissiveIntensity: 0.9 } : { metalness: 0.4 }), dx, dy, 1.83));
      g.add(box(0.05, 0.72, 0.11, M(0xf2ead8), dx, dy, 1.84));
    }
    g.add(box(4.7, 0.22, 3.9, M(0x9a938a), 0, 0.11, 0));
    return g;
  }
  function predio(cor = 0xc9d4de, alt = 9, janelasAcesas = false) {
    const g = new THREE.Group();
    const rnd = seedRand((alt * 13 + cor % 991) | 0);
    g.add(box(4.6, alt, 4, M(cor), 0, alt / 2, 0));
    g.add(box(4.9, 0.35, 4.3, M(0x6b4a3a), 0, alt + 0.17, 0)); // cornija
    const telhado = cone(3.4, 1.5, M([0xb3543a, 0x7a4a5a, 0x546a7a][Math.floor(rnd() * 3)], 0.9), 0, alt + 1.05, 0, 4);
    telhado.rotation.y = Math.PI / 4; telhado.scale.set(1.02, 1, 0.9); g.add(telhado);
    g.add(box(0.5, 1.1, 0.5, M(0x9a6a52), 1.4, alt + 1.2, -0.8)); // chaminé
    for (let f = 0; f < Math.floor(alt / 1.7); f++) {
      g.add(box(4.7, 0.14, 4.1, M(0xf2ead8), 0, 0.55 + f * 1.7, 0)); // faixa entre andares
      for (let c = 0; c < 3; c++) {
        const acesa = janelasAcesas && rnd() > 0.35;
        const x = -1.4 + c * 1.4, y = 1.3 + f * 1.7;
        g.add(box(1.0, 1.2, 0.07, M(0xf2ead8), x, y, 2.01)); // caixilho
        g.add(box(0.85, 1.05, 0.09, M(acesa ? 0xffc96b : 0x87b8d4, 0.18,
          acesa ? { emissive: 0xff9d2e, emissiveIntensity: 1.1 } : { metalness: 0.45 }), x, y, 2.03));
        g.add(box(0.06, 1.05, 0.1, M(0xf2ead8), x, y, 2.04));
        g.add(box(1.1, 0.1, 0.22, M(0xf2ead8), x, y - 0.65, 2.08)); // peitoril
      }
    }
    // térreo: porta + vitrine + toldo (loja de verdade, não caixa lisa)
    g.add(box(1.0, 2.0, 0.1, M(0x6b4423, 0.7), -1.35, 1.0, 2.03));
    g.add(sph(0.06, M(0xd9a514, 0.35, { metalness: 0.8 }), -1.02, 1.0, 2.1));
    g.add(box(2.1, 1.5, 0.09, M(janelasAcesas ? 0xffd98a : 0x9fd4ef, 0.2,
      janelasAcesas ? { emissive: 0xff9d2e, emissiveIntensity: 0.8 } : { metalness: 0.4 }), 0.95, 1.05, 2.03));
    const toldo = box(3.9, 0.09, 1.0, M([0xc0272d, 0x2e9e4f, 0x2e6fb7][Math.floor(rnd() * 3)], 0.9), 0, 2.25, 2.45);
    toldo.rotation.x = 0.32; g.add(toldo);
    return g;
  }
  function comodo({ corParede = 0xf0e2cc, corChao = 0xb08954, tipoChao = "madeira",
                    janela = true, ceuJanela = 0x9fd4ef, largura = 11, altura = 5.2 } = {}) {
    const g = new THREE.Group();
    const piso = chao(corChao, tipoChao); g.add(piso);
    const parede = box(largura, altura, 0.25, M(corParede, 0.95), 0, altura / 2, -3.4);
    parede.castShadow = false; g.add(parede);
    const esq = box(0.25, altura, 7, M(corParede, 0.95), -largura / 2, altura / 2, 0);
    const dir = box(0.25, altura, 7, M(corParede, 0.95), largura / 2, altura / 2, 0);
    esq.castShadow = dir.castShadow = false; g.add(esq, dir);
    g.add(box(largura, 0.22, 0.3, M(0xffffff), 0, 0.11, -3.25)); // rodapé
    if (janela) {
      const jx = -2.1, jy = 2.9;
      g.add(box(2.3, 2.5, 0.12, M(0xffffff), jx, jy, -3.24));
      g.add(box(2.05, 2.25, 0.14, M(ceuJanela, 0.2, { emissive: ceuJanela, emissiveIntensity: 0.45 }), jx, jy, -3.22));
      g.add(box(0.09, 2.25, 0.16, M(0xffffff), jx, jy, -3.2));
      g.add(box(2.05, 0.09, 0.16, M(0xffffff), jx, jy, -3.2));
      g.add(box(2.5, 0.12, 0.4, M(0xffffff), jx, jy - 1.32, -3.12));
      // cortinas
      g.add(box(0.42, 2.7, 0.1, M(0xc0272d, 0.95), jx - 1.28, jy, -3.14));
      g.add(box(0.42, 2.7, 0.1, M(0xc0272d, 0.95), jx + 1.28, jy, -3.14));
    }
    return g;
  }

  // ---------- móveis e objetos de casa ----------
  function mesa(cor = 0x8a5a34) {
    const g = new THREE.Group(); const madeira = M(cor, 0.75);
    g.add(box(2.6, 0.14, 1.35, madeira, 0, 1.02, 0));
    for (const [x, z] of [[-1.15, -0.52], [1.15, -0.52], [-1.15, 0.52], [1.15, 0.52]])
      g.add(box(0.13, 1.0, 0.13, madeira, x, 0.5, z));
    return g;
  }
  function cadeira(cor = 0x7a4a26) {
    const g = new THREE.Group(); const m = M(cor, 0.8);
    g.add(box(0.85, 0.1, 0.8, m, 0, 0.62, 0));
    g.add(box(0.85, 1.05, 0.1, m, 0, 1.2, -0.36));
    for (const [x, z] of [[-0.35, -0.32], [0.35, -0.32], [-0.35, 0.32], [0.35, 0.32]])
      g.add(box(0.09, 0.62, 0.09, m, x, 0.31, z));
    return g;
  }
  function xicara(cor = 0xc0272d, comCafe = true) {
    const g = new THREE.Group();
    g.add(cyl(0.3, 0.22, 0.42, M(cor, 0.35), 0, 0.21, 0, 26));
    if (comCafe) g.add(cyl(0.26, 0.26, 0.04, M(0x3a2412, 0.25), 0, 0.41, 0, 26));
    const alca = torus(0.17, 0.045, M(cor, 0.35), 0.34, 0.22, 0); g.add(alca);
    g.add(cyl(0.42, 0.34, 0.05, M(0xfdf6e3, 0.4), 0, 0.025, 0, 26)); // pires
    return g;
  }
  function bule(cor = 0x2e6fb7) {
    const g = new THREE.Group();
    const corpo = sph(0.42, M(cor, 0.3, { metalness: 0.35 }), 0, 0.4, 0); corpo.scale.y = 0.88; g.add(corpo);
    g.add(cyl(0.16, 0.2, 0.14, M(cor, 0.3), 0, 0.8, 0, 20));
    g.add(sph(0.09, M(0x22242a), 0, 0.92, 0));
    const bico = cyl(0.05, 0.11, 0.55, M(cor, 0.3), 0.48, 0.55, 0, 14); bico.rotation.z = -0.8; g.add(bico);
    const alca = torus(0.24, 0.045, M(0x22242a), -0.44, 0.5, 0); g.add(alca);
    return g;
  }
  function geladeira(cor = 0xe8ecf0) {
    const g = new THREE.Group();
    g.add(box(1.35, 2.9, 1.15, M(cor, 0.35, { metalness: 0.3 }), 0, 1.45, 0));
    g.add(box(1.37, 0.05, 1.17, M(0xb9c2ca), 0, 2.05, 0));
    g.add(cyl(0.035, 0.035, 0.8, M(0x8a939c, 0.3, { metalness: 0.8 }), 0.52, 1.6, 0.62, 10));
    g.add(cyl(0.035, 0.035, 0.5, M(0x8a939c, 0.3, { metalness: 0.8 }), 0.52, 2.35, 0.62, 10));
    const ima = [0xc0272d, 0xf2b705, 0x2e9e4f, 0x2e6fb7];
    ima.forEach((c, i) => g.add(cyl(0.07, 0.07, 0.04, M(c, 0.5), -0.35 + (i % 2) * 0.4, 2.5 - Math.floor(i / 2) * 0.35, 0.6, 14))
      .children);
    g.children.slice(-4).forEach(m => m.rotation.x = Math.PI / 2);
    return g;
  }
  function fogao() {
    const g = new THREE.Group();
    g.add(box(1.5, 1.35, 1.15, M(0xf2f4f6, 0.4), 0, 0.68, 0));
    g.add(box(1.5, 0.1, 1.15, M(0x22242a, 0.5), 0, 1.4, 0));
    for (const [x, z] of [[-0.38, -0.28], [0.38, -0.28], [-0.38, 0.28], [0.38, 0.28]])
      g.add(cyl(0.24, 0.24, 0.05, M(0x3c4148), x, 1.47, z, 22));
    g.add(box(1.15, 0.75, 0.06, M(0x22303c, 0.2, { metalness: 0.5 }), 0, 0.68, 0.59));
    g.add(cyl(0.04, 0.04, 1.2, M(0x8a939c, 0.3, { metalness: 0.8 }), 0, 1.18, 0.64, 10))
      .children;
    g.children[g.children.length - 1].rotation.z = Math.PI / 2;
    for (let i = 0; i < 4; i++) g.add(cyl(0.07, 0.07, 0.08, M(0x22242a), -0.5 + i * 0.33, 1.28, 0.6, 14));
    g.children.slice(-4).forEach(m => m.rotation.x = Math.PI / 2);
    const panela = cyl(0.34, 0.3, 0.3, M(0xb9c2ca, 0.3, { metalness: 0.8 }), -0.38, 1.65, 0.28, 24);
    g.add(panela, cyl(0.36, 0.36, 0.06, M(0x8a939c, 0.3, { metalness: 0.8 }), -0.38, 1.83, 0.28, 24));
    return g;
  }
  function sofa(cor = 0x2e6fb7) {
    const g = new THREE.Group(); const m = M(cor, 0.95);
    g.add(box(3.1, 0.75, 1.35, m, 0, 0.55, 0));
    g.add(box(3.1, 1.15, 0.35, m, 0, 1.25, -0.52));
    g.add(box(0.42, 0.95, 1.35, m, -1.45, 0.85, 0));
    g.add(box(0.42, 0.95, 1.35, m, 1.45, 0.85, 0));
    g.add(box(1.25, 0.28, 1.05, M(0xf2b705, 0.95), -0.68, 1.0, 0.08));
    g.add(box(1.25, 0.28, 1.05, M(0xe85d8a, 0.95), 0.68, 1.0, 0.08));
    return g;
  }
  function cama() {
    const g = new THREE.Group();
    g.add(box(2.2, 0.5, 3.4, M(0x7a4a26, 0.8), 0, 0.35, 0));
    g.add(box(2.2, 1.3, 0.18, M(0x7a4a26, 0.8), 0, 0.95, -1.65));
    g.add(box(2.05, 0.42, 3.2, M(0xfdf6e3, 0.95), 0, 0.78, 0));
    g.add(box(2.08, 0.3, 2.1, M(0x2e9e4f, 0.95), 0, 0.92, 0.5));
    const trav = box(1.25, 0.3, 0.75, M(0xffffff, 0.95), 0, 1.08, -1.15); trav.rotation.x = -0.25; g.add(trav);
    return g;
  }
  function estante() {
    const g = new THREE.Group(); const madeira = M(0x6b4423, 0.8);
    g.add(box(0.12, 3.2, 0.7, madeira, -1.0, 1.6, 0));
    g.add(box(0.12, 3.2, 0.7, madeira, 1.0, 1.6, 0));
    const cores = [0xc0272d, 0x2e6fb7, 0xf2b705, 0x2e9e4f, 0x7a2ea0, 0xe8871e];
    const rnd = seedRand(31);
    for (let p = 0; p < 4; p++) {
      g.add(box(2.1, 0.1, 0.72, madeira, 0, 0.25 + p * 0.85, 0));
      let x = -0.85;
      while (x < 0.75) { const larg = 0.14 + rnd() * 0.12, alt = 0.55 + rnd() * 0.2;
        g.add(box(larg, alt, 0.5, M(cores[(rnd() * 6) | 0], 0.8), x + larg / 2, 0.3 + p * 0.85 + alt / 2, 0));
        x += larg + 0.03; }
    }
    return g;
  }
  function tv(textoTela = "AO VIVO") {
    const g = new THREE.Group();
    g.add(box(2.9, 1.75, 0.14, M(0x14161c, 0.4), 0, 1.65, 0));
    const tex = canvasTex(640, 380, (c, w, h) => {
      const grad = c.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, "#2e7cd6"); grad.addColorStop(1, "#173a5e");
      c.fillStyle = grad; c.fillRect(0, 0, w, h);
      c.fillStyle = "#c0272d"; c.fillRect(24, 24, 150, 54);
      c.fillStyle = "#fff"; c.font = "900 40px DejaVu Sans"; c.textAlign = "center";
      c.fillText(textoTela, w / 2, h / 2 + 16);
      c.fillStyle = "rgba(255,255,255,0.9)"; c.fillRect(0, h - 58, w, 58);
      c.fillStyle = "#1d1d2b"; c.font = "700 34px DejaVu Sans";
      c.fillText("notícia urgente da cidade", w / 2, h - 18);
    });
    const tela = new THREE.Mesh(new THREE.PlaneGeometry(2.72, 1.58),
      new THREE.MeshStandardMaterial({ map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.6 }));
    tela.position.set(0, 1.65, 0.08); g.add(tela);
    g.add(box(0.5, 0.75, 0.3, M(0x14161c), 0, 0.4, 0));
    g.add(box(1.5, 0.09, 0.6, M(0x14161c), 0, 0.05, 0));
    return g;
  }
  function luminaria() {
    const g = new THREE.Group();
    g.add(cyl(0.3, 0.36, 0.09, M(0x3c4148), 0, 0.05, 0, 20));
    g.add(cyl(0.045, 0.045, 2.3, M(0x3c4148, 0.5, { metalness: 0.6 }), 0, 1.2, 0, 12));
    g.add(cyl(0.34, 0.5, 0.65, M(0xffe2a8, 0.9, { emissive: 0xffc96b, emissiveIntensity: 0.85 }), 0, 2.55, 0, 22));
    const p = new THREE.PointLight(0xffc96b, 10, 9); p.position.set(0, 2.5, 0.3); g.add(p);
    return g;
  }

  // ---------- objetos-herói e veículos ----------
  function carro(cor = 0xc0272d) {
    const g = new THREE.Group();
    g.add(box(3.5, 0.78, 1.65, M(cor, 0.32, { metalness: 0.55 }), 0, 0.72, 0));
    g.add(box(1.9, 0.68, 1.5, M(0x22303c, 0.12, { metalness: 0.6 }), -0.15, 1.42, 0));
    g.add(box(2.0, 0.1, 1.56, M(cor, 0.32, { metalness: 0.55 }), -0.15, 1.8, 0));
    for (const [x, z] of [[-1.15, 0.83], [1.15, 0.83], [-1.15, -0.83], [1.15, -0.83]]) {
      const roda = cyl(0.4, 0.4, 0.24, M(0x181a1d, 0.9), x, 0.4, z, 24); roda.rotation.x = Math.PI / 2; g.add(roda);
      const calota = cyl(0.19, 0.19, 0.26, M(0xc9ced4, 0.3, { metalness: 0.8 }), x, 0.4, z, 18);
      calota.rotation.x = Math.PI / 2; g.add(calota);
    }
    for (const z of [-0.55, 0.55]) {
      g.add(sph(0.14, M(0xfff3c4, 0.2, { emissive: 0xffdf8a, emissiveIntensity: 0.8 }), 1.76, 0.82, z));
      g.add(box(0.06, 0.2, 0.34, M(0xc0272d, 0.3, { emissive: 0x7a0f14, emissiveIntensity: 0.6 }), -1.76, 0.82, z));
    }
    g.userData.rodas = g.children.filter(c => c.geometry && c.geometry.type === "CylinderGeometry");
    return g;
  }
  function onibus(cor = 0xf2b705) {
    const g = new THREE.Group();
    g.add(box(5.6, 2.2, 2.0, M(cor, 0.45, { metalness: 0.3 }), 0, 1.65, 0));
    g.add(box(5.65, 0.5, 2.05, M(0x22303c, 0.2, { metalness: 0.4 }), 0, 2.25, 0));
    for (let i = 0; i < 5; i++) g.add(box(0.8, 0.42, 0.06, M(0x9fd4ef, 0.15, { metalness: 0.5 }), -2.1 + i * 1.05, 2.25, 1.04));
    g.add(box(0.85, 1.7, 0.06, M(0x22303c), 2.35, 1.35, 1.04));
    for (const x of [-1.9, 1.9]) for (const z of [-1.0, 1.0]) {
      const roda = cyl(0.52, 0.52, 0.3, M(0x181a1d, 0.9), x, 0.52, z, 26); roda.rotation.x = Math.PI / 2; g.add(roda);
    }
    return g;
  }
  function bicicleta(cor = 0xc0272d) {
    const g = new THREE.Group(); const metal = M(cor, 0.35, { metalness: 0.6 });
    for (const x of [-0.85, 0.85]) {
      const roda = torus(0.52, 0.045, M(0x22242a, 0.8), x, 0.52, 0); g.add(roda);
      for (let i = 0; i < 3; i++) { const raio = cyl(0.015, 0.015, 1.0, M(0xb9c2ca, 0.3, { metalness: 0.8 }), x, 0.52, 0, 6);
        raio.rotation.z = i * Math.PI / 3; g.add(raio); }
    }
    const tubo = (x1, y1, x2, y2) => { const d = Math.hypot(x2 - x1, y2 - y1);
      const m = cyl(0.04, 0.04, d, metal, (x1 + x2) / 2, (y1 + y2) / 2, 0, 10);
      m.rotation.z = Math.atan2(y2 - y1, x2 - x1) - Math.PI / 2; g.add(m); };
    tubo(-0.85, 0.52, -0.15, 1.25); tubo(-0.15, 1.25, 0.62, 1.18); tubo(0.62, 1.18, 0.85, 0.52);
    tubo(-0.15, 1.25, 0.05, 0.55); tubo(0.05, 0.55, 0.62, 1.18); tubo(0.05, 0.55, -0.85, 0.52);
    g.add(box(0.42, 0.09, 0.3, M(0x3a2a16, 0.8), -0.2, 1.32, 0));
    const guidao = cyl(0.035, 0.035, 0.72, M(0x8a939c, 0.3, { metalness: 0.8 }), 0.66, 1.32, 0, 10);
    guidao.rotation.x = Math.PI / 2; g.add(guidao);
    return g;
  }
  function navio() {
    const g = new THREE.Group();
    const casco = box(6.4, 1.5, 2.0, M(0x8a3324, 0.6, { metalness: 0.3 }), 0, 0.85, 0); g.add(casco);
    const proa = cone(1.0, 2.0, M(0x8a3324, 0.6), 4.1, 0.85, 0, 4);
    proa.rotation.z = -Math.PI / 2; proa.rotation.y = Math.PI / 4; proa.scale.set(1, 1, 0.75); g.add(proa);
    g.add(box(6.5, 0.18, 2.1, M(0x5a3d24, 0.8), 0, 1.68, 0));
    g.add(box(1.9, 1.5, 1.7, M(0xf2f4f6, 0.6), -1.9, 2.5, 0));
    g.add(box(1.6, 0.55, 1.75, M(0x22303c, 0.25), -1.9, 3.0, 0));
    const cores = [0xc0272d, 0x2e6fb7, 0x2e9e4f, 0xe8871e];
    cores.forEach((c, i) => g.add(box(1.5, 0.85, 1.7, M(c, 0.65), 0.2 + (i % 2) * 1.6, 2.2 + Math.floor(i / 2) * 0.9, 0)));
    g.add(cyl(0.09, 0.13, 3.2, M(0x3c4148), 2.6, 3.2, 0, 12));
    return g;
  }
  function barco() {
    const g = new THREE.Group();
    const casco = box(3.2, 0.85, 1.3, M(0x2e6fb7, 0.55), 0, 0.5, 0); g.add(casco);
    const proa = cone(0.65, 1.3, M(0x2e6fb7, 0.55), 2.15, 0.5, 0, 4);
    proa.rotation.z = -Math.PI / 2; proa.rotation.y = Math.PI / 4; g.add(proa);
    g.add(box(3.25, 0.14, 1.38, M(0xfdf6e3, 0.8), 0, 0.98, 0));
    g.add(cyl(0.05, 0.07, 3.0, M(0x6b4a2f), -0.2, 2.4, 0, 10));
    const velaTex = canvasTex(256, 320, (c, w, h) => { c.fillStyle = "#fdf6e3"; c.fillRect(0, 0, w, h);
      c.fillStyle = "#c0272d"; c.fillRect(0, h * 0.62, w, h * 0.16); });
    const vela = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 2.3),
      new THREE.MeshStandardMaterial({ map: velaTex, side: THREE.DoubleSide, roughness: 0.9 }));
    vela.position.set(0.72, 2.5, 0); vela.castShadow = true; g.add(vela);
    return g;
  }
  function aviao() {
    const g = new THREE.Group(); const branco = M(0xf2f4f6, 0.35, { metalness: 0.35 });
    const corpo = cyl(0.55, 0.55, 4.6, branco, 0, 1.1, 0, 26); corpo.rotation.z = Math.PI / 2; g.add(corpo);
    const nariz = sph(0.55, branco, 2.3, 1.1, 0); nariz.scale.x = 1.5; g.add(nariz);
    g.add(box(1.15, 0.1, 4.4, M(0x2e6fb7, 0.45), -0.2, 0.95, 0));
    g.add(box(0.85, 1.15, 0.12, M(0xc0272d, 0.45), -2.25, 1.75, 0));
    g.add(box(0.7, 0.09, 1.9, M(0x2e6fb7, 0.45), -2.3, 1.25, 0));
    for (let i = 0; i < 7; i++) for (const z of [-0.56, 0.56])
      g.add(sph(0.11, M(0x22303c, 0.2), -1.6 + i * 0.52, 1.32, z));
    for (const z of [-1.5, 1.5]) {
      const turb = cyl(0.3, 0.34, 0.95, M(0x8a939c, 0.35, { metalness: 0.6 }), 0.1, 0.55, z, 20);
      turb.rotation.z = Math.PI / 2; g.add(turb);
    }
    return g;
  }
  function foguete() {
    const g = new THREE.Group();
    g.add(cyl(0.55, 0.62, 2.3, M(0xe8ecf0, 0.35, { metalness: 0.4 }), 0, 1.55, 0, 28));
    g.add(cone(0.55, 1.05, M(0xc0272d, 0.45), 0, 3.22, 0, 28));
    const janela = cyl(0.27, 0.27, 0.1, M(0x9fd4ef, 0.15, { metalness: 0.5 }), 0, 2.1, 0.56, 24);
    janela.rotation.x = Math.PI / 2; g.add(janela);
    for (let i = 0; i < 3; i++) { const a = i / 3 * Math.PI * 2 + 0.5;
      const aleta = box(0.08, 0.95, 0.62, M(0xc0272d, 0.5), Math.sin(a) * 0.72, 0.45, Math.cos(a) * 0.72);
      aleta.rotation.y = a; g.add(aleta); }
    const chama = cone(0.42, 1.25, M(0xff8c2e, 0.6,
      { emissive: 0xff6a00, emissiveIntensity: 2.0, transparent: true, opacity: 0.92 }), 0, -0.35, 0, 20);
    chama.rotation.x = Math.PI; g.add(chama);
    g.userData.atualizar = t => { chama.scale.set(1, 0.85 + Math.sin(t * 17) * 0.22, 1); };
    return g;
  }
  function satelite() {
    const g = new THREE.Group();
    g.add(box(0.9, 1.3, 0.9, M(0xd9dee4, 0.35, { metalness: 0.7 }), 0, 1.3, 0));
    for (const s of [-1, 1]) {
      g.add(box(1.9, 0.95, 0.06, M(0x1d3a6e, 0.3, { metalness: 0.6, emissive: 0x1d3a6e, emissiveIntensity: 0.35 }),
        s * 1.55, 1.3, 0));
      g.add(cyl(0.05, 0.05, 0.7, M(0x8a939c, 0.3, { metalness: 0.8 }), s * 0.72, 1.3, 0, 10))
        .children;
      g.children[g.children.length - 1].rotation.z = Math.PI / 2;
    }
    const antena = cone(0.42, 0.35, M(0xf2f4f6, 0.4), 0, 0.45, 0.3, 22);
    antena.rotation.x = Math.PI * 0.85; g.add(antena);
    g.add(sph(0.09, M(0xc0272d, 0.4, { emissive: 0xc0272d, emissiveIntensity: 1.6 }), 0, 2.1, 0));
    return g;
  }
  function lua(raio = 1.35) {
    const tex = canvasTex(512, 256, (c, w, h) => {
      c.fillStyle = "#e8e2d2"; c.fillRect(0, 0, w, h);
      const rnd = seedRand(9);
      for (let i = 0; i < 90; i++) { const r = 4 + rnd() * 26, x = rnd() * w, y = rnd() * h;
        c.fillStyle = "rgba(150,142,124,0.75)"; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
        c.fillStyle = "rgba(245,240,226,0.8)"; c.beginPath(); c.arc(x - r * 0.25, y - r * 0.25, r * 0.72, 0, 7); c.fill(); }
    });
    const g = new THREE.Group();
    const m = new THREE.Mesh(new THREE.SphereGeometry(raio, 40, 28),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, emissive: 0xcfc4a4, emissiveIntensity: 0.22 }));
    m.position.y = raio; m.castShadow = true; g.add(m);
    g.userData.atualizar = t => { m.rotation.y = t * 0.14; };
    return g;
  }
  function terra(raio = 1.3) {
    const tex = canvasTex(512, 256, (c, w, h) => {
      c.fillStyle = "#2e7cd6"; c.fillRect(0, 0, w, h); c.fillStyle = "#3f9e4d";
      const blob = (x, y, r) => { c.beginPath(); c.ellipse(x, y, r, r * 0.72, 0.4, 0, 7); c.fill(); };
      blob(120, 80, 62); blob(150, 165, 40); blob(300, 70, 74); blob(320, 150, 46); blob(430, 185, 38);
      c.fillStyle = "rgba(255,255,255,0.85)"; c.fillRect(0, 0, w, 16); c.fillRect(0, h - 16, w, 16);
    });
    const g = new THREE.Group();
    const m = new THREE.Mesh(new THREE.SphereGeometry(raio, 40, 28),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 0.6 }));
    m.position.y = raio; m.castShadow = true; g.add(m);
    g.userData.atualizar = t => { m.rotation.y = t * 0.3; };
    return g;
  }
  function vulcao(esc = 1) {
    const g = new THREE.Group();
    const corpo = cone(3.4, 4.4, M(0x5c4a3a, 1, { flatShading: true }), 0, 2.2, 0, 11); g.add(corpo);
    g.add(cyl(0.85, 1.15, 0.5, M(0x3a2e24, 1, { flatShading: true }), 0, 4.35, 0, 11));
    const lava = cyl(0.78, 0.78, 0.14, M(0xff6a00, 0.5, { emissive: 0xff5500, emissiveIntensity: 2.2 }), 0, 4.62, 0, 22);
    g.add(lava);
    for (let i = 0; i < 3; i++) { const a = i * 2.2 + 0.6;
      const rio = box(0.42, 3.4, 0.14, M(0xff7a1a, 0.5, { emissive: 0xff5500, emissiveIntensity: 1.7 }),
        Math.sin(a) * 1.55, 2.5, Math.cos(a) * 1.55);
      rio.rotation.set(Math.cos(a) * 0.62, a, -Math.sin(a) * 0.62); g.add(rio); }
    const fumaca = particulas(0x8a8f96, 26, 1.6, 4.8, 3.2); g.add(fumaca);
    g.scale.setScalar(esc);
    g.userData.atualizar = t => { if (fumaca.userData.atualizar) fumaca.userData.atualizar(t); };
    return g;
  }
  function placa(texto, sub = "") {
    const tex = canvasTex(640, 420, (g, w, h) => {
      g.fillStyle = "#fdf6e3"; g.fillRect(0, 0, w, h);
      g.strokeStyle = "#8a2be2"; g.lineWidth = 14; g.strokeRect(10, 10, w - 20, h - 20);
      g.fillStyle = "#1d1d2b"; g.textAlign = "center"; g.font = "900 58px DejaVu Sans, sans-serif";
      const palavras = String(texto).toUpperCase().split(" "); let linha = "", y = 120;
      for (const p of palavras) {
        if ((linha + " " + p).length > 16) { g.fillText(linha, w / 2, y); y += 66; linha = p; }
        else linha = (linha + " " + p).trim();
      }
      g.fillText(linha, w / 2, y);
      g.fillStyle = "#c0272d"; g.font = "700 40px DejaVu Sans, sans-serif";
      g.fillText(sub, w / 2, h - 52);
    });
    const g = new THREE.Group();
    g.add(box(2.5, 1.65, 0.09, new THREE.MeshStandardMaterial({ map: tex, roughness: 0.7 }), 0, 1.55, 0));
    g.add(cyl(0.05, 0.05, 1.5, M(0x6b4a2f), -0.9, 0.4, -0.08, 10));
    g.add(cyl(0.05, 0.05, 1.5, M(0x6b4a2f), 0.9, 0.4, -0.08, 10));
    return g;
  }
  function documento(titulo, linhas = [], carimbo = "") {
    const tex = canvasTex(480, 640, (g, w, h) => {
      g.fillStyle = "#fdf8ec"; g.fillRect(0, 0, w, h);
      g.strokeStyle = "#b9a888"; g.lineWidth = 6; g.strokeRect(14, 14, w - 28, h - 28);
      g.fillStyle = "#1d1d2b"; g.textAlign = "center"; g.font = "900 52px DejaVu Sans";
      g.fillText(String(titulo).toUpperCase(), w / 2, 92);
      g.font = "700 34px DejaVu Sans"; g.fillStyle = "#3c4148";
      linhas.slice(0, 7).forEach((l, i) => g.fillText(l, w / 2, 175 + i * 56));
      if (carimbo) { g.save(); g.translate(w / 2, h - 120); g.rotate(-0.22);
        g.strokeStyle = "#c0272d"; g.lineWidth = 8; g.strokeRect(-170, -52, 340, 104);
        g.fillStyle = "#c0272d"; g.font = "900 58px DejaVu Sans";
        g.fillText(String(carimbo).toUpperCase(), 0, 22); g.restore(); }
    });
    const g = new THREE.Group();
    const folha = new THREE.Mesh(new THREE.PlaneGeometry(1.55, 2.05),
      new THREE.MeshStandardMaterial({ map: tex, side: THREE.DoubleSide, roughness: 0.85 }));
    folha.position.y = 1.35; folha.castShadow = true; g.add(folha);
    g.add(box(1.62, 2.12, 0.04, M(0xe8dcc0, 0.9), 0, 1.35, -0.035));
    return g;
  }
  function celular(textoTela = "09:41", sub = "") {
    const g = new THREE.Group();
    g.add(box(1.05, 2.1, 0.13, M(0x1c1e24, 0.35, { metalness: 0.6 }), 0, 1.05, 0));
    const tex = canvasTex(256, 512, (c, w, h) => {
      const grad = c.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, "#2e7cd6"); grad.addColorStop(1, "#7a2ea0");
      c.fillStyle = grad; c.fillRect(0, 0, w, h);
      c.fillStyle = "#fff"; c.textAlign = "center"; c.font = "900 62px DejaVu Sans";
      const palavras = String(textoTela).split(" "); let linha = "", y = 150;
      for (const p of palavras) { if ((linha + " " + p).length > 9) { c.fillText(linha, w / 2, y); y += 72; linha = p; }
        else linha = (linha + " " + p).trim(); }
      c.fillText(linha, w / 2, y);
      c.font = "700 32px DejaVu Sans"; c.fillText(sub, w / 2, y + 62);
      const cores = ["#f2b705", "#2e9e4f", "#c0272d", "#fff"];
      for (let i = 0; i < 8; i++) { c.fillStyle = cores[i % 4];
        c.beginPath(); c.roundRect(28 + (i % 4) * 54, 360 + Math.floor(i / 4) * 74, 42, 42, 10); c.fill(); }
    });
    const tela = new THREE.Mesh(new THREE.PlaneGeometry(0.94, 1.98),
      new THREE.MeshStandardMaterial({ map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.55 }));
    tela.position.set(0, 1.05, 0.075); g.add(tela);
    return g;
  }
  function relogio() {
    const g = new THREE.Group();
    g.add(torus(1.05, 0.16, M(0xd9a514, 0.3, { metalness: 0.85 }), 0, 1.25, 0));
    const mostrador = cyl(1.02, 1.02, 0.12, M(0xfdf8ec, 0.5), 0, 1.25, -0.02, 40);
    mostrador.rotation.x = Math.PI / 2; g.add(mostrador);
    for (let i = 0; i < 12; i++) { const a = i / 12 * Math.PI * 2;
      const marca = box(0.07, i % 3 ? 0.16 : 0.26, 0.05, M(0x22242a),
        Math.sin(a) * 0.84, 1.25 + Math.cos(a) * 0.84, 0.07);
      marca.rotation.z = -a; g.add(marca); }
    const hora = box(0.1, 0.55, 0.05, M(0x22242a), 0, 1.45, 0.1); g.add(hora);
    const min = box(0.07, 0.85, 0.05, M(0xc0272d), 0, 1.57, 0.12); g.add(min);
    g.add(sph(0.11, M(0xd9a514, 0.3, { metalness: 0.85 }), 0, 1.25, 0.14));
    g.userData.atualizar = t => {
      hora.rotation.z = -t * 0.5; hora.position.set(Math.sin(t * 0.5) * 0.2, 1.25 + Math.cos(t * 0.5) * 0.2, 0.1);
      min.rotation.z = -t * 2.4; min.position.set(Math.sin(t * 2.4) * 0.32, 1.25 + Math.cos(t * 2.4) * 0.32, 0.12);
    };
    return g;
  }
  function moeda(simbolo = "R$") {
    const g = new THREE.Group();
    const disco = cyl(1.05, 1.05, 0.16, M(0xf2b705, 0.25, { metalness: 0.9 }), 0, 1.15, 0, 44);
    disco.rotation.x = Math.PI / 2; g.add(disco);
    const tex = canvasTex(320, 320, (c) => {
      c.fillStyle = "#f7c948"; c.beginPath(); c.arc(160, 160, 158, 0, 7); c.fill();
      c.strokeStyle = "#b97f06"; c.lineWidth = 12; c.beginPath(); c.arc(160, 160, 138, 0, 7); c.stroke();
      c.fillStyle = "#8a5d04"; c.textAlign = "center"; c.font = "900 150px DejaVu Sans";
      c.fillText(simbolo, 160, 218);
    });
    const face = new THREE.Mesh(new THREE.CircleGeometry(1.0, 44),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 0.35, metalness: 0.5 }));
    face.position.set(0, 1.15, 0.09); g.add(face);
    g.userData.atualizar = t => { g.rotation.y = Math.sin(t * 2.2) * 0.5; };
    return g;
  }
  function livro(titulo = "O GRANDE SEGREDO", cor = 0x7a2ea0) {
    const g = new THREE.Group();
    g.add(box(1.5, 2.05, 0.34, M(cor, 0.6), 0, 1.05, 0));
    g.add(box(1.38, 1.92, 0.36, M(0xfdf6e3, 0.9), 0.07, 1.05, 0.01));
    const tex = canvasTex(300, 410, (c, w, h) => {
      c.fillStyle = "#" + cor.toString(16).padStart(6, "0"); c.fillRect(0, 0, w, h);
      c.strokeStyle = "#f2b705"; c.lineWidth = 8; c.strokeRect(16, 16, w - 32, h - 32);
      c.fillStyle = "#fff"; c.textAlign = "center"; c.font = "900 46px DejaVu Sans";
      const palavras = String(titulo).toUpperCase().split(" "); let linha = "", y = 140;
      for (const p of palavras) { if ((linha + " " + p).length > 10) { c.fillText(linha, w / 2, y); y += 58; linha = p; }
        else linha = (linha + " " + p).trim(); }
      c.fillText(linha, w / 2, y);
    });
    const capa = new THREE.Mesh(new THREE.PlaneGeometry(1.44, 1.98),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 0.6 }));
    capa.position.set(0, 1.05, 0.24); g.add(capa);
    return g;
  }
  function chave() {
    const g = new THREE.Group(); const ouro = M(0xd9a514, 0.28, { metalness: 0.9 });
    g.add(torus(0.55, 0.13, ouro, 0, 2.0, 0));
    g.add(cyl(0.11, 0.11, 1.7, ouro, 0, 0.85, 0, 16));
    g.add(box(0.5, 0.16, 0.14, ouro, 0.28, 0.3, 0));
    g.add(box(0.38, 0.16, 0.14, ouro, 0.22, 0.05, 0));
    return g;
  }
  function coneTransito() {
    const g = new THREE.Group();
    g.add(box(0.85, 0.09, 0.85, M(0xd95f1e, 0.8), 0, 0.045, 0));
    g.add(cyl(0.09, 0.4, 1.05, M(0xf26d21, 0.65), 0, 0.62, 0, 26));
    g.add(cyl(0.225, 0.3, 0.26, M(0xf4f6f8, 0.35, { emissive: 0x888888, emissiveIntensity: 0.25 }), 0, 0.68, 0, 26));
    g.add(sph(0.1, M(0xf26d21, 0.65), 0, 1.15, 0));
    return g;
  }
  function cerca(largura = 6, cor = 0x8a939c) {
    const g = new THREE.Group(); const metal = M(cor, 0.45, { metalness: 0.7 });
    for (let x = -largura / 2; x <= largura / 2; x += 0.55)
      g.add(cyl(0.035, 0.035, 1.7, metal, x, 0.85, 0, 8));
    g.add(box(largura, 0.08, 0.08, metal, 0, 1.62, 0));
    g.add(box(largura, 0.08, 0.08, metal, 0, 0.25, 0));
    return g;
  }
  function caixaPapelão() { return caixaPapelao(); }
  function caixaPapelao() {
    const g = new THREE.Group(); const papelao = M(0xc9a06a, 0.95);
    g.add(box(1.5, 1.15, 1.15, papelao, 0, 0.58, 0));
    g.add(box(1.54, 0.1, 0.58, M(0xb98d54, 0.95), 0, 1.18, -0.3));
    g.add(box(1.54, 0.1, 0.58, M(0xd4ac74, 0.95), 0, 1.18, 0.3));
    g.add(box(0.22, 1.17, 1.17, M(0xe8dcc0, 0.9), 0, 0.58, 0));
    return g;
  }
  function mala(cor = 0xc0272d) {
    const g = new THREE.Group();
    g.add(box(1.35, 1.85, 0.55, M(cor, 0.7), 0, 1.0, 0));
    g.add(box(1.37, 0.16, 0.57, M(0x22242a), 0, 1.0, 0));
    const alca = torus(0.3, 0.05, M(0x22242a), 0, 2.05, 0); alca.scale.y = 0.7; g.add(alca);
    for (const x of [-0.45, 0.45]) { const roda = cyl(0.13, 0.13, 0.1, M(0x22242a), x, 0.13, 0, 16);
      roda.rotation.x = Math.PI / 2; g.add(roda); }
    return g;
  }
  function guardaChuva(cor = 0xc0272d) {
    const g = new THREE.Group();
    const copa = cone(1.45, 0.62, M(cor, 0.75), 0, 2.55, 0, 18); g.add(copa);
    g.add(cyl(0.04, 0.04, 2.3, M(0x3c4148, 0.4, { metalness: 0.7 }), 0, 1.35, 0, 10));
    const cabo = torus(0.2, 0.04, M(0x6b4423), 0.18, 0.28, 0); g.add(cabo);
    return g;
  }
  function balaoAr(cor = 0xe85d8a) {
    const g = new THREE.Group();
    const b = sph(0.85, M(cor, 0.35), 0, 2.2, 0); b.scale.y = 1.18; g.add(b);
    g.add(cone(0.14, 0.22, M(cor, 0.5), 0, 1.12, 0, 14));
    g.add(cyl(0.015, 0.015, 1.1, M(0x8a939c), 0, 0.55, 0, 6));
    return g;
  }
  function bauTesouro() {
    const g = new THREE.Group(); const madeira = M(0x6b4423, 0.85);
    g.add(box(1.9, 0.95, 1.15, madeira, 0, 0.48, 0));
    const tampa = cyl(0.58, 0.58, 1.9, madeira, 0, 0.98, 0, 20);
    tampa.rotation.z = Math.PI / 2; tampa.scale.set(1, 1, 1); g.add(tampa);
    for (const x of [-0.7, 0, 0.7]) g.add(box(0.16, 1.5, 1.2, M(0xd9a514, 0.3, { metalness: 0.85 }), x, 0.72, 0));
    g.add(box(0.34, 0.42, 0.14, M(0xd9a514, 0.3, { metalness: 0.85 }), 0, 0.95, 0.62));
    g.add(sph(0.09, M(0x3a2a16), 0, 0.95, 0.7));
    return g;
  }
  function coroa() {
    const g = new THREE.Group(); const ouro = M(0xf2b705, 0.25, { metalness: 0.9 });
    g.add(cyl(0.78, 0.85, 0.5, ouro, 0, 0.55, 0, 26));
    for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2;
      g.add(cone(0.2, 0.62, ouro, Math.sin(a) * 0.72, 1.08, Math.cos(a) * 0.72, 10));
      g.add(sph(0.11, M([0xc0272d, 0x2e6fb7, 0x2e9e4f][i % 3], 0.3), Math.sin(a) * 0.72, 1.45, Math.cos(a) * 0.72)); }
    return g;
  }
  function telescopio() {
    const g = new THREE.Group();
    const tubo = cyl(0.24, 0.32, 2.2, M(0x22304a, 0.35, { metalness: 0.6 }), 0, 1.9, 0, 22);
    tubo.rotation.z = 0.72; g.add(tubo);
    const lente = cyl(0.3, 0.3, 0.14, M(0x9fd4ef, 0.15, { metalness: 0.6 }), 0.78, 2.62, 0, 22);
    lente.rotation.z = 0.72; g.add(lente);
    for (let i = 0; i < 3; i++) { const a = i / 3 * Math.PI * 2;
      const perna = cyl(0.045, 0.045, 1.7, M(0x8a939c, 0.4, { metalness: 0.7 }),
        Math.sin(a) * 0.5, 0.8, Math.cos(a) * 0.5, 10);
      perna.rotation.set(Math.cos(a) * 0.5, 0, -Math.sin(a) * 0.5); g.add(perna); }
    return g;
  }
  function termometro() {
    const g = new THREE.Group();
    g.add(box(0.75, 3.1, 0.18, M(0xfdf6e3, 0.7), 0, 1.75, 0));
    g.add(cyl(0.13, 0.13, 2.3, M(0xe8ecf0, 0.3), 0, 2.0, 0.12, 16));
    const mercurio = cyl(0.09, 0.09, 1.5, M(0xc0272d, 0.4, { emissive: 0x7a0f14, emissiveIntensity: 0.5 }), 0, 1.6, 0.13, 14);
    g.add(mercurio);
    g.add(sph(0.3, M(0xc0272d, 0.4, { emissive: 0x7a0f14, emissiveIntensity: 0.5 }), 0, 0.62, 0.12));
    for (let i = 0; i < 8; i++) g.add(box(i % 2 ? 0.22 : 0.36, 0.045, 0.05, M(0x22242a), 0.28, 0.95 + i * 0.3, 0.11));
    g.userData.atualizar = t => { const h = 1.1 + Math.sin(t * 0.9) * 0.55;
      mercurio.scale.y = h / 1.5; mercurio.position.y = 0.85 + h / 2; };
    return g;
  }
  function fogueira() {
    const g = new THREE.Group();
    for (let i = 0; i < 7; i++) { const a = i / 7 * Math.PI * 2;
      g.add(sph(0.22, M(0x8a8f96, 1, { flatShading: true }), Math.sin(a) * 0.85, 0.16, Math.cos(a) * 0.85)); }
    for (let i = 0; i < 4; i++) { const tronco = cyl(0.09, 0.11, 1.3, M(0x5a3d24, 0.95), 0, 0.28, 0, 10);
      tronco.rotation.set(Math.PI / 2.4, i * 1.7, 0); g.add(tronco); }
    const chamas = [];
    [[0.5, 1.35, 0xff6a00], [0.34, 1.05, 0xff9a1a], [0.2, 0.75, 0xffd23e]].forEach(([r, h, c]) => {
      const f = cone(r, h, M(c, 0.6, { emissive: c, emissiveIntensity: 1.9, transparent: true, opacity: 0.92 }),
        0, 0.35 + h / 2, 0, 16); chamas.push(f); g.add(f); });
    const luz = new THREE.PointLight(0xff8c2e, 22, 12); luz.position.set(0, 1.4, 0.6); g.add(luz);
    g.userData.atualizar = t => chamas.forEach((f, i) => {
      f.scale.set(1 + Math.sin(t * 9 + i * 2) * 0.12, 1 + Math.sin(t * 11 + i) * 0.18, 1);
      f.rotation.y = t * (1.4 + i * 0.5); });
    return g;
  }
  function barraca(cor = 0xe8871e) {
    const g = new THREE.Group();
    const corpo = cone(1.9, 2.1, M(cor, 0.9, { flatShading: true }), 0, 1.05, 0, 4);
    corpo.rotation.y = Math.PI / 4; corpo.scale.set(1.25, 1, 1); g.add(corpo);
    const porta = cone(0.72, 1.25, M(0x3a2a16, 0.95, { flatShading: true }), 0, 0.63, 1.28, 4);
    porta.rotation.y = Math.PI / 4; porta.scale.set(0.8, 1, 0.4); g.add(porta);
    return g;
  }
  function ponte(largura = 9) {
    const g = new THREE.Group(); const madeira = M(0x7a4a26, 0.85);
    for (let i = 0; i < 12; i++) { const x = -largura / 2 + i * (largura / 11);
      const y = 1.15 - Math.pow(Math.abs(x) / (largura / 2), 2) * 0.75;
      g.add(box(largura / 11 - 0.04, 0.14, 1.9, madeira, x, y, 0)); }
    for (const z of [-0.88, 0.88]) for (let i = 0; i <= 6; i++) {
      const x = -largura / 2 + i * (largura / 6);
      const y = 1.15 - Math.pow(Math.abs(x) / (largura / 2), 2) * 0.75;
      g.add(cyl(0.06, 0.06, 0.95, madeira, x, y + 0.45, z, 8)); }
    return g;
  }
  function ancora() {
    const g = new THREE.Group(); const metal = M(0x3c4148, 0.45, { metalness: 0.75 });
    g.add(torus(0.34, 0.08, metal, 0, 2.55, 0));
    g.add(cyl(0.09, 0.09, 2.2, metal, 0, 1.35, 0, 14));
    const trav = cyl(0.07, 0.07, 1.5, metal, 0, 2.05, 0, 12); trav.rotation.z = Math.PI / 2; g.add(trav);
    for (const s of [-1, 1]) {
      const braco = torus(0.75, 0.09, metal, s * 0.55, 0.75, 0);
      braco.rotation.z = s * 0.9; g.add(braco);
      g.add(cone(0.24, 0.55, metal, s * 1.18, 1.05, 0, 12));
      g.children[g.children.length - 1].rotation.z = s * -0.7;
    }
    return g;
  }
  function particulas(cor = 0xffffff, n = 60, largura = 6, alturaBase = 0.2, altura = 3.4, tamanho = 0.07) {
    const geo = new THREE.BufferGeometry(); const pos = new Float32Array(n * 3);
    const rnd = seedRand(n * 131 + largura * 17 | 0); const sementes = [];
    for (let i = 0; i < n; i++) sementes.push([rnd(), rnd(), rnd()]);
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    const pontos = new THREE.Points(geo, new THREE.PointsMaterial({
      color: cor, size: tamanho, transparent: true, opacity: 0.9, depthWrite: false }));
    pontos.userData.atualizar = t => {
      for (let i = 0; i < n; i++) { const [a, b, c] = sementes[i];
        pos[i * 3] = (a - 0.5) * largura + Math.sin(t * 0.9 + i) * 0.25;
        pos[i * 3 + 1] = alturaBase + ((b + t * 0.07 * (0.6 + c)) % 1) * altura;
        pos[i * 3 + 2] = (c - 0.5) * 3.5; }
      geo.attributes.position.needsUpdate = true;
    };
    pontos.userData.atualizar(0);
    return pontos;
  }
  function chuva(n = 220) {
    const p = particulas(0x9fd4ef, n, 11, 0, 6.5, 0.1);
    const base = p.userData.atualizar;
    p.userData.atualizar = t => base(-t * 2.6);
    return p;
  }

  // ---------- seres vivos 2D ----------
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
    yellow: 0, gazeX: 0.4, gazeY: -0.2, mouthW: 34, smile: 0.25, open: 0, oMouth: 0,
    teeth: 0, tremble: 0, sweat: 0, squeeze: 0, vein: 0, tear: 0 };
  const POSES = {
    "em-pe":        { armR: [470, 640], armL: [170, 660], lean: 0 },
    "apontando":    { armR: [545, 430], armL: [175, 690], lean: 6, grip: false },
    "apontando-esq":{ armR: [465, 690], armL: [95, 430], lean: -6, grip: false },
    "segurando":    { armR: [500, 560], armL: [330, 600], lean: 5, grip: true },
    "segurando-alto":{ armR: [520, 330], armL: [300, 420], lean: -4, grip: true },
    "assustado":    { armR: [540, 260], armL: [100, 280], lean: -7 },
    "comemorando":  { armR: [530, 210], armL: [110, 210], lean: 0 },
    "andando":      { armR: [455, 620], armL: [185, 640], lean: 4, walkAmp: 1 },
    "correndo":     { armR: [500, 520], armL: [150, 560], lean: 13, walkAmp: 1.5 },
    "empurrando":   { armR: [545, 470], armL: [520, 560], lean: 16, grip: true },
    "filmando":     { armR: [520, 360], armL: [300, 470], lean: 3, grip: true },
    "sentado":      { armR: [460, 600], armL: [180, 620], lean: 2, sentado: true },
    "flutuando":    { armR: [545, 380], armL: [95, 430], lean: 0, flutuando: true },
    "caindo":       { armR: [550, 230], armL: [90, 260], lean: 0, caindo: true },
    "nadando":      { armR: [540, 330], armL: [120, 560], lean: 10, walkAmp: 0.7 },
    "mao-na-cabeca":{ armR: [430, 190], armL: [170, 680], lean: -5 },
    "rezando":      { armR: [360, 500], armL: [280, 500], lean: 3, grip: true },
  };
  function boneco({ figurino = "cidadao", expressao = "neutro", pose = "em-pe",
                    escala = 1, sombra = true, olhar = 0.45 } = {}) {
    const design = FIGURINOS[figurino] || CITIZEN;
    const canvas = document.createElement("canvas");
    canvas.width = 480; canvas.height = 768;
    const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace;
    const PW = 1.55, PH = PW * 1024 / 640;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(PW, PH),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.04, side: THREE.DoubleSide }));
    plane.position.y = PH / 2 - 0.07;
    const g = new THREE.Group(); g.add(plane);
    let shadow = null;
    if (sombra) {
      shadow = new THREE.Mesh(new THREE.CircleGeometry(0.52, 24),
        new THREE.MeshBasicMaterial({ color: 0x10131c, transparent: true, opacity: 0.34, depthWrite: false }));
      shadow.rotation.x = -Math.PI / 2; shadow.position.set(-0.15, 0.02, -0.08);
      shadow.scale.set(1.35, 0.8, 1); g.add(shadow);
    }
    g.scale.setScalar(escala);
    const ctx = canvas.getContext("2d");
    g.userData.atualizar = (t, u = 0) => {
      const p = POSES[pose] || POSES["em-pe"];
      const bob = p.walkAmp ? Math.abs(Math.sin(t * 6.4)) * 0.07
        : p.flutuando ? Math.sin(t * 1.9) * 0.16 : Math.sin(t * 2.3) * 0.018;
      plane.position.y = PH / 2 - 0.07 + bob - (p.sentado ? 0.55 : 0);
      plane.rotation.z = p.flutuando ? Math.sin(t * 1.3) * 0.24
        : p.caindo ? Math.sin(t * 2.6) * 0.35 : 0;
      if (shadow) shadow.material.opacity = p.flutuando ? 0.16 : 0.34;
      // Rosto e a piada: expressao pode ser lista; troca a cada plano
      // (~0,85s, mesmo ritmo de corte do motor) com pop de squash.
      const listaExpr = Array.isArray(expressao) ? expressao : [expressao];
      const idxExpr = Math.floor(t / 0.85) % listaExpr.length;
      const faseExpr = (t % 0.85) / 0.85;
      const popExpr = faseExpr < 0.18 ? Math.sin(faseExpr / 0.18 * Math.PI) * 0.06 : 0;
      const face = { ...FACE_BASE, ...(FACES[listaExpr[idxExpr]] || FACES.neutro),
        gazeX: olhar, gazeY: -0.2 + Math.sin(t * 0.8) * 0.1 };
      ctx.setTransform(0.75, 0, 0, 0.75, 0, 0);
      drawCharacter(ctx, design, {
        t, view: 0.24 * Math.sign(olhar || 1), headView: 0.38 * Math.sign(olhar || 1),
        headTilt: Math.sin(t * 1.6) * 4 + Math.sin(t * 7.7) * 1.1, lean: (p.lean || 0) + Math.sin(t * 2) * 1.6,
        squash: Math.sin(t * 2.2) * 0.035 + Math.sin(t * 5.3) * 0.008 + popExpr,
        armR: [p.armR[0], p.armR[1] + Math.sin(t * 2.6) * 18],
        armL: [p.armL[0], p.armL[1] + Math.cos(t * 2.2) * 18],
        grip: !!p.grip, walkPhase: t * 6.4, walkAmp: p.walkAmp || 0,
        blink: ((t + Math.sin(t * 0.37) * 0.9) % 3.4) > 3.26 ? 1 : 0, mouth: 0.3 + Math.abs(Math.sin(t * 9)) * 0.4,
        face, rimColor: "#ffd9a0",
      });
      tex.needsUpdate = true;
      // billboard suave para a câmera
      const wp = new THREE.Vector3(); g.getWorldPosition(wp);
      plane.rotation.y = Math.atan2(camera.position.x - wp.x, camera.position.z - wp.z)
        - g.rotation.y;
    };
    g.userData.atualizar(0, 0);
    return g;
  }
  function desenhaBicho2d(tipo, t) {
    const c = document.createElement("canvas"); c.width = 440; c.height = 380;
    const g = c.getContext("2d"); const ink = "#241a12";
    g.lineJoin = "round"; g.lineCap = "round";
    if (tipo === "gato") {
      const rabo = Math.sin(t * 3.2) * 26;
      g.beginPath(); g.moveTo(335, 295);
      g.quadraticCurveTo(412, 260 + rabo, 395, 155 + rabo);
      g.lineWidth = 34; g.strokeStyle = "#e8871e"; g.stroke();
      g.lineWidth = 11; g.strokeStyle = ink; g.fillStyle = "#f49a2e";
      g.beginPath(); g.ellipse(220, 278, 120, 78, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#fdf3e3"; g.beginPath(); g.ellipse(205, 302, 66, 48, 0, 0, 7); g.fill();
      for (const [x, y] of [[152, 342], [282, 342]]) { g.fillStyle = "#f49a2e";
        g.beginPath(); g.ellipse(x, y, 34, 17, 0, 0, 7); g.fill(); g.stroke(); }
      for (const dx of [-58, 58]) { g.fillStyle = "#f49a2e"; g.beginPath();
        g.moveTo(152 + dx, 112); g.lineTo(124 + dx, 28); g.lineTo(198 + dx, 72); g.closePath(); g.fill(); g.stroke();
        g.fillStyle = "#f2a7b8"; g.beginPath();
        g.moveTo(154 + dx, 94); g.lineTo(142 + dx, 50); g.lineTo(180 + dx, 74); g.closePath(); g.fill(); }
      g.fillStyle = "#f49a2e"; g.beginPath(); g.ellipse(152, 154, 106, 94, 0, 0, 7); g.fill(); g.stroke();
      g.strokeStyle = "#c96a10"; g.lineWidth = 9;
      for (const dx of [-38, 0, 38]) { g.beginPath(); g.moveTo(152 + dx, 68); g.lineTo(152 + dx, 98); g.stroke(); }
      g.fillStyle = "#fff";
      for (const dx of [-40, 40]) { g.beginPath(); g.ellipse(152 + dx, 146, 25, 31, 0, 0, 7); g.fill(); }
      g.fillStyle = ink; const olhar = Math.sin(t * 1.4) * 7;
      for (const dx of [-40, 40]) { g.beginPath(); g.ellipse(152 + dx + olhar, 150, 10, 17, 0, 0, 7); g.fill(); }
      g.fillStyle = "#e86a8a"; g.beginPath();
      g.moveTo(140, 182); g.lineTo(164, 182); g.lineTo(152, 196); g.closePath(); g.fill();
      g.strokeStyle = ink; g.lineWidth = 6;
      g.beginPath(); g.arc(140, 198, 13, 0.15, Math.PI * 0.95); g.stroke();
      g.beginPath(); g.arc(164, 198, 13, Math.PI * 0.05, Math.PI * 0.85); g.stroke();
      g.lineWidth = 4;
      for (const s of [-1, 1]) for (let i = 0; i < 3; i++) {
        g.beginPath(); g.moveTo(152 + s * 62, 180 + i * 13); g.lineTo(152 + s * 120, 168 + i * 17); g.stroke(); }
    } else if (tipo === "cachorro") {
      g.lineWidth = 11; g.strokeStyle = ink; g.fillStyle = "#c98d4e";
      g.beginPath(); g.ellipse(225, 272, 125, 80, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#fdf3e3"; g.beginPath(); g.ellipse(215, 300, 72, 50, 0, 0, 7); g.fill();
      for (const [x, y] of [[150, 345], [295, 345]]) { g.fillStyle = "#c98d4e";
        g.beginPath(); g.ellipse(x, y, 36, 18, 0, 0, 7); g.fill(); g.stroke(); }
      const rabo = Math.sin(t * 7) * 22;
      g.beginPath(); g.moveTo(340, 240); g.quadraticCurveTo(405, 200 + rabo, 398, 130 + rabo);
      g.lineWidth = 26; g.strokeStyle = "#c98d4e"; g.stroke();
      g.lineWidth = 11; g.strokeStyle = ink;
      for (const dx of [-78, 78]) { g.fillStyle = "#8a5a2b"; g.beginPath();
        g.ellipse(150 + dx, 150, 34, 72, dx > 0 ? -0.35 : 0.35, 0, 7); g.fill(); g.stroke(); }
      g.fillStyle = "#dcab6e"; g.beginPath(); g.ellipse(150, 158, 102, 92, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#fdf3e3"; g.beginPath(); g.ellipse(150, 205, 58, 44, 0, 0, 7); g.fill();
      g.fillStyle = "#fff";
      for (const dx of [-38, 38]) { g.beginPath(); g.ellipse(150 + dx, 140, 24, 29, 0, 0, 7); g.fill(); }
      g.fillStyle = ink;
      for (const dx of [-38, 38]) { g.beginPath(); g.ellipse(150 + dx, 146, 11, 16, 0, 0, 7); g.fill(); }
      g.beginPath(); g.ellipse(150, 188, 20, 15, 0, 0, 7); g.fill();
      g.fillStyle = "#e86a8a"; g.beginPath(); g.ellipse(150, 240, 20, 30 + Math.sin(t * 6) * 5, 0, 0, 7); g.fill();
      g.strokeStyle = ink; g.lineWidth = 6; g.beginPath(); g.arc(150, 212, 34, 0.2, Math.PI - 0.2); g.stroke();
    } else if (tipo === "passaro" || tipo === "gaivota") {
      const asa = Math.sin(t * 9) * 46;
      g.lineWidth = 11; g.strokeStyle = ink;
      g.fillStyle = tipo === "gaivota" ? "#f4f6f8" : "#4db2e8";
      g.beginPath(); g.ellipse(215, 215, 118, 82, -0.25, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#fdf3e3"; g.beginPath(); g.ellipse(205, 245, 72, 50, -0.25, 0, 7); g.fill();
      g.fillStyle = tipo === "gaivota" ? "#d9dee4" : "#2e7cd6";
      g.beginPath(); g.ellipse(215, 185 - asa * 0.4, 105, 38, -0.55 - asa / 160, 0, 7); g.fill(); g.stroke();
      g.fillStyle = tipo === "gaivota" ? "#f4f6f8" : "#4db2e8";
      g.beginPath(); g.ellipse(318, 128, 66, 60, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#f2b705"; g.beginPath();
      g.moveTo(378, 128); g.lineTo(432, 146); g.lineTo(376, 162); g.closePath(); g.fill(); g.stroke();
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(330, 116, 22, 27, 0, 0, 7); g.fill();
      g.fillStyle = ink; g.beginPath(); g.ellipse(336, 120, 10, 15, 0, 0, 7); g.fill();
      g.strokeStyle = "#e8871e"; g.lineWidth = 8;
      for (const dx of [-28, 28]) { g.beginPath(); g.moveTo(215 + dx, 292); g.lineTo(215 + dx, 338); g.stroke();
        g.beginPath(); g.moveTo(215 + dx - 20, 342); g.lineTo(215 + dx + 24, 342); g.stroke(); }
    } else if (tipo === "peixe") {
      const cauda = Math.sin(t * 6) * 18;
      g.lineWidth = 11; g.strokeStyle = ink; g.fillStyle = "#e8871e";
      g.beginPath(); g.moveTo(105, 190); g.lineTo(28, 112 + cauda); g.lineTo(40, 268 + cauda);
      g.closePath(); g.fill(); g.stroke();
      g.beginPath(); g.ellipse(235, 192, 150, 96, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#f7c948"; g.beginPath(); g.ellipse(255, 228, 105, 58, 0, 0, 7); g.fill();
      g.fillStyle = "#c96a10"; g.beginPath(); g.ellipse(215, 112, 62, 34, -0.4, 0, 7); g.fill(); g.stroke();
      g.beginPath(); g.ellipse(238, 245, 52, 30, 0.7 + Math.sin(t * 6) * 0.2, 0, 7); g.fill(); g.stroke();
      g.strokeStyle = "rgba(36,26,18,0.55)"; g.lineWidth = 7;
      for (const dx of [-30, 25, 80]) { g.beginPath(); g.arc(235 + dx, 192, 62, -1.1, 1.1); g.stroke(); }
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(330, 162, 27, 32, 0, 0, 7); g.fill();
      g.fillStyle = ink; g.beginPath(); g.ellipse(338, 166, 12, 18, 0, 0, 7); g.fill();
      g.strokeStyle = ink; g.lineWidth = 7;
      g.beginPath(); g.arc(368, 212, 20, 0.4, 2.4); g.stroke();
    } else { // dinossauro
      const passo = Math.sin(t * 3.4) * 10;
      g.lineWidth = 12; g.strokeStyle = ink; g.fillStyle = "#5da85c";
      g.beginPath(); g.moveTo(120, 235); g.quadraticCurveTo(20, 215 + passo, 12, 300);
      g.lineTo(125, 300); g.closePath(); g.fill(); g.stroke();
      g.beginPath(); g.ellipse(225, 240, 128, 96, 0, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#eaf3d8"; g.beginPath(); g.ellipse(238, 282, 82, 58, 0, 0, 7); g.fill();
      for (const [x, dy] of [[168, passo], [278, -passo]]) { g.fillStyle = "#5da85c";
        g.beginPath(); g.ellipse(x, 332 + dy * 0.3, 34, 26, 0, 0, 7); g.fill(); g.stroke(); }
      g.fillStyle = "#4c9450";
      for (let i = 0; i < 5; i++) { const x = 135 + i * 42, y = 158 - Math.sin(i / 4 * Math.PI) * 26;
        g.beginPath(); g.moveTo(x - 20, y + 26); g.lineTo(x, y - 26); g.lineTo(x + 20, y + 26);
        g.closePath(); g.fill(); g.stroke(); }
      g.fillStyle = "#5da85c"; g.beginPath(); g.ellipse(345, 128, 74, 62, 0.25, 0, 7); g.fill(); g.stroke();
      g.beginPath(); g.ellipse(392, 162, 52, 34, 0.15, 0, 7); g.fill(); g.stroke();
      g.fillStyle = "#fff";
      for (let i = 0; i < 5; i++) { const x = 362 + i * 17;
        g.beginPath(); g.moveTo(x, 182); g.lineTo(x + 8, 204); g.lineTo(x + 16, 182); g.closePath(); g.fill(); }
      g.strokeStyle = ink; g.lineWidth = 7;
      g.beginPath(); g.moveTo(352, 178); g.quadraticCurveTo(398, 196, 434, 172); g.stroke();
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(338, 112, 24, 29, 0, 0, 7); g.fill();
      g.fillStyle = ink; g.beginPath(); g.ellipse(346, 118, 11, 16, 0, 0, 7); g.fill();
      g.strokeStyle = ink; g.lineWidth = 9;
      g.beginPath(); g.moveTo(312, 74); g.lineTo(362, 88); g.stroke();
      g.lineWidth = 15; g.strokeStyle = "#5da85c";
      g.beginPath(); g.moveTo(322, 240); g.quadraticCurveTo(368, 262, 382, 226 + passo); g.stroke();
    }
    return c;
  }
  function bicho(tipo = "gato", { escala = 1, sombra = true } = {}) {
    const canvas = document.createElement("canvas"); canvas.width = 440; canvas.height = 380;
    const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace;
    const PW = 1.7, PH = PW * 380 / 440;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(PW, PH),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.04, side: THREE.DoubleSide }));
    plane.position.y = PH / 2;
    const g = new THREE.Group(); g.add(plane);
    if (sombra) {
      const shadow = new THREE.Mesh(new THREE.CircleGeometry(0.55, 24),
        new THREE.MeshBasicMaterial({ color: 0x10131c, transparent: true, opacity: 0.3, depthWrite: false }));
      shadow.rotation.x = -Math.PI / 2; shadow.position.set(-0.1, 0.02, -0.06);
      shadow.scale.set(1.4, 0.75, 1); g.add(shadow);
    }
    g.scale.setScalar(escala);
    g.userData.atualizar = t => {
      plane.position.y = PH / 2 + Math.abs(Math.sin(t * 2.6)) * 0.045;
      plane.rotation.z = Math.sin(t * 1.9) * 0.03;
      canvas.getContext("2d").clearRect(0, 0, 440, 380);
      canvas.getContext("2d").drawImage(desenhaBicho2d(tipo, t), 0, 0);
      tex.needsUpdate = true;
      const wp = new THREE.Vector3(); g.getWorldPosition(wp);
      plane.rotation.y = Math.atan2(camera.position.x - wp.x, camera.position.z - wp.z) - g.rotation.y;
    };
    g.userData.atualizar(0);
    return g;
  }

  // ---------- ambientes prontos (fundo em camadas) ----------
  function ambienteRua(noite = false) {
    // Rua densa em camadas como a régua da ponte: calçada, fileira de
    // prédios/casas dos dois lados recuando em profundidade, árvores,
    // postes e nuvens. Nada de fundo vazio com 2 caixas.
    const g = grupo(chao(0x565b63, "asfalto"));
    const calcada = box(46, 0.14, 7, M(0xcbbfa8, 0.95), 0, 0.07, -4.6);
    calcada.castShadow = false; g.add(calcada);
    const cores = [0xe8d9b8, 0xd9a08a, 0xb8c8d8, 0xf0e0cc, 0xc9d4de, 0xe6c9a8];
    for (let i = 0; i < 7; i++)
      g.add(em(predio(cores[i % 6], 7.5 + (i % 3) * 2.6, noite), -19 + i * 6.4, 0, -14 - (i % 2) * 3.2));
    g.add(em(casa(0xf3e2c2, 0xb3543a, noite), -7.6, 0, -8.6, 1.05, 0.28));
    g.add(em(casa(0xf6d9d9, 0x7a4a5a, noite), 8.2, 0, -9.2, 1.05, -0.3));
    g.add(em(predio(0xe6c9a8, 8.5, noite), -11.5, 0, -7.5, 0.9, 0.5));
    g.add(em(predio(0xb8c8d8, 9.5, noite), 12, 0, -8, 0.9, -0.5));
    for (const [x, z, s] of [[-5.6, -5.4, 1.15], [5.9, -5.8, 1.3], [-9.5, -6.4, 1.0], [10, -6.6, 1.1]])
      g.add(em(arvore(s), x, 0, z));
    g.add(em(poste(noite), -4.4, 0, -3.4), em(poste(noite), 4.7, 0, -3.6),
          em(poste(noite), -8.8, 0, -5.2, 0.9), em(poste(noite), 9.2, 0, -5.4, 0.9));
    for (let i = 0; i < 6; i++) g.add(em(nuvem(1.5), -24 + i * 9.5, 11.5 + (i % 3) * 2.2, -36));
    return g;
  }
  function ambientePraia() {
    const g = grupo(chao(0xe8d29a, "areia"));
    const mar = agua(0x1d7fb8, 90, 34); mar.position.set(0, 0.03, -26); g.add(mar);
    g.add(em(montanha(0x5d8a72, 9), -24, 0, -38), em(montanha(0x6f9e7a, 12), 22, 0, -42));
    for (let i = 0; i < 5; i++) g.add(em(nuvem(1.5), -22 + i * 11, 12 + (i % 2) * 2.5, -36));
    g.add(em(arvore(1.2), -7.5, 0, -7), em(arvore(1.0), 8, 0, -8));
    g.userData.atualizar = t => mar.userData.atualizar(t);
    return g;
  }
  function ambienteCampo() {
    const g = grupo(chao(0x5d9c46, "grama"));
    g.add(em(montanha(0x6f9e7a, 11), -22, 0, -40), em(montanha(0x5d8a72, 14), 4, 0, -46),
          em(montanha(0x7fae84, 9), 26, 0, -38));
    const rnd = seedRand(77);
    for (let i = 0; i < 12; i++) g.add(em(arvore(0.9 + rnd() * 1.1), -20 + rnd() * 40, 0, -9 - rnd() * 15));
    g.add(em(casa(0xf3e2c2, 0xb3543a), -9.5, 0, -12, 1, 0.35));
    for (let i = 0; i < 5; i++) g.add(em(nuvem(1.4), -20 + i * 10, 11.5 + (i % 3) * 2, -35));
    return g;
  }
  function ambienteEspaco() {
    const g = grupo(chao(0x2b3550, "asfalto"));
    const geo = new THREE.BufferGeometry(); const pos = []; const rnd = seedRand(5);
    for (let i = 0; i < 700; i++) pos.push((rnd() - 0.5) * 160, rnd() * 70 - 12, -35 - rnd() * 70);
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(pos), 3));
    g.add(new THREE.Points(geo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.5, fog: false })));
    return g;
  }

  function asset(nome, altura) {
    const g = clonarAsset(nome, altura);
    if (g) return g;
    // Nome fora do catálogo: peça de aviso visível para o QA reprovar e
    // o diretor corrigir o nome, nunca silêncio nem objeto aleatório.
    console.error("[asset] desconhecido:", nome);
    return placa("ASSET?", String(nome || ""));
  }

  return { THREE, M, suave, asset, antecipa, impacto, mola, box, cyl, sph, cone, torus, canvasTex, grupo, em, chao, agua,
    nuvem, montanha, arvore, pinheiro, poste, casa, predio, comodo, mesa, cadeira,
    xicara, bule, geladeira, fogao, sofa, cama, estante, tv, luminaria, carro, onibus,
    bicicleta, navio, barco, aviao, foguete, satelite, lua, terra, vulcao, placa,
    documento, celular, relogio, moeda, livro, chave, coneTransito, cerca,
    caixaPapelao, caixaPapelão, mala, guardaChuva, balaoAr, bauTesouro, coroa,
    telescopio, termometro, fogueira, barraca, ponte, ancora, particulas, chuva,
    boneco, bicho, ambienteRua, ambientePraia, ambienteCampo, ambienteEspaco,
    FIGURINOS };
}
