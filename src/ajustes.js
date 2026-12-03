// brstamps — Configurações (ícone no alto à direita, painel lateral). Em todas as páginas.
// Variantes: selos com letra depois do código (C-996A) são variações do selo sem letra (C-996).
// Selos desmembrados: os avulsos (C-939, C-940…) de um selo em faixa (C-939-944).
// Desligados (padrão): o site mostra só os principais e as faixas. A escolha fica salva neste navegador.
// Celular: o placeholder longo das buscas ("Título, ano, RHM, tema ou designer") vira só "Buscar"
(() => {
  const mq = matchMedia("(max-width: 560px)");
  const campos = [...document.querySelectorAll(".busca-grande input, #f-q")];
  campos.forEach((c) => { c.dataset.ph = c.placeholder; });
  const poe = () => campos.forEach((c) => { c.placeholder = mq.matches ? "Buscar" : c.dataset.ph; });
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
    escalaTxt.textContent = real() ? "Selos na proporção real entre eles" : "Cada selo ocupa o quadro todo";
  }
  escala.addEventListener("click", () => {
    const on = !real();
    html.classList.toggle("ajustado", !on);
    try { localStorage.setItem("brstamps-tamanho-real", on ? "1" : "0"); } catch (e) { /* navegação privada */ }
    document.dispatchEvent(new Event("escala"));
  });
  document.addEventListener("escala", mostraEscala);

  const chaveAv = document.getElementById("aj-avulsos");
  const txtAv = document.getElementById("aj-avulsos-txt");
  const ligadoAv = () => html.classList.contains("com-avulsos");
  // números calculados no build para os 4 recortes (data-n="padrão|+variantes|+desmembrados|os dois")
  function numeros() {
    const i = (ligado() ? 1 : 0) + (ligadoAv() ? 2 : 0);
    document.querySelectorAll("[data-n]").forEach((el) => { el.textContent = el.dataset.n.split("|")[i]; });
  }
  function mostra() {
    const on = ligado();
    chave.setAttribute("aria-checked", String(on));
    txt.textContent = on ? "Com as variações (ex.: C-996A)" : "Só o selo principal (ex.: C-996)";
    const av = ligadoAv();
    chaveAv.setAttribute("aria-checked", String(av));
    txtAv.textContent = av ? "Também os avulsos da faixa (ex.: C-939)" : "Só o selo em faixa (ex.: C-939-944)";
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
