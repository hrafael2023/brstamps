// brstamps — ficha completa do selo (modal). Sem dependências.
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
    $(".ficha-aviso").hidden = !!s.meu;
    $(".ficha-rotulo").textContent = [s.rhm ? "RHM " + s.rhm : null, s.tipo, s.ano].filter(Boolean).join(" · ");
    $(".ficha-corpo h2").textContent = s.titulo;
    $(".ficha-dados").innerHTML = s.ficha.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
    $(".ficha-contador").textContent = `${atual + 1} de ${selos.length}`;
    // ao trocar de selo, volta o conteúdo para o topo
    $(".ficha-conteudo").scrollTop = 0;
    $(".ficha-corpo").scrollTop = 0;
    history.replaceState(null, "", "#" + s.slug);
  }

  function abre(i, botao) {
    origem = botao || null;
    mostra(i);
    if (!dlg.open) dlg.showModal();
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
