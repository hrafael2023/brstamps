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
    temasO: (li.dataset.temas || "").split("|").filter(Boolean),
    desO: (li.dataset.des || "").split("|").filter(Boolean),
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

  // ---- filtros contextuais: cada filtro só oferece o que existe com os OUTROS filtros aplicados
  const BASE = document.body.dataset.base || "";
  const anosOriginais = anoSel ? [...anoSel.options].map((o) => o.value) : [];
  let indice = null, pedindoIndice = null;
  const pedeIndice = () => pedindoIndice || (pedindoIndice = fetch(BASE + "/arquivo/indice.json").then((r) => r.json()).then((ix) => {
    indice = ix.selos.map(([, ano, , , , , temas, des, , , , , , , meu, cor]) => ({
      ano, meu, cor: cor || "", temas: temas.map((i) => ix.temas[i]), des: des.map((i) => ix.desenhistas[i]),
    }));
  }));
  // preenche um <select> de filtro mantendo o valor escolhido (mesmo que ele não esteja mais na lista)
  function poeOpcoes(sel, valores, rotuloVazio = "Todos") {
    const atual = sel.value;
    const lista = [...valores];
    if (atual && !lista.includes(atual)) lista.unshift(atual);
    sel.innerHTML = `<option value="">${rotuloVazio}</option>` + lista.map((v) => `<option value="${String(v).replace(/&/g, "&amp;").replace(/"/g, "&quot;")}">${String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;")}</option>`).join("");
    sel.value = atual;
    sel.dispatchEvent(new Event("opcoes"));   // a caixa de opções (desktop) se atualiza
  }
  function atualizaOpcoes(passa, filtro) {
    const temas = new Set(), des = new Set(), cores = new Set();
    for (const it of itens) {
      if (passa(it, "tema")) it.temasO.forEach((x) => temas.add(x));
      if (passa(it, "designer")) it.desO.forEach((x) => des.add(x));
      if (it.meu && it.cor && passa(it, "cor")) cores.add(it.cor);
    }
    const ordena = (xs) => [...xs].sort((a, b) => a.localeCompare(b, "pt"));
    poeOpcoes(campos.tema, ordena(temas));
    poeOpcoes(campos.designer, ordena(des));
    if (campos.cor) {
      const atual = campos.cor.value;
      for (const o of campos.cor.options) if (o.value) o.disabled = !cores.has(o.value) && o.value !== atual;
      campos.cor.dispatchEvent(new Event("opcoes"));
    }
    // Ano: com tema/designer/cor/coleção, só os anos que têm selos assim (consulta o índice do Arquivo)
    if (!anoSel) return;
    const atualAno = anoSel.value;
    const poeAnos = (anos) => {
      anoSel.innerHTML = anos.map((a) => `<option value="${a}">${a}</option>`).join("");
      anoSel.value = atualAno;
      anoSel.dispatchEvent(new Event("opcoes"));
    };
    if (!filtro.tema && !filtro.des && !filtro.cor && !filtro.meus) return poeAnos(anosOriginais);
    pedeIndice().then(() => {
      const anos = new Set([+atualAno]);
      for (const s of indice) {
        if (filtro.meus && !s.meu) continue;
        if (filtro.tema && !s.temas.includes(filtro.tema)) continue;
        if (filtro.des && !s.des.includes(filtro.des)) continue;
        if (filtro.cor && (!s.meu || s.cor !== filtro.cor)) continue;
        anos.add(s.ano);
      }
      poeAnos(anosOriginais.filter((a) => anos.has(+a)));
    }).catch(() => poeAnos(anosOriginais));
  }

  function aplica() {
    // cor só existe nos selos da coleção: com uma cor escolhida, o toggle Coleção fica ligado
    if (campos.cor && campos.cor.value && soColecao) soColecao.setAttribute("aria-checked", "true");
    const cor = campos.cor ? campos.cor.value : "";
    const tema = campos.tema.value, des = campos.designer.value;   // nomes exatos (escolhidos na lista)
    const meus = colecaoLigada();
    const passa = (it, exceto) => (!meus || it.meu)
      && (exceto === "tema" || !tema || it.temasO.includes(tema))
      && (exceto === "designer" || !des || it.desO.includes(des))
      && (exceto === "cor" || !cor || it.cor === cor);   // data-cor só vem preenchido nos selos da coleção
    let n = 0;
    for (const it of itens) {
      const ok = passa(it);
      it.li.hidden = !ok;
      if (ok) n++;
    }
    atualizaOpcoes(passa, { tema, des, cor, meus });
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
  for (const k of ["ordem", "cor", "tema", "designer"]) if (campos[k]) campos[k].addEventListener("change", aplica);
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
