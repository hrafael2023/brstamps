// brstamps — /admin/faltam/ (Faltantes): os selos que ainda faltam no acervo, filtrados por anos
// (seleção múltipla) e por emissão.
// Usa o índice público do arquivo (arquivo/indice.json). Fica atrás do login do admin (admin-cofre.js).
(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = document.body.dataset.base || "";
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (n) => n.toLocaleString("pt-BR");
  const CHAVE = "brstamps-faltam-anos";

  let faltam = [];                 // selos sem foto no acervo
  const anos = new Set();          // anos selecionados (vazio = todos)
  let ultimo = null;               // último ano clicado (para Shift+clique = intervalo)

  // linha do índice: [slug, ano, data, titulo, rhm, tipo, temas, des, chave da imagem, w, h, larguras, mm0, mm1, meu, cor, impr, formato, variante, avulso, faixa, destacado]
  async function carrega() {
    const ix = await (await fetch(BASE + "/arquivo/indice.json", { cache: "no-store" })).json();
    faltam = ix.selos.filter((l) => !l[14]).map((l) => ({
      slug: l[0], ano: l[1], data: l[2] || `${l[1]}-99`, titulo: l[3], rhm: l[4], tipo: l[5], img: `${ix.img}${l[8]}${l[11].length ? "." + l[11][0] : ""}.webp`,
      variante: !!l[18], avulso: !!l[19], destacado: !!l[21],
    }));
  }

  const opcoes = () => ({ variantes: $("f-variantes").checked, avulsos: $("f-avulsos").checked, destacados: $("f-destacados").checked, emissao: $("f-emissao").value });
  const entra = (s, o) => (o.variantes || !s.variante) && (o.avulsos || !s.avulso) && (o.destacados || !s.destacado)
    && (o.emissao === "" || s.tipo === +o.emissao);

  function desenhaAnos() {
    const o = opcoes(), por = new Map();
    faltam.forEach((s) => { if (entra(s, o)) por.set(s.ano, (por.get(s.ano) || 0) + 1); });
    const todos = [];
    for (let a = 1900; a <= 2000; a++) todos.push(a);
    const decadas = [...new Set(todos.map((a) => Math.floor(a / 10) * 10))];
    $("anos").innerHTML = decadas.map((d) => `
      <div class="decada">
        <button type="button" class="dec" data-dec="${d}">${d}s</button>
        <div class="anos-dec">${todos.filter((a) => Math.floor(a / 10) * 10 === d).map((a) => {
          const n = por.get(a) || 0;
          return `<button type="button" class="ano${anos.has(a) ? " on" : ""}" data-ano="${a}" ${n ? "" : "disabled"} title="${n ? n + (n === 1 ? " faltante" : " faltantes") : "nenhum faltando"}"><b>${String(a).slice(2)}</b><small>${n || "✓"}</small></button>`;
        }).join("")}</div>
      </div>`).join("");
  }

  function desenha() {
    const o = opcoes();
    const lista = faltam.filter((s) => entra(s, o) && (!anos.size || anos.has(s.ano)))
      .sort((a, b) => a.data.localeCompare(b.data) || (a.rhm || "").localeCompare(b.rhm || "", "pt", { numeric: true }));
    const sel = [...anos].sort((a, b) => a - b);
    $("resumo").textContent = `${fmt(lista.length)} ${lista.length === 1 ? "selo faltante" : "selos faltantes"}` +
      (sel.length ? ` em ${faixas(sel)}` : " (todos os anos)");
    let html = "", anoAtual = null;
    for (const s of lista) {
      if (s.ano !== anoAtual) {
        if (anoAtual !== null) html += "</ul>";
        anoAtual = s.ano;
        const n = lista.filter((x) => x.ano === anoAtual).length;
        html += `<h2 class="ano-tit">${anoAtual} <span>${n} ${n === 1 ? "faltante" : "faltantes"}</span></h2><ul class="grade">`;
      }
      html += `<li><a class="cartao falta" href="${BASE}/ano/${s.ano}/#${encodeURIComponent(s.slug)}" target="_blank" rel="noopener">
        <span class="img"><img src="${esc(s.img)}" alt="" loading="lazy"></span>
        <span class="info"><span class="meta"><span>${s.rhm ? "RHM " + esc(s.rhm) : "—"}</span><span>${s.ano}</span></span>
        <span class="tit">${esc(s.titulo)}</span></span></a></li>`;
    }
    if (anoAtual !== null) html += "</ul>";
    $("lista").innerHTML = html || `<p class="vazio">Nenhum selo faltando nesse período.</p>`;
    const codigos = lista.map((s) => s.rhm).filter(Boolean);
    $("b-copiar").disabled = !codigos.length;
    $("b-copiar").onclick = async () => {
      const txt = codigos.join(", ");   // só os códigos RHM: C-120, C-132, C-870
      try { await navigator.clipboard.writeText(txt); $("st-copiar").textContent = `${fmt(codigos.length)} códigos RHM copiados.`; }
      catch (e) { $("st-copiar").textContent = "Não deu para copiar neste navegador."; }
    };
    try { localStorage.setItem(CHAVE, JSON.stringify(sel)); } catch (e) {}
  }
  // 1950, 1951, 1952, 1955 -> "1950–1952 e 1955"
  function faixas(sel) {
    const partes = [];
    for (let i = 0; i < sel.length; i++) {
      let j = i;
      while (j + 1 < sel.length && sel[j + 1] === sel[j] + 1) j++;
      partes.push(i === j ? String(sel[i]) : `${sel[i]}–${sel[j]}`);
      i = j;
    }
    return partes.length > 1 ? partes.slice(0, -1).join(", ") + " e " + partes.at(-1) : partes[0];
  }

  function liga() {
    $("anos").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b || b.disabled) return;
      if (b.dataset.dec) {
        const d = +b.dataset.dec, dec = [];
        b.parentElement.querySelectorAll(".ano:not([disabled])").forEach((x) => dec.push(+x.dataset.ano));
        const tudo = dec.every((a) => anos.has(a));
        dec.forEach((a) => (tudo ? anos.delete(a) : anos.add(a)));
        ultimo = null;
      } else {
        const a = +b.dataset.ano;
        if (e.shiftKey && ultimo !== null) {   // Shift+clique: marca o intervalo inteiro
          const [de, ate] = a < ultimo ? [a, ultimo] : [ultimo, a];
          $("anos").querySelectorAll(".ano:not([disabled])").forEach((x) => { const v = +x.dataset.ano; if (v >= de && v <= ate) anos.add(v); });
        } else {
          anos.has(a) ? anos.delete(a) : anos.add(a);
        }
        ultimo = a;
      }
      desenhaAnos(); desenha();
    });
    $("b-de-ate").onclick = () => {
      const de = +$("f-de").value, ate = +$("f-ate").value || de;
      if (!de) return;
      const [x, y] = de <= ate ? [de, ate] : [ate, de];
      anos.clear();
      for (let a = x; a <= y; a++) anos.add(a);
      desenhaAnos(); desenha();
    };
    [$("f-de"), $("f-ate")].forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") $("b-de-ate").click(); }));
    $("b-limpar").onclick = () => { anos.clear(); ultimo = null; desenhaAnos(); desenha(); };
    ["f-variantes", "f-avulsos", "f-destacados", "f-emissao"].forEach((i) => $(i).addEventListener("change", () => { desenhaAnos(); desenha(); }));
  }

  let iniciado = false;
  async function inicia() {
    if (iniciado) return;   // depois de "Sair" e entrar de novo, a página já está montada
    iniciado = true;
    $("resumo").textContent = "Carregando…";
    try {
      await carrega();
      try { JSON.parse(localStorage.getItem(CHAVE) || "[]").forEach((a) => anos.add(a)); } catch (e) {}
      liga(); desenhaAnos(); desenha();
    } catch (e) { $("resumo").textContent = "Não foi possível carregar o arquivo."; }
  }

  window.brstampsCofre.pronto(() => inicia());
})();
