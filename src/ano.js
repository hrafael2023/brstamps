// brstamps — ordenação e filtros da página de ano. Sem dependências.
(() => {
  const lista = document.querySelector(".grade");
  const $ = (id) => document.getElementById(id);
  if (!lista || !$("f-ordem")) return;

  const campos = { ordem: $("f-ordem"), tema: $("f-tema"), designer: $("f-desenhista"), cor: $("f-cor") };
  for (const k in campos) if (!campos[k]) delete campos[k];  // filtro de cor só existe se houver cores
  const total = $("total"), limpar = $("limpar"), soColecao = $("chave-colecao");
  const norm = (t) => String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const itens = [...lista.children].map((li, pos) => ({
    li, pos,
    tipo: li.dataset.tipo,
    titulo: li.dataset.titulo,
    temas: (li.dataset.temas || "").split("|").filter(Boolean).map(norm),
    des: (li.dataset.des || "").split("|").filter(Boolean).map(norm),
    cor: li.dataset.cor || "",
    meu: !!li.querySelector(".selo.tem"),
  }));

  // ---- estado no endereço (?ordem=&cor=&tema=&designer=)
  const p = new URLSearchParams(location.search);
  for (const [k, el] of Object.entries(campos)) if (p.has(k) && !el.disabled) el.value = p.get(k);
  if (soColecao) soColecao.setAttribute("aria-checked", String(p.get("colecao") === "1"));
  const colecaoLigada = () => !!soColecao && soColecao.getAttribute("aria-checked") === "true";

  function consulta() {
    const q = new URLSearchParams();
    for (const [k, el] of Object.entries(campos)) {
      const v = el.value.trim();
      if (v && !(k === "ordem" && v === "antigo")) q.set(k, v);
    }
    if (colecaoLigada()) q.set("colecao", "1");
    return q.toString();
  }

  // os filtros acompanham a troca de ano (setas e seletor de ano)
  const links = [...document.querySelectorAll(".passos a[href]")];
  const anoSel = $("f-ano-pagina");
  if (anoSel) anoSel.addEventListener("change", () => {
    const qs = consulta();
    location.href = anoSel.dataset.base + anoSel.value + "/" + (qs ? "?" + qs : "");
  });
  links.forEach((a) => { a.dataset.base = a.getAttribute("href"); });

  function aplica() {
    // cor só existe nos selos da coleção: com uma cor escolhida, o toggle Coleção fica ligado
    if (campos.cor && campos.cor.value && soColecao) soColecao.setAttribute("aria-checked", "true");
    const cor = campos.cor ? campos.cor.value : "";
    const tema = norm(campos.tema.value.trim()), des = norm(campos.designer.value.trim());
    let n = 0;
    for (const it of itens) {
      const ok = (!colecaoLigada() || it.meu)
        && (!tema || it.temas.some((t) => t.includes(tema)))
        && (!des || it.des.some((t) => t.includes(des)))
        && (!cor || it.cor === cor);   // data-cor só vem preenchido nos selos da coleção
      it.li.hidden = !ok;
      if (ok) n++;
    }
    const ordem = campos.ordem.value;
    const ordenados = [...itens];
    if (ordem === "alfa") ordenados.sort((a, b) => a.titulo.localeCompare(b.titulo, "pt"));
    else if (ordem === "recente") ordenados.reverse();
    // só mexe no DOM se a ordem mudou
    if (ordenados.some((it, i) => lista.children[i] !== it.li)) ordenados.forEach((it) => lista.appendChild(it.li));

    total.textContent = n === 0 ? "Nenhum selo com esses filtros" : n === 1 ? "1 selo" : `${n} selos`;
    const qs = consulta();
    limpar.hidden = !qs;
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
    links.forEach((a) => { a.href = a.dataset.base + (qs ? "?" + qs : ""); });
  }

  let espera;
  for (const k of ["ordem", "cor"]) if (campos[k]) campos[k].addEventListener("change", aplica);
  for (const k of ["tema", "designer"]) {
    campos[k].addEventListener("change", aplica);
    campos[k].addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(aplica, 200); });
  }
  if (soColecao) soColecao.addEventListener("click", () => {
    const liga = !colecaoLigada();
    if (!liga && campos.cor) campos.cor.value = "";   // desligar Coleção tira a cor
    soColecao.setAttribute("aria-checked", String(liga));
    aplica();
  });
  limpar.addEventListener("click", () => {
    for (const [k, el] of Object.entries(campos)) el.value = k === "ordem" ? "antigo" : "";
    if (soColecao) soColecao.setAttribute("aria-checked", "false");
    aplica();
  });
  aplica();
})();
