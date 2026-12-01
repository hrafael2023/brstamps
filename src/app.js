// brstamps — ficha completa do selo (modal) e escala. Sem dependências.
(() => {
  // escala: ajustado (padrão) x tamanho real (preferência fica salva no navegador)
  const raiz = document.documentElement;
  const chave = document.getElementById("chave-escala");
  if (!chave) return;
  const marca = () => chave.setAttribute("aria-checked", String(!raiz.classList.contains("ajustado")));
  chave.addEventListener("click", () => {
    const ajustado = !raiz.classList.contains("ajustado");
    raiz.classList.toggle("ajustado", ajustado);
    try { localStorage.setItem("brstamps-tamanho-real", ajustado ? "0" : "1"); } catch (e) {}
    marca();
    document.dispatchEvent(new Event("escala"));
  });
  marca();
})();
(() => {
  // faixa de anos: mantém a posição em que estava quando você clicou
  const faixa = document.querySelector(".anos-faixa");
  if (!faixa) return;
  const CHAVE = "brstamps-faixa";
  let salvo = null;
  try { salvo = sessionStorage.getItem(CHAVE); sessionStorage.removeItem(CHAVE); } catch (e) {}
  const ativo = faixa.querySelector("[aria-current]");
  if (salvo !== null) {
    faixa.scrollLeft = +salvo;
  } else if (ativo) {
    // chegou de outro lugar: só rola se o ano atual estiver fora de vista
    const esq = ativo.offsetLeft, dir = esq + ativo.offsetWidth;
    if (esq < faixa.scrollLeft || dir > faixa.scrollLeft + faixa.clientWidth) {
      faixa.scrollLeft = Math.max(0, esq - 48);
    }
  }
  faixa.addEventListener("click", (e) => {
    if (!e.target.closest("a")) return;
    try { sessionStorage.setItem(CHAVE, String(faixa.scrollLeft)); } catch (e) {}
  });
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

  // ordem dos cartões visíveis na tela (respeita filtros e ordenação)
  const visiveis = () => [...document.querySelectorAll(".grade > li:not([hidden]) button.selo")].map((b) => +b.dataset.i);
  function passo(d) {
    const o = visiveis();
    if (!o.length) return;
    const p = o.indexOf(atual);
    mostra(o[((p < 0 ? 0 : p + d) + o.length) % o.length]);
  }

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
    const o = visiveis(), pos = o.indexOf(atual);
    $(".ficha-contador").textContent = pos < 0 ? `${atual + 1} de ${selos.length}` : `${pos + 1} de ${o.length}`;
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
(() => {
  // X dos filtros Tema e Designer: volta para "Todos"
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".limpa-campo");
    if (!b) return;
    e.preventDefault();
    const input = b.parentElement.querySelector("input");
    input.value = "";
    input.dispatchEvent(new Event("change", { bubbles: true }));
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
    <div class="combo-cor-lista" role="listbox" aria-label="Cor" hidden>
      <button type="button" role="option" class="combo-cor-todas" data-valor="">Todas</button>
      ${opcoes.map((o) => `<button type="button" role="option" class="combo-cor-op" data-valor="${o.value}" title="${o.value}" aria-label="${o.value}"><i style="--c:${o.dataset.hex}"></i></button>`).join("")}
    </div>`;
  sel.hidden = true;
  sel.after(caixa);
  const botao = caixa.querySelector(".combo-cor-botao"), lista = caixa.querySelector(".combo-cor-lista");
  const itens = [...lista.querySelectorAll("[role=option]")];

  function mostra() {
    const o = opcoes.find((x) => x.value === sel.value);
    botao.innerHTML = o ? `<i style="--c:${o.dataset.hex}"></i><span class="vh">${o.value}</span>` : "Todas";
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
  mostra();
})();

