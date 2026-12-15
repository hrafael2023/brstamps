// idioma da página (o site em inglês fica em /en/)
var EN = document.documentElement.lang === "en", LOC = EN ? "en-US" : "pt-BR";
// botão Compartilhar (ficha e página do selo): painel do sistema quando existe (celular, Safari);
// senão, a lista com Copiar link e as redes. dados() -> {url, texto, img}
function brstampsCompartilha(comp, dados) {
  if (!comp) return;
  const botao = comp.querySelector(".ficha-compartilhar"), painel = comp.querySelector(".compartilha-painel");
  const copiar = comp.querySelector(".compartilha-copiar"), rotulo = copiar.textContent;
  const abre = (sim) => { painel.hidden = !sim; botao.setAttribute("aria-expanded", String(sim)); };
  comp.fecha = () => abre(false);
  const atual = () => { const d = dados(); return d && { ...d, url: new URL(d.url, location.href).href }; };
  botao.addEventListener("click", async () => {
    const d = atual();
    if (!d) return;
    if (navigator.share) {
      try { await navigator.share({ title: d.texto, url: d.url }); } catch (e) {}
      return;
    }
    const u = encodeURIComponent(d.url), t = encodeURIComponent(d.texto);
    const links = {
      whatsapp: `https://wa.me/?text=${t}%20${u}`,
      facebook: `https://www.facebook.com/sharer/sharer.php?u=${u}`,
      x: `https://x.com/intent/post?text=${t}&url=${u}`,
      linkedin: `https://www.linkedin.com/sharing/share-offsite/?url=${u}`,
      pinterest: `https://www.pinterest.com/pin/create/button/?url=${u}&media=${encodeURIComponent(d.img)}&description=${t}`,
      email: `mailto:?subject=${t}&body=${u}`,
    };
    painel.querySelectorAll("a[data-rede]").forEach((a) => { a.href = links[a.dataset.rede]; });
    abre(painel.hidden);
  });
  copiar.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(atual().url); copiar.textContent = EN ? "Link copied" : "Link copiado"; }
    catch (e) {}
    setTimeout(() => { copiar.textContent = rotulo; abre(false); }, 1200);
  });
  painel.addEventListener("click", (e) => { if (e.target.closest("a")) abre(false); });
  document.addEventListener("click", (e) => { if (!painel.hidden && !comp.contains(e.target)) abre(false); });
  comp.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !painel.hidden) { e.preventDefault(); e.stopPropagation(); abre(false); botao.focus(); }
  });
}
// cabeçalho: compartilha a página atual (com os filtros), com a imagem de prévia dela
document.querySelectorAll(".compartilha[data-pagina]").forEach((c) =>
  brstampsCompartilha(c, () => ({ url: location.href.split("#")[0], texto: document.title,
    img: (document.querySelector('meta[property="og:image"]') || {}).content || "" })));
// página do selo: os dados estão no próprio botão
document.querySelectorAll(".compartilha[data-url]").forEach((c) =>
  brstampsCompartilha(c, () => ({ url: c.dataset.url, texto: c.dataset.texto, img: c.dataset.img })));
// brstamps — ficha completa do selo (modal). A escala (Proporção real) fica nas Configurações (ajustes.js).
(() => {
  // ---------- ficha do selo (modal)
  // Dados: no ano e nas coleções vêm na página (#dados); no Arquivo, de /arquivo/fichas/<ano>.json,
  // baixado só para o ano do selo aberto (e dos vizinhos, ao navegar).
  // Navegação: segue a lista que está na tela (filtros e ordem); no Arquivo, todos os resultados da busca.
  const dlg = document.querySelector("dialog.ficha");
  if (!dlg) return;
  const dadosEl = document.getElementById("dados");
  const urlFichas = dlg.dataset.fichas || "";
  const selos = new Map();
  if (dadosEl) JSON.parse(dadosEl.textContent).forEach((s) => selos.set(s.slug, s));
  const anos = new Map();   // ano -> Promise (fichas do ano baixadas)
  const carrega = (slug) => {
    if (!urlFichas || selos.has(slug)) return Promise.resolve();
    const ano = window.brstampsAnoDe ? window.brstampsAnoDe(slug) : null;
    if (!ano) return Promise.resolve();
    if (!anos.has(ano)) {
      anos.set(ano, fetch(`${urlFichas}${ano}.json`).then((r) => r.json())
        .then((lista) => lista.forEach((s) => selos.set(s.slug, s)))
        .catch(() => anos.delete(ano)));   // falhou (rede): tenta de novo na próxima
    }
    return anos.get(ano);
  };
  const $ = (sel) => dlg.querySelector(sel);
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let atual = null;
  let origem = null; // cartão que abriu (para devolver o foco)

  // ordem da navegação: a busca do Arquivo informa a sua; senão, os cartões visíveis na tela
  const ordem = () => (typeof window.brstampsOrdem === "function"
    ? window.brstampsOrdem()
    : [...new Set([...document.querySelectorAll(".grade > li:not([hidden]) .selo[data-slug], .selos-texto .selo[data-slug]")]
      .map((b) => b.dataset.slug))]);   // nos textos: os selos citados, sem repetir

  // atributos da imagem de um selo (foto colorida com srcset, ou a referência do catálogo)
  function aplicaImg(img, s) {
    if (s.meu) {
      img.sizes = SIZES;
      img.srcset = s.meu.srcset;
      img.src = s.meu.src;
      img.width = s.meu.w; img.height = s.meu.h;
    } else if (s.cat) {
      img.removeAttribute("srcset"); img.removeAttribute("sizes");
      img.src = s.cat.src;
      img.width = s.cat.w; img.height = s.cat.h;
    }
    img.alt = s.titulo;
  }
  const SIZES = "(max-width: 820px) 80vw, 560px";
  const cache = new Map();   // slug -> Promise (imagem baixada e decodificada)
  let trocas = 0;
  function carregaImg(s) {
    if (!s || !(s.meu || s.cat)) return Promise.resolve();
    if (!cache.has(s.slug)) {
      const pre = new Image();
      aplicaImg(pre, s);
      cache.set(s.slug, (pre.decode ? pre.decode() : Promise.resolve()).catch(() => {}));
    }
    return cache.get(s.slug);
  }
  // deixa prontos o anterior e o próximo, para a troca ser imediata
  function vizinhos(slug) {
    const o = ordem(), p = o.indexOf(slug);
    [o[p - 1], o[p + 1]].forEach((x) => x && carrega(x).then(() => carregaImg(selos.get(x))));
  }

  async function passo(d) {
    const o = ordem(), p = o.indexOf(atual), n = p + d;
    if (p < 0 || n < 0 || n >= o.length) return;   // sem loop: para no primeiro e no último
    await carrega(o[n]);
    mostra(o[n]);
  }

  // celular: o título tem altura fixa de 2 linhas; se passar disso, rola devagar para mostrar o resto
  function rolaTitulo() {
    const h2 = $(".ficha-topo h2"), txt = h2.firstElementChild;
    if (!txt) return;
    h2.classList.remove("rola");
    const sobra = txt.offsetHeight - h2.clientHeight;
    if (sobra > 2 && getComputedStyle(h2).overflow === "hidden") {
      h2.style.setProperty("--rola", `-${sobra}px`);
      h2.classList.add("rola");
    }
  }
  addEventListener("resize", () => { if (dlg.open) rolaTitulo(); });
  function mostra(slug) {
    const s = selos.get(slug);
    if (!s) return;
    atual = slug;
    $(".compartilha").fecha();
    dlg.classList.toggle("tem", !!s.meu);
    dlg.classList.toggle("falta", !s.meu);
    // a imagem só troca depois de carregada: antes, o navegador mostrava a foto anterior já com
    // o tamanho/proporção da nova (o selo parecia pequeno e depois "crescia")
    const vez = ++trocas;
    carregaImg(s).then(() => {
      if (vez !== trocas) return;   // já passou para outro selo
      aplicaImg($(".ficha-img img"), s);
      escalaFicha();
    });
    $(".ficha-aviso").hidden = !!s.meu;
    $(".ficha-rotulo").textContent = [s.rhm ? "RHM " + s.rhm : null, s.ano].filter(Boolean).join(" · ");
    $(".ficha-topo h2").innerHTML = `<span>${esc(s.titulo)}</span>`;
    requestAnimationFrame(rolaTitulo);
    // Formato, Emissão, Temas, Impressão e Designers: links para o Arquivo com o filtro (s.links, do build)
    const dd = (k, v) => {
      const ls = (s.links || {})[k];
      if (!ls) return esc(v);
      if (ls[0][0] === null) return `<a href="${esc(ls[0][1])}">${esc(v)}</a>`;
      const sep = k === (EN ? "Printing" : "Impressão") ? (EN ? " and " : " e ") : " | ";
      return ls.map(([t, u]) => `<a href="${esc(u)}">${esc(t)}</a>`).join(sep);
    };
    $(".ficha-dados").innerHTML = s.ficha.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${dd(k, v)}</dd>`).join("");
    const o = ordem(), pos = o.indexOf(slug);
    $(".ficha-contador").textContent = pos < 0 ? "" : `${(pos + 1).toLocaleString(LOC)} ${EN ? "of" : "de"} ${o.length.toLocaleString(LOC)}`;
    $(".ficha-ant").disabled = pos <= 0;
    $(".ficha-prox").disabled = pos < 0 || pos >= o.length - 1;
    // ao trocar de selo, volta o conteúdo para o topo
    $(".ficha-conteudo").scrollTop = 0;
    $(".ficha-corpo").scrollTop = 0;
    history.replaceState(null, "", location.pathname + location.search + "#" + slug);
    vizinhos(slug);
  }

  // na ficha, o modo tamanho real usa a mesma escala da grade
  function escalaFicha() {
    const s = selos.get(atual);
    const img = $(".ficha-img img");
    if (!s || document.documentElement.classList.contains("ajustado") || !s.mm) {
      img.style.cssText = "";
      return;
    }
    const caixa = $(".ficha-img").getBoundingClientRect();
    // celular: a faixa de baixo da caixa fica para o botão de tela cheia; o selo centraliza acima dela
    const reserva = matchMedia("(max-width: 560px)").matches ? 68 : 0;
    const alto = caixa.height - reserva;
    const lado = Math.min(caixa.width, alto);
    const ref = +dlg.dataset.ref, ocupa = +dlg.dataset.ocupa;
    const k = (lado * ocupa) / Math.max(ref, s.mm[0], s.mm[1]);
    img.style.cssText = `inset:auto;left:50%;top:${alto / 2}px;transform:translate(-50%,-50%);` +
      `object-fit:contain;width:${s.mm[0] * k}px;height:${s.mm[1] * k}px`;
  }
  window.addEventListener("resize", () => dlg.open && escalaFicha());
  document.addEventListener("escala", () => dlg.open && escalaFicha());

  async function abre(slug, cartao) {
    await carrega(slug);
    if (!selos.has(slug)) return;
    origem = cartao || null;
    mostra(slug);
    if (!dlg.open) {
      dlg.showModal();
      // o navegador põe o foco no 1º botão (Compartilhar) e as setas o deixavam marcado: foco na própria ficha
      dlg.tabIndex = -1; dlg.focus({ preventScroll: true });
    }
    escalaFicha();       // mede a caixa depois de aberta
  }

  function fecha() {
    if (dlg.open) dlg.close();
  }

  dlg.addEventListener("close", () => {
    history.replaceState(null, "", location.pathname + location.search);
    if (origem && document.contains(origem)) origem.focus({ preventScroll: true });
  });

  document.addEventListener("click", (e) => {
    const b = e.target.closest(".selo[data-slug]");
    if (!b || dlg.contains(b)) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;   // abrir em nova aba continua valendo
    e.preventDefault();
    abre(b.dataset.slug, b);
  });
  $(".ficha-fechar").addEventListener("click", fecha);
  // compartilhar: o link é a página do selo (/selo/<slug>/), com a imagem de prévia dele
  brstampsCompartilha(dlg.querySelector(".compartilha"), () => {
    const s = selos.get(atual);
    return s && { url: dlg.querySelector(".compartilha").dataset.selo.replace("0000", s.slug),
                  texto: `${s.titulo} (${s.ano}) · brstamps`, img: $(".ficha-img img").currentSrc || "" };
  });
  // tela cheia: só o selo (na maior resolução) e o botão de fechar
  const tela = document.querySelector("dialog.tela-selo");
  $(".ficha-tela").addEventListener("click", () => {
    const s = selos.get(atual);
    if (!s || !tela) return;
    const img = tela.querySelector("img");
    aplicaImg(img, s);
    if (img.srcset) img.sizes = "100vw";
    tela.classList.toggle("falta", !s.meu);
    tela.showModal();
  });
  if (tela) {
    tela.querySelector(".tela-fechar").addEventListener("click", () => tela.close());
    tela.addEventListener("click", (e) => { if (e.target === tela) tela.close(); });   // clique fora do selo fecha
    // Esc fecha só a tela cheia e volta para a ficha
    dlg.addEventListener("cancel", (e) => { if (tela.open) { e.preventDefault(); tela.close(); } });
    tela.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); tela.close(); } });
  }
  $(".ficha-ant").addEventListener("click", () => passo(-1));
  $(".ficha-prox").addEventListener("click", () => passo(1));
  // clique fora da caixa fecha
  dlg.addEventListener("click", (e) => { if (e.target === dlg) fecha(); });
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") passo(-1);
    if (e.key === "ArrowRight") passo(1);
  });
  // celular: deslizar o dedo para o lado troca de selo
  let toque = null;
  dlg.addEventListener("touchstart", (e) => {
    const t = e.touches[0]; toque = e.touches.length === 1 ? { x: t.clientX, y: t.clientY } : null;
  }, { passive: true });
  dlg.addEventListener("touchend", (e) => {
    if (!toque) return;
    const t = e.changedTouches[0], dx = t.clientX - toque.x, dy = t.clientY - toque.y;
    toque = null;
    if (Math.abs(dx) > 60 && Math.abs(dx) > 1.5 * Math.abs(dy)) passo(dx < 0 ? 1 : -1);
  }, { passive: true });

  // link direto: /ano/1934/#c-92 (ou /arquivo/?q=...#c-92) abre a ficha
  function peloEndereco() {
    const alvo = decodeURIComponent(location.hash.slice(1));
    if (!alvo || (dlg.open && alvo === atual)) return;
    if (!urlFichas && !selos.has(alvo)) return;
    abre(alvo, document.querySelector(`.selo[data-slug="${CSS.escape(alvo)}"]`));
  }
  window.addEventListener("hashchange", peloEndereco);
  window.brstampsAbreFicha = peloEndereco;   // a busca do Arquivo chama depois de montar a lista
  peloEndereco();
})();
(() => {
  // X dos filtros Tema e Designer: volta para "Todos"
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".limpa-campo");
    if (!b) return;
    e.preventDefault();
    const campo = b.parentElement.querySelector("select, input");
    campo.value = "";
    campo.dispatchEvent(new Event("change", { bubbles: true }));
  });
})();
(() => {
  // ---------- Ordenar e filtros em lista (Ano, Formato, Tema, Impressão, Designer)
  // Celular: <select> nativo (lista do sistema). Computador: caixa com rolagem interna, no estilo da Cor,
  // com campo para filtrar quando a lista é longa. O <select> continua por baixo (é ele que os scripts leem).
  const campos = [...document.querySelectorAll(".filtros-campos select, .vista .ordenar select")].filter((s) => s.id !== "f-cor");
  const desktop = matchMedia("(min-width: 901px) and (pointer: fine)").matches;
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const prop = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");

  campos.forEach((sel) => {
    const embrulho = sel.closest(".campo-lista");
    const marcaValor = () => embrulho && embrulho.classList.toggle("tem-valor", !!sel.value);
    let mostra = marcaValor;
    // o "Limpar filtros", o × e os scripts mudam sel.value direto: acompanha
    Object.defineProperty(sel, "value", { get() { return prop.get.call(this); }, set(v) { prop.set.call(this, v); mostra(); } });
    sel.addEventListener("change", () => mostra());
    sel.addEventListener("opcoes", () => mostra());
    if (!desktop) { marcaValor(); return; }

    const caixa = document.createElement("div");
    caixa.className = "combo";
    caixa.innerHTML = `<button type="button" class="combo-botao" aria-haspopup="listbox" aria-expanded="false"></button>
      <div class="combo-painel" hidden>
        <input type="search" class="combo-filtro" placeholder="${EN ? "Filter…" : "Filtrar…"}" aria-label="${EN ? "Filter options" : "Filtrar opções"}" autocomplete="off" hidden>
        <div class="combo-lista" role="listbox"></div>
      </div>`;
    sel.hidden = true;
    sel.after(caixa);
    const botao = caixa.querySelector(".combo-botao"), painel = caixa.querySelector(".combo-painel");
    const filtro = caixa.querySelector(".combo-filtro"), lista = caixa.querySelector(".combo-lista");
    // Ano: anos completos ganham o selo verde (o texto nativo traz " ✓", que aqui vira o ícone)
    const completos = new Set((sel.dataset.completos || "").split(",").filter(Boolean));
    const rotulo = (o) => completos.has(o.value)
      ? `${esc(o.textContent.replace(/ ✓$/, ""))}<svg class="icone-completo" viewBox="0 0 24 24" aria-label="${EN ? "Complete year" : "Ano completo"}"><use href="#icone-completo"/></svg>`
      : esc(o.textContent);

    mostra = () => {
      marcaValor();
      const o = sel.options[sel.selectedIndex];
      botao.innerHTML = o ? rotulo(o) : "";
      botao.classList.toggle("vazio", !sel.value);
    };
    function desenhaLista() {
      const q = filtro.value.trim().normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      lista.innerHTML = [...sel.options].filter((o) => !q || !o.value ||
        o.textContent.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().includes(q))
        .map((o) => `<button type="button" role="option" class="combo-op" data-valor="${esc(o.value)}" aria-selected="${o.value === sel.value}">${rotulo(o)}</button>`).join("");
    }
    const itens = () => [...lista.querySelectorAll(".combo-op")];
    function abre(sim) {
      painel.hidden = !sim; botao.setAttribute("aria-expanded", String(sim));
      if (!sim) return;
      document.querySelectorAll(".combo-painel").forEach((p) => { if (p !== painel) p.hidden = true; });
      painel.classList.remove("a-direita");   // perto da borda direita: abre alinhado à direita
      if (painel.getBoundingClientRect().right > document.documentElement.clientWidth - 8) painel.classList.add("a-direita");
      filtro.value = ""; filtro.hidden = sel.options.length <= 15;
      desenhaLista();
      const marcado = lista.querySelector('[aria-selected="true"]');
      if (marcado) marcado.scrollIntoView({ block: "nearest" });
      (filtro.hidden ? (marcado || itens()[0]) : filtro).focus({ preventScroll: true });
    }
    botao.addEventListener("click", (e) => { e.preventDefault(); abre(painel.hidden); });
    filtro.addEventListener("input", desenhaLista);
    lista.addEventListener("click", (e) => {
      const b = e.target.closest(".combo-op"); if (!b) return;
      e.preventDefault();
      sel.value = b.dataset.valor;
      sel.dispatchEvent(new Event("change", { bubbles: true }));
      abre(false); botao.focus({ preventScroll: true });
    });
    painel.addEventListener("keydown", (e) => {
      const xs = itens(), i = xs.indexOf(document.activeElement);
      if (e.key === "Escape") { abre(false); botao.focus({ preventScroll: true }); }
      else if (e.key === "ArrowDown") { e.preventDefault(); (xs[Math.min(i + 1, xs.length - 1)] || xs[0])?.focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (i <= 0 && !filtro.hidden) filtro.focus(); else xs[Math.max(i - 1, 0)]?.focus(); }
      else if (e.key === "Enter" && document.activeElement === filtro && xs[1]) { e.preventDefault(); xs[1].click(); }
    });
    document.addEventListener("click", (e) => { if (!caixa.contains(e.target)) abre(false); });
    mostra();
  });
})();
(() => {
  // filtro de cor: combo com círculos (o <select> continua por baixo, escondido)
  const sel = document.getElementById("f-cor");
  if (!sel) return;
  const opcoes = [...sel.options].filter((o) => o.value);
  const caixa = document.createElement("div");
  caixa.className = "combo-cor";
  caixa.innerHTML = `<button type="button" class="combo-cor-botao" aria-haspopup="listbox" aria-expanded="false"></button>
    <div class="combo-cor-lista" role="listbox" aria-label="${EN ? "Color" : "Cor"}" hidden>
      <button type="button" role="option" class="combo-cor-todas" data-valor="">Todas</button>
      ${opcoes.map((o) => `<button type="button" role="option" class="combo-cor-op" data-valor="${o.value}" title="${o.value}" aria-label="${o.value}"><i style="--c:${o.dataset.hex}"></i></button>`).join("")}
    </div>`;
  sel.hidden = true;
  sel.after(caixa);
  const botao = caixa.querySelector(".combo-cor-botao"), lista = caixa.querySelector(".combo-cor-lista");
  const todosItens = [...lista.querySelectorAll("[role=option]")];
  let itens = todosItens;
  // filtros contextuais: as 10 cores ficam sempre; as que não existem com os outros filtros
  // (option.disabled) aparecem cinza-claro e riscadas, sem clique
  function filtraItens() {
    todosItens.forEach((b) => {
      const o = opcoes.find((x) => x.value === b.dataset.valor);
      const off = !!(o && o.disabled);
      b.disabled = off;
      b.title = o ? (off ? `${o.value} — ${EN ? "not available on this page" : "indisponível nesta página"}` : o.value) : b.title;
      b.setAttribute("aria-disabled", String(off));
    });
    itens = todosItens.filter((b) => !b.disabled);
  }
  sel.addEventListener("opcoes", filtraItens);

  function mostra() {
    const embrulho = sel.closest(".campo-lista");
    if (embrulho) embrulho.classList.toggle("tem-valor", !!sel.value);   // × no lugar da seta
    const o = opcoes.find((x) => x.value === sel.value);
    botao.innerHTML = o ? `<i style="--c:${o.dataset.hex}"></i><span class="vh">${o.value}</span>` : (EN ? "All" : "Todas");
    botao.title = o ? o.value : "";
    itens.forEach((b) => b.setAttribute("aria-selected", String(b.dataset.valor === sel.value)));
  }
  // o "Limpar filtros" e a leitura do endereço mudam sel.value direto: acompanha
  const prop = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
  Object.defineProperty(sel, "value", { get() { return prop.get.call(this); }, set(v) { prop.set.call(this, v); mostra(); } });

  const abre = (sim) => {
    lista.hidden = !sim; botao.setAttribute("aria-expanded", String(sim));
    if (sim) (itens.find((b) => b.getAttribute("aria-selected") === "true") || itens[0]).focus();
  };
  botao.addEventListener("click", (e) => { e.preventDefault(); abre(lista.hidden); });
  lista.addEventListener("click", (e) => {
    const b = e.target.closest("[role=option]"); if (!b) return;
    e.preventDefault();
    sel.value = b.dataset.valor;
    sel.dispatchEvent(new Event("change", { bubbles: true }));
    abre(false); botao.focus({ preventScroll: true });
  });
  lista.addEventListener("keydown", (e) => {
    const i = itens.indexOf(document.activeElement);
    if (e.key === "Escape") { abre(false); botao.focus({ preventScroll: true }); }
    else if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); itens[(i + 1) % itens.length].focus(); }
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); itens[(i - 1 + itens.length) % itens.length].focus(); }
  });
  document.addEventListener("click", (e) => { if (!caixa.contains(e.target)) abre(false); });
  filtraItens();
  mostra();
})();
(() => {
  // ---------- Ordenar nas coleções: reordena os cartões da grade (data do selo ou título)
  const sel = document.querySelector("[data-ordena-grade]");
  const grade = document.querySelector(".grade");
  if (!sel || !grade) return;
  const itens = [...grade.children];
  const ordena = () => {
    const v = sel.value;
    const lista = itens.slice().sort((a, b) => (v === "alfa"
      ? a.dataset.titulo.localeCompare(b.dataset.titulo, EN ? "en" : "pt")
      : a.dataset.data.localeCompare(b.dataset.data)));
    if (v === "recente") lista.reverse();
    lista.forEach((li) => grade.appendChild(li));
  };
  sel.addEventListener("change", ordena);
})();

// Página de ano: setas ← e → do teclado vão para o ano anterior / próximo
// (não quando há uma ficha ou painel aberto, um campo em foco ou uma lista de filtro aberta)
(() => {
  const links = document.querySelectorAll(".capa .passos a.passo[href]");
  if (!links.length) return;
  const ant = [...links].find((a) => /^(Ano anterior|Previous year)/.test(a.getAttribute("aria-label") || ""));
  const prox = [...links].find((a) => /^(Próximo ano|Next year)/.test(a.getAttribute("aria-label") || ""));
  document.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (document.querySelector("dialog[open]")) return;
    const alvo = e.target;
    if (alvo.closest && alvo.closest("input, textarea, select, [contenteditable], [role=listbox], [role=option], [role=slider]")) return;
    const a = e.key === "ArrowLeft" ? ant : prox;
    if (a) location.href = a.href;
  });
})();

// Selo do Dia (home, só no computador): selo do acervo emitido neste dia e mês, em algum ano (dados em /selo-do-dia.json)
(() => {
  const box = document.getElementById("selo-dia");
  if (!box || !matchMedia("(min-width: 1000px)").matches) return;
  const hoje = new Date(), dia = String(hoje.getMonth() + 1).padStart(2, "0") + "-" + String(hoje.getDate()).padStart(2, "0");
  fetch(box.dataset.dias).then((r) => r.json()).then((dias) => {
    const s = dias[dia];
    if (!s) return;   // nenhum selo emitido neste dia: a seção não aparece
    const img = new Image();
    img.src = s.s; img.width = s.w; img.height = s.h; img.alt = s.t; img.decoding = "async";
    if (s.ss) { img.srcset = s.ss; img.sizes = "300px"; }
    const quadro = box.querySelector(".selo-dia-img");
    // largura do selo no quadro (como nos cartões): Proporção real usa --rw; senão cabe em 74% × 74%
    quadro.style.setProperty("--rw", s.rw + "%");
    quadro.style.setProperty("--aw", (s.w >= s.h ? 74 : 74 * s.w / s.h).toFixed(2) + "%");
    quadro.append(img);
    // quadro do tamanho de um cartão dos Últimos selos (mesma escala do selo)
    const cel = document.querySelector(".grade-ultimos > li");
    const larg = () => { if (cel) box.style.width = cel.getBoundingClientRect().width + "px"; };
    larg(); addEventListener("resize", larg);
    box.querySelector(".selo-dia-meta").textContent = s.r ? "RHM " + s.r : "";
    box.title = s.t;
    box.href = s.u;
    box.hidden = false;
  }).catch(() => {});
})();

// página do selo (/selo/<slug>/): o selo no mesmo tamanho da ficha (o quadro da ficha, não a área
// maior da página); com a Proporção real, na mesma escala dos milímetros
(() => {
  const caixa = document.querySelector(".selo-pagina-img[data-mm]");
  if (!caixa) return;
  const img = caixa.querySelector("img");
  const [mw, mh] = caixa.dataset.mm.split(",").map(Number), ref = +caixa.dataset.ref, ocupa = +caixa.dataset.ocupa;
  function escala() {
    const b = caixa.getBoundingClientRect(), vw = innerWidth, vh = innerHeight;
    // lado do quadro da imagem na ficha (ver dialog.ficha no CSS): computador e celular
    const ladoFicha = vw > 820 ? Math.min(Math.min(1120, vw - 32) * 1.1 / 2.1, Math.min(820, vh - 32) - 156)
      : Math.min(vw - 32, vh * 0.5 - 68);
    const lado = Math.min(b.width, b.height, ladoFicha);
    let w, h;
    if (document.documentElement.classList.contains("ajustado") || !mw) {
      const k = Math.min(lado * 0.84 / img.naturalWidth || 0, lado * 0.84 / img.naturalHeight || 0);
      w = img.naturalWidth * k; h = img.naturalHeight * k;
    } else {
      const k = (lado * ocupa) / Math.max(ref, mw, mh);
      w = mw * k; h = mh * k;
    }
    if (!w || !h) return;
    img.style.cssText = `inset:auto;left:50%;top:50%;transform:translate(-50%,-50%);object-fit:contain;width:${w}px;height:${h}px`;
  }
  if (img.complete) escala(); else img.addEventListener("load", escala);
  addEventListener("resize", escala);
  document.addEventListener("escala", escala);
})();
