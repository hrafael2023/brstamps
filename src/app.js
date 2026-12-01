// brstamps — ficha completa do selo (modal) e escala. Sem dependências.
(() => {
  // escala: tamanho real x ajustado (preferência fica salva no navegador)
  const raiz = document.documentElement;
  const botoes = document.querySelectorAll("[data-escala]");
  const marca = () => botoes.forEach((b) =>
    b.setAttribute("aria-pressed", String((b.dataset.escala === "ajustado") === raiz.classList.contains("ajustado"))));
  botoes.forEach((b) => b.addEventListener("click", () => {
    raiz.classList.toggle("ajustado", b.dataset.escala === "ajustado");
    try { localStorage.setItem("brstamps-escala", b.dataset.escala); } catch (e) {}
    marca();
    document.dispatchEvent(new Event("escala"));
  }));
  marca();
})();
(() => {
  // faixa de anos: mostra o ano atual sem mexer na rolagem da página
  const faixa = document.querySelector(".anos-faixa");
  const ativo = faixa && faixa.querySelector("[aria-current]");
  if (ativo) faixa.scrollLeft = ativo.offsetLeft - faixa.clientWidth / 2 + ativo.clientWidth / 2;
})();
(() => {
  const dados = document.getElementById("dados");
  const dlg = document.querySelector("dialog.ficha");
  if (!dados || !dlg) return;
  const selos = JSON.parse(dados.textContent);
  const porSlug = new Map(selos.map((s, i) => [s.slug, i]));
  const $ = (sel) => dlg.querySelector(sel);
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let atual = -1;
  let origem = null; // botão que abriu (para devolver o foco)

  function mostra(i) {
    atual = (i + selos.length) % selos.length;
    const s = selos[atual];
    dlg.classList.toggle("tem", !!s.meu);
    dlg.classList.toggle("falta", !s.meu);
    const img = $(".ficha-img img");
    if (s.meu) {
      img.srcset = s.meu.srcset;
      img.sizes = "(max-width: 820px) 80vw, 560px";
      img.src = s.meu.src;
      img.width = s.meu.w; img.height = s.meu.h;
    } else if (s.cat) {
      img.removeAttribute("srcset"); img.removeAttribute("sizes");
      img.src = s.cat.src;
      img.width = s.cat.w; img.height = s.cat.h;
    }
    img.alt = s.titulo;
    escalaFicha();
    $(".ficha-aviso").hidden = !!s.meu;
    $(".ficha-rotulo").textContent = [s.rhm ? "RHM " + s.rhm : null, s.tipo, s.ano].filter(Boolean).join(" · ");
    $(".ficha-topo h2").textContent = s.titulo;
    $(".ficha-dados").innerHTML = s.ficha.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
    $(".ficha-contador").textContent = `${atual + 1} de ${selos.length}`;
    // ao trocar de selo, volta o conteúdo para o topo
    $(".ficha-conteudo").scrollTop = 0;
    $(".ficha-corpo").scrollTop = 0;
    history.replaceState(null, "", "#" + s.slug);
  }

  // na ficha, o modo tamanho real usa a mesma escala da grade
  function escalaFicha() {
    const s = selos[atual];
    const img = $(".ficha-img img");
    if (!s || document.documentElement.classList.contains("ajustado") || !s.mm) {
      img.style.cssText = "";
      return;
    }
    const caixa = $(".ficha-img").getBoundingClientRect();
    const lado = Math.min(caixa.width, caixa.height);
    const ref = +dlg.dataset.ref, ocupa = +dlg.dataset.ocupa;
    const k = (lado * ocupa) / Math.max(ref, s.mm[0], s.mm[1]);
    img.style.cssText = `inset:auto;left:50%;top:50%;transform:translate(-50%,-50%);` +
      `object-fit:contain;width:${s.mm[0] * k}px;height:${s.mm[1] * k}px`;
  }
  window.addEventListener("resize", () => dlg.open && escalaFicha());
  document.addEventListener("escala", () => dlg.open && escalaFicha());

  function abre(i, botao) {
    origem = botao || null;
    mostra(i);
    if (!dlg.open) dlg.showModal();
    escalaFicha();       // mede a caixa depois de aberta
  }

  function fecha() {
    if (dlg.open) dlg.close();
  }

  dlg.addEventListener("close", () => {
    history.replaceState(null, "", location.pathname + location.search);
    if (origem) origem.focus();
  });

  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.selo");
    if (b) abre(+b.dataset.i, b);
  });
  $(".ficha-fechar").addEventListener("click", fecha);
  $(".ficha-ant").addEventListener("click", () => mostra(atual - 1));
  $(".ficha-prox").addEventListener("click", () => mostra(atual + 1));
  // clique fora da caixa fecha
  dlg.addEventListener("click", (e) => { if (e.target === dlg) fecha(); });
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") mostra(atual - 1);
    if (e.key === "ArrowRight") mostra(atual + 1);
  });

  // link direto: /ano/1934/#c-92 abre a ficha
  function peloEndereco() {
    const alvo = decodeURIComponent(location.hash.slice(1));
    if (!porSlug.has(alvo)) return;
    const i = porSlug.get(alvo);
    if (dlg.open && i === atual) return;
    abre(i, document.querySelector(`button.selo[data-i="${i}"]`));
  }
  window.addEventListener("hashchange", peloEndereco);
  peloEndereco();
})();
