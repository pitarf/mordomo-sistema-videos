// Linha do tempo da edição por trecho: sliders + beats afetados ao vivo.
(function () {
  var ini = document.getElementById("trecho-inicio");
  var fim = document.getElementById("trecho-fim");
  if (!ini || !fim) return;
  var dur = parseFloat(ini.max);
  var caixa = document.getElementById("trecho-visual");
  var rotulo = document.getElementById("trecho-rotulo");
  var beats = JSON.parse(document.getElementById("beats-json").textContent);
  var lista = document.getElementById("beats-afetados");
  var player = document.getElementById("player");
  function fmt(s) { return Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0"); }
  function atualizar() {
    var a = parseFloat(ini.value), b = parseFloat(fim.value);
    if (b <= a) { b = a + 0.5; fim.value = b; }
    caixa.style.left = (a / dur * 100) + "%";
    caixa.style.width = ((b - a) / dur * 100) + "%";
    rotulo.textContent = fmt(a) + " a " + fmt(b) + " (" + (b - a).toFixed(1) + "s)";
    var afetados = beats.filter(function (x) { return x.fim_s > a && x.inicio_s < b; });
    lista.textContent = afetados.length
      ? "Beats afetados: " + afetados.map(function (x) { return "#" + x.indice; }).join(", ")
      : "Nenhum beat nesse trecho.";
    if (player) player.currentTime = a;
  }
  ini.addEventListener("input", atualizar);
  fim.addEventListener("input", atualizar);
  atualizar();
})();

// Botão copiar da descrição do post (parte 2).
(function () {
  var botao = document.getElementById("copiar-descricao");
  var caixa = document.getElementById("descricao-post");
  if (!botao || !caixa) return;
  botao.addEventListener("click", function () {
    function feito() {
      var s = document.getElementById("copiado");
      if (s) s.textContent = "copiado ✓";
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(caixa.value).then(feito, function () {
        caixa.select(); document.execCommand("copy"); feito();
      });
    } else {
      caixa.select(); document.execCommand("copy"); feito();
    }
  });
})();

// Editor em lote: abas, preview 9:16 em tempo real, arrastar/zoom,
// presets de posição e pré-definições de overlay (até 7).
(function () {
  var form = document.getElementById("form-lote");
  if (!form) return;
  function campo(nome) { return form.elements[nome]; }
  // abas
  form.querySelectorAll(".aba").forEach(function (botao) {
    botao.addEventListener("click", function () {
      form.querySelectorAll(".aba").forEach(function (b) {
        b.classList.toggle("ativa", b === botao);
      });
      form.querySelectorAll(".painel-aba").forEach(function (p) {
        p.classList.toggle("oculto", p.dataset.painel !== botao.dataset.aba);
      });
    });
  });
  // sliders mostram o valor
  form.querySelectorAll("input[type=range]").forEach(function (s) {
    var rotulo = form.querySelector(
      '.valor-slider[data-para="' + s.name + '"]');
    function mostra() { if (rotulo) rotulo.textContent = s.value; }
    s.addEventListener("input", mostra); mostra();
  });
  // presets de posição Topo/Topo Alto/Centro/Rodapé
  form.querySelectorAll(".preset-pos").forEach(function (b) {
    b.addEventListener("click", function () {
      var alvo = campo(b.dataset.alvo);
      if (alvo) { alvo.value = b.dataset.valor;
        alvo.dispatchEvent(new Event("input")); }
    });
  });
  // preview em tempo real
  var previa = document.getElementById("previa-lote");
  function atualizar() {
    previa.style.background = campo("cor_fundo").value;
    previa.style.color = campo("cor_texto").value;
    document.getElementById("previa-nome").textContent =
      campo("nome_perfil").value || "Acabei de achar";
    document.getElementById("previa-nome").style.color =
      campo("cor_nome").value;
    document.getElementById("previa-arroba").textContent =
      campo("arroba").value || "@acabeideachar";
    document.getElementById("previa-arroba").style.color =
      campo("cor_arroba").value;
    document.getElementById("previa-selo").style.display =
      campo("selo").value === "1" ? "" : "none";
    document.getElementById("previa-perfil").style.display =
      campo("perfil").value === "1" ? "flex" : "none";
    document.getElementById("previa-perfil").style.justifyContent =
      { esquerda: "flex-start", centro: "center",
        direita: "flex-end" }[campo("alinhamento").value];
    var primeira = (campo("headlines").value || "").split("\n")[0];
    var titulo = document.getElementById("previa-headline");
    titulo.textContent = primeira || "Não sei como vivia sem isso";
    titulo.style.display = campo("headline").value === "1" ? "" : "none";
    titulo.style.fontSize = (campo("titulo_tamanho").value * 0.55) + "px";
    var rodape = document.getElementById("previa-rodape");
    rodape.textContent = campo("rodape").value;
    rodape.style.fontSize = (campo("inferior_tamanho").value * 0.5) + "px";
    rodape.style.color = campo("inferior_cor").value;
    if (campo("inferior_pos_y").value > 0) {
      rodape.style.bottom = "auto";
      rodape.style.top = campo("inferior_pos_y").value + "%";
    } else { rodape.style.top = "auto"; rodape.style.bottom = "24%"; }
    var video = document.getElementById("previa-video");
    video.style.transform = "scale(" + (campo("zoom").value / 100) + ")";
  }
  form.addEventListener("input", atualizar);
  atualizar();
  // foto do perfil no preview
  var foto = document.getElementById("foto-perfil");
  foto.addEventListener("change", function () {
    if (!foto.files[0]) return;
    var leitor = new FileReader();
    leitor.onload = function () {
      document.getElementById("previa-foto").style.backgroundImage =
        "url(" + leitor.result + ")";
    };
    leitor.readAsDataURL(foto.files[0]);
  });
  // arrastar o vídeo no preview = posição; scroll = zoom
  var video = document.getElementById("previa-video"), arrastando = null;
  video.addEventListener("pointerdown", function (e) {
    arrastando = { x: e.clientX, y: e.clientY,
      px: +campo("pos_x").value, py: +campo("pos_y").value };
    video.setPointerCapture(e.pointerId);
  });
  video.addEventListener("pointermove", function (e) {
    if (!arrastando) return;
    campo("pos_x").value = Math.max(0, Math.min(100,
      arrastando.px + (e.clientX - arrastando.x) / 2));
    campo("pos_y").value = Math.max(0, Math.min(100,
      arrastando.py + (e.clientY - arrastando.y) / 2));
    form.dispatchEvent(new Event("input"));
  });
  video.addEventListener("pointerup", function () { arrastando = null; });
  video.addEventListener("wheel", function (e) {
    e.preventDefault();
    campo("zoom").value = Math.max(50, Math.min(300,
      +campo("zoom").value + (e.deltaY < 0 ? 5 : -5)));
    form.dispatchEvent(new Event("input"));
  }, { passive: false });
  // pré-definições de overlay
  function dadosForm() {
    var dados = new URLSearchParams();
    new FormData(form).forEach(function (v, k) {
      if (typeof v === "string") dados.append(k, v);
    });
    return dados;
  }
  document.getElementById("salvar-preset").addEventListener("click", function () {
    var dados = dadosForm();
    dados.append("preset_nome",
      document.getElementById("preset-nome").value || "Overlay");
    fetch("/editor-lote/presets", { method: "POST", body: dados })
      .then(function (r) { return r.json(); })
      .then(function (r) {
        document.getElementById("preset-status").textContent =
          r.ok ? "salva ✓ recarregando…" : (r.erro || "não salvou");
        if (r.ok) setTimeout(function () { location.reload(); }, 600);
      });
  });
  form.querySelectorAll(".aplicar-preset").forEach(function (b) {
    b.addEventListener("click", function () {
      var cfg = JSON.parse(b.dataset.config);
      if (Array.isArray(cfg.canais) && campo("canais_destino")) {
        campo("canais_destino").value = cfg.canais.map(function (c) {
          return [c.nome, c.arroba, c.cor_fundo, c.rodape, c.nome_perfil]
            .join(" | ").replace(/( \| )+$/, "");
        }).join("\n");
      }
      Object.keys(cfg).forEach(function (k) {
        var el = campo(k);
        if (!el || el.type === "file") return;
        el.value = (typeof cfg[k] === "boolean") ? (cfg[k] ? "1" : "0")
          : cfg[k];
      });
      form.dispatchEvent(new Event("input"));
    });
  });
  form.querySelectorAll(".apagar-preset").forEach(function (b) {
    b.addEventListener("click", function () {
      fetch("/editor-lote/presets/" + b.dataset.id + "/apagar",
        { method: "POST" }).then(function () { location.reload(); });
    });
  });
})();

// Copiar descrição por vídeo/canal (editor em lote).
(function () {
  document.querySelectorAll(".copiar-descricao").forEach(function (b) {
    b.addEventListener("click", function () {
      var caixa = document.getElementById(b.dataset.alvo);
      if (!caixa) return;
      function feito() { b.textContent = "Copiado ✓"; }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(caixa.value).then(feito, function () {
          caixa.select(); document.execCommand("copy"); feito();
        });
      } else { caixa.select(); document.execCommand("copy"); feito(); }
    });
  });
})();

// Editor em lote: grade de seleção dos vídeos dele, arrastar arquivos,
// @ arrastável no preview e logo no preview.
(function () {
  var form = document.getElementById("form-lote");
  var entrada = document.getElementById("videos-lote");
  if (!form || !entrada) return;
  var grade = document.getElementById("grade-selecao");
  var oculto = document.getElementById("selecionados-indices");
  var contagem = document.getElementById("sel-contagem");
  function sincronizar() {
    var marcados = [];
    grade.querySelectorAll("input[type=checkbox]").forEach(function (c) {
      if (c.checked) marcados.push(c.value);
      c.closest(".sel-item").classList.toggle("fora", !c.checked);
    });
    oculto.value = marcados.join(",");
    contagem.textContent = grade.children.length
      ? marcados.length + " de " + grade.children.length + " no lote" : "";
  }
  function montarGrade() {
    grade.innerHTML = "";
    Array.prototype.forEach.call(entrada.files, function (arq, i) {
      var item = document.createElement("label");
      item.className = "sel-item";
      var ehFoto = arq.type.indexOf("image/") === 0;
      var video = document.createElement(ehFoto ? "img" : "video");
      video.src = URL.createObjectURL(arq);
      video.alt = ehFoto ? "Prévia da foto" : "";
      if (!ehFoto) { video.muted = true; video.preload = "metadata"; }
      var caixa = document.createElement("input");
      caixa.type = "checkbox"; caixa.value = i; caixa.checked = true;
      caixa.addEventListener("change", sincronizar);
      var nome = document.createElement("span");
      nome.textContent = (ehFoto ? "Foto · " : "Vídeo · ") + arq.name;
      item.appendChild(video); item.appendChild(caixa);
      item.appendChild(nome); grade.appendChild(item);
    });
    sincronizar();
  }
  entrada.addEventListener("change", montarGrade);
  document.getElementById("sel-todos").addEventListener("click", function () {
    grade.querySelectorAll("input[type=checkbox]").forEach(function (c) {
      c.checked = true;
    }); sincronizar();
  });
  document.getElementById("sel-nenhum").addEventListener("click", function () {
    grade.querySelectorAll("input[type=checkbox]").forEach(function (c) {
      c.checked = false;
    }); sincronizar();
  });
  var zona = document.getElementById("zona-arrastar");
  ["dragover", "dragenter"].forEach(function (ev) {
    zona.addEventListener(ev, function (e) {
      e.preventDefault(); zona.classList.add("arrastando");
    });
  });
  ["dragleave", "drop"].forEach(function (ev) {
    zona.addEventListener(ev, function (e) {
      e.preventDefault(); zona.classList.remove("arrastando");
    });
  });
  zona.addEventListener("drop", function (e) {
    var videos = Array.prototype.filter.call(e.dataTransfer.files,
      function (f) { return f.type.indexOf("video/") === 0 || f.type.indexOf("image/") === 0; });
    if (!videos.length) return;
    var dt = new DataTransfer();
    videos.forEach(function (f) { dt.items.add(f); });
    entrada.files = dt.files;
    montarGrade();
  });
  form.addEventListener("submit", function (e) {
    if (entrada.files.length && !oculto.value) {
      e.preventDefault();
      contagem.textContent = "selecione pelo menos uma foto ou um vídeo";
    }
  });
  // @ arrastável: posição % salva nos campos ocultos (vai no preset)
  var previa = document.getElementById("previa-lote");
  var marca = document.getElementById("previa-marca");
  function campo(nome) { return form.elements[nome]; }
  function limitesMarca() {
    var r = previa.getBoundingClientRect();
    return {
      x: Math.max(2, 98 - marca.offsetWidth / r.width * 100),
      y: Math.max(2, 98 - marca.offsetHeight / r.height * 100)
    };
  }
  function posicionarMarca() {
    marca.textContent = campo("arroba").value || "@acabeideachar";
    marca.style.fontSize = (campo("marca_tamanho").value * 0.32) + "px";
    marca.style.color = campo("marca_cor").value || "#ffffff";
    marca.style.display = campo("marca_dagua").value === "1" ? "" : "none";
    var lim = limitesMarca();
    campo("marca_pos_x").value = Math.max(2, Math.min(lim.x,
      +campo("marca_pos_x").value));
    campo("marca_pos_y").value = Math.max(2, Math.min(lim.y,
      +campo("marca_pos_y").value));
    marca.style.left = campo("marca_pos_x").value + "%";
    marca.style.top = campo("marca_pos_y").value + "%";
    form.querySelectorAll(".posicao-marca").forEach(function (b) {
      var x = b.dataset.horizontal === "esquerda" ? 4 :
        b.dataset.horizontal === "direita" ? lim.x : lim.x / 2;
      var y = b.dataset.vertical === "topo" ? 4 :
        b.dataset.vertical === "rodape" ? Math.min(lim.y, 88) : lim.y / 2;
      b.classList.toggle("ativa",
        Math.abs(+campo("marca_pos_x").value - x) < 3 &&
        Math.abs(+campo("marca_pos_y").value - y) < 3);
    });
  }
  form.querySelectorAll(".posicao-marca").forEach(function (b) {
    b.addEventListener("click", function () {
      campo("marca_dagua").value = "1";
      posicionarMarca();
      var lim = limitesMarca();
      campo("marca_pos_x").value = b.dataset.horizontal === "esquerda" ? 4 :
        b.dataset.horizontal === "direita" ? Math.round(lim.x) :
        Math.round(lim.x / 2);
      campo("marca_pos_y").value = b.dataset.vertical === "topo" ? 4 :
        b.dataset.vertical === "rodape" ? Math.round(Math.min(lim.y, 88)) :
        Math.round(lim.y / 2);
      posicionarMarca();
      form.dispatchEvent(new Event("input"));
    });
  });
  var arrastandoMarca = false, deslocMarca = { x: 0, y: 0 };
  marca.addEventListener("pointerdown", function (e) {
    var r = marca.getBoundingClientRect();
    deslocMarca = { x: e.clientX - r.left, y: e.clientY - r.top };
    arrastandoMarca = true; marca.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  marca.addEventListener("pointermove", function (e) {
    if (!arrastandoMarca) return;
    var r = previa.getBoundingClientRect(), lim = limitesMarca();
    campo("marca_pos_x").value = Math.max(2, Math.min(lim.x,
      Math.round((e.clientX - deslocMarca.x - r.left) / r.width * 100)));
    campo("marca_pos_y").value = Math.max(2, Math.min(lim.y,
      Math.round((e.clientY - deslocMarca.y - r.top) / r.height * 100)));
    posicionarMarca();
  });
  marca.addEventListener("pointerup", function () {
    arrastandoMarca = false;
  });
  // logo no preview
  var logo = document.getElementById("logo-lote");
  var previaLogo = document.getElementById("previa-logo");
  function posicionarLogo() {
    previaLogo.style.left = campo("logo_pos_x").value + "%";
    previaLogo.style.top = campo("logo_pos_y").value + "%";
    previaLogo.style.width = campo("logo_tamanho").value + "%";
  }
  logo.addEventListener("change", function () {
    if (!logo.files[0]) return;
    var leitor = new FileReader();
    leitor.onload = function () {
      previaLogo.src = leitor.result;
      previaLogo.style.display = "";
      posicionarLogo();
    };
    leitor.readAsDataURL(logo.files[0]);
  });
  form.addEventListener("input", function () {
    posicionarMarca(); posicionarLogo();
  });
  posicionarMarca(); posicionarLogo();
})();

// Ícone de info: modal com instruções de preparar o pedido por estilo.
(function () {
  var fundo = document.getElementById("info-estilo-fundo");
  var dadosEl = document.getElementById("info-estilos-json");
  if (!fundo || !dadosEl) return;
  var estilos = [];
  try { estilos = JSON.parse(dadosEl.textContent); } catch (e) { return; }
  var titulo = document.getElementById("info-estilo-titulo");
  var pausado = document.getElementById("info-estilo-pausado");
  var corpo = document.getElementById("info-estilo-corpo");
  var fechar = document.getElementById("info-estilo-fechar");
  var ultimoBotao = null;
  function el(tag, texto, classe) {
    var n = document.createElement(tag);
    if (classe) n.className = classe;
    if (texto != null) n.textContent = texto;
    return n;
  }
  function secao(nome, itens, classe) {
    if (!itens || (Array.isArray(itens) && !itens.length)) return;
    var s = el("section", null, "info-estilo-secao" + (classe ? " " + classe : ""));
    s.appendChild(el("h3", nome));
    if (Array.isArray(itens)) {
      var ul = el("ul");
      itens.forEach(function (item) { ul.appendChild(el("li", item)); });
      s.appendChild(ul);
    } else {
      s.appendChild(el("p", itens));
    }
    corpo.appendChild(s);
  }
  function fecharModal() {
    fundo.hidden = true;
    if (ultimoBotao) ultimoBotao.focus();
  }
  function abrir(estilo, botao) {
    var ins = estilo.instrucoes || {};
    ultimoBotao = botao;
    titulo.textContent = estilo.nome;
    pausado.hidden = estilo.ativo !== false;
    corpo.textContent = "";
    if (ins.resumo) corpo.appendChild(el("p", ins.resumo));
    secao("O que mandar", ins.mandar);
    secao("Exemplo bom", ins.exemplo_bom, "exemplo-bom");
    secao("Exemplo que rende mal", ins.exemplo_ruim, "exemplo-ruim");
    secao("O que o agente faz", ins.agente);
    secao("Aprovação", ins.aprovacao);
    secao("Custo esperado", ins.custo);
    secao("Dicas para o melhor resultado", ins.dicas);
    if (ins.exemplo_prompt) {
      var sp = el("section", null, "info-estilo-secao exemplo-prompt");
      sp.appendChild(el("h3", "Exemplo de prompt megadetalhado"));
      sp.appendChild(el("p", "Copie e adapte: troque ideia, personagens e objetos, mantendo beat, tempo, ação ligada à narração e o que evitar.", "info-estilo-ajuda"));
      var acoes = el("div", null, "info-estilo-acoes");
      var btnCopiar = el("button", "Copiar exemplo", "info-estilo-acao");
      btnCopiar.type = "button";
      btnCopiar.addEventListener("click", function () {
        function feito() { btnCopiar.textContent = "Copiado"; setTimeout(function () { btnCopiar.textContent = "Copiar exemplo"; }, 2500); }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(ins.exemplo_prompt).then(feito, function () { fallback(); });
        } else { fallback(); }
        function fallback() {
          var ta = document.createElement("textarea");
          ta.value = ins.exemplo_prompt;
          document.body.appendChild(ta); ta.select();
          try { document.execCommand("copy"); } catch (e) {}
          ta.remove(); feito();
        }
      });
      acoes.appendChild(btnCopiar);
      var campoRoteiro = document.querySelector('textarea[name="roteiro"]');
      if (campoRoteiro && estilo.ativo !== false) {
        var btnUsar = el("button", "Usar como base no formulário", "info-estilo-acao");
        btnUsar.type = "button";
        btnUsar.addEventListener("click", function () {
          if (campoRoteiro.value.trim() && !window.confirm("O campo de roteiro/prompt já tem texto. Substituir pelo exemplo deste estilo?")) return;
          campoRoteiro.value = ins.exemplo_prompt;
          var campoIdeia = document.querySelector('textarea[name="ideia"], input[name="ideia"]');
          var m = ins.exemplo_prompt.match(/^(?:IDEIA(?:\/TÍTULO)?|TÍTULO):\s*(.+)$/m);
          if (campoIdeia && !campoIdeia.value.trim() && m) campoIdeia.value = m[1].slice(0, 500);
          var sel = document.querySelector('select[name="estilo"]');
          if (sel) sel.value = estilo.id;
          fecharModal();
          campoRoteiro.focus();
        });
        acoes.appendChild(btnUsar);
      }
      sp.appendChild(acoes);
      sp.appendChild(el("pre", ins.exemplo_prompt, "info-estilo-prompt"));
      corpo.appendChild(sp);
    }
    // Não deixa o refresh automático fechar o modal no meio da leitura.
    document.querySelectorAll('meta[http-equiv="refresh"]').forEach(function (m) { m.remove(); });
    fundo.hidden = false;
    fechar.focus();
  }
  document.querySelectorAll("[data-info-estilo]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var estilo = estilos.find(function (e) { return e.id === botao.getAttribute("data-info-estilo"); });
      if (estilo) abrir(estilo, botao);
    });
  });
  fechar.addEventListener("click", fecharModal);
  fundo.addEventListener("mousedown", function (e) {
    if (e.target === fundo) fecharModal();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !fundo.hidden) fecharModal();
  });
})();
