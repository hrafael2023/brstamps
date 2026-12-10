// brstamps — /admin: cria coleções com IA via GitHub Actions. Sem dependências.
// Login: admin-cofre.js (token do GitHub criptografado com a senha, neste navegador).
(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = document.body.dataset.base || "";
  const REPO = document.body.dataset.repo;
  const WORKFLOW = "colecao-ia.yml";
  const RAMO_RESULTADOS = "admin-resultados";
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const norm = (t) => String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const compacto = (t) => norm(t).replace(/[^a-z0-9]/g, "");
  const slugify = (t) => norm(t).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  const hoje = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
  const espera = (ms) => new Promise((r) => setTimeout(r, ms));

  let token = "";   // vem do login (admin-cofre.js)

  // ---------- GitHub
  async function gh(caminho, { metodo = "GET", corpo, bruto = false } = {}) {
    const r = await fetch("https://api.github.com" + caminho, {
      method: metodo,
      headers: {
        Authorization: "Bearer " + token,
        Accept: bruto ? "application/vnd.github.raw+json" : "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        ...(corpo ? { "Content-Type": "application/json" } : {}),
      },
      body: corpo ? JSON.stringify(corpo) : undefined,
      cache: "no-store",
    });
    if (r.status === 204) return null;
    if (r.status === 404) return { naoExiste: true };
    if (r.status === 401) throw new Error("Token inválido ou expirado. ");
    if (r.status === 403) {
      const qual = caminho.includes("/actions/") ? "Actions" : "Contents";
      throw new Error(`O token não tem a permissão <b>${qual}: Read and write</b>. No GitHub, edite o token (Settings → Developer settings → Fine-grained tokens) e adicione essa permissão; o token continua o mesmo.`);
    }
    if (!r.ok) throw new Error(`GitHub respondeu ${r.status}.`);
    return bruto ? r.text() : r.json();
  }
  const b64 = (texto) => { const b = new TextEncoder().encode(texto); let s = ""; b.forEach((x) => (s += String.fromCharCode(x))); return btoa(s); };

  // ---------- tela de configuração
  const mostraConfig = () => window.brstampsCofre.novoToken("O token do GitHub não funciona mais. Cole um token novo e crie a senha de novo.");

  // ---------- estado
  const SELOS = new Map();          // slug -> selo (do índice público do arquivo)
  const POR_RHM = new Map();        // rhm compacto -> slug
  let resultados = [], selecionados = new Set(), capa = null, aba = "res", slugManual = false;
  let urlEn = "";   // endereço em inglês da coleção aberta (campo url: do .md em inglês)

  async function carregaIndice() {
    const ix = await (await fetch(BASE + "/arquivo/indice.json")).json();
    for (const [slug, ano, data, titulo, rhm, tipo, temas, des, chave, , , larg, , , meu] of ix.selos) {
      const img = `${ix.img}${chave}${larg.length ? "." + larg[0] : ""}.webp`;
      const s = { slug, ano, data: data || `${ano}-99`, titulo, rhm, tipo, img, meu,
        temas: temas.map((i) => ix.temas[i]), desenhistas: des.map((i) => ix.desenhistas[i]) };
      s.texto = norm([titulo, rhm, ano, s.temas.join(" "), s.desenhistas.join(" ")].join(" "));
      SELOS.set(slug, s);
      if (rhm) POR_RHM.set(compacto(rhm), slug);
    }
  }

  async function carregaColecoes() {
    const lista = await gh(`/repos/${REPO}/contents/conteudo/colecoes?ref=main`);
    const sel = $("escolha");
    sel.length = 1;
    if (Array.isArray(lista)) lista.filter((f) => f.name.endsWith(".md")).forEach((f) => {
      const nome = f.name.replace(/\.md$/, "");
      sel.insertAdjacentHTML("beforeend", `<option value="${esc(nome)}">${esc(nome)}</option>`);
    });
  }

  async function inicia() {
    $("config").hidden = true; $("app").hidden = false;
    $("c-data").value = hoje();
    try {
      await Promise.all([SELOS.size ? null : carregaIndice(), carregaColecoes()]);
      desenha();
    } catch (e) { status($("st-ia"), e.message, "erro"); if (/Token/.test(e.message)) mostraConfig(); }
  }

  // ---------- grade
  const ordenar = (slugs) => [...slugs].filter((s) => SELOS.has(s)).sort((a, b) => {
    const x = SELOS.get(a), y = SELOS.get(b);
    return x.data.localeCompare(y.data) || x.rhm.localeCompare(y.rhm, "pt", { numeric: true });
  });
  function status(el, txt, tipo) { el.innerHTML = txt || ""; el.className = "status" + (tipo ? " " + tipo : ""); }
  function desenha() {
    const lista = aba === "res" ? resultados.filter((s) => SELOS.has(s)) : ordenar(selecionados);
    $("n-res").textContent = resultados.length;
    $("n-sel").textContent = selecionados.size;
    $("aba-res").setAttribute("aria-selected", aba === "res");
    $("aba-sel").setAttribute("aria-selected", aba === "sel");
    $("vazio").hidden = lista.length > 0;
    $("vazio").innerHTML = aba === "sel" ? "Nenhum selo selecionado ainda."
      : "Descreva a coleção e clique em <b>Gerar com IA</b>, ou procure selos em <b>Buscar no arquivo</b>. Clique num selo para marcar ou desmarcar; a ★ define a capa.";
    $("grade").innerHTML = lista.map((slug) => {
      const s = SELOS.get(slug), sel = selecionados.has(slug);
      return `<li class="${sel ? "sel" : ""}" data-slug="${esc(slug)}">
        <button class="cartao ${s.meu ? "tem" : "falta"}" data-acao="marcar">
          <span class="img"><img src="${s.img}" alt="" loading="lazy"></span>
          <span class="info"><span class="meta"><span>${s.rhm ? "RHM " + esc(s.rhm) : "—"}</span><span>${s.ano}</span></span>
          <span class="tit">${esc(s.titulo)}</span></span>
        </button>
        <span class="marca">${sel ? "✓" : ""}</span>
        <button class="estrela ${capa === slug ? "ativa" : ""}" data-acao="capa" title="Usar como capa">★</button>
      </li>`;
    }).join("");
  }
  function mostraCapa() { const s = capa && SELOS.get(capa); $("c-capa").value = s ? `${s.rhm} · ${s.titulo}` : ""; }
  $("grade").addEventListener("click", (e) => {
    const li = e.target.closest("li"); if (!li) return;
    const slug = li.dataset.slug, acao = e.target.closest("[data-acao]")?.dataset.acao;
    if (acao === "capa") { capa = capa === slug ? null : slug; if (capa) selecionados.add(slug); }
    else if (acao === "marcar") { selecionados.has(slug) ? selecionados.delete(slug) : selecionados.add(slug); if (!selecionados.has(capa)) capa = null; }
    mostraCapa(); desenha();
  });
  $("aba-res").onclick = () => { aba = "res"; desenha(); };
  $("aba-sel").onclick = () => { aba = "sel"; desenha(); };
  $("b-todos").onclick = () => { (aba === "res" ? resultados : [...selecionados]).forEach((s) => selecionados.add(s)); desenha(); };
  $("b-nenhum").onclick = () => { (aba === "res" ? resultados : [...selecionados]).forEach((s) => selecionados.delete(s)); if (!selecionados.has(capa)) capa = null; mostraCapa(); desenha(); };

  // ---------- gerar com IA (GitHub Action)
  function chipsFiltros(f) {
    const c = [];
    if (f.ano_de || f.ano_ate) c.push(`${f.ano_de || "…"}–${f.ano_ate || "…"}`);
    if (f.emissao !== "todas") c.push({ comemorativo: "Comemorativo", aereo: "Aéreo", semipostal: "Semipostal", taxa: "Taxa postal" }[f.emissao] || f.emissao);
    f.temas.forEach((t) => c.push("tema: " + t));
    f.palavras.forEach((p) => c.push("“" + p + "”"));
    f.desenhistas.forEach((p) => c.push("designer: " + p));
    f.impressao.forEach((p) => c.push("impressão: " + p));
    f.cores.forEach((p) => c.push("cor: " + p));
    (f.cor_predominante || []).forEach((p) => c.push("cor predominante: " + p));
    if (f.formato !== "todos") c.push(f.formato === "so_blocos" ? "só blocos" : "sem blocos");
    if (f.colecao !== "todos") c.push(f.colecao === "tenho" ? "só os do acervo" : "só os que faltam no acervo");
    if (f.quantidade) c.push("até " + f.quantidade);
    return c.map((x) => `<span class="chip">${esc(x)}</span>`).join("");
  }

  async function acompanha(ref, inicio, rotulo) {
    let tentativa = 0;
    while (Date.now() - inicio < 6 * 60 * 1000) {
      await espera(tentativa < 5 ? 5000 : 4000);
      tentativa++;
      const r = await gh(`/repos/${REPO}/contents/resultados/${ref}.json?ref=${RAMO_RESULTADOS}`, { bruto: true });
      if (r && !r.naoExiste) return JSON.parse(r);
      // a cada ~20 s, confere se o Action falhou antes de gravar o resultado
      if (tentativa % 5 === 0) {
        const runs = await gh(`/repos/${REPO}/actions/workflows/${WORKFLOW}/runs?event=workflow_dispatch&per_page=15`);
        const run = runs.workflow_runs?.find((x) => (x.display_title || x.name || "").includes(ref));
        if (run) {
          rotulo.textContent = run.status === "queued" ? "Na fila…" : "Gerando…";
          if (run.status === "completed" && run.conclusion !== "success") {
            throw new Error(`O Action falhou (${run.conclusion}). <a href="${run.html_url}" target="_blank" rel="noopener">Ver detalhes</a>`);
          }
        }
      }
    }
    throw new Error("Demorou demais. Confira a aba Actions do repositório.");
  }
  const novoRef = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
  async function disparaIA(inputs, rotulo) {
    await gh(`/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, { metodo: "POST", corpo: { ref: "main", inputs } });
    rotulo.textContent = "Gerando…";
    const r = await acompanha(inputs.ref, Date.now(), rotulo);
    if (r.status !== "ok") throw new Error(esc(r.motivo || "Falhou."));
    return r;
  }

  $("b-ia").onclick = async () => {
    const pedido = $("pedido").value.trim();
    if (!pedido) return status($("st-ia"), "Descreva a coleção primeiro.", "erro");
    const botao = $("b-ia");
    botao.disabled = true; botao.classList.add("girando"); $("b-ia-txt").textContent = "Enviando…";
    status($("st-ia"), ""); $("criterios").innerHTML = "";
    try {
      const r = await disparaIA({ pedido, ref: novoRef(), modo: "filtros" }, $("b-ia-txt"));
      $("criterios").innerHTML = chipsFiltros(r.filtros);
      resultados = r.slugs.filter((s) => SELOS.has(s));
      selecionados = new Set(resultados); capa = null; mostraCapa();
      if (!$("c-titulo").value || confirm("Substituir título e descrição pelos sugeridos pela IA?")) {
        $("c-titulo").value = r.titulo; $("c-descricao").value = r.descricao;
        if (!slugManual) $("c-slug").value = slugify(r.titulo);
      }
      status($("st-ia"), `${r.total} selos encontrados.${r.aviso ? "\n" + esc(r.aviso) : ""}`, r.total ? "ok" : "erro");
      aba = "res"; desenha();
    } catch (e) { status($("st-ia"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando"); $("b-ia-txt").textContent = "Gerar com IA";
  };

  // ---------- refazer a busca de uma coleção existente a partir do pedido (mantém seleção e textos)
  $("b-refazer").onclick = async () => {
    const pedido = $("pedido").value.trim();
    if (!pedido) return status($("st-ia"), "Esta coleção não tem o pedido original salvo. Escreva o pedido acima e clique em <b>Refazer busca</b>.", "erro");
    const botao = $("b-refazer");
    botao.disabled = true; botao.classList.add("girando"); $("b-refazer-txt").textContent = "Enviando…";
    status($("st-ia"), ""); $("criterios").innerHTML = "";
    try {
      const r = await disparaIA({ pedido, ref: novoRef(), modo: "filtros" }, $("b-refazer-txt"));
      $("criterios").innerHTML = chipsFiltros(r.filtros);
      resultados = ordenar(r.slugs.filter((s) => SELOS.has(s)));
      const novos = resultados.filter((s) => !selecionados.has(s));
      resultados = [...novos, ...resultados.filter((s) => selecionados.has(s))];
      status($("st-ia"), `${resultados.length} selos encontrados: ${resultados.length - novos.length} já estão na coleção e ${novos.length} ${novos.length === 1 ? "é novo" : "são novos"} (aparecem primeiro, desmarcados). Marque os que quiser incluir e publique.${r.aviso ? "\n" + esc(r.aviso) : ""}`, "ok");
      aba = "res"; desenha();
    } catch (e) { status($("st-ia"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando"); $("b-refazer-txt").textContent = "Refazer busca";
  };

  // ---------- sugerir textos com IA (título, descrição e texto de abertura)
  $("b-textos").onclick = async () => {
    const slugs = ordenar(selecionados).slice(0, 200);
    if (!slugs.length) return status($("st-textos"), "Selecione alguns selos antes de pedir os textos.", "erro");
    const botao = $("b-textos");
    botao.disabled = true; botao.classList.add("girando"); $("b-textos-txt").textContent = "Enviando…";
    status($("st-textos"), "");
    try {
      const r = await disparaIA({ pedido: $("pedido").value.trim().slice(0, 500), ref: novoRef(), modo: "textos", selos: slugs.join(",") }, $("b-textos-txt"));
      // preenche sempre (é um pedido explícito) e guarda o que havia para "Desfazer"
      const campos = ["c-titulo", "c-descricao", "c-texto", "c-slug", "c-titulo-en", "c-descricao-en", "c-texto-en"];
      const antes = campos.map((i) => $(i).value);
      $("c-titulo").value = r.titulo || ""; $("c-descricao").value = r.descricao || ""; $("c-texto").value = r.texto || "";
      $("c-titulo-en").value = r.titulo_en || ""; $("c-descricao-en").value = r.descricao_en || ""; $("c-texto-en").value = r.texto_en || "";
      if (!slugManual) $("c-slug").value = slugify(r.titulo || "");
      const aviso = selecionados.size > 200 ? "Textos sugeridos a partir dos 200 primeiros selos." : "Título, descrição e texto preenchidos, em português e em inglês. Revise antes de publicar.";
      status($("st-textos"), aviso + (antes.some(Boolean) ? ' <a href="#" id="desfazer-textos">Desfazer</a>' : ""), "ok");
      const d = $("desfazer-textos");
      if (d) d.onclick = (e) => { e.preventDefault(); campos.forEach((i, k) => ($(i).value = antes[k])); status($("st-textos"), "Textos anteriores restaurados."); };
    } catch (e) { status($("st-textos"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando"); $("b-textos-txt").textContent = "Sugerir textos com IA";
  };

  // ---------- traduzir para o inglês (também roda sozinho ao publicar, se o inglês estiver vazio)
  async function traduz(rotulo) {
    const textos = { titulo: $("c-titulo").value.trim(), descricao: $("c-descricao").value.trim(), texto: $("c-texto").value.trim() };
    const r = await disparaIA({ ref: novoRef(), modo: "traduzir", textos: JSON.stringify(textos) }, rotulo);
    $("c-titulo-en").value = r.titulo_en || ""; $("c-descricao-en").value = r.descricao_en || ""; $("c-texto-en").value = r.texto_en || "";
  }
  $("b-traduzir").onclick = async () => {
    if (!$("c-titulo").value.trim()) return status($("st-traduzir"), "Escreva o título em português primeiro.", "erro");
    if ($("c-titulo-en").value.trim() && !confirm("Substituir os textos em inglês pela tradução?")) return;
    const botao = $("b-traduzir");
    botao.disabled = true; botao.classList.add("girando"); $("b-traduzir-txt").textContent = "Enviando…";
    status($("st-traduzir"), "");
    try { await traduz($("b-traduzir-txt")); status($("st-traduzir"), "Traduzido. Revise antes de publicar.", "ok"); }
    catch (e) { status($("st-traduzir"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando"); $("b-traduzir-txt").textContent = "Traduzir para inglês";
  };

  // ---------- busca manual no arquivo (sem IA)
  $("b-buscar").onclick = () => {
    const termos = norm($("busca").value).split(/\s+/).filter(Boolean);
    const de = +$("f-de").value || 0, ate = +$("f-ate").value || 0;
    if (!termos.length && !de && !ate) return;
    const inteiro = compacto($("busca").value);
    const exato = inteiro && /\d/.test(inteiro) && POR_RHM.get(inteiro);
    resultados = exato ? [exato] : [...SELOS.values()].filter((s) =>
      (!de || s.ano >= de) && (!ate || s.ano <= ate) && termos.every((t) => s.texto.includes(t))).map((s) => s.slug);
    resultados = ordenar(resultados);
    status($("st-ia"), `${resultados.length} selos na busca. Clique para marcar.`);
    aba = "res"; desenha();
  };
  $("busca").addEventListener("keydown", (e) => { if (e.key === "Enter") $("b-buscar").click(); });

  // ---------- coleção existente
  function leMd(texto) {
    const m = texto.match(/^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$/);
    const meta = {}; let chave = null;
    for (const linha of (m ? m[1] : "").split("\n")) {
      const item = linha.match(/^\s*-\s+(.*)$/);
      if (item && chave) { if (!Array.isArray(meta[chave])) meta[chave] = meta[chave] ? [meta[chave]] : []; meta[chave].push(item[1].trim()); }
      else if (linha.includes(":")) { const i = linha.indexOf(":"); chave = linha.slice(0, i).trim().toLowerCase(); meta[chave] = linha.slice(i + 1).trim(); }
    }
    let rhms = meta.selos || [];
    if (typeof rhms === "string") rhms = rhms.split(/[,\s]+/).filter(Boolean);
    return { meta, rhms, corpo: m ? m[2].trim() : texto };
  }
  $("escolha").onchange = async () => {
    const nome = $("escolha").value;
    selecionados = new Set(); resultados = []; capa = null; slugManual = false; urlEn = "";
    ["c-titulo", "c-slug", "c-descricao", "c-texto", "c-capa", "pedido", "c-titulo-en", "c-descricao-en", "c-texto-en"].forEach((i) => ($(i).value = ""));
    status($("st-traduzir"), "");
    $("c-data").value = hoje(); $("criterios").innerHTML = ""; status($("st-ia"), "");
    if (nome) {
      try {
        const md = await gh(`/repos/${REPO}/contents/conteudo/colecoes/${encodeURIComponent(nome)}.md?ref=main`, { bruto: true });
        const { meta, rhms, corpo } = leMd(md);
        const slugs = rhms.map((r) => POR_RHM.get(compacto(r))).filter(Boolean);
        selecionados = new Set(slugs); resultados = slugs;
        $("c-titulo").value = meta.titulo || ""; $("c-slug").value = nome; slugManual = true;
        $("c-descricao").value = meta.descricao || ""; $("c-texto").value = corpo; $("c-data").value = meta.data || hoje();
        $("pedido").value = meta.pedido || "";
        capa = meta.capa ? POR_RHM.get(compacto(meta.capa)) || null : null; mostraCapa();
        const en = await gh(`/repos/${REPO}/contents/conteudo/en/colecoes/${encodeURIComponent(nome)}.md?ref=main`, { bruto: true });
        if (typeof en === "string") {
          const e = leMd(en);
          $("c-titulo-en").value = e.meta.titulo || ""; $("c-descricao-en").value = e.meta.descricao || ""; $("c-texto-en").value = e.corpo;
          urlEn = e.meta.url || "";
        } else status($("st-traduzir"), "Esta coleção ainda não tem versão em inglês. Ela será traduzida ao publicar.");
      } catch (e) { status($("st-ia"), e.message, "erro"); }
    }
    $("b-deletar").hidden = !nome; $("b-refazer").hidden = !nome;
    aba = nome ? "sel" : "res"; desenha();
  };
  $("c-titulo").addEventListener("input", () => { if (!slugManual) $("c-slug").value = slugify($("c-titulo").value); });
  $("c-slug").addEventListener("input", () => { slugManual = !!$("c-slug").value; });

  // ---------- publicar (grava o .md na main pela API; o site se atualiza sozinho)
  $("b-publicar").onclick = async () => {
    const titulo = $("c-titulo").value.trim(), nome = slugify($("c-slug").value || titulo);
    const slugs = ordenar(selecionados).filter((s) => SELOS.get(s).rhm);
    if (!titulo) return status($("st-salvar"), "Dê um título à coleção.", "erro");
    if (!slugs.length) return status($("st-salvar"), "Selecione pelo menos um selo (com número RHM).", "erro");
    const limpa = (t) => String(t || "").replace(/\s+/g, " ").trim();
    const linhas = ["---", `titulo: ${limpa(titulo)}`, `data: ${$("c-data").value || hoje()}`];
    if (limpa($("c-descricao").value)) linhas.push(`descricao: ${limpa($("c-descricao").value)}`);
    if (capa && SELOS.get(capa)?.rhm) linhas.push(`capa: ${SELOS.get(capa).rhm}`);
    if (limpa($("pedido").value)) linhas.push(`pedido: ${limpa($("pedido").value)}`);
    linhas.push("selos:", ...slugs.map((s) => `  - ${SELOS.get(s).rhm}`), "---");
    const texto = $("c-texto").value.trim();
    const conteudo = linhas.join("\n") + "\n" + (texto ? texto + "\n" : "");
    const caminho = `/repos/${REPO}/contents/conteudo/colecoes/${nome}.md`;
    const caminhoEn = `/repos/${REPO}/contents/conteudo/en/colecoes/${nome}.md`;
    const botao = $("b-publicar");
    botao.disabled = true; botao.classList.add("girando");
    try {
      const atual = await gh(caminho + "?ref=main");
      if (!atual.naoExiste && $("escolha").value !== nome && !confirm(`Já existe a coleção "${nome}". Substituir?`)) throw new Error("Nada foi publicado.");
      // versão em inglês: traduz antes, se estiver vazia (o site tem sempre os dois idiomas)
      if (!$("c-titulo-en").value.trim()) {
        status($("st-salvar"), "Traduzindo para o inglês antes de publicar…");
        await traduz($("st-salvar"));
      }
      const tituloEn = limpa($("c-titulo-en").value);
      if (!tituloEn) throw new Error("A tradução para o inglês veio vazia. Nada foi publicado.");
      const atualEn = await gh(caminhoEn + "?ref=main");
      if (!urlEn || $("escolha").value !== nome) urlEn = slugify(tituloEn);
      const linhasEn = ["---", `titulo: ${tituloEn}`, `url: ${urlEn}`];
      if (limpa($("c-descricao-en").value)) linhasEn.push(`descricao: ${limpa($("c-descricao-en").value)}`);
      linhasEn.push("---");
      const textoEn = $("c-texto-en").value.trim();
      const conteudoEn = linhasEn.join("\n") + "\n" + (textoEn ? textoEn + "\n" : "");
      status($("st-salvar"), "Publicando…");
      await gh(caminhoEn, { metodo: "PUT", corpo: {
        message: `Coleção (inglês): ${nome}`, content: b64(conteudoEn), branch: "main", ...(atualEn.sha ? { sha: atualEn.sha } : {}),
      } });
      await gh(caminho, { metodo: "PUT", corpo: {
        message: `Coleção: ${nome}`, content: b64(conteudo), branch: "main", ...(atual.sha ? { sha: atual.sha } : {}),
      } });
      if (![...$("escolha").options].some((o) => o.value === nome)) $("escolha").insertAdjacentHTML("beforeend", `<option value="${esc(nome)}">${esc(nome)}</option>`);
      $("escolha").value = nome; $("c-slug").value = nome; slugManual = true;
      $("b-deletar").hidden = false; $("b-refazer").hidden = false;
      status($("st-salvar"), `Publicada (${slugs.length} selos). Em cerca de 1 minuto estará em <a href="${BASE}/colecoes/${nome}/" target="_blank" rel="noopener">/colecoes/${nome}/</a> e <a href="${BASE}/en/collections/${urlEn}/" target="_blank" rel="noopener">/en/collections/${urlEn}/</a>.`, "ok");
    } catch (e) { status($("st-salvar"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando");
  };

  // ---------- deletar (apaga o .md da main pela API; fica no histórico do git)
  $("b-deletar").onclick = async () => {
    const nome = $("escolha").value;
    if (!nome) return;
    if (!confirm(`Deletar a coleção "${nome}"? Ela sai do site em cerca de 1 minuto.`)) return;
    const caminho = `/repos/${REPO}/contents/conteudo/colecoes/${nome}.md`;
    const botao = $("b-deletar");
    botao.disabled = true; botao.classList.add("girando");
    try {
      const atual = await gh(caminho + "?ref=main");
      if (atual.naoExiste) throw new Error(`A coleção "${nome}" não existe mais.`);
      const caminhoEn = `/repos/${REPO}/contents/conteudo/en/colecoes/${nome}.md`;
      const atualEn = await gh(caminhoEn + "?ref=main");
      if (!atualEn.naoExiste) await gh(caminhoEn, { metodo: "DELETE", corpo: { message: `Coleção removida (inglês): ${nome}`, sha: atualEn.sha, branch: "main" } });
      await gh(caminho, { metodo: "DELETE", corpo: { message: `Coleção removida: ${nome}`, sha: atual.sha, branch: "main" } });
      [...$("escolha").options].find((o) => o.value === nome)?.remove();
      $("escolha").value = ""; await $("escolha").onchange();
      status($("st-salvar"), `Coleção "${esc(nome)}" deletada. Em cerca de 1 minuto sai do site.`, "ok");
    } catch (e) { status($("st-salvar"), e.message, "erro"); }
    botao.disabled = false; botao.classList.remove("girando");
  };

  window.brstampsCofre.pronto((t) => { token = t; inicia(); });
})();
