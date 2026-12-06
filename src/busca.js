// brstamps — busca, ordenação e filtros do Arquivo E das páginas de ano (mesmo código).
// Página de ano = Arquivo com o filtro Ano fixo (vem em .filtros[data-ano]). Mudar o Ano navega:
// um ano -> /ano/AAAA/ ; "Todos" (ou ×) -> /arquivo/, levando os outros filtros. Sem dependências.
(() => {
  const BASE = document.body.dataset.base || "";   // já com /en no site em inglês
  const EN = document.documentElement.lang === "en", LOC = EN ? "en-US" : "pt-BR";
  // nomes das seções no endereço: /ano/ e /arquivo/ (português) ou /year/ e /archive/ (inglês)
  const R_ANO = document.body.dataset.rAno || "ano", R_ARQ = document.body.dataset.rArquivo || "arquivo";
  const TODOS = EN ? "All" : "Todos", TODAS = EN ? "All" : "Todas";
  const $ = (id) => document.getElementById(id);
  const ANO_FIXO = (document.querySelector(".filtros") || {}).dataset?.ano || "";
  // nomes dos parâmetros do endereço em inglês (/en/archive/?theme=football&issue=airmail);
  // os nomes em português continuam valendo na leitura
  const PARAM_EN = { q: "q", ordem: "sort", ano: "year", cor: "color", tema: "theme", impressao: "printing",
    designer: "designer", formato: "format", emissao: "issue", acervo: "holdings", p: "page" };
  const ORDEM_EN = { antigo: "oldest", recente: "newest", alfa: "az" };
  const nomeP = (k) => (EN && PARAM_EN[k]) || k;
  const leP = (p, k) => (p.has(nomeP(k)) ? p.get(nomeP(k)) : p.get(k));
  // link antigo do Arquivo com ?ano=AAAA: vai para a página do ano, com os outros filtros
  if (!ANO_FIXO) {
    const p0 = new URLSearchParams(location.search);
    if (leP(p0, "ano")) {
      const a = leP(p0, "ano"); ["ano", "p"].forEach((k) => { p0.delete(k); p0.delete(nomeP(k)); });
      location.replace(`${BASE}/${R_ANO}/${a}/${p0.toString() ? "?" + p0 : ""}${location.hash}`);
      return;
    }
  }
  const campos = {
    q: $("f-q"), ordem: $("f-ordem"), ano: $("f-ano"),
    tema: $("f-tema"), impressao: $("f-impressao"), designer: $("f-desenhista"), formato: $("f-formato"), emissao: $("f-emissao"), cor: $("f-cor"),
  };
  for (const k in campos) if (!campos[k]) delete campos[k];  // filtro de cor só existe se houver cores
  const lista = $("resultados"), paginas = $("paginas"), limpar = $("limpar");
  const soColecao = $("chave-colecao");
  const colecaoLigada = () => !!soColecao && soColecao.getAttribute("aria-checked") === "true";
  const POR_PAGINA = 100;
  const EMISSOES = EN ? ["Commemoratives", "Airmail", "Semi-postals", "Postal tax"]
    : ["Comemorativos", "Aéreos", "Semipostais", "Taxa postal"];   // opções do filtro Emissão (mesma ordem)

  // sem acento, minúsculo
  const norm = (t) => String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const compacto = (t) => norm(t).replace(/[^a-z0-9]/g, "");
  // valor de filtro no endereço vira slug: "Aéreos" -> "aereos", "Papai Noel" -> "papai-noel"
  const slug = (t) => norm(t).replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  const COM_SLUG = ["formato", "emissao", "cor", "tema", "impressao", "designer"];
  const ANTIGOS = { formato: { folhinhas: "blocos" } };   // links de antes da troca de nome
  // código RHM normalizado: "C-0795A (H-18)" -> { cod: "c795a", base: "c795" } (sem hífen nem zeros à esquerda)
  const chaveRhm = (c) => {
    const m = norm(String(c).trim().split(/\s+/)[0]).replace(/-/g, "").match(/^([a-z]+)0*(\d+)([a-z]*)$/);
    return m ? { cod: m[1] + m[2] + m[3], base: m[1] + m[2] } : null;
  };
  // selo em faixa: "C-939-944" / "C1608-C1613" -> { pre: "c", de: 939, ate: 944 }
  const intervaloRhm = (c) => {
    const m = norm(String(c || "").trim().split(/\s+/)[0]).match(/^([a-z]+)-?0*(\d+)\s*[-/]\s*(?:[a-z]+-?)?0*(\d+)$/);
    return m && +m[3] > +m[2] ? { pre: m[1], de: +m[2], ate: +m[3] } : null;
  };
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  let selos = [], resultado = [], pagina = 1, REF = 55, OCUPA = 0.84, FORMATOS = ["Selos", "Blocos"];

  fetch(`${BASE}/${R_ARQ}/indice.json`)
    .then((r) => r.json())
    .then((ix) => {
      REF = ix.ref; OCUPA = ix.ocupa;
      // imagem compacta no índice: chave + larguras (ver indice_busca no build.py)
      // (ix.img: pasta das imagens, a mesma nos dois idiomas; BASE no inglês termina em /en)
      const urlImg = (k, ws) => `${ix.img}${k}${ws.length ? "." + ws[0] : ""}.webp`;
      const srcsetImg = (k, ws) => ws.map((x) => `${ix.img}${k}.${x}.webp ${x}w`).join(", ");
      selos = ix.selos.map(([slug, ano, data, titulo, rhm, tipo, temas, des, chaveImg, w, h, larguras, mmw, mmh, meu, cor, imp, fmt, variante, avulso, faixa, destacado]) => {
        const img = urlImg(chaveImg, larguras), srcset = srcsetImg(chaveImg, larguras);
        const t = temas.map((i) => ix.temas[i]);
        const d = des.map((i) => ix.desenhistas[i]);
        const im = (imp || []).map((i) => ix.impressoes[i]);
        return {
          slug, ano, data: data || `${ano}-99`, titulo, rhm, tipo, temas: t, desenhistas: d, impressoes: im, formato: ix.formatos[fmt || 0], variante: !!variante, avulso: !!avulso, destacado: !!destacado, faixa: faixa || "", intervalo: intervaloRhm(rhm),
          img, w, h, srcset, mm: [mmw, mmh], meu, cor: cor || "",
          texto: norm([titulo, rhm, ano, t.join(" "), d.join(" ")].join(" ")),
          rhmc: compacto(rhm), rhmk: chaveRhm(rhm || ""),
          temasN: t.map(norm), desN: d.map(norm),
        };
      });
      // opções completas antes de ler o endereço (o valor da URL precisa existir no <select>)
      poeOpcoes(campos.tema, ix.temas);
      poeOpcoes(campos.impressao, ix.impressoes, TODAS);
      FORMATOS = ix.formatos;
      poeOpcoes(campos.formato, ix.formatos);
      if (campos.emissao) poeOpcoes(campos.emissao, EMISSOES, TODAS);
      poeOpcoes(campos.designer, ix.desenhistas);
      lerEndereco();
      aplica("inicio");
      if (window.brstampsAbreFicha) window.brstampsAbreFicha();   // link com #selo: abre a ficha
      if (location.search) rolaParaBusca();   // chegou com busca/filtro (ex.: busca da home)
    })
    .catch(() => { if ($("titulo-busca")) $("titulo-busca").textContent = EN ? "The search could not be loaded." : "Não foi possível carregar a busca."; });

  // ---- estado no endereço (?q=&ordem=&ano=&cor=&tema=&impressao=&designer=&formato=&emissao=)
  function lerEndereco() {
    const p = new URLSearchParams(location.search);
    for (const [k, el] of Object.entries(campos)) {
      const bruto = leP(p, k);
      if (k === "ano" || bruto === null) continue;
      if (k === "ordem") { el.value = Object.keys(ORDEM_EN).find((x) => ORDEM_EN[x] === bruto) || bruto; continue; }
      if (!COM_SLUG.includes(k)) { el.value = bruto; continue; }
      // slug (ou o nome, em links antigos) -> a opção com o mesmo slug
      let v = slug(bruto);
      v = (ANTIGOS[k] && ANTIGOS[k][v]) || v;
      const o = [...el.options].find((x) => x.value && slug(x.value) === v);
      el.value = o ? o.value : "";
    }
    campos.ano.value = ANO_FIXO;   // o ano vem do endereço da página (/ano/AAAA/), não da consulta
    if (soColecao) soColecao.setAttribute("aria-checked", String(["acervo", "holdings", "colecao", "collection"].some((k) => p.get(k) === "1")));   // colecao/collection: links antigos
    pagina = Math.max(1, parseInt(leP(p, "p"), 10) || 1);
  }
  // filtros (menos o ano, que está no caminho) como ?consulta
  function consulta() {
    const p = new URLSearchParams();
    for (const [k, el] of Object.entries(campos)) {
      const v = el.value.trim();
      if (k !== "ano" && v && !(k === "ordem" && v === "antigo"))
        p.set(nomeP(k), COM_SLUG.includes(k) ? slug(v) : (k === "ordem" && EN ? ORDEM_EN[v] || v : v));
    }
    if (colecaoLigada()) p.set(nomeP("acervo"), "1");
    return p;
  }
  function gravaEndereco() {
    const p = consulta();
    const filtros = p.toString();
    if (pagina > 1) p.set(nomeP("p"), pagina);
    const qs = p.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
    // setas ← AAAA / AAAA → da página de ano levam os mesmos filtros
    document.querySelectorAll(".passos a[href]").forEach((a) => {
      a.dataset.base = a.dataset.base || a.getAttribute("href");
      a.href = a.dataset.base + (filtros ? "?" + filtros : "");
    });
  }
  // mudar o Ano troca de página: um ano -> /ano/AAAA/ ; Todos -> /arquivo/
  function irParaAno(ano) {
    if (ano === ANO_FIXO) return;
    const f = consulta().toString();
    location.href = (ano ? `${BASE}/${R_ANO}/${ano}/` : `${BASE}/${R_ARQ}/`) + (f ? "?" + f : "");
  }

  // ---- filtro e ordem
  // leva o campo de busca para o topo da tela (abaixo do cabeçalho fixo), escondendo a capa
  // a ficha (app.js) navega por TODOS os resultados da busca, não só pela página atual
  window.brstampsOrdem = () => resultado.map((s) => s.slug);
  // ano de um selo: a ficha do Arquivo baixa só o arquivo de fichas desse ano
  window.brstampsAnoDe = (slug) => { const s = selos.find((x) => x.slug === slug); return s ? s.ano : null; };

  function rolaParaBusca() {
    // rola até a frase do título (nº de selos + filtros); no Arquivo, desde o topo da capa
    const alvo = (ANO_FIXO ? $("titulo-busca") : document.querySelector(".capa")) || document.querySelector(".filtros");
    if (!alvo) return;
    const cab = document.querySelector(".topo");
    const y = alvo.getBoundingClientRect().top + scrollY - (cab ? cab.offsetHeight : 0) - (ANO_FIXO ? 28 : 12);
    if (Math.abs(scrollY - y) > 4) window.scrollTo({ top: y, behavior: "instant" });
  }

  // ---- título que descreve os filtros ativos
  // Ex.: "Blocos amarelos impressos em offset de 1973 com o tema Futebol, de Ziraldo, no acervo"
  // O tema entra como "com o tema X": são ~500 temas, quase todos substantivos ("Futebol",
  // "Papai Noel", "UNESCO"), que não viram adjetivo. A cor concorda com Selos / Blocos (masculino).
  // formas: [singular m, singular f, plural m, plural f]
  const CORES = {
    Vermelho: ["vermelho", "vermelha", "vermelhos", "vermelhas"], Laranja: ["laranja", "laranja", "laranja", "laranja"],
    Amarelo: ["amarelo", "amarela", "amarelos", "amarelas"], Verde: ["verde", "verde", "verdes", "verdes"],
    Azul: ["azul", "azul", "azuis", "azuis"], Roxo: ["roxo", "roxa", "roxos", "roxas"],
    Marrom: ["marrom", "marrom", "marrons", "marrons"], Preto: ["preto", "preta", "pretos", "pretas"],
    Branco: ["branco", "branca", "brancos", "brancas"], Cinza: ["cinza", "cinza", "cinza", "cinza"],
  };
  const IMPRESSOS = ["impresso", "impressa", "impressos", "impressas"];
  const TIPOS_FRASE = {   // Emissão: "selos aéreos", "blocos comemorativos", "selos de taxa postal"
    Comemorativos: ["comemorativo", "comemorativa", "comemorativos", "comemorativas"],
    "Aéreos": ["aéreo", "aérea", "aéreos", "aéreas"],
    Semipostais: ["semipostal", "semipostal", "semipostais", "semipostais"],
    "Taxa postal": ["de taxa postal", "de taxa postal", "de taxa postal", "de taxa postal"],
  };
  const tituloBusca = $("titulo-busca");
  const tituloPadrao = tituloBusca ? tituloBusca.textContent : "";
  const temFiltro = () => ["formato", "emissao", "cor", "impressao", "tema", "designer", "q"].some((k) => campos[k] && campos[k].value.trim())
    || colecaoLigada();
  // n = nº de resultados, que abre a frase: "20 blocos azuis impressos em offset no acervo"
  // inglês: "20 blue commemorative stamps printed in offset from 1973 on the theme Football, by Ziraldo, in the holdings"
  const ADJ_EN = { Commemoratives: "commemorative", Airmail: "airmail", "Semi-postals": "semi-postal", "Postal tax": "postal tax" };
  function fraseEn(n) {
    const v = (k) => (campos[k] ? campos[k].value.trim() : "");
    const formato = v("formato"), emissao = v("emissao"), cor = v("cor"), imp = v("impressao"), tema = v("tema"), des = v("designer");
    const q = v("q"), ano = ANO_FIXO, colecao = colecaoLigada();
    const nTxt = n.toLocaleString(LOC);
    if (!temFiltro()) return ANO_FIXO ? `${nTxt} ${n === 1 ? "stamp issued" : "stamps issued"} in ${ANO_FIXO}` : `All ${nTxt} stamps`;
    const bloco = formato === FORMATOS[1], plural = n !== 1;
    const nome = bloco ? (plural ? "souvenir sheets" : "souvenir sheet") : (plural ? "stamps" : "stamp");
    const adj = [cor && cor.toLowerCase(), emissao && ADJ_EN[emissao]].filter(Boolean).join(" ");
    let t = (n === 0 ? "No" : nTxt) + (adj ? " " + adj : "") + " " + nome;
    if (imp) t += /emboss|relief/i.test(imp) ? ` with ${imp.toLowerCase()}` : ` printed in ${imp.toLowerCase()}`;
    if (ano) t += ` from ${ano}`;
    if (tema) t += ` on the theme ${tema}`;
    const virgula = !!(des && (ano || tema));
    if (des) t += `${virgula ? "," : ""} by ${des}`;
    if (colecao) t += (tema || virgula ? ", in the holdings" : " in the holdings");
    const qt = q && q.trim().replace(/^["“”]([^"“”]*)["“”]$/, "$1");
    if (q) t += `${tema || des || colecao ? "," : ""} matching “${qt}”`;
    return t;
  }
  function frase(n) {
    if (EN) return fraseEn(n);
    const v = (k) => (campos[k] ? campos[k].value.trim() : "");
    const formato = v("formato"), emissao = v("emissao"), cor = v("cor"), imp = v("impressao"), tema = v("tema"), des = v("designer");
    const q = v("q"), ano = ANO_FIXO, colecao = colecaoLigada();
    const nTxt = n.toLocaleString(LOC);
    if (!temFiltro()) return ANO_FIXO ? `${nTxt} ${n === 1 ? "selo emitido" : "selos emitidos"} em ${ANO_FIXO}` : `Todos os ${nTxt} selos`;
    const fem = false, bloco = formato === FORMATOS[1], plural = n > 1;   // selo e bloco: masculinos
    const forma = (f) => f[(plural ? 2 : 0) + (fem ? 1 : 0)];
    let t = n === 0 ? (bloco ? "Nenhum bloco" : "Nenhum selo")
      : `${nTxt} ${bloco ? (plural ? "blocos" : "bloco") : (plural ? "selos" : "selo")}`;
    if (emissao && TIPOS_FRASE[emissao]) t += " " + forma(TIPOS_FRASE[emissao]);
    if (cor && CORES[cor]) t += " " + forma(CORES[cor]);
    if (imp) t += /relevo/i.test(imp) ? ` com ${imp.toLowerCase()}` : ` ${forma(IMPRESSOS)} em ${imp.toLowerCase()}`;
    if (ano) t += ` de ${ano}`;
    if (tema) t += ` com o tema ${tema}`;
    // vírgula antes do designer só depois de ano/tema ("de 1973, de Ziraldo"); senão "12 selos de Ziraldo"
    const virgula = !!(des && (ano || tema));
    if (des) t += `${virgula ? "," : ""} de ${des}`;
    if (colecao) t += (tema || virgula ? ", no acervo" : " no acervo");
    const qt = q && q.trim().replace(/^["“”]([^"“”]*)["“”]$/, "$1");   // "C-22" entre aspas: título com “C-22”, sem aspas dobradas
    if (q) t += `${tema || des || colecao ? "," : ""} com “${qt}”`;
    return t;
  }
  function atualizaTitulo(n) {
    const filtros = temFiltro();
    limpar.hidden = !filtros && !ANO_FIXO;   // na página de ano, o próprio ano é um filtro
    if (!tituloBusca) return;
    const t = frase(n);
    tituloBusca.textContent = t === null ? tituloPadrao : t + (ANO_FIXO ? "." : "");
    tituloBusca.classList.toggle("com-filtros", filtros);
    const sub = $("sub-busca");   // Arquivo: "Selos comemorativos… deles no acervo" só sem filtros
    if (sub) sub.hidden = filtros;
  }

  // preenche um <select> de filtro mantendo o valor escolhido (mesmo que ele não esteja mais na lista)
  // anos com todos os selos no acervo (selo "Ano completo"): vêm do build no <select id="f-ano">
  const COMPLETOS = new Set(((campos.ano && campos.ano.dataset.completos) || "").split(",").filter(Boolean));
  function poeOpcoes(sel, valores, rotuloVazio = TODOS, texto = (v) => v) {
    const atual = sel.value;
    const lista = [...valores];
    if (atual && !lista.includes(atual)) lista.unshift(atual);
    sel.innerHTML = `<option value="">${rotuloVazio}</option>` + lista.map((v) => `<option value="${String(v).replace(/&/g, "&amp;").replace(/"/g, "&quot;")}">${String(texto(v)).replace(/&/g, "&amp;").replace(/</g, "&lt;")}</option>`).join("");
    sel.value = atual;
    sel.dispatchEvent(new Event("opcoes"));   // a caixa de opções (desktop) se atualiza
  }

  // ---- filtros contextuais: cada filtro só oferece o que existe com os OUTROS filtros aplicados
  function atualizaOpcoes(passa) {
    const anos = new Set(), cores = new Set(), temas = new Set(), des = new Set(), imps = new Set(), fmts = new Set(), emis = new Set();
    for (const s of selos) {
      if (passa(s, "ano")) anos.add(s.ano);
      if (s.meu && s.cor && passa(s, "cor")) cores.add(s.cor);
      if (passa(s, "tema")) s.temas.forEach((x) => temas.add(x));
      if (passa(s, "designer")) s.desenhistas.forEach((x) => des.add(x));
      if (passa(s, "impressao")) s.impressoes.forEach((x) => imps.add(x));
      if (passa(s, "formato")) fmts.add(s.formato);
      if (passa(s, "emissao")) emis.add(EMISSOES[s.tipo]);
    }
    poeOpcoes(campos.ano, [...anos].sort((a, b) => a - b).map(String), TODOS, (v) => (COMPLETOS.has(v) ? v + " ✓" : v));
    if (campos.cor) {
      const atualCor = campos.cor.value;
      for (const o of campos.cor.options) if (o.value) o.disabled = !cores.has(o.value) && o.value !== atualCor;
      campos.cor.dispatchEvent(new Event("opcoes"));   // o combo de círculos se redesenha
    }
    const ordena = (xs) => [...xs].sort((a, b) => a.localeCompare(b, EN ? "en" : "pt"));
    poeOpcoes(campos.tema, ordena(temas));
    poeOpcoes(campos.impressao, ordena(imps), TODAS);
    poeOpcoes(campos.designer, ordena(des));
    poeOpcoes(campos.formato, FORMATOS.filter((x) => fmts.has(x)));
    if (campos.emissao) poeOpcoes(campos.emissao, EMISSOES.filter((x) => emis.has(x)), TODAS);
  }

  // um trecho entre aspas vira um teste exato: código RHM inteiro ou palavra/frase inteira
  function exato(trecho) {
    const c = compacto(trecho);
    const k = /\d/.test(c) ? chaveRhm(trecho) : null;
    if (k || intervaloRhm(trecho)) {
      const kn = k && k.cod === k.base && k.base.match(/^([a-z]+)(\d+)$/);
      // C-940 entre aspas também acha a faixa C-939-944 (quando os avulsos estão escondidos)
      return (s) => s.rhmc === c || !!(k && s.rhmk && s.rhmk.cod === k.cod)
        || !!(kn && s.intervalo && s.intervalo.pre === kn[1] && s.intervalo.de <= +kn[2] && +kn[2] <= s.intervalo.ate);
    }
    const frase = norm(trecho).replace(/\s+/g, " ").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const re = new RegExp("(^|[^a-z0-9])" + frase + "($|[^a-z0-9])");
    return (s) => re.test(s.texto);
  }

  function aplica(origem) {
    if (origem !== "inicio") pagina = 1;   // mudou filtro/busca: volta para a 1ª página
    // cor só existe nos selos do acervo: com uma cor escolhida, o toggle Acervo fica ligado
    if (campos.cor && campos.cor.value && soColecao) soColecao.setAttribute("aria-checked", "true");
    // trechos entre aspas são buscados exatos: "C-22" é só o C-22 (nem C-220, nem C-22A);
    // "rio" é a palavra inteira (não acha "Riograndense"). O resto da busca segue normal.
    const bruto = campos.q.value.replace(/[“”„]/g, '"');
    const exatos = [...bruto.matchAll(/"([^"]*)"?/g)].map((m) => m[1].trim()).filter(Boolean).map(exato);
    const livre0 = bruto.replace(/"[^"]*"?/g, " ");
    // lista de códigos ("C-1255, C-1313, C-1433" ou "C-1255 C-1313"): mostra cada um deles (exato)
    const pedacos = livre0.split(/[,;\s]+/).filter(Boolean);
    const codigos = pedacos.length > 1 && pedacos.every((t) => /^[a-z]{1,3}-?\d+[a-z]*(-\d+)?$/i.test(t))
      ? pedacos.map(exato) : null;
    const livre = codigos ? "" : livre0;
    const termos = norm(livre).split(/\s+/).filter(Boolean);
    const ano = campos.ano.value, cor = campos.cor ? campos.cor.value : "";
    const emi = campos.emissao ? campos.emissao.value : "";
    const tema = campos.tema.value, des = campos.designer.value, imp = campos.impressao.value, fmt = campos.formato.value;   // nomes exatos (escolhidos na lista)
    // digitou um código RHM ("C-2", "c2", "C-0795")? mostra os códigos que COMEÇAM com ele:
    // C-2 -> C-2, C-20…C-29, C-200…, C-2000…; C-996 -> C-996 e a variante C-996A; C-996A -> só ela.
    // (variantes e avulsos continuam dependendo das Configurações)
    const inteiro = compacto(livre);
    const kq = /\d/.test(inteiro) ? chaveRhm(livre) : null;
    const kqn = kq && kq.base.match(/^([a-z]+)(\d+)$/);
    // faixa C-939-944: entra se o 1º número começa com o digitado (C-93) ou se contém o nº (C-940)
    const naFaixa = (s) => !!(kqn && s.intervalo && s.intervalo.pre === kqn[1] && kq.cod === kq.base
      && (String(s.intervalo.de).startsWith(kqn[2]) || (s.intervalo.de <= +kqn[2] && +kqn[2] <= s.intervalo.ate)));
    const ehCodigo = (s) => s.rhmc === inteiro || naFaixa(s) || !!(kq && s.rhmk && s.rhmk.cod.startsWith(kq.cod));
    const rhmExato = !!kq && selos.some(ehCodigo);
    const soMeus = colecaoLigada();
    const comVariantes = document.documentElement.classList.contains("com-variantes");
    const comAvulsos = document.documentElement.classList.contains("com-avulsos");
    const comDestacados = document.documentElement.classList.contains("com-destacados");

    // passa(s, "ano") aplica todos os filtros MENOS o de ano (usado para montar as opções de cada filtro)
    const passa = (s, exceto) => {
      if (s.variante && !comVariantes) return false;   // Configurações › Variantes
      if (s.avulso && !comAvulsos) return false;   // Configurações › Avulsos
      if (s.destacado && !comDestacados) return false;   // Configurações › Selos destacados
      if (soMeus && !s.meu) return false;
      if (exceto !== "ano" && ano && s.ano !== +ano) return false;   // na página de ano, nem o RHM exato sai do ano
      if (!exatos.every((f) => f(s))) return false;
      if (codigos) return codigos.some((f) => f(s));
      if (rhmExato) return ehCodigo(s);
      if (exceto !== "tema" && tema && !s.temas.includes(tema)) return false;
      if (exceto !== "designer" && des && !s.desenhistas.includes(des)) return false;
      if (exceto !== "impressao" && imp && !s.impressoes.includes(imp)) return false;
      if (exceto !== "formato" && fmt && s.formato !== fmt) return false;
      if (exceto !== "emissao" && emi && EMISSOES[s.tipo] !== emi) return false;
      if (exceto !== "cor" && cor && (!s.meu || s.cor !== cor)) return false;   // cor: só os do acervo
      // cada palavra tem que aparecer (no texto ou no RHM sem pontuação: "c92" = "C-92")
      return termos.every((t) => s.texto.includes(t) || (compacto(t) && s.rhmc.includes(compacto(t))));
    };
    resultado = selos.filter((s) => passa(s));
    atualizaOpcoes(passa);

    const ordem = campos.ordem.value;
    if (ordem === "alfa") resultado.sort((a, b) => a.titulo.localeCompare(b.titulo, EN ? "en" : "pt"));
    else {
      resultado.sort((a, b) => (a.data < b.data ? -1 : a.data > b.data ? 1 : a.rhm.localeCompare(b.rhm, "pt", { numeric: true })));
      if (ordem === "recente") resultado.reverse();
    }

    const n = resultado.length;
    atualizaTitulo(n);   // o nº de selos está na frase do título
    mostraPagina();
    if (origem !== "inicio" && origem !== "variantes") setTimeout(rolaParaBusca, 0);   // depois de desenhar: rola até a busca
  }

  function cartao(s) {
    const k = OCUPA / Math.max(REF, s.mm[0], s.mm[1]);
    const rw = (s.mm[0] * k * 100).toFixed(2), rh = (s.mm[1] * k * 100).toFixed(2);
    const srcset = s.srcset ? ` srcset="${s.srcset}" sizes="(min-width: 1100px) 240px, (min-width: 800px) 24vw, 36vw"` : "";
    const autor = s.desenhistas.join(", ");
    return `<li><a class="selo ${s.meu ? "tem" : "falta"}" href="${BASE}/${R_ANO}/${s.ano}/#${s.slug}" data-slug="${s.slug}" aria-haspopup="dialog">
  <span class="selo-img" style="--rw:${rw}%;--rh:${rh}%"><img src="${s.img}"${srcset} width="${s.w}" height="${s.h}" alt="${esc(s.titulo)}" loading="lazy" decoding="async"></span>
  <span class="selo-info">
    <span class="selo-meta"><span class="selo-rhm">${s.rhm ? "RHM " + esc(s.rhm) : "—"}</span><span class="selo-tipo">${s.ano}</span></span>
    <span class="selo-titulo">${esc(s.titulo)}</span>
    ${autor ? `<span class="selo-autor">Designer: <b>${esc(autor)}</b></span>` : ""}
  </span>
</a></li>`;
  }

  // ---- paginação (100 por página): ← anterior 1 … 4 5 [6] 7 8 … 28 próxima →
  function mostraPagina() {
    const nPag = Math.max(1, Math.ceil(resultado.length / POR_PAGINA));
    pagina = Math.min(pagina, nPag);
    lista.innerHTML = resultado.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA).map(cartao).join("");
    paginas.hidden = nPag < 2;
    if (nPag < 2) paginas.innerHTML = "";
    if (nPag > 1) {
      const nums = new Set([1, nPag]);
      const raio = innerWidth <= 560 ? 1 : 2;   // no celular, menos números para caber numa linha
      for (let i = pagina - raio; i <= pagina + raio; i++) if (i > 1 && i < nPag) nums.add(i);
      const ordem = [...nums].sort((a, b) => a - b);
      let html = `<button type="button" data-p="${pagina - 1}"${pagina === 1 ? " disabled" : ""} aria-label="${EN ? "Previous page" : "Página anterior"}">←<span class="pag-txt"> ${EN ? "previous" : "anterior"}</span></button>`;
      ordem.forEach((n, i) => {
        if (i && n - ordem[i - 1] > 1) html += `<span class="paginas-reticencias">…</span>`;
        html += `<button type="button" data-p="${n}"${n === pagina ? ' aria-current="page"' : ""}>${n}</button>`;
      });
      html += `<button type="button" data-p="${pagina + 1}"${pagina === nPag ? " disabled" : ""} aria-label="${EN ? "Next page" : "Próxima página"}"><span class="pag-txt">${EN ? "next" : "próxima"} </span>→</button>`;
      paginas.innerHTML = html;
    }
    gravaEndereco();
  }
  paginas.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-p]");
    if (!b || b.disabled || b.hasAttribute("aria-current")) return;
    pagina = +b.dataset.p;
    mostraPagina();
    rolaParaBusca();
  });

  // ---- eventos
  document.addEventListener("brstamps:variantes", () => aplica("variantes"));   // toggle nas Configurações
  let espera;
  campos.q.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(aplica, 120); });
  for (const k of ["ordem", "cor", "tema", "impressao", "designer", "formato", "emissao"]) if (campos[k]) campos[k].addEventListener("change", aplica);
  campos.ano.addEventListener("change", () => irParaAno(campos.ano.value));
  if (soColecao) soColecao.addEventListener("click", () => {
    const liga = !colecaoLigada();
    if (!liga && campos.cor) campos.cor.value = "";   // desligar Acervo tira a cor
    soColecao.setAttribute("aria-checked", String(liga));
    aplica();
  });
  limpar.addEventListener("click", () => {
    // página de ano: limpar tudo inclusive o ano = ir para o Arquivo sem filtros
    if (ANO_FIXO) { location.href = `${BASE}/${R_ARQ}/`; return; }
    for (const [k, el] of Object.entries(campos)) if (k !== "ano") el.value = k === "ordem" ? "antigo" : "";
    if (soColecao) soColecao.setAttribute("aria-checked", "false");
    aplica();
  });
  // busca do topo = sempre no arquivo inteiro: limpa os filtros (inclusive o ano) e busca.
  // (a busca de baixo é a contextual: procura dentro dos filtros aplicados)
  const topo = document.querySelector(".busca-topo");
  if (topo) topo.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const termo = topo.q.value.trim();
    if (ANO_FIXO) {   // página de ano: o ano também é filtro -> vai para o Arquivo
      location.href = `${BASE}/${R_ARQ}/${termo ? "?q=" + encodeURIComponent(termo) : ""}`;
      return;
    }
    for (const [k, el] of Object.entries(campos)) if (k !== "ordem" && k !== "ano") el.value = "";
    if (soColecao) soColecao.setAttribute("aria-checked", "false");
    campos.q.value = termo;
    aplica();
  });
})();
