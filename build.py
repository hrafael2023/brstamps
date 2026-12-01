#!/usr/bin/env python3
"""
Gera o site estático em dist/ a partir de data/selos.json.

Só usa a biblioteca padrão do Python, então roda em qualquer hospedagem
(Cloudflare Pages, Netlify, Vercel...) com:  python3 build.py

Variável opcional:
    SITE_URL=https://meudominio.com.br   (para canonical, sitemap e Open Graph)
"""

import hashlib
import html
import json
import os
import shutil
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DIST = RAIZ / "dist"
SRC = RAIZ / "src"
PUBLIC = RAIZ / "public"
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
# subpasta onde o site fica (GitHub Pages: "/brstamps"; domínio próprio: "")
BASE = os.environ.get("BASE_PATH", "").rstrip("/")
NOME = "brstamps"
TIPOS = {"comemorativo": "Comemorativo", "aereo": "Aéreo"}
# escala real: um quadro da grade equivale a REF_MM milímetros
REF_MM = 55
OCUPA = 0.84          # fração do quadro usada pelo maior selo que cabe inteiro
e = html.escape


# ------------------------------------------------------------------ util
def grava(caminho, texto):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")


def asset(nome):
    """Copia src/<nome> para dist/assets com hash no nome (cache eterno)."""
    dados = (SRC / nome).read_bytes()
    h = hashlib.sha1(dados).hexdigest()[:8]
    base, ext = nome.rsplit(".", 1)
    destino = DIST / "assets" / f"{base}.{h}.{ext}"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return BASE + "/" + destino.relative_to(DIST).as_posix()


def num(x):
    """29.0 -> '29'; 29.4 -> '29,4'"""
    return (f"{x:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


def texto_mm(s):
    w, h = s["mm"]
    base = f"{num(w)} × {num(h)} mm"
    return {"estimado": f"≈ {base} (estimado)",
            "scan": f"{base} (medido no scan)"}.get(s["mm_fonte"], base)


def escala(s):
    """Largura e altura (% do quadro) no modo tamanho real."""
    w, h = s["mm"]
    k = OCUPA / max(REF_MM, w, h)
    return w * k * 100, h * k * 100, max(w, h) > REF_MM


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


# ------------------------------------------------------------------ html
def pagina(titulo, descricao, caminho, corpo, css, js=None, nav=""):
    canon = f'<link rel="canonical" href="{SITE_URL}{caminho}">' if SITE_URL else ""
    og = (f'<meta property="og:url" content="{SITE_URL}{caminho}">' if SITE_URL else "")
    scripts = [js] if isinstance(js, str) else (js or [])
    script = "".join(f'<script src="{j}" defer></script>' for j in scripts)
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descricao)}">
<meta name="theme-color" content="#ffffff">
{canon}
<meta property="og:type" content="website">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descricao)}">
{og}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2316201e'/%3E%3Ctext x='16' y='21' font-family='Arial' font-weight='700' font-size='13' fill='white' text-anchor='middle'%3EBR%3C/text%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400..700&display=swap">
<link rel="stylesheet" href="{css}">
<script>try{{if(localStorage.getItem("brstamps-escala")==="ajustado")document.documentElement.classList.add("ajustado")}}catch(e){{}}</script>
{script}
</head>
<body data-base="{BASE}">
<header class="topo"><div class="wrap">
  <a class="marca" href="{BASE}/"><svg class="marca-icone" viewBox="0 0 30 30" aria-hidden="true"><path fill="#16201e" d="M3 3h24v24H3z"/><g fill="#fff"><circle cx="7" cy="3" r="1.4"/><circle cx="7" cy="27" r="1.4"/><circle cx="3" cy="7" r="1.4"/><circle cx="27" cy="7" r="1.4"/><circle cx="11" cy="3" r="1.4"/><circle cx="11" cy="27" r="1.4"/><circle cx="3" cy="11" r="1.4"/><circle cx="27" cy="11" r="1.4"/><circle cx="15" cy="3" r="1.4"/><circle cx="15" cy="27" r="1.4"/><circle cx="3" cy="15" r="1.4"/><circle cx="27" cy="15" r="1.4"/><circle cx="19" cy="3" r="1.4"/><circle cx="19" cy="27" r="1.4"/><circle cx="3" cy="19" r="1.4"/><circle cx="27" cy="19" r="1.4"/><circle cx="23" cy="3" r="1.4"/><circle cx="23" cy="27" r="1.4"/><circle cx="3" cy="23" r="1.4"/><circle cx="27" cy="23" r="1.4"/></g><text x="15" y="19.5" fill="#fff" font-family="Arial,sans-serif" font-weight="700" font-size="10" text-anchor="middle">BR</text></svg><span class="marca-nome">{NOME}</span></a>
  <form class="busca-topo" action="{BASE}/busca/" role="search">
    <input type="search" name="q" placeholder="Buscar selos" aria-label="Buscar por título, ano, RHM, tema ou desenhista" autocomplete="off">
  </form>
  <nav>{nav}</nav>
</div></header>
<main class="wrap">
{corpo}
</main>
<footer class="rodape"><div class="wrap">
  <span>{NOME} — selos comemorativos e aéreos do Brasil, 1900–2000.</span>
</div></footer>
</body>
</html>
"""


def img_tag(s, eager=False):
    carga = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    alt = e(s["titulo"])
    if "meu" in s:
        src = s["meu"]["src"]
        larguras = sorted(int(w) for w in src)
        srcset = ", ".join(f"{BASE}/{src[str(w)]} {w}w" for w in larguras)
        menor = src[str(larguras[0])]
        w, h = s["meu"]["w"], s["meu"]["h"]
        return (f'<img src="{BASE}/{menor}" srcset="{srcset}" '
                f'sizes="(min-width: 1100px) 240px, (min-width: 800px) 24vw, 36vw" '
                f'width="{w}" height="{h}" alt="{alt}" {carga} decoding="async">')
    if "cat" in s:
        c = s["cat"]
        return (f'<img src="{BASE}/{c["src"]}" width="{c["w"]}" height="{c["h"]}" '
                f'alt="{alt}" {carga} decoding="async">')
    return ""


def cartao(s, i):
    tem = "meu" in s
    rw, rh, reduz = escala(s)
    temas = " · ".join(s["temas"])
    autor = ", ".join(s["desenhistas"])
    dados = (f'data-tipo="{s["tipo"]}" data-data="{e(s["data"])}" data-titulo="{e(s["titulo"])}" '
             f'data-temas="{e("|".join(s["temas"]))}" data-des="{e("|".join(s["desenhistas"]))}"')
    return f"""<li {dados}><button class="selo {'tem' if tem else 'falta'}" type="button" data-i="{i}" aria-haspopup="dialog">
  <span class="selo-img" style="--rw:{rw:.2f}%;--rh:{rh:.2f}%">{img_tag(s, eager=i < 4)}</span>
  <span class="selo-info">
    <span class="selo-meta"><span class="selo-rhm">{e('RHM ' + s['rhm']) if s['rhm'] else '—'}</span><span class="selo-tipo">{TIPOS[s['tipo']]}</span></span>
    <span class="selo-titulo">{e(s['titulo'])}</span>
    {f'<span class="selo-temas">{e(temas)}</span>' if temas else ''}
    {f'<span class="selo-autor">Desenho: <b>{e(autor)}</b></span>' if autor else ''}
  </span>
</button></li>"""


def dados_modal(s):
    d = {"slug": s["slug"], "titulo": s["titulo"], "rhm": s["rhm"],
         "tipo": TIPOS[s["tipo"]], "ano": s["ano"], "mm": s["mm"]}
    # tamanho na ficha: medida usada na escala (com a origem dela)
    ficha = [list(c) for c in s["ficha"]]
    campos = [c for c, _ in ficha]
    if "Tamanho" in campos:
        ficha[campos.index("Tamanho")][1] = texto_mm(s)
    else:
        pos = campos.index("Cores") if "Cores" in campos else len(ficha)
        ficha.insert(pos, ["Tamanho", texto_mm(s)])
    d["ficha"] = ficha
    if "cat" in s:
        d["cat"] = {"src": BASE + "/" + s["cat"]["src"], "w": s["cat"]["w"], "h": s["cat"]["h"]}
    if "meu" in s:
        src = s["meu"]["src"]
        larguras = sorted(int(w) for w in src)
        grande = 800 if 800 in larguras else larguras[-1]
        d["meu"] = {"src": BASE + "/" + src[str(grande)],
                    "srcset": ", ".join(f"{BASE}/{src[str(w)]} {w}w" for w in larguras),
                    "w": s["meu"]["w"], "h": s["meu"]["h"]}
    return d


FICHA = f"""<dialog class="ficha" aria-labelledby="ficha-titulo" data-ref="{REF_MM}" data-ocupa="{OCUPA}">
  <div class="ficha-topo">
    <div>
      <p class="rotulo ficha-rotulo"></p>
      <h2 id="ficha-titulo"></h2>
    </div>
    <button class="ficha-fechar" type="button" aria-label="Fechar">×</button>
  </div>
  <div class="ficha-conteudo">
    <div class="ficha-img"><img alt="" decoding="async"><p class="ficha-aviso">Imagem de referência — ainda não está na coleção</p></div>
    <div class="ficha-corpo">
      <dl class="ficha-dados"></dl>
    </div>
  </div>
  <div class="ficha-rodape">
    <button class="ficha-ant" type="button" aria-label="Selo anterior"><span aria-hidden="true">←</span> Anterior</button>
    <span class="ficha-contador" aria-live="polite"></span>
    <button class="ficha-prox" type="button" aria-label="Próximo selo">Próximo <span aria-hidden="true">→</span></button>
  </div>
</dialog>"""


# ------------------------------------------------------------------ páginas
def barra_filtros(selos):
    """Ordenação e filtros da página de ano (tema/desenhista só os do ano)."""
    temas = sorted({t for s in selos for t in s["temas"]}, key=str.lower)
    desenh = sorted({x for s in selos for x in s["desenhistas"]}, key=str.lower)
    opc = lambda xs: "".join(f'<option value="{e(x)}">' for x in xs)
    return f"""<section class="filtros filtros-ano" aria-label="Ordenação e filtros">
  <div class="filtros-campos">
    <label><span>Ordenar</span>
      <select id="f-ordem">
        <option value="antigo">Mais antigo</option>
        <option value="recente">Mais recente</option>
        <option value="alfa">Ordem alfabética</option>
      </select></label>
    <label><span>Emissão</span>
      <select id="f-emissao">
        <option value="">Todas</option>
        <option value="comemorativo">Comemorativo</option>
        <option value="aereo">Aéreo</option>
      </select></label>
    <label><span>Tema</span>
      <input id="f-tema" list="l-temas" placeholder="Todos" autocomplete="off"></label>
    <label><span>Desenhista</span>
      <input id="f-desenhista" list="l-desenhistas" placeholder="Todos" autocomplete="off"></label>
  </div>
  <datalist id="l-temas">{opc(temas)}</datalist>
  <datalist id="l-desenhistas">{opc(desenh)}</datalist>
</section>"""


def pagina_ano(ano, selos, anos, css, js):
    i = anos.index(ano)
    ant = anos[i - 1] if i > 0 else None
    prox = anos[i + 1] if i < len(anos) - 1 else None
    n_meu = sum("meu" in s for s in selos)
    n_com = sum(s["tipo"] == "comemorativo" for s in selos)
    n_aer = len(selos) - n_com
    atual = ' aria-current="page"'
    faixa = "".join(f'<a href="{BASE}/ano/{a}/"{atual if a == ano else ""}>{a}</a>' for a in anos)
    passo = lambda a, txt, rot: (f'<a class="passo" href="{BASE}/ano/{a}/" aria-label="{rot} {a}">{txt}</a>' if a
                                 else f'<a class="passo" aria-disabled="true">{txt}</a>')
    dados = json.dumps([dados_modal(s) for s in selos], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    corpo = f"""
<nav class="migalhas" aria-label="Você está em"><a href="{BASE}/">Início</a><span>/</span>{ano}</nav>
<section class="capa">
  <div>
    <p class="rotulo">Brasil · selos de</p>
    <h1>{ano}</h1>
    <p class="sub">{plural(len(selos), 'selo', 'selos')} comemorativos e aéreos emitidos em {ano}.</p>
  </div>
  <div class="passos">{passo(ant, '← ' + str(ant) if ant else '←', 'Ano anterior')}{passo(prox, (str(prox) + ' →') if prox else '→', 'Próximo ano')}</div>
</section>
<div class="numeros">
  <div><b>{len(selos)}</b><span>selos</span></div>
  <div><b>{n_com}</b><span>comemorativos</span></div>
  <div><b>{n_aer}</b><span>aéreos</span></div>
  <div><b>{n_meu}</b><span>na coleção</span></div>
</div>
<nav class="anos-faixa" aria-label="Anos">{faixa}</nav>
{barra_filtros(selos)}
<div class="vista">
  <p class="resultado-total" id="total" aria-live="polite">{plural(len(selos), 'selo', 'selos')}</p>
  <button type="button" class="limpar" id="limpar" hidden>Limpar filtros</button>
  <button type="button" class="chave" role="switch" aria-checked="true" id="chave-escala">
    <span class="chave-trilho" aria-hidden="true"><span class="chave-botao"></span></span>
    <span class="chave-rotulo">Tamanho real</span>
  </button>
</div>
<ul class="grade">
{''.join(cartao(s, i) for i, s in enumerate(selos))}
</ul>
{FICHA}
<script id="dados" type="application/json">{dados}</script>
"""
    desc = f"Selos comemorativos e aéreos do Brasil de {ano}: {len(selos)} emissões com código RHM, temas e desenhistas."
    return pagina(f"{ano} · Selos do Brasil · {NOME}", desc, f"/ano/{ano}/", corpo, css, js,
                  nav=f'<a href="{BASE}/">Anos</a>')


def pagina_inicio(por_ano, css):
    todos = [s for v in por_ano.values() for s in v]
    n_meu = sum("meu" in s for s in todos)
    decadas = []
    for d in range(1900, 2001, 10):
        celulas = []
        for a in range(d, min(d + 10, 2001)):
            ss = por_ano.get(a, [])
            if ss:
                m = sum("meu" in s for s in ss)
                extra = f' · <em>{m} na coleção</em>' if m else ""
                celulas.append(f'<li><a href="{BASE}/ano/{a}/"><b>{a}</b><span>{plural(len(ss), "selo", "selos")}{extra}</span></a></li>')
            else:
                celulas.append(f'<li class="vazio"><a aria-disabled="true"><b>{a}</b><span>sem emissões</span></a></li>')
        decadas.append(f'<section class="decada"><h2>{d}s</h2><ul class="anos">{"".join(celulas)}</ul></section>')
    # (formata milhar com ponto sem afetar o resto do HTML)
    fmt = lambda n: f"{n:,}".replace(",", ".")
    corpo = f"""
<section class="capa">
  <div>
    <p class="rotulo">Brasil · 1900–2000</p>
    <h1 style="font-size:clamp(44px,7vw,96px);letter-spacing:-.045em">Selos comemorativos<br>e aéreos</h1>
    <p class="sub">Um catálogo visual, ano a ano. As imagens em cinza são referências; as coloridas já estão na coleção.</p>
    <form class="busca-grande" action="{BASE}/busca/" role="search">
      <input type="search" name="q" placeholder="Título, ano, RHM, tema ou desenhista" aria-label="Buscar selos" autocomplete="off">
      <button type="submit">Buscar</button>
    </form>
  </div>
</section>
<div class="numeros" style="margin-bottom:48px">
  <div><b>{fmt(len(todos))}</b><span>selos catalogados</span></div>
  <div><b>{fmt(sum(s['tipo'] == 'comemorativo' for s in todos))}</b><span>comemorativos</span></div>
  <div><b>{fmt(sum(s['tipo'] == 'aereo' for s in todos))}</b><span>aéreos</span></div>
  <div><b>{fmt(n_meu)}</b><span>na coleção</span></div>
</div>
{''.join(decadas)}
"""
    return pagina(f"{NOME} · Selos comemorativos e aéreos do Brasil",
                  "Catálogo visual dos selos comemorativos e aéreos do Brasil de 1900 a 2000, ano a ano.",
                  "/", corpo, css, nav=f'<a href="{BASE}/" aria-current="page">Anos</a>')


def indice_busca(selos):
    """Índice compacto para a busca (temas e desenhistas como listas de índices)."""
    temas = sorted({t for s in selos for t in s["temas"]}, key=str.lower)
    desenh = sorted({x for s in selos for x in s["desenhistas"]}, key=str.lower)
    it, id_ = {t: i for i, t in enumerate(temas)}, {x: i for i, x in enumerate(desenh)}
    linhas = []
    for s in selos:
        if "meu" in s:
            src = s["meu"]["src"]
            larg = sorted(int(w) for w in src)
            img = f"{BASE}/{src[str(larg[0])]}"
            srcset = ", ".join(f"{BASE}/{src[str(w)]} {w}w" for w in larg)
            w, h = s["meu"]["w"], s["meu"]["h"]
        else:
            img, srcset = f"{BASE}/{s['cat']['src']}", ""
            w, h = s["cat"]["w"], s["cat"]["h"]
        linhas.append([s["slug"], s["ano"], s["data"], s["titulo"], s["rhm"],
                       1 if s["tipo"] == "aereo" else 0,
                       [it[t] for t in s["temas"]], [id_[x] for x in s["desenhistas"]],
                       img, w, h, srcset, s["mm"][0], s["mm"][1], 1 if "meu" in s else 0])
    return json.dumps({"ref": REF_MM, "ocupa": OCUPA, "temas": temas, "desenhistas": desenh,
                       "selos": linhas}, ensure_ascii=False, separators=(",", ":"))


def pagina_busca(anos, css, js):
    opc_anos = "".join(f'<option value="{a}">{a}</option>' for a in anos)
    corpo = f"""
<nav class="migalhas" aria-label="Você está em"><a href="{BASE}/">Início</a><span>/</span>Busca</nav>
<section class="filtros" aria-label="Busca e filtros">
  <form class="filtros-busca" role="search" onsubmit="return false">
    <input type="search" id="f-q" placeholder="Título, ano, RHM, tema ou desenhista" aria-label="Buscar" autocomplete="off">
  </form>
  <div class="filtros-campos">
    <label><span>Ordenar</span>
      <select id="f-ordem">
        <option value="antigo">Mais antigo</option>
        <option value="recente">Mais recente</option>
        <option value="alfa">Ordem alfabética</option>
      </select></label>
    <label><span>Ano</span>
      <select id="f-ano"><option value="">Todos</option>{opc_anos}</select></label>
    <label><span>Emissão</span>
      <select id="f-emissao">
        <option value="">Todas</option>
        <option value="comemorativo">Comemorativo</option>
        <option value="aereo">Aéreo</option>
      </select></label>
    <label><span>Tema</span>
      <input id="f-tema" list="l-temas" placeholder="Todos" autocomplete="off"></label>
    <label><span>Desenhista</span>
      <input id="f-desenhista" list="l-desenhistas" placeholder="Todos" autocomplete="off"></label>
  </div>
  <datalist id="l-temas"></datalist>
  <datalist id="l-desenhistas"></datalist>
</section>
<div class="vista">
  <p class="resultado-total" id="total" aria-live="polite">Carregando…</p>
  <button type="button" class="limpar" id="limpar" hidden>Limpar filtros</button>
  <button type="button" class="chave" role="switch" aria-checked="true" id="chave-escala">
    <span class="chave-trilho" aria-hidden="true"><span class="chave-botao"></span></span>
    <span class="chave-rotulo">Tamanho real</span>
  </button>
</div>
<ul class="grade" id="resultados"></ul>
<div id="mais" class="mais" hidden></div>
"""
    return pagina(f"Busca · {NOME}", "Busque selos comemorativos e aéreos do Brasil por título, ano, RHM, tema ou desenhista.",
                  "/busca/", corpo, css, js, nav=f'<a href="{BASE}/">Anos</a>')


def pagina_404(css):
    corpo = """
<section class="capa"><div>
  <p class="rotulo">Erro 404</p>
  <h1>Ops.</h1>
  <p class="sub">Esta página não existe. <a href="BASE/">Voltar para os anos</a>.</p>
</div></section>
"""
    corpo = corpo.replace('href="BASE/', f'href="{BASE}/')
    return pagina(f"Página não encontrada · {NOME}", "Página não encontrada.", "/404.html", corpo, css)


# ------------------------------------------------------------------ main
def main():
    selos = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    por_ano = defaultdict(list)
    for s in selos:
        por_ano[s["ano"]].append(s)
    anos = sorted(por_ano)

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(PUBLIC, DIST)
    css, js, js_ano = asset("estilo.css"), asset("app.js"), asset("ano.js")

    grava(DIST / "index.html", pagina_inicio(por_ano, css))
    for a in anos:
        grava(DIST / "ano" / str(a) / "index.html", pagina_ano(a, por_ano[a], anos, css, [js, js_ano]))
    grava(DIST / "404.html", pagina_404(css))
    grava(DIST / "busca" / "indice.json", indice_busca(selos))
    grava(DIST / "busca" / "index.html", pagina_busca(anos, css, [js, asset("busca.js")]))

    if SITE_URL:
        urls = [f"{SITE_URL}/"] + [f"{SITE_URL}/ano/{a}/" for a in anos]
        grava(DIST / "sitemap.xml",
              '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
              + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")
        grava(DIST / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"Site gerado em {DIST}: {len(anos)} anos, {len(selos)} selos, "
          f"{sum('meu' in s for s in selos)} na coleção.")


if __name__ == "__main__":
    main()
