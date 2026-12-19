// Motor dirigido pela IA: executa o código de cena gerado pelo diretor
// (só dentro do Chromium isolado do worker Modal) usando o kit de peças.
// Render determinístico: tudo é função de t. window.renderFrame(t).
import * as THREE from "three";
import { criarKit, carregarAssets, assetDisponivel } from "./kit.js";

export async function iniciar(plano) {
  const beats = plano.beats;
  window.DURATION = plano.duracao_s;
  const W = 720, H = 1280;
  const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true });
  renderer.setSize(W, H);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  document.body.appendChild(renderer.domElement);
  const overlay = document.createElement("canvas"); overlay.width = W; overlay.height = H;
  const octx = overlay.getContext("2d");

  const scene = new THREE.Scene();
  const ceu = plano.ceu || "dia";
  const paletas = {
    "dia": [0x2e7cd6, 0x8ec9e8, 0xf6e3bb, 0xcfe4ee],
    "noite": [0x0b1633, 0x1d3468, 0x3a4a7a, 0x16233f],
    "por-do-sol": [0x3a4a8a, 0xe8875a, 0xf7c948, 0xe8b48a],
    "espaco": [0x02040c, 0x0a1230, 0x16234a, 0x0a1230],
    "interior": [0x8a7a66, 0xa89478, 0xc9b896, 0xa89478],
    "tempestade": [0x2c3542, 0x4a5866, 0x7a8894, 0x4a5866],
  };
  const [top, mid, bot, fogCor] = paletas[ceu] || paletas.dia;
  // Nevoa atmosferica quente e perto (util da prova 2.5D): fundo
  // derrete em camadas sem apagar a acao do primeiro plano.
  scene.fog = new THREE.Fog(fogCor, 18, 70);
  const skyU = { uTop: { value: new THREE.Color(top) }, uMid: { value: new THREE.Color(mid) },
                uBot: { value: new THREE.Color(bot) } };
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(180, 24, 16), new THREE.ShaderMaterial({
    uniforms: skyU,
    side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: "varying vec3 vP; void main(){ vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }",
    fragmentShader: `uniform vec3 uTop; uniform vec3 uMid; uniform vec3 uBot; varying vec3 vP;
      void main(){ float h=normalize(vP).y;
        vec3 c = h>0.08 ? mix(uMid,uTop,smoothstep(0.08,0.6,h)) : mix(uBot,uMid,smoothstep(-0.1,0.08,h));
        gl_FragColor=vec4(c,1.0); }`,
  })));

  const camera = new THREE.PerspectiveCamera(55, W / H, 0.05, 340);
  const noite = ceu === "noite" || ceu === "espaco";
  const hemi = new THREE.HemisphereLight(noite ? 0x8fb4ff : 0xcfe8ff, 0x8a6a42, noite ? 0.75 : 0.95);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(noite ? 0xbdd4ff : 0xfff2dc, noite ? 1.6 : 2.7);
  sun.position.set(9, 14, 7); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16 });
  sun.shadow.bias = -0.0002; sun.shadow.normalBias = 0.04; sun.shadow.radius = 4;
  scene.add(sun, sun.target);
  const rim = new THREE.DirectionalLight(0xffc98a, 0.7); rim.position.set(-8, 5, -9); scene.add(rim);

  await carregarAssets();
  const kit = criarKit(scene, camera);
  // Código da IA: define function cena(kit, beat, i). Roda só aqui, no
  // Chromium descartável do worker, sem acesso a segredo nenhum.
  let fabrica;
  try {
    fabrica = new Function('"use strict";\n' + plano.codigo_cena + "\nreturn cena;")();
  } catch (e) {
    console.error("[erro-cena] sintaxe:", e.message);
    fabrica = () => { throw e; };
  }

  // Cena de reserva: beat quebrado ou reprovado até o fim NÃO vira placa
  // de erro nem job falhado. O sistema monta cena simples e certa só com
  // peças testadas do kit/assets, ilustrando a frase: ambiente do lugar,
  // objeto herói reconhecível grande, boneco interagindo ao lado.
  function cenaReserva(beat, i) {
    const texto = ((beat.frase || "") + " " + (beat.cenario || "") + " " +
                   (beat.objeto_heroi || "") + " " + (beat.acao || "")).toLowerCase();
    const tem = (...palavras) => palavras.some(w => texto.includes(w));
    let ambiente, heroi = null, heroiPos = [0.85, 0, -0.9], pose = "segurando";
    if (tem("oceano", "mar", "praia", "navio", "barco", "onda", "ilha", "porto", "farol", "peixe", "água", "agua")) {
      ambiente = kit.ambientePraia();
      heroi = tem("navio", "cargueiro") ? kit.asset("navio", 3.2)
        : tem("farol") ? kit.asset("farol", 5.2)
        : tem("peixe") ? kit.bicho("peixe", { escala: 1.15 })
        : kit.asset("barco", 1.7);
      heroiPos = [1.0, 0.15, -2.2];
    } else if (tem("espaço", "espaco", "lua", "terra", "planeta", "satélite", "satelite", "foguete", "astronauta", "estrela")) {
      ambiente = kit.ambienteEspaco();
      heroi = tem("foguete") ? kit.foguete()
        : tem("satélite", "satelite") ? kit.satelite()
        : tem("terra") ? kit.terra(1.25) : kit.lua(1.3);
      heroiPos = [1.05, 1.15, -1.6]; pose = "flutuando";
    } else if (tem("cozinha", "café", "cafe", "xícara", "xicara", "mesa", "quarto", "cama", "casa por dentro", "sala", "banheiro")) {
      ambiente = kit.comodo({});
      heroi = tem("cama", "dormir", "acord") ? kit.asset("cama-real")
        : tem("café", "cafe", "xícara", "xicara") ? kit.xicara()
        : kit.asset("mesa-real");
      heroiPos = tem("café", "cafe", "xícara", "xicara") ? [0.55, 1.15, 0.15] : [0.8, 0, -0.8];
      if (tem("café", "cafe", "xícara", "xicara")) heroi.scale.setScalar(2.0);
    } else if (tem("vulcão", "vulcao", "lava", "cinza", "erupção", "erupcao")) {
      ambiente = kit.ambienteCampo();
      heroi = kit.vulcao(1.15); heroiPos = [1.4, 0, -5.5];
    } else if (tem("dinossauro", "tiranossauro", "reserva", "fazenda", "plantação", "plantacao", "campo", "floresta", "árvore", "arvore")) {
      ambiente = kit.ambienteCampo();
      heroi = tem("dinossauro", "tiranossauro") ? kit.bicho("dinossauro", { escala: 1.25 })
        : tem("plantação", "plantacao", "milho") ? kit.asset("milho", 2.0)
        : kit.asset("arvore", 4.2);
      heroiPos = [1.0, 0, -1.4];
    } else if (tem("avião", "aviao", "aeroporto", "voo", "voando")) {
      ambiente = kit.ambienteRua(false);
      heroi = kit.asset("aviao", 2.0); heroiPos = [0.9, 1.5, -2.4];
    } else if (tem("helicóptero", "helicoptero", "drone")) {
      ambiente = kit.ambienteRua(false);
      heroi = kit.asset(tem("drone") ? "drone" : "helicoptero");
      heroiPos = [0.95, 1.7, -1.8];
    } else if (tem("ônibus", "onibus", "caminhão", "caminhao", "carro", "rua", "cidade", "trânsito", "transito", "prédio", "predio")) {
      ambiente = kit.ambienteRua(ceu === "noite");
      heroi = tem("ônibus", "onibus") ? kit.asset("onibus")
        : tem("caminhão", "caminhao") ? kit.asset("caminhao")
        : kit.asset("carro");
      heroiPos = [1.05, 0, -1.9];
    } else if (tem("gato")) {
      ambiente = kit.ambienteRua(ceu === "noite");
      heroi = kit.bicho("gato", { escala: 1.1 }); heroiPos = [0.85, 0, 0.1];
    } else if (tem("cachorro")) {
      ambiente = kit.ambienteCampo();
      heroi = kit.bicho("cachorro", { escala: 1.1 }); heroiPos = [0.85, 0, 0.1];
    } else if (tem("celular", "telefone", "tela", "computador", "dinheiro", "moeda", "livro", "documento", "placa", "relógio", "relogio", "tempo", "minuto", "ano", "futuro")) {
      ambiente = kit.ambienteRua(ceu === "noite");
      heroi = tem("celular", "telefone", "tela") ? kit.celular()
        : tem("dinheiro", "moeda") ? kit.moeda()
        : tem("livro") ? kit.livro()
        : tem("documento", "placa") ? kit.documento("ATENÇÃO", ["leia com calma"], "URGENTE")
        : kit.relogio();
      heroiPos = [0.8, 1.15, -0.4];
    } else {
      ambiente = ceu === "noite" || ceu === "espaco" ? kit.ambienteRua(true)
        : kit.ambienteCampo();
      heroi = kit.asset("arvore", 4.0); heroiPos = [1.5, 0, -3.2];
    }
    const g = kit.grupo(ambiente);
    if (heroi) { kit.em(heroi, heroiPos[0], heroiPos[1], heroiPos[2]); g.add(heroi); }
    const boneco = kit.em(kit.boneco({
      figurino: plano.figurino_protagonista || "cidadao",
      expressao: beat.expressao || "curioso", pose, olhar: 0.5 }),
      -0.95, pose === "flutuando" ? 0.55 : 0, 0.55, 0.95);
    g.add(boneco);
    const yBase = heroi ? heroi.position.y : 0;
    return { grupo: g, reserva: true,
      atualizar(t, u) {
        if (heroi) {
          heroi.position.y = yBase + Math.sin(t * 1.7 + i) * 0.06 + kit.suave(u) * 0.12;
          heroi.rotation.y = Math.sin(t * 0.6 + i) * 0.08;
        }
      },
      camera: [0, 1.95, 7.6], alvo: [0, 1.55, 0],
      cameraFim: [0.45, 2.08, 6.9], alvoFim: [0.1, 1.6, 0] };
  }

  const reservaForcada = new Set(plano.beats_reserva || []);
  window.__beatsQuebrados = [];
  const cenas = beats.map((beat, i) => {
    let r = {};
    if (reservaForcada.has(i)) {
      r = cenaReserva(beat, i);
    } else {
      try {
        r = fabrica(kit, beat, i) || {};
        if (!r.grupo) throw new Error("cena sem grupo");
      } catch (e) {
        // Beat quebrado é defeito do código gerado, não do usuário:
        // entra a cena de reserva coerente e o worker manda a IA
        // regenerar só este beat. Placa de erro no vídeo é proibida.
        console.error(`[erro-cena] beat ${i}:`, e.message);
        window.__beatsQuebrados.push({ beat: i, erro: String(e.message || e) });
        r = cenaReserva(beat, i);
      }
    }
    const grupo = r.grupo || new THREE.Group();
    grupo.visible = false;
    scene.add(grupo);
    const atualizaveis = [];
    grupo.traverse(o => { if (o.userData && o.userData.atualizar) atualizaveis.push(o); });
    return { grupo, atualizaveis, atualizar: r.atualizar,
             camera: r.camera || [0, 1.95, 7.6], alvo: r.alvo || [0, 1.55, 0],
             cameraFim: r.cameraFim, alvoFim: r.alvoFim,
             focoRosto: r.focoRosto, focoObjeto: r.focoObjeto };
  });

  // Contorno de tinta (skill cartoon-audio-short): arestas escuras nas
  // peças 3D acabadas, nunca nos cartões 2D nem no chão/fundo gigante.
  const matTinta = new THREE.LineBasicMaterial({
    color: 0x2a1a12, transparent: true, opacity: 0.5 });
  for (const cena of cenas) {
    const alvos = [];
    cena.grupo.traverse(o => {
      if (!o.isMesh || !o.geometry || o.material?.transparent) return;
      if (o.geometry.type === "PlaneGeometry" ||
          o.geometry.type === "CircleGeometry") return;
      o.geometry.computeBoundingSphere();
      const r = o.geometry.boundingSphere?.radius || 0;
      if (r < 0.16 || r > 9) return;
      alvos.push(o);
    });
    for (const o of alvos.slice(0, 260)) {
      try {
        const arestas = new THREE.LineSegments(
          new THREE.EdgesGeometry(o.geometry, 32), matTinta);
        arestas.raycast = () => {};
        o.add(arestas);
      } catch (e) { /* peça sem aresta não derruba a cena */ }
    }
  }

  const clamp01 = v => Math.min(1, Math.max(0, v));
  const suave = v => { v = clamp01(v);
    return v * v * v * (v * (v * 6 - 15) + 10); };  // smootherstep
  const lerp3 = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);

  function legenda(t, beat) {
    if (plano.legenda === false) return;
    const palavras = beat.frase.split(/\s+/).filter(Boolean);
    const dur = Math.max(0.01, beat.fim_s - beat.inicio_s);
    const u = clamp01((t - beat.inicio_s) / dur);
    const idx = Math.min(palavras.length - 1, Math.floor(u * palavras.length));
    // progresso dentro da palavra atual: pop de entrada, sem piscar
    const uPalavra = clamp01(u * palavras.length - idx);
    const pop = uPalavra < 0.35 ? Math.sin(uPalavra / 0.35 * Math.PI) : 0;
    const janela = palavras.slice(Math.max(0, idx - 1), idx + 2);
    octx.textAlign = "center"; octx.textBaseline = "middle";
    const tamanhos = janela.map((p, k) =>
      (Math.max(0, idx - 1) + k === idx) ? 60 + pop * 10 : 44);
    let larguras = janela.map((p, k) => {
      octx.font = `900 ${tamanhos[k]}px DejaVu Sans, sans-serif`;
      return octx.measureText(p + " ").width;
    });
    const total = larguras.reduce((a, b) => a + b, 0);
    const escala = total > W * 0.94 ? W * 0.94 / total : 1;
    const y = H * 0.86;
    // pilula escura atras: legenda legivel sobre qualquer cenario
    octx.save();
    octx.fillStyle = "rgba(8,8,16,0.42)";
    const pw = total * escala + 44, ph = 92;
    octx.beginPath(); octx.roundRect(W / 2 - pw / 2, y - ph / 2, pw, ph, 26);
    octx.fill(); octx.restore();
    let x = W / 2 - total * escala / 2;
    janela.forEach((p, k) => {
      const atual = Math.max(0, idx - 1) + k === idx;
      octx.font = `900 ${Math.round(tamanhos[k] * escala)}px DejaVu Sans, sans-serif`;
      octx.lineWidth = 10; octx.strokeStyle = "rgba(10,10,18,0.92)";
      octx.strokeText(p, x + larguras[k] * escala / 2, y - (atual ? pop * 6 : 0));
      octx.fillStyle = atual ? "#f2b705" : "#ffffff";
      octx.fillText(p, x + larguras[k] * escala / 2, y - (atual ? pop * 6 : 0));
      x += larguras[k] * escala;
    });
    if (t < 2.6 && plano.titulo) {
      const entradaTit = suave(t / 0.35);
      octx.font = `900 ${Math.round(44 + entradaTit * 6)}px DejaVu Sans, sans-serif`;
      const linhas = []; let linha = "";
      for (const p of plano.titulo.split(" ")) {
        if ((linha + " " + p).length > 20) { linhas.push(linha); linha = p; }
        else linha = (linha + " " + p).trim();
      }
      linhas.push(linha);
      linhas.slice(0, 3).forEach((l, k) => {
        octx.lineWidth = 11; octx.strokeStyle = "rgba(10,10,18,0.92)";
        octx.strokeText(l, W / 2, 118 + k * 58);
        octx.fillStyle = "#ffffff"; octx.fillText(l, W / 2, 118 + k * 58);
      });
    }
  }

  window.renderFrame = (t, formato = "jpeg") => {
    let i = beats.findIndex(b => t >= b.inicio_s && t < b.fim_s);
    if (i < 0) i = t < beats[0].inicio_s ? 0 : beats.length - 1;
    const beat = beats[i];
    const u = clamp01((t - beat.inicio_s) / Math.max(0.01, beat.fim_s - beat.inicio_s));
    const cena = cenas[i];
    cenas.forEach((c, k) => { c.grupo.visible = k === i; });
    // transição de entrada dirigida, sem corte seco
    const entrada = suave((t - beat.inicio_s) / 0.45);
    const lado = i % 2 ? 1 : -1;
    cena.grupo.position.set(0, 0, 0);
    cena.grupo.rotation.set(0, 0, 0);
    switch (beat.transicao) {
      case "objeto-jogado-revela-cena":
      case "close-documento-empurrado":
        cena.grupo.position.x = (1 - entrada) * 3.2 * lado; break;
      case "mergulho-ceu-chao":
        cena.grupo.position.y = -(1 - entrada) * 1.4; break;
      case "subida-chao-ceu":
        cena.grupo.position.y = (1 - entrada) * 1.2; break;
      case "objeto-gigante-tampa-tela": {
        const s = 0.92 + entrada * 0.08; cena.grupo.scale.setScalar(s); break; }
      default: cena.grupo.scale.setScalar(1);
    }
    if (beat.transicao !== "objeto-gigante-tampa-tela") cena.grupo.scale.setScalar(1);
    for (const o of cena.atualizaveis) {
      try { o.userData.atualizar(t, u); } catch (e) { /* peça isolada não derruba o frame */ }
    }
    if (cena.atualizar) cena.atualizar(t, u, beat);
    // Céu por beat: beat.ceu (e beat.ceuFim) interpola céu, névoa e luz
    // dentro do beat. É o que permite dia virar noite e amanhecer no
    // mesmo vídeo, como a luz muda na régua da ponte.
    if (beat.ceu) {
      const pa = paletas[beat.ceu] || paletas.dia;
      const pb = paletas[beat.ceuFim || beat.ceu] || pa;
      const k = suave(u);
      const mistura = (a, b) => new THREE.Color(a).lerp(new THREE.Color(b), k);
      skyU.uTop.value.copy(mistura(pa[0], pb[0]));
      skyU.uMid.value.copy(mistura(pa[1], pb[1]));
      skyU.uBot.value.copy(mistura(pa[2], pb[2]));
      scene.fog.color.copy(mistura(pa[3], pb[3]));
      const escuro = c => (c === "noite" || c === "espaco") ? 1 : c === "por-do-sol" ? 0.45 : 0;
      const e = escuro(beat.ceu) + (escuro(beat.ceuFim || beat.ceu) - escuro(beat.ceu)) * k;
      sun.intensity = 2.7 - e * 1.15;
      sun.color.copy(mistura(0xfff2dc, 0xbdd4ff).lerp(new THREE.Color(0xfff2dc), 0));
      sun.color.lerpColors(new THREE.Color(0xfff2dc), new THREE.Color(0xbdd4ff), e);
      hemi.intensity = 0.95 - e * 0.25;
    }

    const camFim = cena.cameraFim || [cena.camera[0] * 0.92, cena.camera[1] + 0.12, cena.camera[2] - 0.85];
    const alvoFim = cena.alvoFim || cena.alvo;
    let pos = lerp3(cena.camera, camFim, suave(u));
    let alvo = lerp3(cena.alvo, alvoFim, suave(u));
    if (beat.transicao === "zoom-no-olho" && u > 0.8) {
      const k = suave((u - 0.8) / 0.2);
      pos = lerp3(pos, [alvo[0], 2.35, 2.6], k); alvo = [alvo[0], 2.3, 0];
    }
    if (beat.transicao === "chicote-segue-objeto") pos[0] += (1 - entrada) * 2.8 * lado;
    if (beat.transicao === "camera-atravessa-janela" || beat.transicao === "camera-atravessa-porta")
      pos[2] += (1 - entrada) * 2.6;
    if (beat.transicao === "giro-ao-redor-do-boneco")
      pos[0] += Math.sin(entrada * Math.PI) * 2.0 * lado;
    // Câmera nunca parada: creep lento mesmo em hold, deslize contínuo.
    pos[0] += Math.sin(t * 0.43 + i * 1.7) * 0.055;
    pos[1] += Math.sin(t * 0.61 + i) * 0.035;
    pos[2] += Math.sin(t * 0.29 + i * 2.3) * 0.09;
    // Ritmo de corte (util do estilo Roblox, codigo nosso): dentro do
    // beat, plano novo a cada ~0,85s alternando medio -> close de rosto
    // -> objeto -> reacao -> medio invertido. Rosto em close e a piada;
    // nada fica parado no mesmo enquadramento por um beat inteiro.
    if (plano.ritmo !== false) {
      const segDur = 0.85;
      const seg = Math.floor((t - beat.inicio_s) / segDur);
      const faseSeg = ((t - beat.inicio_s) % segDur) / segDur;
      const padrao = ["medio", "rosto", "objeto", "reacao", "invertido", "rosto"];
      const tipo = padrao[(seg + i) % padrao.length];
      const focoR = cena.focoRosto || [alvo[0] - 0.55, 2.05, alvo[2]];
      const focoO = cena.focoObjeto || [alvo[0] + 0.8, 1.35, alvo[2] - 0.4];
      const punch = 1 - (faseSeg < 0.16 ? Math.sin(faseSeg / 0.16 * Math.PI) * 0.07 : 0);
      if (tipo === "rosto" || tipo === "reacao") {
        const dist = (tipo === "rosto" ? 4.35 : 5.0) * punch;
        alvo = [focoR[0], focoR[1], focoR[2]];
        pos = [focoR[0] + 0.32, focoR[1] + 0.22, focoR[2] + dist];
      } else if (tipo === "objeto") {
        alvo = [focoO[0], focoO[1], focoO[2]];
        pos = [focoO[0] - 0.55, focoO[1] + 0.65, focoO[2] + 5.4 * punch];
      } else if (tipo === "invertido") {
        pos = [-pos[0] * 0.75, pos[1] + 0.18, pos[2] - 0.5];
      }
    }
    camera.position.set(pos[0], pos[1], pos[2]);
    camera.lookAt(alvo[0], alvo[1], alvo[2]);
    // Roll com critério: drama na transição, impacto no fim do beat.
    let roll = Math.sin(t * 0.5 + i) * 0.006;
    if (beat.transicao === "chicote-segue-objeto")
      roll += (1 - entrada) * 0.05 * lado;
    if (beat.transicao === "zoom-no-olho" && u > 0.8)
      roll += suave((u - 0.8) / 0.2) * 0.035;
    if (u > 0.92) roll += Math.sin((u - 0.92) / 0.08 * Math.PI) * 0.012;
    camera.rotation.z += roll;

    renderer.render(scene, camera);
    // Grade pintada quente (util da prova 2.5D): saturacao e contraste
    // suaves, brilho (glow) contido e desfoque de profundidade nas
    // bordas com centro nitido, em todo frame e mais forte em close.
    octx.save();
    octx.filter = "saturate(1.18) contrast(1.06) brightness(1.03)";
    octx.drawImage(renderer.domElement, 0, 0);
    octx.restore();
    octx.save();
    octx.globalCompositeOperation = "screen";
    octx.globalAlpha = 0.10;
    octx.filter = "blur(16px) brightness(1.25)";
    octx.drawImage(renderer.domElement, -20, -20, W + 40, H + 40);
    octx.restore();
    const perto = pos[2] < 6.9;
    octx.save();
    octx.filter = perto ? "blur(5px)" : "blur(3px)";
    octx.globalAlpha = perto ? 0.55 : 0.32;
    octx.drawImage(renderer.domElement, -14, -14, W + 28, H + 28);
    octx.restore();
    octx.save();
    octx.beginPath();
    octx.ellipse(W / 2, H * 0.44, W * 0.58, H * 0.40, 0, 0, 7);
    octx.clip();
    octx.filter = "saturate(1.18) contrast(1.06) brightness(1.03)";
    octx.drawImage(renderer.domElement, 0, 0);
    octx.restore();
    // veu quente de luz no topo, como sol pintado
    const veu = octx.createLinearGradient(0, 0, 0, H * 0.55);
    veu.addColorStop(0, "rgba(255,196,110,0.13)");
    veu.addColorStop(1, "rgba(255,196,110,0)");
    octx.fillStyle = veu; octx.fillRect(0, 0, W, H);
    const vin = octx.createRadialGradient(
      W / 2, H / 2, H * 0.34, W / 2, H / 2, H * 0.78);
    vin.addColorStop(0, "rgba(0,0,0,0)");
    vin.addColorStop(1, "rgba(24,12,8,0.30)");
    octx.fillStyle = vin; octx.fillRect(0, 0, W, H);
    legenda(t, beat);
    return overlay.toDataURL(formato === "png" ? "image/png" : "image/jpeg", 0.88);
  };
  window.ready = true;
}
