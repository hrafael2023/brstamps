// brstamps — Configurações (ícone no alto à direita, painel lateral). Em todas as páginas.
// Variantes: selos com letra depois do código (C-996A) são variações do selo sem letra (C-996).
// Selos desmembrados: os avulsos (C-939, C-940…) de um selo em faixa (C-939-944).
// Selos destacados: os selos recortados de um bloco (C-848, do bloco B-36).
// Desligados (padrão): o site mostra só os principais e as faixas. A escolha fica salva neste navegador.
// Celular: o placeholder longo das buscas ("Título, ano, RHM, tema ou designer") vira só "Buscar"
var EN = document.documentElement.lang === "en";   // var: app.js declara o mesmo
// combo PT / EN do topo: vai para a mesma página no outro idioma (mantém a ficha aberta, #slug)
(() => {
  const sel = document.getElementById("idioma");
  if (sel) sel.addEventListener("change", () => { location.href = sel.value + location.hash; });
})();
(() => {
  const mq = matchMedia("(max-width: 560px)");
  const campos = [...document.querySelectorAll(".busca-grande input, #f-q")];
  campos.forEach((c) => { c.dataset.ph = c.placeholder; });
  const poe = () => campos.forEach((c) => { c.placeholder = mq.matches ? (EN ? "Search" : "Buscar") : c.dataset.ph; });
  poe();
  mq.addEventListener("change", poe);
})();
(() => {
  const CHAVE = "brstamps-variantes";
  const html = document.documentElement;
  const painel = document.getElementById("ajustes");
  const abre = document.getElementById("ajustes-abre");
  if (!painel || !abre) return;
  const fecha = document.getElementById("ajustes-x");
  const chave = document.getElementById("aj-variantes");
  const txt = document.getElementById("aj-variantes-txt");
  const ligado = () => html.classList.contains("com-variantes");
  // Proporção real (antes "Tamanho real" na barra): avisa a ficha aberta pelo evento "escala"
  const escala = document.getElementById("aj-escala");
  const escalaTxt = document.getElementById("aj-escala-txt");
  const real = () => !html.classList.contains("ajustado");
  function mostraEscala() {
    escala.setAttribute("aria-checked", String(real()));
    escalaTxt.textContent = real() ? (EN ? "Stamps in true proportion to each other" : "Selos na proporção real entre eles") : (EN ? "Each stamp fills its frame" : "Cada selo ocupa o quadro todo");
  }
  escala.addEventListener("click", () => {
    const on = !real();
    html.classList.toggle("ajustado", !on);
    try { localStorage.setItem("brstamps-tamanho-real", on ? "1" : "0"); } catch (e) { /* navegação privada */ }
    document.dispatchEvent(new Event("escala"));
  });
  document.addEventListener("escala", mostraEscala);
  // box "ative a Proporção real" nos textos com "proporcao: sim"
  const avisoBtn = document.getElementById("aviso-proporcao-btn");
  if (avisoBtn) {
    const mostraAviso = () => {
      avisoBtn.disabled = real();
      avisoBtn.textContent = real() ? (EN ? "True proportion is on ✓" : "Proporção real ativada ✓") : (EN ? "Turn on True proportion" : "Ativar Proporção real");
    };
    avisoBtn.addEventListener("click", () => { if (!real()) escala.click(); });
    document.addEventListener("escala", mostraAviso);
    mostraAviso();
  }

  const chaveAv = document.getElementById("aj-avulsos");
  const txtAv = document.getElementById("aj-avulsos-txt");
  const ligadoAv = () => html.classList.contains("com-avulsos");
  const chaveDe = document.getElementById("aj-destacados");
  const txtDe = document.getElementById("aj-destacados-txt");
  const ligadoDe = () => html.classList.contains("com-destacados");
  // números calculados no build para os 8 recortes (índice = variantes + 2 × avulsos + 4 × destacados)
  function numeros() {
    const i = (ligado() ? 1 : 0) + (ligadoAv() ? 2 : 0) + (ligadoDe() ? 4 : 0);
    document.querySelectorAll("[data-n]").forEach((el) => { el.textContent = el.dataset.n.split("|")[i]; });
  }
  function mostra() {
    const on = ligado();
    chave.setAttribute("aria-checked", String(on));
    txt.textContent = on ? (EN ? "With the variations (e.g. C-996A)" : "Com as variações (ex.: C-996A)") : (EN ? "Main stamp only (e.g. C-996)" : "Só o selo principal (ex.: C-996)");
    const av = ligadoAv();
    chaveAv.setAttribute("aria-checked", String(av));
    txtAv.textContent = av ? (EN ? "Also the singles of the strip (e.g. C-939)" : "Também os avulsos da faixa (ex.: C-939)") : (EN ? "Se-tenant strip only (e.g. C-939-944)" : "Só o selo em faixa (ex.: C-939-944)");
    const de = ligadoDe();
    chaveDe.setAttribute("aria-checked", String(de));
    txtDe.textContent = de ? (EN ? "Also the stamps cut from the sheet (e.g. C-848)" : "Também os selos recortados do bloco (ex.: C-848)") : (EN ? "Souvenir sheet only (e.g. B-36)" : "Só o bloco (ex.: B-36)");
  }
  chave.addEventListener("click", () => {
    const on = !ligado();
    html.classList.toggle("com-variantes", on);
    try { localStorage.setItem(CHAVE, on ? "1" : "0"); } catch (e) { /* navegação privada */ }
    mostra();
    numeros();
    document.dispatchEvent(new CustomEvent("brstamps:variantes", { detail: on }));   // busca.js refaz a lista
  });
  chaveAv.addEventListener("click", () => {
    const on = !ligadoAv();
    html.classList.toggle("com-avulsos", on);
    try { localStorage.setItem("brstamps-avulsos", on ? "1" : "0"); } catch (e) { /* navegação privada */ }
    mostra();
    numeros();
    document.dispatchEvent(new CustomEvent("brstamps:variantes", { detail: on }));   // busca.js refaz a lista
  });

  chaveDe.addEventListener("click", () => {
    const on = !ligadoDe();
    html.classList.toggle("com-destacados", on);
    try { localStorage.setItem("brstamps-destacados", on ? "1" : "0"); } catch (e) { /* navegação privada */ }
    mostra();
    numeros();
    document.dispatchEvent(new CustomEvent("brstamps:variantes", { detail: on }));   // busca.js refaz a lista
  });

  // itens com link ⓘ são <div role="switch">: o clique no link abre a página, não liga/desliga;
  // Espaço/Enter no item liga/desliga como num botão
  [chave, chaveAv, chaveDe].forEach((el) => {
    el.addEventListener("click", (ev) => { if (ev.target.closest(".gv-info")) ev.stopImmediatePropagation(); }, true);
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || (ev.key !== " " && ev.key !== "Enter")) return;
      ev.preventDefault();
      el.click();
    });
  });

  abre.addEventListener("click", () => { painel.showModal(); abre.setAttribute("aria-expanded", "true"); });
  painel.addEventListener("close", () => abre.setAttribute("aria-expanded", "false"));
  fecha.addEventListener("click", () => painel.close());
  // clique no fundo escuro (fora do painel) fecha; a área vazia do próprio painel, não
  painel.addEventListener("click", (e) => {
    if (e.target !== painel) return;
    const r = painel.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) painel.close();
  });

  mostra();
  mostraEscala();
  numeros();
})();
