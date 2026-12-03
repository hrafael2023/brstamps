// brstamps — /admin/cores/: corrige à mão a cor predominante dos selos da coleção.
// Grava data/cores-manuais.json ({slug: cor}) na main pela API do GitHub; o build aplica
// essas cores por cima da análise automática e o site se atualiza em cerca de 1 minuto.
// O token é o mesmo do /admin (localStorage deste navegador).
(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = document.body.dataset.base || "";
  const REPO = document.body.dataset.repo;
  const CHAVE_TOKEN = "brstamps-admin-token";
  const ARQ = "data/cores-manuais.json";
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const norm = (t) => String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const HEX = {};
  document.querySelectorAll(".cor-opcao").forEach((b) => { HEX[b.dataset.cor] = b.querySelector(".bola").style.background; });

  let token = "";
  try { token = localStorage.getItem(CHAVE_TOKEN) || ""; } catch (e) {}

  async function gh(caminho, { metodo = "GET", corpo } = {}) {
    const r = await fetch("https://api.github.com" + caminho, {
      method: metodo,
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        ...(corpo ? { "Content-Type": "application/json" } : {}),
      },
      body: corpo ? JSON.stringify(corpo) : undefined,
      cache: "no-store",
    });
    if (r.status === 404) return { naoExiste: true };
    if (r.status === 401) throw new Error("Token inválido ou expirado. Clique em “Trocar token”.");
    if (r.status === 403) throw new Error("O token não tem a permissão <b>Contents: Read and write</b>.");
    if (r.status === 409) throw new Error("conflito");
    if (!r.ok) throw new Error(`GitHub respondeu ${r.status}.`);
    return r.json();
  }
  const deB64 = (b) => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
  const b64 = (texto) => { const b = new TextEncoder().encode(texto); let s = ""; b.forEach((x) => (s += String.fromCharCode(x))); return btoa(s); };

  function mostraConfig() { $("config").hidden = false; $("app").hidden = true; }
  $("cfg-salvar").onclick = async () => {
    token = $("cfg-token").value.trim();
    if (!token) return;
    $("cfg-status").textContent = "Verificando…";
    try {
      const r = await gh(`/repos/${REPO}`);
      if (r.naoExiste) throw new Error("O token não enxerga o repositório " + REPO + ".");
      try { localStorage.setItem(CHAVE_TOKEN, token); } catch (e) {}
      $("cfg-token").value = "";
      inicia();
    } catch (e) { $("cfg-status").innerHTML = e.message; }
  };
  $("trocar-token").onclick = () => { try { localStorage.removeItem(CHAVE_TOKEN); } catch (e) {} token = ""; mostraConfig(); };

  // ---------- dados
  let selos = [];                 // só os da coleção
  let manuais = {};               // slug -> cor (o que está gravado no repositório)
  let aviso = "";                 // última cor salva (fica ao lado da contagem)
  const status = (txt, tipo) => { $("cc-status").innerHTML = txt || ""; $("cc-status").className = "status cc-status" + (tipo ? " " + tipo : ""); };

  async function leManuais() {
    const r = await gh(`/repos/${REPO}/contents/${ARQ}?ref=main`);
    return r.naoExiste ? { dados: {}, sha: null } : { dados: JSON.parse(deB64(r.content)), sha: r.sha };
  }

  async function inicia() {
    $("config").hidden = true; $("app").hidden = false;
    status("Carregando…");
    try {
      const [ix, m, extra] = await Promise.all([
        fetch(BASE + "/arquivo/indice.json", { cache: "no-store" }).then((r) => r.json()),
        leManuais(),
        fetch(BASE + "/admin/cores/dados.json", { cache: "no-store" }).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
      ]);
      manuais = m.dados;
      selos = ix.selos.filter((x) => x[14]).map(([slug, ano, data, titulo, rhm, , , , img, , , , , , , cor]) =>
        ({ slug, ano, data: data || `${ano}-99`, titulo, rhm, img, cor: manuais[slug] || cor || "" }))
        .sort((a, b) => a.data.localeCompare(b.data) || a.rhm.localeCompare(b.rhm, "pt", { numeric: true }));
      selos.forEach((s) => {
        s.texto = norm([s.titulo, s.rhm, s.rhm.replace(/-/g, ""), s.ano].join(" "));
        const [adicionado, px] = extra[s.slug] || [0, null];
        s.adicionado = adicionado; s.px = px;
      });
      status("");
      desenha();
    } catch (e) { status(e.message, "erro"); if (/Token/.test(e.message)) mostraConfig(); }
  }

  // ---------- grade
  function cartao(s) {
    return `<li data-slug="${esc(s.slug)}">
      <div class="cartao tem">
        <span class="img"><img src="${s.img}" alt="" loading="lazy"></span>
        <span class="info"><span class="meta"><span>${s.rhm ? "RHM " + esc(s.rhm) : "—"}</span><span>${s.ano}</span></span>
        <span class="cor-linha"><span class="bola" style="background:${HEX[s.cor] || "transparent"}"></span>${esc(s.cor || "sem cor")}${manuais[s.slug] ? ' <em title="Escolhida à mão">· manual</em>' : ""}
          ${nota(s) === null ? "" : `<span class="match ${nivel(nota(s))}" title="Color match: quanto da tinta do selo cai nesta cor">${nota(s)}%</span>`}
          <button class="btn claro editar" data-acao="editar">Editar</button></span></span>
      </div>
    </li>`;
  }
  // color match: % da tinta do selo (sem o papel) que cai na cor escolhida; Branco: % da foto toda
  const nota = (s) => (s.px && s.cor ? s.px[s.cor] || 0 : null);
  const nivel = (n) => (n >= 50 ? "alto" : n >= 25 ? "medio" : "baixo");
  const ORDENS = {
    recentes: (a, b) => b.adicionado - a.adicionado || a.rhm.localeCompare(b.rhm, "pt", { numeric: true }),
    rhm: (a, b) => (!a.rhm - !b.rhm) || a.rhm.localeCompare(b.rhm, "pt", { numeric: true }),   // A, B, C…; sem RHM no fim
    melhor: (a, b) => (nota(b) ?? -1) - (nota(a) ?? -1),
    pior: (a, b) => (nota(a) ?? 101) - (nota(b) ?? 101),
  };
  function desenha() {
    const termos = norm($("cc-busca").value).split(/\s+/).filter(Boolean);
    const cor = $("cc-cor").value;
    const lista = selos.filter((s) => (!cor || s.cor === cor) && termos.every((t) => s.texto.includes(t)))
      .sort(ORDENS[$("cc-ordem").value] || ORDENS.recentes);
    $("grade").innerHTML = lista.map(cartao).join("");
    const n = `${lista.length} ${lista.length === 1 ? "selo" : "selos"} da coleção`;
    status(aviso ? `${n} · ${aviso}` : n, aviso ? "ok" : "");
  }
  $("cc-busca").addEventListener("input", desenha);
  $("cc-cor").addEventListener("change", desenha);
  $("cc-ordem").addEventListener("change", desenha);

  // ---------- editor
  const editor = $("editor");
  let atual = null;
  $("grade").addEventListener("click", (e) => {
    if (!e.target.closest("[data-acao=editar]")) return;
    atual = selos.find((s) => s.slug === e.target.closest("li").dataset.slug);
    $("ed-titulo").textContent = atual.titulo;
    $("ed-meta").textContent = [atual.rhm && "RHM " + atual.rhm, atual.ano].filter(Boolean).join(" · ");
    $("ed-img").src = atual.img;
    $("ed-status").textContent = ""; $("ed-status").className = "status";
    document.querySelectorAll(".cor-opcao").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.cor === atual.cor)); b.disabled = false;
      b.querySelector(".pct").textContent = atual.px ? (atual.px[b.dataset.cor] || 0) + "%" : "";
    });
    editor.showModal();
  });
  $("ed-fechar").onclick = () => editor.close();
  editor.addEventListener("click", (e) => { if (e.target === editor) editor.close(); });

  // grava uma cor (relê o arquivo antes de cada gravação; tenta de novo se outro commit passar na frente)
  let fila = Promise.resolve();
  async function grava(slug, cor) {
    for (let tentativa = 0; tentativa < 3; tentativa++) {
      const { dados, sha } = await leManuais();
      dados[slug] = cor;
      const ordenado = Object.fromEntries(Object.keys(dados).sort((a, b) => a.localeCompare(b, "pt", { numeric: true })).map((k) => [k, dados[k]]));
      try {
        await gh(`/repos/${REPO}/contents/${ARQ}`, { metodo: "PUT", corpo: {
          message: `Cor: ${slug.toUpperCase()} → ${cor}`, content: b64(JSON.stringify(ordenado, null, 2) + "\n"), branch: "main", ...(sha ? { sha } : {}),
        } });
        return ordenado;
      } catch (e) { if (e.message !== "conflito" || tentativa === 2) throw e; }
    }
  }
  document.querySelectorAll(".cor-opcao").forEach((b) => b.addEventListener("click", () => {
    const s = atual, cor = b.dataset.cor;
    if (!s) return;
    if (cor === s.cor && manuais[s.slug] === cor) { editor.close(); return; }
    document.querySelectorAll(".cor-opcao").forEach((x) => { x.disabled = true; x.setAttribute("aria-pressed", String(x === b)); });
    $("ed-status").textContent = "Salvando…"; $("ed-status").className = "status";
    fila = fila.then(() => grava(s.slug, cor)).then((novo) => {
      manuais = novo; s.cor = cor;
      editor.close();
      aviso = `${esc(s.rhm || s.titulo)} agora é <b>${esc(cor)}</b>. O site se atualiza em cerca de 1 minuto.`;
      desenha();
    }).catch((e) => {
      $("ed-status").innerHTML = e.message; $("ed-status").className = "status erro";
      document.querySelectorAll(".cor-opcao").forEach((x) => { x.disabled = false; x.setAttribute("aria-pressed", String(x.dataset.cor === s.cor)); });
    });
  }));

  token ? inicia() : mostraConfig();
})();
