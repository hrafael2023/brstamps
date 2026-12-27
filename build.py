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
import re
import shutil
from collections import defaultdict
from pathlib import Path
import subprocess
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import cores_manuais   # tools/cores_manuais.py: a cor do /admin/cores/ vence a automática
try:
    import og   # tools/og.py: imagens de compartilhamento (precisa do Pillow; sem ele, sai sem og:image)
except ImportError:
    og = None

RAIZ = Path(__file__).resolve().parent
DIST = RAIZ / "dist"
SRC = RAIZ / "src"
PUBLIC = RAIZ / "public"
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
# subpasta onde o site fica (GitHub Pages: "/brstamps"; domínio próprio: "")
BASE = os.environ.get("BASE_PATH", "").rstrip("/")
NOME = "brstamps"
REPO = os.environ.get("GITHUB_REPOSITORY", "hrafael2023/brstamps")   # usado pelo /admin
TIPOS = {"comemorativo": "Comemorativo", "aereo": "Aéreo", "semipostal": "Semipostal", "taxa": "Taxa postal"}
TIPOS_SINGULAR = {"comemorativo": "comemorativo", "aereo": "aéreo", "semipostal": "semipostal", "taxa": "taxa postal"}
TIPOS_PLURAL = {"comemorativo": "comemorativos", "aereo": "aéreos", "semipostal": "semipostais", "taxa": "taxa postal"}
ORDEM_TIPOS = list(TIPOS)          # índice do tipo no indice.json (mesma ordem em busca.js)
DESC_TIPOS = "comemorativos, aéreos, semipostais e de taxa postal"
# escala real: um quadro da grade equivale a REF_MM milímetros
REF_MM = 55


# exceções: selos com número próprio no RHM que tratamos como variante de outro
# (aparecem só com "Variantes" ligado nas Configurações)
VARIANTES_EXTRA = {
    "C-751": "C-750",   # EXFILBRA '72: mesma emissão, só a cor muda (castanho-oliva / verde-escuro)
}


def marca_variantes(selos):
    """s["variante"] = True quando o código RHM tem letra depois do número (C-996A, C-13Es, C29A)
    E o selo principal (C-996) existe no catálogo. Sem o principal, o selo não é escondido."""
    norm = lambda c: re.sub(r"^([A-Z]+)-?0*(\d+)$", r"\1\2", c.upper())
    tok = lambda s: (s.get("rhm") or "").split(" ")[0]
    bases = {norm(tok(s)) for s in selos}
    for s in selos:
        m = re.match(r"^([A-Za-z]+-?\d+)([A-Za-z]+)$", tok(s))
        s["variante"] = bool(m) and norm(m.group(1)) in bases
        if tok(s) in VARIANTES_EXTRA:
            s["variante"] = True


FAIXA_RE = re.compile(r"^([A-Z]+)-?0*(\d+)\s*[-/]\s*(?:[A-Z]+-?)?0*(\d+)$")


def marca_avulsos(selos):
    """s["avulso"] = True para os selos desmembrados de uma faixa: C-939, C-940… quando existe
    o selo em faixa C-939-944 (se-tenant, folha de minisselos). O site privilegia a faixa; os
    avulsos aparecem só com "Selos desmembrados" ligado nas Configurações. s["faixa"] guarda
    o código da faixa (busca por C-940 mostra a faixa)."""
    tok = lambda s: (s.get("rhm") or "").split(" ")[0].upper()
    faixas = []
    for s in selos:
        m = FAIXA_RE.match(tok(s))
        if m and int(m.group(3)) > int(m.group(2)):
            faixas.append((m.group(1), int(m.group(2)), int(m.group(3)), s["rhm"]))
    for s in selos:
        m = re.match(r"^([A-Z]+)-?0*(\d+)[A-Z]*$", tok(s))
        f = m and next((x for x in faixas if x[0] == m.group(1) and x[1] <= int(m.group(2)) <= x[2]), None)
        s["avulso"] = bool(f)
        if f:
            s["faixa"] = f[3]


def padrao(s):
    """Aparece com as Configurações no padrão (sem variantes, avulsos nem selos destacados de bloco)."""
    return not s.get("variante") and not s.get("avulso") and not s.get("destacado")


def visoes(selos):
    """Os 8 recortes das Configurações, na ordem do índice usado por ajustes.js:
    variantes + 2 × avulsos + 4 × destacados (0 = padrão, 7 = tudo ligado)."""
    return [[s for s in selos if (v or not s.get("variante")) and (a or not s.get("avulso"))
             and (d or not s.get("destacado"))]
            for d in (0, 1) for a in (0, 1) for v in (0, 1)]


def troca_n(vals):
    """data-n="a|b|…" (um valor por recorte, 8 ao todo); vazio quando são todos iguais."""
    return f' data-n="{"|".join(vals)}"' if len(set(vals)) > 1 else ""


def _versao():
    """Commit (curto) e data/hora de Brasília da publicação, para o rodapé."""
    sha = os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("GITHUB_SHA", "")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                 cwd=Path(__file__).parent).stdout.strip()
        except OSError:
            sha = ""
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    return (f"{sha[:7]} · {agora}" if sha else agora), (sha or "local")


def data_versao():
    """Data/hora da publicação no rodapé: 06/12/2026 12:01 em português; Dec 6, 2026, 12:01 em inglês."""
    if " · " not in VERSAO:
        return ""
    d = VERSAO.split(" · ")[1]
    if LANG != "en":
        return d
    dt = datetime.strptime(d, "%d/%m/%Y %H:%M")
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}, {dt.strftime('%H:%M')}"


VERSAO, VERSAO_COMPLETA = _versao()
AJUSTES_JS = ""   # definido em main() (asset com hash)
ADMIN_COFRE_JS = ""   # login do admin (asset com hash), definido em main()
ANOS_COMPLETOS = set()   # anos com todos os selos no acervo (definido em main())
CORES = ["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Roxo", "Marrom", "Preto", "Branco", "Cinza"]
# amostra de cada cor no filtro (círculos)
HEX_COR = {"Vermelho": "#c62828", "Laranja": "#ef7d22", "Amarelo": "#f4c430", "Verde": "#2e8b57",
           "Azul": "#1e5bb8", "Roxo": "#7b3fa0", "Marrom": "#8b5a2b", "Preto": "#1b1b1b",
           "Branco": "#ffffff", "Cinza": "#9e9e9e"}
OCUPA = 0.84          # fração do quadro usada pelo maior selo que cabe inteiro
e = html.escape


# ------------------------------------------------------------------ idiomas
# O site sai duas vezes: em português na raiz e em inglês em /en/ (usa_idioma() troca os textos).
# T(pt, en) escolhe o texto do idioma da vez; L(caminho) dá o endereço de uma página no idioma.
# Os caminhos no código ficam sempre no formato português: /ano/1950/ vira /en/year/1950/.
LANG = "pt"
IDIOMAS = ("pt", "en")
ROTAS_EN = {"arquivo": "archive", "ano": "year", "colecoes": "collections", "textos": "articles",
            "sobre": "about", "contato": "contact", "variantes": "variants", "avulsos": "singles",
            "destacados": "detached", "busca": "search", "selo": "stamp"}
SLUGS_EN = {}   # (seção, slug em português) -> slug em inglês (campo "url:" do .md em inglês)


def T(pt, en):
    return en if LANG == "en" else pt


PARAM_EN = {"ordem": "sort", "ano": "year", "cor": "color", "tema": "theme", "impressao": "printing",
            "formato": "format", "emissao": "issue", "acervo": "holdings", "p": "page"}


def L(caminho, lang=None):
    """Endereço de uma página no idioma (caminho no formato português, com BASE)."""
    if (lang or LANG) == "pt":
        return BASE + caminho
    caminho, _, consulta = caminho.partition("?")
    if consulta:   # parâmetros dos filtros em inglês (?emissao=aereos -> ?issue=airmail; o valor já vem em inglês)
        consulta = "&".join(PARAM_EN.get(k, k) + "=" + v for k, _, v in (x.partition("=") for x in consulta.split("&")))
        return L(caminho, lang) + "?" + consulta
    partes = caminho.split("/")
    if len(partes) > 2 and partes[1] in ROTAS_EN:
        if len(partes) > 3 and (partes[1], partes[2]) in SLUGS_EN:
            partes[2] = SLUGS_EN[(partes[1], partes[2])]
        partes[1] = ROTAS_EN[partes[1]]
    return BASE + "/en" + "/".join(partes)


def destino(caminho):
    """Arquivo em dist/ da página (ou do .json) do caminho, no idioma da vez."""
    rel = L(caminho)[len(BASE):].split("?")[0].lstrip("/")
    return DIST / rel if re.search(r"\.\w+$", rel) else DIST / rel / "index.html"


def fmt_n(n):
    """2547 -> '2.547' (pt) / '2,547' (en)"""
    return f"{n:,}" if LANG == "en" else f"{n:,}".replace(",", ".")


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
    t = f"{x:.1f}".rstrip("0").rstrip(".")
    return t if LANG == "en" else t.replace(".", ",")


def texto_mm(s):
    if s.get("mm_lado"):
        return f"{num(s['mm_lado'])} × {num(s['mm_lado'])} mm ({T('losango', 'diamond')})"
    w, h = s["mm"]
    base = f"{num(w)} × {num(h)} mm"
    return {"estimado": f"≈ {base} ({T('estimado', 'estimated')})",
            "scan": f"{base} ({T('medido no scan', 'measured on the scan')})"}.get(s["mm_fonte"], base)


def escala(s):
    """Largura e altura (% do quadro) no modo tamanho real."""
    w, h = s["mm"]
    k = OCUPA / max(REF_MM, w, h)
    return w * k * 100, h * k * 100, max(w, h) > REF_MM


def plural(n, um, varios):
    return f"{fmt_n(n)} {um if n == 1 else varios}"


def slug_filtro(v):
    """Mesmo slug do busca.js para valores de filtro no endereço ("Taxa postal" -> "taxa-postal")."""
    import unicodedata
    v = unicodedata.normalize("NFD", v).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", v).strip("-")


EMISSAO_FILTRO = {"comemorativo": "Comemorativos", "aereo": "Aéreos", "semipostal": "Semipostais", "taxa": "Taxa postal"}

# textos de cada idioma que o resto do código lê como globais (usa_idioma troca)
TEXTOS_IDIOMA = {
    "pt": dict(TIPOS=TIPOS, TIPOS_SINGULAR=TIPOS_SINGULAR, TIPOS_PLURAL=TIPOS_PLURAL, DESC_TIPOS=DESC_TIPOS,
               EMISSAO_FILTRO=EMISSAO_FILTRO, FORMATOS=["Selos", "Blocos"],
               MENU=[("arquivo", "Arquivo", "/arquivo/"), ("colecoes", "Coleções", "/colecoes/"),
                     ("textos", "Textos", "/textos/"), ("sobre", "Sobre", "/sobre/")]),
    "en": dict(TIPOS={"comemorativo": "Commemorative", "aereo": "Airmail", "semipostal": "Semi-postal", "taxa": "Postal tax"},
               TIPOS_SINGULAR={"comemorativo": "commemorative", "aereo": "airmail", "semipostal": "semi-postal", "taxa": "postal tax"},
               TIPOS_PLURAL={"comemorativo": "commemoratives", "aereo": "airmail", "semipostal": "semi-postals", "taxa": "postal tax"},
               DESC_TIPOS="commemorative, airmail, semi-postal and postal tax",
               EMISSAO_FILTRO={"comemorativo": "Commemoratives", "aereo": "Airmail", "semipostal": "Semi-postals", "taxa": "Postal tax"},
               FORMATOS=["Stamps", "Souvenir sheets"],
               MENU=[("arquivo", "Archive", "/arquivo/"), ("colecoes", "Collections", "/colecoes/"),
                     ("textos", "Articles", "/textos/"), ("sobre", "About", "/sobre/")]),
}


def usa_idioma(lang):
    global LANG
    LANG = lang
    globals().update(TEXTOS_IDIOMA[lang])


COR_EN = {"Vermelho": "Red", "Laranja": "Orange", "Amarelo": "Yellow", "Verde": "Green", "Azul": "Blue",
          "Roxo": "Purple", "Marrom": "Brown", "Preto": "Black", "Branco": "White", "Cinza": "Gray"}


def nome_cor(c):
    return COR_EN.get(c, c) if LANG == "en" else c


# rótulos da ficha (Colnect em português -> em inglês)
FICHA_EN = {"Série": "Series", "Código de Catálogo": "Catalog codes", "Temas": "Themes", "Cunhada em": "Issued on",
            "Prazo de validade": "Expiry date", "Tamanho": "Size", "Cores": "Colors", "Filigrana": "Watermark",
            "Desenhistas": "Designers", "Tiragens": "Printers", "Formato": "Format", "Emissão": "Emission",
            "Picote": "Perforation", "Impressão": "Printing", "Valor de Face": "Face value",
            "Quantidade Emitida": "Print run", "Descrição": "Description", "Papel": "Paper", "Goma": "Gum",
            "Itens relacionados": "Related items", "Sobreimpressos": "Overprints"}
# rótulo mostrado no site quando difere do rótulo do Colnect (que é a chave em data/en.json)
ROTULO_EN = {"Emission": "Issue"}


def selos_em_ingles(selos):
    """Cópia dos selos com título, temas, cor e ficha em inglês (data/en.json, gerado por
    tools/dados_en.py a partir do Colnect em inglês). O que faltar fica em português."""
    arq = RAIZ / "data" / "en.json"
    en = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    saida = []
    for s in selos:
        x, d = dict(s), en.get(s["slug"], {})
        x["_fmt"], x["_impr"] = formato(s), d.get("impressoes") or impressoes(s)
        x["titulo"] = d.get("titulo") or s["titulo"]
        x["temas"] = d.get("temas") or s["temas"]
        if s.get("cor"):
            x["cor"] = COR_EN.get(s["cor"], s["cor"])
        valores = dict(d.get("ficha", []))
        # nomes de pessoas (designers) ficam com a grafia do português, que tem os acentos
        x["ficha"] = [[ROTULO_EN.get(FICHA_EN.get(c, c), FICHA_EN.get(c, c)),
                       v if c == "Desenhistas" else valores.get(FICHA_EN.get(c, c), v)]
                      for c, v in s["ficha"]]
        saida.append(x)
    return saida


def numeros(selos, rotulo_total, links=False, fixo=False):
    """Faixa de números: total, todos os tipos (0 quando não há) e quantos no acervo.
    rotulo_total = (singular, plural); com 1 o rótulo vai no singular.
    links=True (home): cada número vira link para o Arquivo já filtrado, com seta →.
    fixo=True: números fixos, sem trocar com as Configurações (páginas de variantes, avulsos e destacados)."""
    fmt = fmt_n

    def itens(ss):
        conta = lambda n, um, varios: (n, um if n == 1 else varios)
        xs = [conta(len(ss), *rotulo_total)]
        xs += [conta(sum(s["tipo"] == t for s in ss), TIPOS_SINGULAR[t], TIPOS_PLURAL[t]) for t in ORDEM_TIPOS]
        xs.append((sum("meu" in s for s in ss), T("no acervo", "in the holdings")))
        return xs
    # padrão = sem variantes nem desmembrados; ajustes.js troca pelo valor do recorte ligado (data-n)
    cols = [itens(selos)] if fixo else [itens(v) for v in visoes(selos)]
    destinos = ([L("/arquivo/")]
                + [L("/arquivo/?emissao=" + slug_filtro(EMISSAO_FILTRO[t])) for t in ORDEM_TIPOS]
                + [L("/arquivo/?acervo=1")])
    def item(i, xs):
        ns, rs = [fmt(n) for n, _ in xs], [r for _, r in xs]
        miolo = f"<b{troca_n(ns)}>{ns[0]}</b><span{troca_n(rs)}>{rs[0]}</span>"
        if links:
            return f'<a class="num-link" href="{destinos[i]}">{miolo}<i class="seta" aria-hidden="true">→</i></a>'
        return f"<div>{miolo}</div>"
    return (f'<div class="numeros{" numeros-links" if links else ""}" style="--n:{len(cols[0])}">'
            + "".join(item(i, xs) for i, xs in enumerate(zip(*cols))) + "</div>")


# ------------------------------------------------------------------ html
MENU = [("arquivo", "Arquivo", "/arquivo/"), ("colecoes", "Coleções", "/colecoes/"),
        ("textos", "Textos", "/textos/"), ("sobre", "Sobre", "/sobre/")]


def menu(secao):
    atual = ' aria-current="page"'
    return "".join(f'<a href="{L(url)}" data-t="{nome}"{atual if chave == secao else ""}>{nome}</a>'
                   for chave, nome, url in MENU)


def combo_idioma(caminho, so_pt=False):
    """Combo PT / EN do topo: cada opção leva à mesma página no outro idioma."""
    nomes = {"pt": "Português", "en": "English"}
    ops = "".join(f'<option value="{L(caminho, l) if not so_pt else L("/", l)}"{" selected" if l == LANG else ""} lang="{l}" data-nome="{nomes[l]}">{l.upper()}</option>'
                  for l in IDIOMAS)
    return (f'<label class="idioma"><span class="vh">{T("Idioma", "Language")}</span>'
            f'<select id="idioma" aria-label="{T("Idioma", "Language")}">{ops}</select></label>')


def idioma_gaveta(caminho, so_pt=False):
    """Idioma dentro das Configurações (só no celular, onde o combo sai do topo para dar espaço)."""
    nomes = {"pt": "Português", "en": "English"}
    ATUAL = ' aria-current="true"'
    links = "".join(f'<a class="gv-lingua" lang="{l}" href="{L(caminho, l) if not so_pt else L("/", l)}"'
                    f'{ATUAL if l == LANG else ""}>{nomes[l]}</a>' for l in IDIOMAS)
    return f"""<div class="gv-item gv-idioma">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9s1.3-6.4 3.8-9z"/></svg>
      <span><b>{T("Idioma", "Language")}</b></span>
      <span class="gv-linguas" role="group" aria-label="{T("Idioma", "Language")}">{links}</span>
    </div>"""


# Vercel Web Analytics (sem cookies): só no build do Vercel, onde existe /_vercel/insights/
ANALYTICS = ('<script>window.va=window.va||function(){(window.vaq=window.vaq||[]).push(arguments)};</script>'
             '<script defer src="/_vercel/insights/script.js"></script>') if os.environ.get("VERCEL") else ""


OG_IMAGENS = {}   # chave -> endereço da imagem já gerada (a mesma serve aos dois idiomas)
OG_PADRAO = ""    # imagem das páginas sem imagem própria (definida em gera_idioma)


OG_PENDENTES = []   # imagens a gerar: (fotos, destino, fundo, marca)


def _gera_og(job):
    fotos, arq, fundo, marca = job
    try:
        og.compoe(fotos, arq, fundo=fundo, marca=marca)
        return None
    except OSError as erro:
        return f"imagem de compartilhamento {Path(arq).name}: {erro}"


def gera_og_pendentes():
    """Gera as imagens de compartilhamento da fila, usando todos os núcleos (são ~1.800, uma por selo)."""
    if not OG_PENDENTES:
        return
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as ex:
        for erro in ex.map(_gera_og, OG_PENDENTES, chunksize=16):
            if erro:
                print("  aviso:", erro)
    print(f"  {len(OG_PENDENTES)} imagens de compartilhamento geradas")
    OG_PENDENTES.clear()


def og_imagem(chave, selos, fundo="#f3f4f1", marca=False):
    """Imagem de compartilhamento (1200 × 630, tools/og.py) com os selos do acervo da lista, na
    proporção real. Vai para dist/og/<chave>.<hash>.jpg; o hash muda quando os selos, o fundo ou
    o desenho (og.py) mudam, para as redes sociais buscarem a nova."""
    if not og or not SITE_URL:
        return ""
    fotos = []
    for s in selos:
        if "meu" in s:
            src = s["meu"]["src"]
            fotos.append((RAIZ / "public" / src[str(max(int(w) for w in src))], s["mm"][0], s["mm"][1]))
    if not fotos and not marca:
        return ""
    assinatura = (repr(([(str(p.relative_to(RAIZ)), w, h) for p, w, h in fotos], fundo, marca))
                  + (RAIZ / "tools" / "og.py").read_text(encoding="utf-8"))
    nome = f"{chave}.{hashlib.md5(assinatura.encode()).hexdigest()[:8]}.jpg"
    if nome not in OG_IMAGENS:
        arq = DIST / "og" / nome
        if not arq.exists():   # gerada no fim do build, em paralelo (gera_og_pendentes)
            OG_PENDENTES.append(([(str(p), w, h) for p, w, h in fotos], str(arq), fundo, marca))
        OG_IMAGENS[nome] = f"{SITE_URL}{BASE}/og/{nome}"
    return OG_IMAGENS[nome]


def pagina(titulo, descricao, caminho, corpo, css, js=None, secao="", so_pt=False, imagem=None, tipo_og="website"):
    """caminho: endereço da página no formato português (/ano/1950/); so_pt: sem versão em inglês.
    imagem: endereço da imagem de compartilhamento (sem ela, a padrão do site)."""
    url = lambda l: SITE_URL + L(caminho, l)[len(BASE):]
    canon = f'<link rel="canonical" href="{url(LANG)}">' if SITE_URL else ""
    if SITE_URL and not so_pt:
        canon += "".join(f'<link rel="alternate" hreflang="{"pt-BR" if l == "pt" else "en"}" href="{url(l)}">' for l in IDIOMAS)
        canon += f'<link rel="alternate" hreflang="x-default" href="{url("pt")}">'
    # Open Graph e cartão do X/Twitter: título, descrição, endereço, idioma e imagem
    og_tags = [f'<meta property="og:url" content="{url(LANG)}">'] if SITE_URL else []
    og_tags.append(f'<meta property="og:locale" content="{T("pt_BR", "en_US")}">')
    if not so_pt:
        og_tags.append(f'<meta property="og:locale:alternate" content="{T("en_US", "pt_BR")}">')
    img_og = imagem or OG_PADRAO
    if img_og:
        og_tags += [f'<meta property="og:image" content="{img_og}">',
                    '<meta property="og:image:type" content="image/jpeg">',
                    '<meta property="og:image:width" content="1200">',
                    '<meta property="og:image:height" content="630">',
                    f'<meta property="og:image:alt" content="{e(titulo)}">',
                    '<meta name="twitter:card" content="summary_large_image">']
    else:
        og_tags.append('<meta name="twitter:card" content="summary">')
    og_html = "\n".join(og_tags)
    scripts = [AJUSTES_JS] + ([js] if isinstance(js, str) else (js or []))
    script = "".join(f'<script src="{j}" defer></script>' for j in scripts)
    script += ANALYTICS
    return f"""<!doctype html>
<html lang="{T("pt-BR", "en")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descricao)}">
<meta name="theme-color" content="#ffffff">
<link rel="manifest" href="{L("/manifest.webmanifest")}">
<link rel="apple-touch-icon" href="{BASE}/icones/apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="{NOME}">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<script>if("serviceWorker"in navigator)addEventListener("load",function(){{navigator.serviceWorker.register("{BASE}/sw.js").catch(function(){{}})}})</script>
{canon}
<meta property="og:type" content="{tipo_og}">
<meta property="og:site_name" content="{NOME}">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descricao)}">
{og_html}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='17 10.5 80 80'%3E%3Cstyle%3Epath{{fill:%23111}}@media(prefers-color-scheme:dark){{path{{fill:%23fff}}}}%3C/style%3E%3Cpath d='M30.0 20.1 L30.0 22.2 L30.9 23.6 L32.4 24.8 L35.6 24.8 L38.6 22.2 L41.0 21.3 L42.2 21.3 L44.6 22.1 L48.2 25.7 L51.2 27.7 L52.8 28.1 L54.0 28.7 L55.8 28.9 L59.8 28.8 L61.5 28.1 L62.8 27.8 L65.6 25.9 L68.4 23.1 L69.6 22.1 L71.9 21.3 L73.1 21.3 L75.5 22.1 L77.1 23.7 L79.0 24.9 L81.5 24.9 L82.1 24.7 L83.8 23.2 L84.1 21.9 L84.1 20.2 L83.9 19.2 L80.8 15.9 L77.5 14.1 L73.8 13.2 L71.4 13.2 L67.9 13.9 L64.4 15.9 L60.6 19.7 L58.4 20.8 L55.9 20.8 L53.6 19.7 L50.0 16.1 L48.6 15.1 L47.5 14.7 L46.4 13.9 L42.9 13.2 L40.5 13.2 L37.1 13.9 L35.6 14.8 L35.0 14.9 L33.5 15.9 L31.0 18.3ZM30.0 39.5 L30.0 41.5 L31.1 43.2 L32.1 44.0 L33.8 44.5 L35.9 44.0 L38.1 42.0 L39.6 41.0 L41.4 40.7 L43.8 41.0 L45.4 42.0 L48.2 45.0 L50.9 46.8 L51.6 47.0 L53.2 47.8 L56.2 48.2 L61.0 47.8 L62.2 47.1 L63.4 46.8 L66.0 45.0 L68.6 42.2 L70.5 41.0 L72.2 40.7 L74.6 41.0 L76.2 42.0 L78.1 43.8 L80.1 44.5 L82.5 43.8 L83.9 42.3 L84.1 41.3 L84.0 38.8 L82.9 37.2 L81.8 36.1 L78.4 33.8 L76.2 33.0 L74.2 32.7 L69.6 32.8 L66.4 34.0 L63.4 36.1 L60.8 38.8 L59.8 39.6 L57.8 40.1 L55.6 40.0 L54.5 39.6 L53.4 38.8 L51.8 37.0 L49.5 35.0 L48.8 34.7 L47.9 34.0 L47.1 33.8 L45.8 33.1 L43.4 32.7 L38.8 32.8 L35.9 33.8 L34.0 35.0 L31.0 37.7ZM30.0 59.1 L30.0 61.1 L30.2 61.7 L31.4 63.2 L33.0 64.1 L34.4 64.2 L35.5 63.8 L36.8 63.1 L38.2 61.4 L40.1 60.4 L42.8 60.3 L45.1 61.4 L47.8 64.2 L50.1 66.1 L51.2 66.4 L52.4 67.2 L56.8 68.1 L58.8 67.9 L61.9 67.2 L62.8 66.6 L64.1 66.1 L66.4 64.3 L69.1 61.4 L71.0 60.4 L74.1 60.4 L76.1 61.6 L77.8 63.2 L79.8 64.2 L81.4 64.1 L82.6 63.3 L83.6 62.3 L84.1 61.1 L84.0 58.6 L82.9 56.9 L81.5 55.6 L78.1 53.3 L75.0 52.3 L73.4 52.2 L70.1 52.3 L67.1 53.3 L64.1 55.2 L61.4 58.1 L60.2 58.9 L58.0 59.8 L56.2 59.8 L54.4 59.2 L53.1 58.2 L50.5 55.4 L47.2 53.3 L45.9 53.1 L44.0 52.3 L39.4 52.3 L36.2 53.3 L34.4 54.3 L31.9 56.4 L30.9 57.6ZM30.0 78.7 L30.1 81.1 L30.9 82.2 L32.4 83.5 L35.5 83.5 L38.8 80.7 L40.8 80.0 L42.1 79.8 L44.6 80.7 L48.5 84.5 L51.4 86.3 L53.0 86.7 L54.2 87.3 L56.5 87.6 L59.4 87.5 L62.9 86.3 L65.8 84.5 L69.4 80.8 L71.6 80.0 L73.0 79.8 L75.2 80.6 L78.5 83.3 L79.2 83.6 L81.4 83.6 L82.0 83.3 L83.8 81.7 L84.1 80.6 L84.1 78.7 L83.9 77.8 L80.8 74.6 L79.4 73.6 L78.5 73.3 L77.4 72.6 L73.4 71.7 L70.9 71.8 L68.2 72.5 L65.8 73.6 L63.0 75.7 L60.4 78.5 L58.1 79.5 L55.6 79.3 L53.8 78.3 L50.8 75.3 L48.5 73.6 L47.6 73.3 L46.5 72.6 L42.5 71.7 L40.0 71.8 L36.9 72.6 L36.0 73.2 L34.9 73.6 L32.0 75.8 L30.9 77.1Z'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400..700&display=swap">
<link rel="stylesheet" href="{css}">
<script>(function(){{try{{if(localStorage.getItem("brstamps-tema")==="escuro")document.documentElement.dataset.tema="escuro"}}catch(e){{}}}})()</script>
<script>(function(){{var r=true;try{{r=localStorage.getItem("brstamps-tamanho-real")!=="0"}}catch(e){{}}if(!r)document.documentElement.classList.add("ajustado");try{{if(localStorage.getItem("brstamps-variantes")==="1")document.documentElement.classList.add("com-variantes")}}catch(e){{}}try{{if(localStorage.getItem("brstamps-avulsos")==="1")document.documentElement.classList.add("com-avulsos")}}catch(e){{}}try{{if(localStorage.getItem("brstamps-destacados")==="1")document.documentElement.classList.add("com-destacados")}}catch(e){{}}}})()</script>
{script}
</head>
<body data-base="{L("")}" data-r-ano="{L("/ano/")[len(L("")):].strip("/")}" data-r-arquivo="{L("/arquivo/")[len(L("")):].strip("/")}">
<header class="topo"><div class="wrap">
  <a class="marca" href="{L("/")}"><svg class="marca-icone" viewBox="17 10.5 80 80" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M30.0 20.1 L30.0 22.2 L30.9 23.6 L32.4 24.8 L35.6 24.8 L38.6 22.2 L41.0 21.3 L42.2 21.3 L44.6 22.1 L48.2 25.7 L51.2 27.7 L52.8 28.1 L54.0 28.7 L55.8 28.9 L59.8 28.8 L61.5 28.1 L62.8 27.8 L65.6 25.9 L68.4 23.1 L69.6 22.1 L71.9 21.3 L73.1 21.3 L75.5 22.1 L77.1 23.7 L79.0 24.9 L81.5 24.9 L82.1 24.7 L83.8 23.2 L84.1 21.9 L84.1 20.2 L83.9 19.2 L80.8 15.9 L77.5 14.1 L73.8 13.2 L71.4 13.2 L67.9 13.9 L64.4 15.9 L60.6 19.7 L58.4 20.8 L55.9 20.8 L53.6 19.7 L50.0 16.1 L48.6 15.1 L47.5 14.7 L46.4 13.9 L42.9 13.2 L40.5 13.2 L37.1 13.9 L35.6 14.8 L35.0 14.9 L33.5 15.9 L31.0 18.3ZM30.0 39.5 L30.0 41.5 L31.1 43.2 L32.1 44.0 L33.8 44.5 L35.9 44.0 L38.1 42.0 L39.6 41.0 L41.4 40.7 L43.8 41.0 L45.4 42.0 L48.2 45.0 L50.9 46.8 L51.6 47.0 L53.2 47.8 L56.2 48.2 L61.0 47.8 L62.2 47.1 L63.4 46.8 L66.0 45.0 L68.6 42.2 L70.5 41.0 L72.2 40.7 L74.6 41.0 L76.2 42.0 L78.1 43.8 L80.1 44.5 L82.5 43.8 L83.9 42.3 L84.1 41.3 L84.0 38.8 L82.9 37.2 L81.8 36.1 L78.4 33.8 L76.2 33.0 L74.2 32.7 L69.6 32.8 L66.4 34.0 L63.4 36.1 L60.8 38.8 L59.8 39.6 L57.8 40.1 L55.6 40.0 L54.5 39.6 L53.4 38.8 L51.8 37.0 L49.5 35.0 L48.8 34.7 L47.9 34.0 L47.1 33.8 L45.8 33.1 L43.4 32.7 L38.8 32.8 L35.9 33.8 L34.0 35.0 L31.0 37.7ZM30.0 59.1 L30.0 61.1 L30.2 61.7 L31.4 63.2 L33.0 64.1 L34.4 64.2 L35.5 63.8 L36.8 63.1 L38.2 61.4 L40.1 60.4 L42.8 60.3 L45.1 61.4 L47.8 64.2 L50.1 66.1 L51.2 66.4 L52.4 67.2 L56.8 68.1 L58.8 67.9 L61.9 67.2 L62.8 66.6 L64.1 66.1 L66.4 64.3 L69.1 61.4 L71.0 60.4 L74.1 60.4 L76.1 61.6 L77.8 63.2 L79.8 64.2 L81.4 64.1 L82.6 63.3 L83.6 62.3 L84.1 61.1 L84.0 58.6 L82.9 56.9 L81.5 55.6 L78.1 53.3 L75.0 52.3 L73.4 52.2 L70.1 52.3 L67.1 53.3 L64.1 55.2 L61.4 58.1 L60.2 58.9 L58.0 59.8 L56.2 59.8 L54.4 59.2 L53.1 58.2 L50.5 55.4 L47.2 53.3 L45.9 53.1 L44.0 52.3 L39.4 52.3 L36.2 53.3 L34.4 54.3 L31.9 56.4 L30.9 57.6ZM30.0 78.7 L30.1 81.1 L30.9 82.2 L32.4 83.5 L35.5 83.5 L38.8 80.7 L40.8 80.0 L42.1 79.8 L44.6 80.7 L48.5 84.5 L51.4 86.3 L53.0 86.7 L54.2 87.3 L56.5 87.6 L59.4 87.5 L62.9 86.3 L65.8 84.5 L69.4 80.8 L71.6 80.0 L73.0 79.8 L75.2 80.6 L78.5 83.3 L79.2 83.6 L81.4 83.6 L82.0 83.3 L83.8 81.7 L84.1 80.6 L84.1 78.7 L83.9 77.8 L80.8 74.6 L79.4 73.6 L78.5 73.3 L77.4 72.6 L73.4 71.7 L70.9 71.8 L68.2 72.5 L65.8 73.6 L63.0 75.7 L60.4 78.5 L58.1 79.5 L55.6 79.3 L53.8 78.3 L50.8 75.3 L48.5 73.6 L47.6 73.3 L46.5 72.6 L42.5 71.7 L40.0 71.8 L36.9 72.6 L36.0 73.2 L34.9 73.6 L32.0 75.8 L30.9 77.1Z"/></svg><span class="marca-nome">{NOME}</span></a>
  <nav class="menu" aria-label="Principal">{menu(secao)}</nav>
  <form class="busca-topo" action="{L("/arquivo/")}" role="search">
    <input type="search" name="q" placeholder="{T("Buscar", "Search")}" aria-label="{T("Buscar por título, ano, RHM, tema ou designer", "Search by title, year, RHM, theme or designer")}" autocomplete="off">
  </form>
  {compartilha_html('data-pagina="1"', " compartilha-topo")}
  {combo_idioma(caminho, so_pt)}
  <details class="menu-movel">
    <summary aria-label="{T("Abrir menu", "Open menu")}"><span></span><span></span><span></span></summary>
    <nav aria-label="Principal">{menu(secao)}</nav>
  </details>
  <button type="button" class="ajustes-btn" id="ajustes-abre" aria-label="{T("Configurações", "Settings")}" aria-haspopup="dialog" aria-expanded="false" title="{T("Configurações", "Settings")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg></button>
</div></header>
<main class="wrap">
{corpo}
</main>
<dialog class="gaveta" id="ajustes" aria-labelledby="ajustes-titulo">
  <div class="gaveta-topo">
    <b id="ajustes-titulo">{T("Configurações", "Settings")}</b>
    <button type="button" class="ajustes-btn" id="ajustes-x" aria-label="{T("Fechar", "Close")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
  </div>
  <div class="gaveta-itens">
    {idioma_gaveta(caminho, so_pt)}
    <div class="gv-item" id="aj-variantes" role="switch" tabindex="0" aria-checked="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="11" height="11"/><rect x="10" y="10" width="11" height="11"/></svg>
      <span><b>{T("Variantes", "Variants")}<a class="gv-info" href="{L("/variantes/")}" aria-label="{T("Ver todos os selos variantes", "See all variant stamps")}" title="{T("Ver todos os selos variantes", "See all variant stamps")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/></svg></a></b><small id="aj-variantes-txt">{T("Versões de um mesmo selo com diferença de papel, picote, filigrana ou cor. Têm uma letra depois do número (ex.: <span class='cod'>C-996A</span>).", "Versions of the same stamp that differ in paper, perforation, watermark or color. They have a letter after the number (e.g. <span class='cod'>C-996A</span>).")}</small></span>
      <i class="liga" aria-hidden="true"></i>
    </div>
    <div class="gv-item" id="aj-avulsos" role="switch" tabindex="0" aria-checked="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="7" width="8" height="10"/><rect x="13.5" y="7" width="8" height="10"/><path d="M12 5v14" stroke-dasharray="1.5 2"/></svg>
      <span><b>{T("Avulsos", "Singles")}<a class="gv-info" href="{L("/avulsos/")}" aria-label="{T("Ver todos os selos avulsos", "See all single stamps")}" title="{T("Ver todos os selos avulsos", "See all single stamps")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/></svg></a></b><small id="aj-avulsos-txt">{T("Cada selo separado de um <span class='cod'>se-tenant</span>, a faixa em que selos diferentes saem unidos (ex.: <span class='cod'>C-939</span>, da faixa <span class='cod'>C-939-944</span>).", "Each stamp separated from a <span class='cod'>se-tenant</span>, a strip of different stamps issued joined together (e.g. <span class='cod'>C-939</span>, from strip <span class='cod'>C-939-944</span>).")}</small></span>
      <i class="liga" aria-hidden="true"></i>
    </div>
    <div class="gv-item" id="aj-destacados" role="switch" tabindex="0" aria-checked="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="4" width="19" height="16"/><rect x="7" y="8" width="7" height="8" stroke-dasharray="1.5 2"/></svg>
      <span><b>{T("Selos destacados", "Detached stamps")}<a class="gv-info" href="{L("/destacados/")}" aria-label="{T("Ver todos os selos destacados", "See all detached stamps")}" title="{T("Ver todos os selos destacados", "See all detached stamps")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/></svg></a></b><small id="aj-destacados-txt">{T("Selos retirados de um bloco, a pequena folha comemorativa com um ou mais selos (ex.: <span class='cod'>C-848</span>, do bloco <span class='cod'>B-36</span>).", "Stamps taken from a souvenir sheet, a small commemorative sheet with one or more stamps (e.g. <span class='cod'>C-848</span>, from sheet <span class='cod'>B-36</span>).")}</small></span>
      <i class="liga" aria-hidden="true"></i>
    </div>
    <button type="button" class="gv-item" id="aj-escala" role="switch" aria-checked="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9V3h6M21 15v6h-6M3 3l7 7M21 21l-7-7"/></svg>
      <span><b>{T("Proporção real", "True proportion")}</b><small id="aj-escala-txt">{T("Cada selo aparece no tamanho certo em relação aos outros. Desligada, todos ocupam o quadro inteiro.", "Each stamp appears at the right size relative to the others. When off, every stamp fills its frame.")}</small></span>
      <i class="liga" aria-hidden="true"></i>
    </button>
  </div>
  <button type="button" class="gv-item gaveta-tema" id="aj-tema" role="switch" aria-checked="false">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>
    <span><b>{T("Modo escuro", "Dark mode")}</b><small id="aj-tema-txt">{T("Fundo escuro e letras claras em todo o site.", "Dark background and light text across the site.")}</small></span>
    <i class="liga" aria-hidden="true"></i>
  </button>
  <p class="gaveta-pe" title="{T("Versão publicada", "Published version")} (commit {VERSAO_COMPLETA})">{T("Versão", "Version")} <b>{VERSAO.split(" · ")[0]}</b>{" · " + data_versao() if data_versao() else ""}</p>
</dialog>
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


def cartao(s, i, mostra_ano=False):
    tem = "meu" in s
    rw, rh, reduz = escala(s)
    autor = ", ".join(s["desenhistas"])
    dados = (f'data-tipo="{s["tipo"]}" data-data="{e(s["data"])}" data-titulo="{e(s["titulo"])}" '
             f'data-temas="{e("|".join(s["temas"]))}" data-des="{e("|".join(s["desenhistas"]))}" '
             f'data-cor="{e(s.get("cor", "") if "meu" in s else "")}"')
    return f"""<li {dados}><button class="selo {'tem' if tem else 'falta'}" type="button" data-slug="{e(s['slug'])}" aria-haspopup="dialog">
  <span class="selo-img" style="--rw:{rw:.2f}%;--rh:{rh:.2f}%">{img_tag(s, eager=i < 4)}</span>
  <span class="selo-info">
    <span class="selo-meta"><span class="selo-rhm">{e('RHM ' + s['rhm']) if s['rhm'] else '—'}</span><span class="selo-tipo">{s['ano']}</span></span>
    <span class="selo-titulo">{e(s['titulo'])}</span>
    {f'<span class="selo-autor">Designer: <b>{e(autor)}</b></span>' if autor else ''}
  </span>
</button></li>"""


def dados_modal(s):
    d = {"slug": s["slug"], "titulo": s["titulo"], "rhm": s["rhm"],
         "tipo": TIPOS[s["tipo"]], "ano": s["ano"], "mm": s["mm"]}
    # tamanho na ficha: medida usada na escala (com a origem dela)
    ficha = [list(c) for c in s["ficha"]]
    campos = [c for c, _ in ficha]
    tam, cores = T("Tamanho", "Size"), T("Cores", "Colors")
    if tam in campos:
        ficha[campos.index(tam)][1] = texto_mm(s)
    else:
        pos = campos.index(cores) if cores in campos else len(ficha)
        ficha.insert(pos, [tam, texto_mm(s)])
    if s.get("cor"):
        campos = [c for c, _ in ficha]
        pos = campos.index(cores) if cores in campos else len(ficha)
        ficha.insert(pos, [T("Cor predominante", "Dominant color"), s["cor"]])
    ficha = [["Designers" if c == "Desenhistas" else c, v] for c, v in ficha]
    d["ficha"] = ficha
    d["links"] = links_ficha(s, [c for c, _ in ficha])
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


def links_ficha(s, campos):
    """Formato, Emissão, Temas, Impressão e Designers da ficha como links para o Arquivo com o filtro
    (o mesmo que escolher o valor no filtro). {campo: [[texto, endereço], ...]} só dos campos presentes."""
    filtro = lambda chave, valor: L(f"/arquivo/?{chave}={slug_filtro(valor)}")
    links = {
        T("Temas", "Themes"): [[t, filtro("tema", t)] for t in s["temas"]],
        "Designers": [[x, filtro("designer", x)] for x in s["desenhistas"]],
        T("Impressão", "Printing"): [[x, filtro("impressao", x)] for x in impressoes(s)],
        T("Formato", "Format"): [[None, filtro("formato", FORMATOS[formato(s)])]],
        T("Emissão", "Issue"): [[None, filtro("emissao", EMISSAO_FILTRO[s["tipo"]])]] if s["tipo"] in EMISSAO_FILTRO else [],
    }
    return {k: v for k, v in links.items() if k in campos and v}


def dd_ficha(k, v, links):
    """Valor da ficha (HTML): com link para o filtro quando o campo tem (texto None = o valor inteiro)."""
    ls = links.get(k)
    if not ls:
        return e(v)
    if ls[0][0] is None:
        return f'<a href="{e(ls[0][1])}">{e(v)}</a>'
    sep = T(" e ", " and ") if k == T("Impressão", "Printing") else " | "
    return sep.join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in ls)


def compartilha_html(dados, classe=""):
    """Botão Compartilhar + lista de redes (o app.js liga; dados: atributos data-* com o link)."""
    redes = "".join(f'<a data-rede="{r}" target="_blank" rel="noopener">{n}</a>' for r, n in
                    (("whatsapp", "WhatsApp"), ("facebook", "Facebook"), ("x", "X"), ("linkedin", "LinkedIn"), ("pinterest", "Pinterest")))
    return f"""<div class="compartilha{classe}" {dados}>
        <button class="ficha-compartilhar" type="button" aria-haspopup="true" aria-expanded="false" title="{T("Compartilhar", "Share")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 10.5l6.8-4M8.6 13.5l6.8 4"/></svg><span>{T("Compartilhar", "Share")}</span></button>
        <div class="compartilha-painel" hidden>
          <button type="button" class="compartilha-copiar">{T("Copiar link", "Copy link")}</button>
          {redes}
          <a data-rede="email">E-mail</a>
        </div>
      </div>"""


def ficha_html():
    return f"""<dialog class="ficha" aria-labelledby="ficha-titulo" data-ref="{REF_MM}" data-ocupa="{OCUPA}">
  <div class="ficha-topo">
    <div>
      <p class="rotulo ficha-rotulo"></p>
      <h2 id="ficha-titulo"></h2>
    </div>
    <div class="ficha-acoes">
      {compartilha_html(f'data-selo="{L("/selo/0000/")}"')}
      <button class="ficha-fechar" type="button" aria-label="{T("Fechar", "Close")}">×</button>
    </div>
  </div>
  <div class="ficha-conteudo">
    <div class="ficha-img"><img alt="" decoding="async"><p class="ficha-aviso">{T("Imagem de referência — ainda não está no acervo", "Reference image — not in the holdings yet")}</p>
      <button class="ficha-tela" type="button" aria-label="{T("Ver só o selo, em tela cheia", "See the stamp alone, full screen")}" title="{T("Tela cheia", "Full screen")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg></button></div>
    <div class="ficha-corpo">
      <dl class="ficha-dados"></dl>
    </div>
  </div>
  <div class="ficha-rodape">
    <button class="ficha-ant" type="button" aria-label="{T("Selo anterior", "Previous stamp")}"><span aria-hidden="true">←</span> {T("Anterior", "Previous")}</button>
    <span class="ficha-contador" aria-live="polite"></span>
    <button class="ficha-prox" type="button" aria-label="{T("Próximo selo", "Next stamp")}">{T("Próximo", "Next")} <span aria-hidden="true">→</span></button>
  </div>
</dialog>
<dialog class="tela-selo" aria-label="{T("Selo em tela cheia", "Stamp in full screen")}">
  <img alt="" decoding="async">
  <button class="tela-fechar ficha-fechar" type="button" aria-label="{T("Fechar tela cheia", "Close full screen")}">×</button>
</dialog>"""


# ------------------------------------------------------------------ páginas
def limpa():
    return f'<button type="button" class="limpa-campo" aria-label="{T("Limpar filtro", "Clear filter")}" title="{T("Limpar", "Clear")}">×</button>'


def filtro_cor(selos):
    """Select de cor predominante (vira o combo de círculos). Sempre as 10 cores;
    as que não existem entre os selos do acervo desta página vêm desabilitadas."""
    tem = {s.get("cor") for s in selos if "meu" in s}
    opc = "".join(f'<option value="{nome_cor(c)}" data-hex="{HEX_COR[c]}"{"" if nome_cor(c) in tem else " disabled"}>{nome_cor(c)}</option>'
                  for c in CORES)
    return f"""    <label><span>{T("Cor", "Color")}</span>
      <span class="campo-lista"><select id="f-cor"><option value="">{T("Todas", "All")}</option>{opc}</select>{limpa()}</span></label>
"""


def bloco_busca(selos, anos, ano=None, cartoes=""):
    """Busca + filtros + grade + paginação: o MESMO bloco no Arquivo e nas páginas de ano
    (busca.js cuida dos dois). Na página de ano, o filtro Ano já vem marcado (data-ano) e a
    grade já vem com os selos do ano (para quem chega sem JavaScript e para o Google)."""
    # anos completos: " ✓" no texto (lista nativa do celular); no computador o combo desenha o selo
    opc_anos = "".join(f'<option value="{a}"{" selected" if a == ano else ""}>{a}{" ✓" if a in ANOS_COMPLETOS else ""}</option>' for a in anos)
    return SIMBOLO_COMPLETO + f"""<section class="filtros" aria-label="{T("Busca e filtros", "Search and filters")}"{f' data-ano="{ano}"' if ano else ''}>
  <div class="filtros-campos filtros-ano">
    <label><span>{T("Ano", "Year")}</span>
      <span class="campo-lista"><select id="f-ano" data-completos="{",".join(map(str, sorted(ANOS_COMPLETOS)))}"><option value="">{T("Todos", "All")}</option>{opc_anos}</select>{limpa()}</span></label>
  </div>
  <form class="filtros-busca" role="search" onsubmit="return false">
    <input type="search" id="f-q" placeholder="{T("Busque por título, RHM, tema, ano ou designer", "Search by title, RHM, theme, year or designer")}" aria-label="{T("Buscar", "Search")}" autocomplete="off">
  </form>
  <div class="filtros-campos filtros-seis">
    <label><span>{T("Formato", "Format")}</span>
      <span class="campo-lista"><select id="f-formato"><option value="">{T("Todos", "All")}</option></select>{limpa()}</span></label>
    <label><span>{T("Emissão", "Issue")}</span>
      <span class="campo-lista"><select id="f-emissao"><option value="">{T("Todas", "All")}</option></select>{limpa()}</span></label>
{filtro_cor(selos)}    <label><span>{T("Tema", "Theme")}</span>
      <span class="campo-lista"><select id="f-tema"><option value="">{T("Todos", "All")}</option></select>{limpa()}</span></label>
    <label><span>{T("Impressão", "Printing")}</span>
      <span class="campo-lista"><select id="f-impressao"><option value="">{T("Todas", "All")}</option></select>{limpa()}</span></label>
    <label><span>{T("Designer", "Designer")}</span>
      <span class="campo-lista"><select id="f-desenhista"><option value="">{T("Todos", "All")}</option></select>{limpa()}</span></label>
  </div>
</section>
<div class="vista">
  <label class="ordenar"><span>{T("Ordenar", "Sort")}</span>
    <select id="f-ordem" aria-label="{T("Ordenar", "Sort")}">
      <option value="antigo">{T("Mais antigo", "Oldest first")}</option>
      <option value="recente">{T("Mais recente", "Newest first")}</option>
      <option value="alfa">{T("Ordem alfabética", "Alphabetical")}</option>
    </select></label>
  <span class="chaves">
  <button type="button" class="chave" role="switch" aria-checked="false" id="chave-colecao">
    <span class="chave-trilho" aria-hidden="true"><span class="chave-botao"></span></span>
    <span class="chave-rotulo">{T("Acervo", "Holdings")}</span>
  </button>
  </span>
</div>
<ul class="grade" id="resultados">{cartoes}</ul>
<nav class="paginas" id="paginas" aria-label="{T("Páginas", "Pages")}" hidden></nav>"""


def ano_completo(selos):
    """Todos os selos do ano (de todas as emissões: comemorativos, aéreos, semipostais, taxa
    postal) estão no acervo. Conta os selos principais; as variantes (C-996A) não entram."""
    principais = [s for s in selos if padrao(s)]
    return bool(principais) and all("meu" in s for s in principais)


# selo "Ano completo": roseta (borda de selo) com um visto, ao lado do ano como um *
ICONE_COMPLETO = ('<svg class="icone-completo" viewBox="0 0 24 24" role="img" aria-label="ROT_COMPLETO">'
                  '<title>TIT_COMPLETO</title>'
                  '<path fill="url(#grad-completo)" d="M12.00 0.00 L14.69 1.95 L18.00 1.61 L19.35 4.65 L22.39 6.00 L22.05 9.31 L24.00 12.00 L22.05 14.69 L22.39 18.00 L19.35 19.35 L18.00 22.39 L14.69 22.05 L12.00 24.00 L9.31 22.05 L6.00 22.39 L4.65 19.35 L1.61 18.00 L1.95 14.69 L0.00 12.00 L1.95 9.31 L1.61 6.00 L4.65 4.65 L6.00 1.61 L9.31 1.95Z"/>'
                  '<path d="m7.6 12.3 3 3 5.8-6.2" fill="none" stroke="#fff" stroke-width="2.2" '
                  'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def icone_completo():
    return (ICONE_COMPLETO.replace("ROT_COMPLETO", T("Ano completo", "Complete year"))
            .replace("TIT_COMPLETO", T("Ano completo: todos os selos do ano estão no acervo",
                                       "Complete year: every stamp of the year is in the holdings")))


# o mesmo desenho como <symbol>, para o combo do filtro Ano (app.js usa <use href="#icone-completo">)
# + o gradiente verde -> amarelo do título da home (usado pelo selo da página e da lista)
SIMBOLO_COMPLETO = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
                    '<defs><linearGradient id="grad-completo" x1="0" y1="0" x2="1" y2="0">'
                    '<stop offset="0" stop-color="#009c3b"/><stop offset=".5" stop-color="#6dbb1e"/>'
                    '<stop offset="1" stop-color="#f2c200"/></linearGradient></defs>'
                    '<symbol id="icone-completo" viewBox="0 0 24 24">'
                    + ICONE_COMPLETO.split("</title>", 1)[1].replace("</svg>", "") + '</symbol></svg>')


def pagina_ano(ano, selos, anos, css, js):
    i = anos.index(ano)
    ant = anos[i - 1] if i > 0 else None
    prox = anos[i + 1] if i < len(anos) - 1 else None
    n_meu = sum("meu" in s for s in selos)
    passo = lambda a, txt, rot: (f'<a class="passo" href="{L("/ano/%s/" % a)}" aria-label="{rot} {a}">{txt}</a>' if a
                                 else f'<a class="passo" aria-disabled="true">{txt}</a>')
    passos = (f'<div class="passos">{passo(ant, "← " + str(ant) if ant else "←", T("Ano anterior", "Previous year"))}'
              f'{passo(prox, (str(prox) + " →") if prox else "→", T("Próximo ano", "Next year"))}</div>')
    dados = json.dumps([dados_modal(s) for s in selos], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    corpo = f"""
<a class="voltar" href="{L("/arquivo/")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>{T("Voltar", "Back")}</a>
<section class="capa">
  <div>
    <p class="rotulo">{T("Brasil · selos de", "Brazil · stamps of")}</p>
    <h1 class="h1-ano">{ano}{icone_completo() if ano_completo(selos) else ""}</h1>
    <p class="sub" id="titulo-busca" aria-live="polite">{plural(sum(padrao(s) for s in selos), T('selo emitido', 'stamp issued'), T('selos emitidos', 'stamps issued'))} {T("em", "in")} {ano}.</p>
    <div class="capa-acoes"><button type="button" class="passo" id="limpar">× {T("Limpar filtros", "Clear filters")}</button></div>
  </div>
  {passos}
</section>
{numeros(selos, (T('selo', 'stamp'), T('selos', 'stamps')))}
{bloco_busca(selos, anos, ano, "".join(cartao(s, i) for i, s in enumerate(x for x in selos if padrao(x))))}
<nav class="passos-fim" aria-label="{T("Outros anos", "Other years")}">{passos}</nav>
{ficha_html()}
<script id="dados" type="application/json">{dados}</script>
"""
    desc = T(f"Selos {DESC_TIPOS} do Brasil de {ano}: {plural(len(selos), 'emissão', 'emissões')} com código RHM, temas e designers.",
             f"{DESC_TIPOS.capitalize()} stamps of Brazil from {ano}: {plural(len(selos), 'issue', 'issues')} with RHM number, themes and designers.")
    return pagina(f"{ano} · {T('Selos do Brasil', 'Stamps of Brazil')} · {NOME}", desc, f"/ano/{ano}/", corpo, css, js,
                  secao="arquivo", imagem=og_imagem(f"ano-{ano}", [s for s in selos if "meu" in s and padrao(s)][:3]))


def pagina_selo(s, css, js):
    """Página própria de cada selo (/selo/<slug>/): a ficha completa, a imagem grande e a prévia
    de compartilhamento com o próprio selo. É o link do botão Compartilhar."""
    d = dados_modal(s)
    ano, slug, tem = s["ano"], s["slug"], "meu" in s
    rotulo = " · ".join(x for x in (f"RHM {s['rhm']}" if s["rhm"] else "", d["tipo"], str(ano)) if x)
    if tem:
        src = s["meu"]["src"]
        larguras = sorted(int(w) for w in src)
        srcset = ", ".join(f"{BASE}/{src[str(w)]} {w}w" for w in larguras)
        meio = src[str(800 if 800 in larguras else larguras[-1])]
        img = (f'<img src="{BASE}/{meio}" srcset="{srcset}" sizes="(min-width: 900px) 50vw, 100vw" '
               f'width="{s["meu"]["w"]}" height="{s["meu"]["h"]}" alt="{e(s["titulo"])}" loading="eager" fetchpriority="high" decoding="async">')
        grande = f"{SITE_URL}{BASE}/{src[str(larguras[-1])]}"
    else:
        img = img_tag(s, eager=True)
        grande = f"{SITE_URL}{BASE}/{s['cat']['src']}" if "cat" in s else ""
    aviso = "" if tem else f'<p class="ficha-aviso">{T("Imagem de referência — ainda não está no acervo", "Reference image — not in the holdings yet")}</p>'
    dados_l = "".join(f"<dt>{e(k)}</dt><dd>{dd_ficha(k, v, d['links'])}</dd>" for k, v in d["ficha"])
    titulo = f"{s['titulo']} ({ano})"
    url_selo = L(f"/selo/{slug}/")
    corpo = f"""
<a class="voltar" href="{L(f"/ano/{ano}/")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>{T("Selos de", "Stamps of")} {ano}</a>
<article class="selo-pagina">
  <div class="selo-pagina-img {"tem" if tem else "falta"}" data-mm="{s["mm"][0]},{s["mm"][1]}" data-ref="{REF_MM}" data-ocupa="{OCUPA}">{img}{aviso}</div>
  <div class="selo-pagina-corpo">
    <p class="rotulo">{e(rotulo)}</p>
    <h1>{e(s["titulo"])}</h1>
    <div class="selo-pagina-acoes">
      <a class="passo" href="{L(f"/ano/{ano}/")}#{e(slug)}">{T("Ver entre os selos de", "See among the stamps of")} {ano}</a>
      {compartilha_html(f'data-url="{url_selo}" data-texto="{e(titulo)} · {NOME}" data-img="{e(grande)}"')}
    </div>
    <dl class="ficha-dados">{dados_l}</dl>
  </div>
</article>
"""
    autor = ", ".join(s["desenhistas"])
    desc = T(f"Selo {d['tipo'].lower()} do Brasil de {ano}" + (f", RHM {s['rhm']}" if s["rhm"] else "")
             + (f", de {autor}" if autor else "") + ": ficha técnica completa e imagem em alta resolução.",
             f"{d['tipo'].capitalize()} stamp of Brazil from {ano}" + (f", RHM {s['rhm']}" if s["rhm"] else "")
             + (f", by {autor}" if autor else "") + ": full technical data and a high-resolution image.")
    return pagina(f"{titulo} · {NOME}", desc, f"/selo/{slug}/", corpo, css, js, secao="arquivo",
                  imagem=og_imagem(f"selo-{slug}", [s]) or None)


def ultimos_adicionados(selos, n=4):
    """Os n selos do acervo que entraram por último: data do commit que trouxe a 1ª foto
    (public/img/m/<slug>.*.webp). Foto refeita (girada, trocada) não conta como nova.
    As datas ficam em data/entradas.json (o Vercel clona só os últimos 10 commits); o git completo,
    quando existe, completa o que faltar."""
    arq = RAIZ / "data" / "entradas.json"
    quando = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    try:
        log = subprocess.run(["git", "log", "--reverse", "--diff-filter=A", "--name-only", "--format=@%ct",
                              "--", "public/img/m"], capture_output=True, text=True, cwd=RAIZ, timeout=60).stdout
    except Exception:
        log = ""
    ts = 0
    for linha in log.splitlines():
        if linha.startswith("@"):
            ts = int(linha[1:])
        elif linha.endswith(".webp"):
            quando.setdefault(linha.rsplit("/", 1)[-1].split(".")[0], ts)
    meus = [(quando[s["slug"]], i, s) for i, s in enumerate(selos)
            if "meu" in s and padrao(s) and s["slug"] in quando]
    return [s for _, _, s in sorted(meus, key=lambda x: (x[0], x[1]), reverse=True)[:n]]


HIST_DIA = RAIZ / "data" / "selo-do-dia.json"   # {ano: {MM-DD: slug}}: Selo do Dia já mostrado em cada ano
SELO_DO_DIA = {}   # MM-DD -> slug do ano corrente (calculado uma vez, vale para os dois idiomas)


def escolhe_selos_do_dia(selos):
    """Selo do Dia: para cada dia do ano (MM-DD), um selo do acervo emitido naquele dia em algum ano
    (01/01 fica de fora: é a data usada quando não se sabe o dia). Sorteado entre os candidatos sem
    repetir os dos anos anteriores (só quando todos já saíram, recomeça pelos mais antigos).
    O sorteio tem semente (ano + dia): sai igual no Mac e no Vercel; o histórico fica em
    data/selo-do-dia.json, gravado nos builds locais."""
    import random
    por_dia = defaultdict(list)
    for s in selos:
        d = s["data"]
        if "meu" in s and padrao(s) and re.fullmatch(r"\d{4}-\d\d-\d\d", d) and d[5:] != "01-01":
            por_dia[d[5:]].append(s["slug"])
    hist = json.loads(HIST_DIA.read_text(encoding="utf-8")) if HIST_DIA.exists() else {}
    agora = datetime.now(timezone(timedelta(hours=-3))).year
    for ano in range(min([agora] + [int(a) for a in hist]), agora + 1):   # anos sem registro: refaz o sorteio
        reg = hist.setdefault(str(ano), {})
        for dia, cand in por_dia.items():
            if reg.get(dia) in cand:
                continue
            ultimo = {}   # slug -> último ano em que saiu
            for a in sorted(hist, key=int):
                if int(a) < ano and dia in hist[a]:
                    ultimo[hist[a][dia]] = int(a)
            nunca = sorted(c for c in cand if c not in ultimo)
            pool = nunca or sorted(c for c in cand if ultimo[c] == min(ultimo[x] for x in cand))
            reg[dia] = random.Random(f"{ano}-{dia}").choice(pool)
        hist[str(ano)] = dict(sorted(reg.items()))
    if not os.environ.get("VERCEL"):
        HIST_DIA.write_text(json.dumps(hist, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    SELO_DO_DIA.clear()
    SELO_DO_DIA.update(hist[str(agora)])


def selos_do_dia(selos):
    """Dados do Selo do Dia no idioma da vez: imagem, RHM e endereço da página do selo."""
    por_slug = {s["slug"]: s for s in selos}
    dias = {}
    for dia, slug in sorted(SELO_DO_DIA.items()):
        x = por_slug.get(slug)
        if not x or "meu" not in x:
            continue
        src = x["meu"]["src"]
        larg = sorted(int(w) for w in src)
        dias[dia] = {"t": x["titulo"], "r": x["rhm"], "u": L(f"/selo/{x['slug']}/"),
                     "s": f"{BASE}/{src[str(larg[0])]}", "ss": ", ".join(f"{BASE}/{src[str(w)]} {w}w" for w in larg),
                     "w": x["meu"]["w"], "h": x["meu"]["h"],
                     "rw": round(escala(x)[0], 2), "rh": round(escala(x)[1], 2)}   # tamanho no quadro, como nos cartões
    return json.dumps(dias, ensure_ascii=False, separators=(",", ":"))


def pagina_inicio(selos, colecoes, textos, por_rhm, css, js):
    ultimos = ultimos_adicionados(selos)
    dados = json.dumps([dados_modal(s) for s in ultimos], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    bloco_ultimos = (f"""<section class="bloco-home">
  <header class="bloco-topo"><h2>{T("Últimos selos", "Latest stamps")}</h2><a href="{L("/arquivo/?acervo=1")}">{T("Ver o acervo", "See the holdings")} →</a></header>
  <ul class="grade grade-ultimos">
{''.join(cartao(s, i, mostra_ano=True) for i, s in enumerate(ultimos))}
  </ul>
</section>
""" if ultimos else "")
    corpo = f"""
<section class="capa">
  <div>
    <h1 class="h1-medio h1-gradiente">{T("100 Anos de<br>Filatelia Brasileira", "100 Years of<br>Brazilian Philately")}</h1>
    <p class="sub">{T("Um arquivo visual da história, da arte gráfica e da memória postal do Brasil entre 1900 e 2000.", "A visual archive of the history, graphic art and postal memory of Brazil from 1900 to 2000.")}</p>
    <form class="busca-grande" action="{L("/arquivo/")}" role="search">
      <input type="search" name="q" placeholder="{T("Busque por título, RHM, tema, ano ou designer", "Search by title, RHM, theme, year or designer")}" aria-label="{T("Buscar selos", "Search stamps")}" autocomplete="off">
      <button type="submit">{T("Buscar", "Search")}</button>
    </form>
  </div>
  <a class="selo-dia" id="selo-dia" data-dias="{L("/selo-do-dia.json")}" hidden>
    <span class="rotulo">{T("Selo do Dia", "Stamp of the Day")}</span>
    <span class="selo-dia-img"></span>
    <span class="selo-dia-meta"></span>
  </a>
</section>
{numeros(selos, (T('selo', 'stamp'), T('selos', 'stamps')), links=True)}
{bloco_ultimos}<section class="bloco-home">
  <header class="bloco-topo"><h2>{T("Coleções", "Collections")}</h2><a href="{L("/colecoes/")}">{T("Ver todas", "See all")} →</a></header>
  {cartoes_colecoes(colecoes[:3])}
</section>
<section class="bloco-home">
  <header class="bloco-topo"><h2>{T("Textos", "Articles")}</h2><a href="{L("/textos/")}">{T("Ver todos", "See all")} →</a></header>
  {itens_textos(textos[:3], por_rhm)}
</section>
""" + (f"""{ficha_html()}
<script id="dados" type="application/json">{dados}</script>
""" if ultimos else "")
    return pagina(T(f"{NOME} · Arquivo Visual da Filatelia Brasileira", f"{NOME} · Visual Archive of Brazilian Philately"),
                  T("A arte gráfica e a memória postal do Brasil entre 1900 e 2000.",
                    "The graphic art and postal memory of Brazil from 1900 to 2000."),
                  "/", corpo, css, js if ultimos else None)


def impressoes(s):
    """Técnicas de impressão do selo ("Offset e Baixo-relevo" -> ["Offset", "Baixo-relevo"])."""
    if "_impr" in s:   # versão em inglês: as técnicas já vêm prontas
        return s["_impr"]
    v = dict(map(tuple, s.get("ficha", []))).get("Impressão", "")
    return [x.strip() for x in re.split(r"\s+e\s+|,", v) if x.strip()]


FORMATOS = ["Selos", "Blocos"]   # filtro Formato: só "Folha de lembrança" vira Bloco


def formato(s):
    if "_fmt" in s:
        return s["_fmt"]
    return 1 if dict(map(tuple, s.get("ficha", []))).get("Formato") == "Folha de lembrança" else 0


def indice_busca(selos):
    """Índice compacto para a busca (temas, desenhistas e impressões como listas de índices)."""
    temas = sorted({t for s in selos for t in s["temas"]}, key=str.lower)
    desenh = sorted({x for s in selos for x in s["desenhistas"]}, key=str.lower)
    impr = sorted({x for s in selos for x in impressoes(s)}, key=str.lower)
    it, id_ = {t: i for i, t in enumerate(temas)}, {x: i for i, x in enumerate(desenh)}
    ii = {x: i for i, x in enumerate(impr)}
    linhas = []
    for s in selos:
        # imagem compacta: chave "m/<slug>.<hash>" + larguras [400, 800, …] (img/m/<chave>.<largura>.webp)
        # ou "c/<slug>.<hash>" + [] (img/c/<chave>.webp); o JavaScript monta os endereços
        if "meu" in s:
            src = s["meu"]["src"]
            larg = sorted(int(w) for w in src)
            chave = re.fullmatch(r"img/(m/.+)\.\d+\.webp", src[str(larg[0])]).group(1)
            assert all(src[str(x)] == f"img/{chave}.{x}.webp" for x in larg), s["slug"]
            img, srcset = chave, larg
            w, h = s["meu"]["w"], s["meu"]["h"]
        else:
            img, srcset = re.fullmatch(r"img/(c/.+)\.webp", s["cat"]["src"]).group(1), []
            w, h = s["cat"]["w"], s["cat"]["h"]
        linhas.append([s["slug"], s["ano"], s["data"], s["titulo"], s["rhm"],
                       ORDEM_TIPOS.index(s["tipo"]),
                       [it[t] for t in s["temas"]], [id_[x] for x in s["desenhistas"]],
                       img, w, h, srcset, s["mm"][0], s["mm"][1], 1 if "meu" in s else 0, s.get("cor", ""),
                       [ii[x] for x in impressoes(s)], formato(s), 1 if s.get("variante") else 0,
                       1 if s.get("avulso") else 0, s.get("faixa", ""), 1 if s.get("destacado") else 0])
    return json.dumps({"img": f"{BASE}/img/", "ref": REF_MM, "ocupa": OCUPA, "temas": temas, "desenhistas": desenh,
                       "impressoes": impr, "formatos": FORMATOS,
                       "selos": linhas}, ensure_ascii=False, separators=(",", ":"))


def pagina_arquivo(selos, anos, css, js):
    fmt = fmt_n
    vs = visoes(selos)
    principais = vs[0]
    n_meus = [fmt(sum("meu" in s for s in v)) for v in vs]
    corpo = f"""
<section class="capa">
  <div>
    <p class="rotulo">{T("Arquivo", "Archive")} · 1900–2000</p>
    <h1 class="h1-frase" id="titulo-busca" aria-live="polite">{T("Todos os", "All")} {fmt(len(principais))} {T("selos", "stamps")}</h1>
    <p class="sub" id="sub-busca">{T(f"Selos {DESC_TIPOS}", DESC_TIPOS.capitalize() + " stamps")}, <span{troca_n(n_meus)}>{n_meus[0]}</span> {T("deles no acervo", "of them in the holdings")}.</p>
    <div class="capa-acoes"><button type="button" class="passo" id="limpar" hidden>× {T("Limpar filtros", "Clear filters")}</button></div>
    <script>if (/[?&](q|ano|cor|tema|impressao|designer|formato|emissao)=[^&]/.test(location.search)) document.getElementById("limpar").hidden = false;</script>
  </div>
</section>
{bloco_busca(selos, anos)}
{ficha_html().replace('<dialog class="ficha"', f'<dialog class="ficha" data-fichas="{L("/arquivo/fichas/")}"', 1)}
"""
    return pagina(f"{T('Arquivo', 'Archive')} · {NOME}", T(f"Todos os selos {DESC_TIPOS} do Brasil, 1900–2000: busca por título, ano, RHM, tema ou designer.",
                  f"All {DESC_TIPOS} stamps of Brazil, 1900–2000: search by title, year, RHM, theme or designer."),
                  "/arquivo/", corpo, css, js, secao="arquivo")


def redireciona(destino):
    """Página que leva para outro endereço (mantém ?filtros e #ficha)."""
    return f"""<!doctype html><html lang="{T("pt-BR", "en")}"><head><meta charset="utf-8">
<title>{NOME}</title><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={L(destino)}">
<script>location.replace("{L(destino)}" + location.search + location.hash)</script>
</head><body><a href="{L(destino)}">{T("Continuar", "Continue")}</a></body></html>"""


def pagina_404(css):
    corpo = f"""
<section class="capa"><div>
  <p class="rotulo">{T("Erro 404", "Error 404")}</p>
  <h1>{T("Ops.", "Oops.")}</h1>
  <p class="sub">{T("Esta página não existe.", "This page does not exist.")} <a href="{L("/arquivo/")}">{T("Ir para o arquivo", "Go to the archive")}</a>.</p>
</div></section>
"""
    return pagina(f"{T('Página não encontrada', 'Page not found')} · {NOME}", T("Página não encontrada.", "Page not found."), "/404.html", corpo, css)


def pagina_sem_conexao(css):
    """Mostrada pelo app instalado (service worker) quando não há internet e a página não está guardada."""
    corpo = f"""
<section class="capa"><div>
  <p class="rotulo">{T("Sem conexão", "Offline")}</p>
  <h1>{T("Você está sem internet.", "You are offline.")}</h1>
  <p class="sub">{T("As páginas que você já abriu continuam disponíveis. Esta ainda não foi guardada.", "Pages you have already opened are still available. This one has not been saved yet.")} <a href="javascript:location.reload()">{T("Tentar de novo", "Try again")}</a>.</p>
</div></section>
"""
    return pagina(f"{T('Sem conexão', 'Offline')} · {NOME}", T("Sem conexão.", "Offline."), "/sem-conexao.html", corpo, css)


def manifesto():
    """Manifesto do app (instalar no Android/Chrome); um por idioma, para o app abrir no idioma certo."""
    icone = lambda nome, lado, uso: {"src": f"{BASE}/icones/{nome}", "sizes": f"{lado}x{lado}", "type": "image/png", "purpose": uso}
    return json.dumps({
        "id": L("/"), "lang": T("pt-BR", "en"), "dir": "ltr",
        "name": f"{NOME} · {T('Arquivo Visual da Filatelia Brasileira', 'Visual Archive of Brazilian Philately')}",
        "short_name": NOME,
        "description": T("A arte gráfica e a memória postal do Brasil entre 1900 e 2000.",
                         "The graphic art and postal memory of Brazil between 1900 and 2000."),
        "start_url": L("/"), "scope": BASE + "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": "#ffffff",
        "icons": [icone("icone-192.png", 192, "any"), icone("icone-512.png", 512, "any"),
                  icone("icone-mascaravel-512.png", 512, "maskable")],
    }, ensure_ascii=False, indent=1)


SW_JS = """// gerado pelo build.py: app instalável (páginas já vistas funcionam sem internet)
const V = "%(versao)s", BASE = "%(base)s";
const FIXO = "brstamps-fixo-" + V, PAGINAS = "brstamps-paginas", IMAGENS = "brstamps-imagens";
const SEM_CONEXAO = { pt: BASE + "/sem-conexao.html", en: BASE + "/en/sem-conexao.html" };
const LIMITE = { [PAGINAS]: 80, [IMAGENS]: 600 };
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(FIXO).then((c) => c.addAll([SEM_CONEXAO.pt, SEM_CONEXAO.en, %(assets)s])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("brstamps-fixo-") && k !== FIXO).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
async function guarda(nome, req, resp) {
  const c = await caches.open(nome);
  await c.put(req, resp);
  const ks = await c.keys();
  for (let i = 0; i < ks.length - LIMITE[nome]; i++) await c.delete(ks[i]);   // tira os mais antigos
}
self.addEventListener("fetch", (e) => {
  const req = e.request, u = new URL(req.url);
  if (req.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith(BASE + "/admin")) return;
  if (req.mode === "navigate") {   // páginas: sempre da internet; sem internet, a cópia guardada
    e.respondWith(fetch(req).then((r) => { if (r.ok) guarda(PAGINAS, req, r.clone()); return r; })
      .catch(async () => (await caches.match(req)) || caches.match(u.pathname.startsWith(BASE + "/en/") ? SEM_CONEXAO.en : SEM_CONEXAO.pt)));
    return;
  }
  const fixo = u.pathname.startsWith(BASE + "/assets/"), img = u.pathname.startsWith(BASE + "/img/");
  if (!fixo && !img) return;   // nome com hash: nunca muda, pode vir do cache
  e.respondWith(caches.match(req).then((r) => r || fetch(req).then((r2) => {
    if (r2.ok) { if (img) guarda(IMAGENS, req, r2.clone()); else caches.open(FIXO).then((c) => c.put(req, r2.clone())); }
    return r2;
  })));
});
"""


# ------------------------------------------------------------------ conteúdo (Markdown)
CONTEUDO = RAIZ / "conteudo"
MESES_EN = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def compacto(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def le_md(arq):
    """Lê um .md com cabeçalho entre --- (chave: valor; listas com '- item')."""
    texto = arq.read_text(encoding="utf-8")
    meta, corpo = {}, texto
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", texto, re.S)
    if m:
        cab, corpo = m.group(1), m.group(2)
        chave = None
        for linha in cab.splitlines():
            if re.match(r"^\s*-\s+", linha) and chave:
                meta.setdefault(chave, [])
                if isinstance(meta[chave], str):
                    meta[chave] = [meta[chave]] if meta[chave] else []
                meta[chave].append(re.sub(r"^\s*-\s+", "", linha).strip())
            elif ":" in linha:
                chave, valor = linha.split(":", 1)
                chave = chave.strip().lower()
                meta[chave] = valor.strip()
    meta["slug"] = arq.stem
    return meta, corpo.strip()


def lista_rhm(valor):
    if isinstance(valor, list):
        itens = valor
    else:
        itens = re.split(r"[,\s]+", valor or "")
    return [i.strip() for i in itens if i.strip()]


def data_extenso(iso):
    try:
        a, m, d = (int(x) for x in iso.split("-"))
        return f"{MESES_EN[m - 1]} {d}, {a}" if LANG == "en" else f"{d} de {MESES[m - 1]} de {a}"
    except Exception:
        return iso


def inline(t):
    t = e(t, quote=False)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}" loading="lazy">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: f'<a href="{L(m.group(2)) if m.group(2).startswith("/") else m.group(2)}">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def cartao_link(s):
    """Cartão que leva à página do ano com a ficha aberta (textos)."""
    rw, rh, _ = escala(s)
    return f"""<a class="selo {'tem' if 'meu' in s else 'falta'}" data-slug="{e(s['slug'])}" href="{L("/ano/%s/" % s['ano'])}#{s['slug']}">
  <span class="selo-img" style="--rw:{rw:.2f}%;--rh:{rh:.2f}%">{img_tag(s)}</span>
  <span class="selo-info">
    <span class="selo-meta"><span class="selo-rhm">{e('RHM ' + s['rhm']) if s['rhm'] else '—'}</span><span class="selo-tipo">{s['ano']}</span></span>
    <span class="selo-titulo">{e(s['titulo'])}</span>
  </span>
</a>"""


def md(texto, por_rhm, avisos, origem):
    """Markdown simples -> HTML. {{selo C-92}} / {{selos C-91 C-92}} inserem selos;
    {{figura nome | legenda}} insere conteudo/textos/figuras/nome.svg."""
    blocos = re.split(r"\n\s*\n", texto.strip())
    saida = []
    for b in blocos:
        b = b.strip("\n")
        if not b.strip():
            continue
        # tabela Markdown simples: | a | b |, linha |---|---|, linhas de dados
        linhas_t = b.strip().splitlines()
        if len(linhas_t) >= 2 and all(l.strip().startswith("|") for l in linhas_t) \
                and re.fullmatch(r"\|?[\s:|-]+\|?", linhas_t[1].strip()):
            cel = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
            cab = "".join(f"<th>{inline(c)}</th>" for c in cel(linhas_t[0]))
            corpo_t = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cel(l)) + "</tr>" for l in linhas_t[2:])
            saida.append(f'<div class="tabela"><table><thead><tr>{cab}</tr></thead><tbody>{corpo_t}</tbody></table></div>')
            continue
        # {{box Título | texto}}: box de fundo branco e fio cinza
        bx = re.fullmatch(r"\s*\{\{\s*box\s+(.+?)\s*\|\s*(.+?)\s*\}\}\s*", b, re.S)
        if bx:
            saida.append(f'<div class="box-texto"><h3>{inline(bx.group(1))}</h3>'
                         f'<p>{inline(" ".join(bx.group(2).split()))}</p></div>')
            continue
        fg = re.fullmatch(r"\s*\{\{\s*figura\s+([\w-]+)\s*(?:\|\s*(.+?))?\s*\}\}\s*", b, re.S)
        if fg:                                   # {{figura nome | legenda}}: SVG de conteudo/textos/figuras
            arq = CONTEUDO / "textos" / "figuras" / f"{fg.group(1)}.svg"
            arq_en = CONTEUDO / "textos" / "figuras" / "en" / f"{fg.group(1)}.svg"
            if LANG == "en" and arq_en.exists():
                arq = arq_en
            if arq.exists():
                leg = f"<figcaption>{inline(' '.join(fg.group(2).split()))}</figcaption>" if fg.group(2) else ""
                saida.append(f'<figure class="figura">{arq.read_text(encoding="utf-8").strip()}{leg}</figure>')
            else:
                avisos.append(f"{origem}: figura {fg.group(1)} não encontrada")
            continue
        sc = re.fullmatch(r"\s*\{\{\s*selos?\s+(.+?)\s*\}\}\s*", b, re.S)
        if sc:
            cards = []
            for cod in lista_rhm(sc.group(1)):
                s = por_rhm.get(compacto(cod))
                if s:
                    cards.append(f"<li>{cartao_link(s)}</li>")
                else:
                    avisos.append(f"{origem}: RHM {cod} não encontrado")
            if cards:
                saida.append(f'<ul class="selos-texto n{min(len(cards), 4)}">{"".join(cards)}</ul>')
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", b)
        if m and "\n" not in b:
            n = min(len(m.group(1)) + 1, 4)          # # vira h2 (o h1 é o título)
            saida.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
        elif re.fullmatch(r"\s*(-{3,}|\*{3,})\s*", b):
            saida.append("<hr>")
        elif all(re.match(r"^\s*>", l) for l in b.splitlines()):
            q = " ".join(re.sub(r"^\s*>\s?", "", l) for l in b.splitlines())
            saida.append(f"<blockquote><p>{inline(q)}</p></blockquote>")
        elif all(re.match(r"^\s*[-*]\s+", l) for l in b.splitlines()):
            itens = "".join("<li>" + inline(re.sub(r"^\s*[-*]\s+", "", l)) + "</li>" for l in b.splitlines())
            saida.append(f"<ul>{itens}</ul>")
        elif all(re.match(r"^\s*\d+[.)]\s+", l) for l in b.splitlines()):
            itens = "".join("<li>" + inline(re.sub(r"^\s*\d+[.)]\s+", "", l)) + "</li>" for l in b.splitlines())
            saida.append(f"<ol>{itens}</ol>")
        else:
            # linhas seguidas = um parágrafo; dois espaços no fim da linha = quebra
            partes = re.split(r" {2,}\n", b)
            saida.append("<p>" + "<br>".join(inline(" ".join(x.split())) for x in partes) + "</p>")
    return "\n".join(saida)


MINUSCULAS = {"a", "à", "ao", "aos", "as", "às", "o", "os", "e", "de", "da", "das", "do", "dos",
              "em", "na", "nas", "no", "nos", "num", "numa", "por", "pela", "pelas", "pelo", "pelos",
              "para", "com", "sem", "sob", "um", "uma", "ou"}


def title_case(t):
    """Títulos de coleções e textos em Title Case, no padrão do português:
    "Arte brasileira em selos" -> "Arte Brasileira em Selos" (artigos, preposições e conjunções
    em minúscula, menos na 1ª palavra; siglas e palavras com maiúscula no meio ficam como estão)."""
    def palavra(w, primeira):
        if any(c.isupper() for c in w[1:]) or not w[:1].isalpha():
            return w
        if not primeira and w.lower() in MINUSCULAS:
            return w.lower()
        return "-".join(p[:1].upper() + p[1:] for p in w.split("-"))
    ws = t.split()   # depois de ":" a palavra volta a ser "primeira" (Subtítulo: Os Tipos…)
    return " ".join(palavra(w, i == 0 or ws[i - 1].endswith(":")) for i, w in enumerate(ws))


def le_pasta(nome):
    pasta = CONTEUDO / nome
    itens = [le_md(a) for a in sorted(pasta.glob("*.md"))] if pasta.exists() else []
    for meta, _ in itens:
        if meta.get("titulo"):
            meta["titulo"] = title_case(meta["titulo"])
    return itens


def le_en(secao, meta, corpo):
    """Versão em inglês de um .md (conteudo/en/<seção>/<mesmo nome>.md): o cabeçalho em inglês
    vence o português (título, resumo, descrição, chamada); o resto (selos, capa, data) vem do
    português. Sem o arquivo em inglês, fica o texto em português."""
    arq = CONTEUDO / "en" / secao / f"{meta['slug']}.md"
    if not arq.exists():
        return meta, corpo, False
    m_en, c_en = le_md(arq)
    novo = dict(meta)
    novo.update({k: v for k, v in m_en.items() if k != "slug"})
    return novo, c_en, True


def og_colecao(meta, selos_c, por_rhm):
    """Imagem de compartilhamento da coleção: o selo da capa sobre a cor do cartão (como na página
    de Coleções). Capa fora do acervo: a imagem padrão."""
    capa = capa_img(meta, selos_c, por_rhm)
    if not capa or "meu" not in capa:
        return ""
    fundo = str(meta.get("fundo") or capa.get("tom") or "#e9ece9").strip()
    return og_imagem(f"colecao-{meta['slug']}", [capa], fundo=fundo)


def capa_img(meta, selos_lista, por_rhm):
    s = por_rhm.get(compacto(meta.get("capa", ""))) if meta.get("capa") else None
    if not s:
        s = next((x for x in selos_lista if "meu" in x), selos_lista[0] if selos_lista else None)
    return s


def tinta(hexa):
    """Cor do texto sobre o fundo: escura em fundo claro, branca em fundo escuro."""
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    lum = .2126 * lin(r) + .7152 * lin(g) + .0722 * lin(b)
    return "#14201c" if lum > .32 else "#ffffff"


def cartoes_colecoes(colecoes):
    """<ul> com os cartões das coleções (página de Coleções e home): bloco na cor do selo da capa
    (campo "fundo: #rrggbb" no .md força outra cor), selo no alto à direita, título embaixo à esquerda."""
    cards = []
    for meta, selos_c, capa in colecoes:
        fundo = str(meta.get("fundo") or (capa or {}).get("tom") or "#e9ece9").strip()
        img = f'<span class="cartao-colecao-selo">{img_tag(capa)}</span>' if capa else ""
        cards.append(f"""<li><a class="cartao-colecao {'tem' if capa and 'meu' in capa else 'falta'}" href="{L("/colecoes/%s/" % meta['slug'])}">
  <span class="cartao-colecao-capa" style="--fundo:{e(fundo)};--tinta:{tinta(fundo)}">
    {img}
    <span class="cartao-colecao-titulo">{e(meta.get('titulo', meta['slug']))}</span>
  </span>
  <span class="cartao-colecao-info">
    <span class="rotulo">{plural(len(selos_c), T('selo', 'stamp'), T('selos', 'stamps'))}</span>
    {f'<span class="cartao-colecao-desc">{e(meta["descricao"])}</span>' if meta.get('descricao') else ''}
  </span>
</a></li>""")
    if not cards:
        return f'<p class="vazio-msg">{T("Nenhuma coleção publicada ainda.", "No collections published yet.")}</p>'
    return f'<ul class="colecoes">{"".join(cards)}</ul>'


def pagina_colecoes(colecoes, css):
    corpo = f"""
<section class="capa"><div>
  <p class="rotulo">{T("Coleções", "Collections")}</p>
  <h1 class="h1-medio">{T("Coleções temáticas", "Thematic Collections")}</h1>
  <p class="sub">{T("Recortes do arquivo por tema, época ou história.", "Selections from the archive by theme, period or story.")}</p>
</div></section>
{cartoes_colecoes(colecoes)}
"""
    return pagina(f"{T('Coleções', 'Collections')} · {NOME}", T(f"Coleções temáticas de selos {DESC_TIPOS} do Brasil.",
                  f"Thematic collections of {DESC_TIPOS} stamps of Brazil."),
                  "/colecoes/", corpo, css, secao="colecoes")


def pagina_colecao(meta, corpo_md, selos_c, por_rhm, avisos, css, js):
    titulo = meta.get("titulo", meta["slug"])
    texto = md(corpo_md, por_rhm, avisos, f"colecoes/{meta['slug']}.md") if corpo_md else ""
    dados = json.dumps([dados_modal(s) for s in selos_c], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    corpo = f"""
<a class="voltar" href="{L("/colecoes/")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>{T("Voltar", "Back")}</a>
<section class="capa"><div>
  <p class="rotulo">{T("Coleção", "Collection")}</p>
  <h1 class="h1-medio">{e(titulo)}</h1>
  {f'<p class="sub">{e(meta["descricao"])}</p>' if meta.get('descricao') else ''}
</div></section>
{numeros(selos_c, (T('selo', 'stamp'), T('selos', 'stamps')))}
{f'<div class="texto texto-colecao">{texto}</div>' if texto else ''}
<div class="vista">
  <label class="ordenar"><span>{T("Ordenar", "Sort")}</span>
    <select id="f-ordem" aria-label="{T("Ordenar", "Sort")}" data-ordena-grade>
      <option value="antigo">{T("Mais antigo", "Oldest first")}</option>
      <option value="recente">{T("Mais recente", "Newest first")}</option>
      <option value="alfa">{T("Ordem alfabética", "Alphabetical")}</option>
    </select></label>
  <p class="resultado-total">{plural(len(selos_c), T('selo', 'stamp'), T('selos', 'stamps'))}</p>
</div>
<ul class="grade">
{''.join(cartao(s, i, mostra_ano=True) for i, s in enumerate(sorted(selos_c, key=lambda s: s["data"] or f"{s['ano']}-99")))}
</ul>
{ficha_html()}
<script id="dados" type="application/json">{dados}</script>
"""
    return pagina(f"{titulo} · {T('Coleções', 'Collections')} · {NOME}", meta.get("descricao") or f"{T('Coleção', 'Collection')} {titulo}: {plural(len(selos_c), T('selo', 'stamp'), T('selos', 'stamps'))}.",
                  f"/colecoes/{meta['slug']}/", corpo, css, js, secao="colecoes", imagem=og_colecao(meta, selos_c, por_rhm))


# páginas de conferência dos selos que as Configurações escondem (ícone ⓘ em cada item)
LISTAS_AJUSTES_EN = {
    "variantes": ("Variants", "Stamps with a letter after the number (C-996A): paper, perforation or color variations of a main stamp."),
    "avulsos": ("Singles", "Stamps separated from a se-tenant strip (C-939, C-940…), which by default appear only as the strip (C-939-944)."),
    "destacados": ("Detached Stamps", "Stamps cut from a souvenir sheet (C-848, from B-36), which by default appear only as the sheet."),
}
LISTAS_AJUSTES = {
    "variantes": ("Variantes", "variante",
                  "Selos com letra depois do código (C-996A): variações de papel, picote ou cor de um selo principal."),
    "avulsos": ("Avulsos", "avulso",
                "Selos desmembrados de uma faixa (C-939, C-940…), que no padrão aparecem só como o selo em faixa (C-939-944)."),
    "destacados": ("Selos destacados", "destacado",
                   "Selos recortados de um bloco ou folha de lembrança (C-848, do B-36), que no padrão aparecem só como o bloco."),
}


def pagina_lista_ajuste(chave, selos, css, js):
    titulo, campo, desc = LISTAS_AJUSTES[chave]
    if LANG == "en":
        titulo, desc = LISTAS_AJUSTES_EN[chave]
    lista = sorted((s for s in selos if s.get(campo)),
                   key=lambda s: (s["data"] or f"{s['ano']}-99", s["rhm"]))
    dados = json.dumps([dados_modal(s) for s in lista], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    corpo = f"""
<a class="voltar" href="{L("/arquivo/")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>{T("Voltar", "Back")}</a>
<section class="capa"><div>
  <p class="rotulo">{T("Configurações", "Settings")}</p>
  <h1 class="h1-medio">{e(titulo)}</h1>
  <p class="sub">{e(desc)}</p>
</div></section>
{numeros(lista, (T('selo', 'stamp'), T('selos', 'stamps')), fixo=True)}
<div class="vista">
  <label class="ordenar"><span>{T("Ordenar", "Sort")}</span>
    <select id="f-ordem" aria-label="{T("Ordenar", "Sort")}" data-ordena-grade>
      <option value="antigo">{T("Mais antigo", "Oldest first")}</option>
      <option value="recente">{T("Mais recente", "Newest first")}</option>
      <option value="alfa">{T("Ordem alfabética", "Alphabetical")}</option>
    </select></label>
  <p class="resultado-total">{plural(len(lista), T('selo', 'stamp'), T('selos', 'stamps'))}</p>
</div>
<ul class="grade">
{''.join(cartao(s, i, mostra_ano=True) for i, s in enumerate(lista))}
</ul>
{ficha_html()}
<script id="dados" type="application/json">{dados}</script>
"""
    return pagina(f"{titulo} · {NOME}", desc, f"/{chave}/", corpo, css, js, secao="arquivo")


def itens_textos(textos, por_rhm):
    """<ul> com as chamadas dos textos (página de Textos e home)."""
    itens = []
    for meta, _ in textos:
        capa = por_rhm.get(compacto(meta.get("capa", ""))) if meta.get("capa") else None
        img = ""
        if capa:
            rw, rh, _ = escala(capa)
            img = f'<span class="selo-img {"tem" if "meu" in capa else "falta"}" style="--rw:{rw:.2f}%;--rh:{rh:.2f}%">{img_tag(capa)}</span>'
        itens.append(f"""<li><a class="item-texto" href="{L("/textos/%s/" % meta['slug'])}">
  {img}
  <span class="item-texto-info">
    <span class="rotulo">{e(data_extenso(meta.get('data', '')))}</span>
    <span class="item-texto-titulo">{e(meta.get('titulo', meta['slug']))}</span>
    {f'<span class="item-texto-resumo">{e(meta["resumo"])}</span>' if meta.get('resumo') else ''}
  </span>
</a></li>""")
    if not itens:
        return f'<p class="vazio-msg">{T("Nenhum texto publicado ainda.", "No articles published yet.")}</p>'
    return f'<ul class="lista-textos">{"".join(itens)}</ul>'


def pagina_textos(textos, por_rhm, css):
    corpo = f"""
<section class="capa"><div>
  <p class="rotulo">{T("Textos", "Articles")}</p>
  <h1 class="h1-medio">{T("Artigos sobre Selos e Filatelia", "Articles on Stamps and Philately")}</h1>
  <p class="sub">{T("Análises que atravessam o arquivo para entender o selo brasileiro como peça de design: formatos, técnicas de impressão, tipos de emissão, cores e lettering, contados com os números e as imagens do acervo.",
                    "Studies that cut across the archive to read the Brazilian stamp as a piece of design: formats, printing techniques, issue types, color and lettering, told through the numbers and images of the holdings.")}</p>
</div></section>
{itens_textos(textos, por_rhm)}
"""
    return pagina(f"{T('Artigos sobre Selos e Filatelia', 'Articles on Stamps and Philately')} · {NOME}",
                  T(f"Artigos sobre selos {DESC_TIPOS} do Brasil e filatelia: formatos, impressão, tipos de emissão e design.",
                    f"Articles on Brazilian {DESC_TIPOS} stamps and philately: formats, printing, issue types and design."),
                  "/textos/", corpo, css, secao="textos")


# "proporcao: sim" no cabeçalho de um texto: box pedindo para ligar a Proporção real
AVISO_PROPORCAO_EN = """<div class="aviso-proporcao" id="aviso-proporcao">
    <p>To see the stamps in this article at their ideal reading size, turn on <b>True proportion</b> in the settings (the gear at the top of the page). Each stamp then appears at the right size relative to the others.</p>
    <button type="button" class="btn-proporcao" id="aviso-proporcao-btn">Turn on True proportion</button>
  </div>"""
AVISO_PROPORCAO = """<div class="aviso-proporcao" id="aviso-proporcao">
    <p>Para ver os selos deste texto no tamanho ideal de leitura, ative a <b>Proporção real</b> nas configurações (a engrenagem no alto da página). Assim cada selo aparece no tamanho certo em relação aos outros.</p>
    <button type="button" class="btn-proporcao" id="aviso-proporcao-btn">Ativar Proporção real</button>
  </div>"""


def pagina_texto(meta, corpo_md, por_rhm, avisos, css, js):
    titulo = meta.get("titulo", meta["slug"])
    texto = md(corpo_md, por_rhm, avisos, f"textos/{meta['slug']}.md")
    # ficha (modal) dos selos citados: navega só entre eles, na ordem em que aparecem no texto
    por_slug = {s["slug"]: s for s in por_rhm.values()}
    slugs = list(dict.fromkeys(re.findall(r'class="selo [^"]*" data-slug="([^"]+)"', texto)))
    dados = json.dumps([dados_modal(por_slug[x]) for x in slugs if x in por_slug], ensure_ascii=False,
                       separators=(",", ":")).replace("</", "<\\/")
    modal = f'{ficha_html()}\n<script id="dados" type="application/json">{dados}</script>' if slugs else ""
    corpo = f"""
<a class="voltar" href="{L("/textos/")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>{T("Voltar", "Back")}</a>
<article class="artigo">
  <header class="artigo-topo">
    <p class="rotulo">{e(data_extenso(meta.get('data', '')))}</p>
    <h1>{e(titulo)}</h1>
    {f'<p class="artigo-resumo">{e(meta["resumo"])}</p>' if meta.get('resumo') else ''}
  </header>
  {T(AVISO_PROPORCAO, AVISO_PROPORCAO_EN) if meta.get('proporcao') else ''}
  <div class="texto">{texto}</div>
  <p class="artigo-volta"><a href="{L("/textos/")}">← {T("Todos os textos", "All articles")}</a></p>
</article>
{modal}
"""
    citados = [por_slug[x] for x in slugs if x in por_slug and "meu" in por_slug[x]][:3]
    return pagina(f"{titulo} · {T('Textos', 'Articles')} · {NOME}", meta.get("resumo") or titulo,
                  f"/textos/{meta['slug']}/", corpo, css, js if slugs else None, secao="textos",
                  imagem=og_imagem(f"texto-{meta['slug']}", citados), tipo_og="article")


def pagina_simples(secao, meta, corpo_md, por_rhm, avisos, css):
    titulo = meta.get("titulo", secao.capitalize())
    texto = md(corpo_md, por_rhm, avisos, f"paginas/{secao}.md")
    corpo = f"""
<section class="capa"><div>
  <p class="rotulo">{e(titulo)}</p>
  <h1 class="h1-medio">{e(meta.get('chamada', titulo))}</h1>
</div></section>
<article class="artigo artigo-pagina"><div class="texto">{texto}</div></article>
"""
    return pagina(f"{titulo} · {NOME}", meta.get("descricao") or titulo, f"/{secao}/", corpo, css, secao=secao)


def config_admin():
    return f"""<section class="config" id="config" hidden>
  <h1>Admin</h1>
  <div id="cfg-login" hidden>
    <p>Digite a senha do admin.</p>
    <label>Senha<input id="cfg-senha" type="password" autocomplete="current-password"></label>
    <p><button class="btn" id="cfg-entrar">Entrar</button></p>
    <p class="cfg-esqueci"><a href="#" id="cfg-esqueci">Esqueci a senha</a></p>
  </div>
  <div id="cfg-novo" hidden>
    <h2 id="cfg-titulo-novo">Configurar o admin</h2>
    <div id="cfg-token-bloco">
      <p>Cole o token do GitHub deste site. Ele fica guardado criptografado neste navegador, e só abre com a sua senha.</p>
      <ol>
        <li>No GitHub: <b>Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token</b>.</li>
        <li>Repository access: <b>Only select repositories</b> → <code>{e(REPO)}</code>.</li>
        <li>Permissions: <b>Actions</b> e <b>Contents</b> em <b>Read and write</b>.</li>
      </ol>
      <label>Token<input id="cfg-token" type="password" autocomplete="off" placeholder="github_pat_…"></label>
    </div>
    <label>Senha (mínimo de 8 caracteres)<input id="cfg-nova" type="password" autocomplete="new-password"></label>
    <label>Repita a senha<input id="cfg-conf" type="password" autocomplete="new-password"></label>
    <p><button class="btn" id="cfg-salvar">Salvar e entrar</button></p>
  </div>
  <p class="status" id="cfg-status"></p>
  <p class="versao-admin" title="Versão publicada (commit {VERSAO_COMPLETA})">Versão {VERSAO}</p>
</section>"""


def menu_admin(atual):
    itens = [("Coleções", "/admin/"), ("Cores", "/admin/cores/"), ("Faltantes", "/admin/faltam/")]
    cur = ' aria-current="page"'
    links = "".join(f'<a href="{BASE}{h}"{cur if n == atual else ""}>{n}</a>' for n, h in itens)
    return f'<nav class="menu-admin">{links}</nav>'


def cabeca_admin(titulo, css, js):
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{titulo} · Admin · {NOME}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400..700&display=swap">
<link rel="stylesheet" href="{css}">
<script src="{ADMIN_COFRE_JS}" defer></script>
<script src="{js}" defer></script>
</head>
<body data-base="{BASE}" data-repo="{REPO}">
"""


def pagina_admin_cores(css, js):
    bolas = "".join(f'<button class="cor-opcao" data-cor="{c}"><span class="bola" style="background:{HEX_COR[c]}"></span>{c}<span class="pct"></span></button>' for c in CORES)
    filtro = "".join(f'<option value="{c}">{c}</option>' for c in CORES)
    return cabeca_admin("Edição de Cores", css, js) + config_admin() + f"""
<div class="app app-cores" id="app" hidden>
  <main>
    <nav class="abas">
      {menu_admin("Cores")}
      <div class="acoes filtros-cores">
        <label class="ordenar-cores">Ordenar<select id="cc-ordem">
          <option value="recentes">Últimos adicionados</option>
          <option value="rhm">Ordem RHM</option>
          <option value="melhor">Melhor color match</option>
          <option value="pior">Pior color match</option>
        </select></label>
        <input id="cc-busca" placeholder="Título, RHM ou ano">
        <select id="cc-cor"><option value="">Todas as cores</option>{filtro}</select>
      </div>
      <div class="conta"><button id="trocar-token">Trocar token</button></div>
    </nav>
    <p class="status cc-status" id="cc-status"></p>
    <ul class="grade grade-cores" id="grade"></ul>
    <footer class="rodape-admin"><p class="versao-admin" title="Versão publicada (commit {VERSAO_COMPLETA})">Versão {VERSAO}</p></footer>
  </main>
</div>

<dialog class="editor-cor" id="editor">
  <header><div><b id="ed-titulo"></b><span id="ed-meta"></span></div><button id="ed-fechar" aria-label="Fechar">×</button></header>
  <div class="ed-corpo">
    <span class="ed-img"><img id="ed-img" alt=""></span>
    <div>
      <p class="ed-rotulo">Cor predominante</p>
      <div class="cores-opcoes">{bolas}</div>
      <p class="status" id="ed-status"></p>
    </div>
  </div>
</dialog>
</body>
</html>
"""


def pagina_admin(css, js):
    return cabeca_admin("Coleções", css, js) + f"""
{config_admin()}

<div class="app" id="app" hidden>
  <aside class="painel">
    <header>{menu_admin("Coleções")}</header>

    <section class="bloco">
      <h2>Coleção</h2>
      <select id="escolha"><option value="">+ Nova coleção</option></select>
    </section>

    <section class="bloco">
      <h2>Pedir à IA</h2>
      <textarea id="pedido" maxlength="500" placeholder="Ex.: selos sobre futebol da década de 70"></textarea>
      <div class="btns"><button class="btn" id="b-ia"><span id="b-ia-txt">Gerar com IA</span></button><button class="btn claro" id="b-refazer" hidden title="Roda de novo o pedido desta coleção e mostra os selos que ela ainda não tem"><span id="b-refazer-txt">Refazer busca</span></button></div>
      <div class="chips" id="criterios"></div>
      <div class="status" id="st-ia"></div>
    </section>

    <section class="bloco">
      <h2>Buscar no arquivo</h2>
      <input id="busca" placeholder="Título, RHM, tema ou designer">
      <div class="linha">
        <label>Ano de<input id="f-de" type="number" min="1900" max="2000"></label>
        <label>Ano até<input id="f-ate" type="number" min="1900" max="2000"></label>
      </div>
      <div class="btns"><button class="btn claro" id="b-buscar">Buscar</button></div>
    </section>

    <section class="bloco">
      <h2>Dados da coleção</h2>
      <label>Título<input id="c-titulo"></label>
      <label>Endereço (nome do arquivo)<input id="c-slug" placeholder="gerado a partir do título"></label>
      <div class="linha">
        <label>Data<input id="c-data" type="date"></label>
        <label>Capa<input id="c-capa" readonly placeholder="★ num selo"></label>
      </div>
      <label>Descrição (uma frase)<input id="c-descricao"></label>
      <label>Texto de abertura (Markdown)<textarea id="c-texto" rows="5"></textarea></label>
      <div class="btns"><button class="btn claro" id="b-textos"><span id="b-textos-txt">Sugerir textos com IA</span></button></div>
      <div class="status" id="st-textos"></div>
    </section>

    <section class="bloco">
      <h2>Em inglês (/en/)</h2>
      <label>Título<input id="c-titulo-en"></label>
      <label>Descrição (uma frase)<input id="c-descricao-en"></label>
      <label>Texto de abertura (Markdown)<textarea id="c-texto-en" rows="5"></textarea></label>
      <div class="btns"><button class="btn claro" id="b-traduzir"><span id="b-traduzir-txt">Traduzir para inglês</span></button></div>
      <p class="dica">Se ficar vazio, a tradução é feita automaticamente ao publicar.</p>
      <div class="status" id="st-traduzir"></div>
    </section>

    <section class="bloco">
      <div class="btns"><button class="btn" id="b-publicar">Publicar coleção</button><button class="btn perigo" id="b-deletar" hidden>Deletar coleção</button></div>
      <div class="status" id="st-salvar"></div>
    </section>
    <footer class="rodape-admin"><p class="versao-admin" title="Versão publicada (commit {VERSAO_COMPLETA})">Versão {VERSAO}</p></footer>
  </aside>

  <main>
    <nav class="abas" role="tablist">
      <button class="aba" role="tab" id="aba-res" aria-selected="true">Resultados (<span id="n-res">0</span>)</button>
      <button class="aba" role="tab" id="aba-sel" aria-selected="false">Selecionados (<span id="n-sel">0</span>)</button>
      <div class="acoes">
        <button class="btn claro" id="b-todos">Marcar todos</button>
        <button class="btn claro" id="b-nenhum">Desmarcar todos</button>
      </div>
      <div class="conta"><button id="trocar-token">Trocar token</button></div>
    </nav>
    <div id="vazio" class="vazio"></div>
    <ul class="grade" id="grade"></ul>
  </main>
</div>
</body>
</html>
"""


def pagina_admin_faltam(css, js):
    """Selos que ainda faltam no acervo, com filtro de anos de seleção múltipla (só para o admin)."""
    return cabeca_admin("Selos Faltantes", css, js) + config_admin() + f"""
<div class="app" id="app" hidden>
  <aside class="painel">
    <header>{menu_admin("Faltantes")}</header>
    <section class="bloco">
      <h2>Anos</h2>
      <p class="dica">Clique nos anos para marcar ou desmarcar. Com <b>Shift</b>, marca o intervalo desde o último ano clicado. O nome da década marca a década inteira. Sem nenhum ano marcado, aparecem todos.</p>
      <div class="linha"><label>De<input id="f-de" type="number" min="1900" max="2000" placeholder="1950"></label><label>Até<input id="f-ate" type="number" min="1900" max="2000" placeholder="1955"></label></div>
      <div class="btns"><button class="btn claro" id="b-de-ate">Marcar período</button><button class="btn claro" id="b-limpar">Limpar anos</button></div>
      <div id="anos" class="anos"></div>
    </section>
    <section class="bloco">
      <h2>Emissão</h2>
      <select id="f-emissao">
        <option value="">Todas</option>
        <option value="0">Comemorativos</option>
        <option value="1">Aéreos</option>
        <option value="2">Semipostais</option>
        <option value="3">Taxa postal</option>
      </select>
    </section>
    <section class="bloco">
      <h2>Incluir também</h2>
      <label class="chk"><input type="checkbox" id="f-variantes"> Variantes (papel e filigrana)</label>
      <label class="chk"><input type="checkbox" id="f-avulsos"> Avulsos de se-tenant</label>
      <label class="chk"><input type="checkbox" id="f-destacados"> Selos destacados de blocos</label>
    </section>
    <section class="bloco">
      <div class="btns"><button class="btn" id="b-copiar" disabled>Copiar lista</button></div>
      <p class="dica">Copia só os códigos RHM, separados por vírgula: C-120, C-132, C-870.</p>
      <div class="status" id="st-copiar"></div>
    </section>
    <footer class="rodape-admin"><p class="versao-admin" title="Versão publicada (commit {VERSAO_COMPLETA})">Versão {VERSAO}</p></footer>
  </aside>
  <main>
    <nav class="abas"><b id="resumo" class="resumo-faltam"></b><div class="conta"><button id="trocar-token">Trocar token</button></div></nav>
    <div id="lista"></div>
  </main>
</div>
</body>
</html>
"""


# ------------------------------------------------------------------ main
def main():
    selos = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    # cor predominante escolhida à mão no /admin/cores/ (vence a análise automática)
    cores_manuais.aplica(selos)
    # selos sem código RHM ficam fora do site: são outra forma de um selo que já tem código
    # (tira se-tenant, selo de folhinha avulso, painel completo, variante de papel/picote).
    # Exceção: se um deles estiver no acervo, aparece (para a foto não sumir sem aviso).
    sem_rhm = [s for s in selos if not s["rhm"] and "meu" not in s]
    selos = [s for s in selos if s["rhm"] or "meu" in s]
    marca_variantes(selos)
    marca_avulsos(selos)
    por_ano = defaultdict(list)
    for s in selos:
        por_ano[s["ano"]].append(s)
    anos = sorted(por_ano)

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(PUBLIC, DIST)
    global AJUSTES_JS, ANOS_COMPLETOS, ADMIN_COFRE_JS
    ANOS_COMPLETOS = {a for a in anos if ano_completo(por_ano[a])}
    css, js, js_busca = asset("estilo.css"), asset("app.js"), asset("busca.js")
    AJUSTES_JS = asset("ajustes.js")
    ADMIN_COFRE_JS = asset("admin-cofre.js")

    # endereço em inglês de coleções e textos: campo "url:" do .md em inglês (senão, o mesmo slug)
    for secao in ("colecoes", "textos"):
        for arq in sorted((CONTEUDO / "en" / secao).glob("*.md")):
            url = le_md(arq)[0].get("url")
            if url:
                SLUGS_EN[(secao, arq.stem)] = url
    sem_dados = []
    escolhe_selos_do_dia(selos)
    for lang in IDIOMAS:
        usa_idioma(lang)
        gera_idioma(selos if lang == "pt" else selos_em_ingles(selos), por_ano, anos, css, js, js_busca, sem_dados)
    usa_idioma("pt")
    gera_og_pendentes()
    # service worker na raiz (vale para /en/ também)
    grava(DIST / "sw.js", SW_JS % {"versao": hashlib.sha1(f"{VERSAO_COMPLETA}{css}{AJUSTES_JS}".encode()).hexdigest()[:10],
                                   "base": BASE, "assets": ", ".join(json.dumps(a) for a in (css, AJUSTES_JS))})

    # admin: só em português
    grava(DIST / "admin" / "index.html", pagina_admin(asset("admin.css"), asset("admin.js")))
    grava(DIST / "admin" / "cores" / "index.html", pagina_admin_cores(asset("admin.css"), asset("admin-cores.js")))
    grava(DIST / "admin" / "faltam" / "index.html", pagina_admin_faltam(asset("admin.css"), asset("admin-faltam.js")))
    # dados do /admin/cores/: quando a foto entrou e quanto dela cai em cada cor (color match)
    dados_cores = {s["slug"]: [s["meu"].get("adicionado", 0), s["meu"].get("px", {})] for s in selos if "meu" in s}
    grava(DIST / "admin" / "cores" / "dados.json", json.dumps(dados_cores, ensure_ascii=False, separators=(",", ":")))
    print(f"  {len(sem_rhm)} selos sem RHM escondidos (repetem selos com código)")
    for a in sem_dados:
        print("  aviso:", a)
    print(f"Site gerado em {DIST}: {len(anos)} anos, {len(selos)} selos, "
          f"{sum('meu' in s for s in selos)} no acervo, em {len(IDIOMAS)} idiomas.")


def gera_idioma(selos, por_ano_pt, anos, css, js, js_busca, avisos):
    """Todas as páginas públicas no idioma da vez (LANG)."""
    global OG_PADRAO
    # imagem padrão de compartilhamento: a marca e os 3 últimos selos que entraram no acervo
    OG_PADRAO = og_imagem("brstamps", ultimos_adicionados(selos, 3), fundo="#ffffff", marca=True)
    por_slug = {s["slug"]: s for s in selos}
    por_ano = {a: [por_slug[s["slug"]] for s in ss] for a, ss in por_ano_pt.items()}
    en = LANG == "en"
    for a in anos:
        grava(destino(f"/ano/{a}/"), pagina_ano(a, por_ano[a], anos, css, [js, js_busca]))
    for s in selos:   # uma página por selo (link do Compartilhar, com a prévia do próprio selo)
        grava(destino(f"/selo/{s['slug']}/"), pagina_selo(s, css, js))
    grava(destino("/404.html"), pagina_404(css))
    grava(destino("/sem-conexao.html"), pagina_sem_conexao(css))
    grava(destino("/selo-do-dia.json"), selos_do_dia(selos))
    grava(destino("/manifest.webmanifest"), manifesto())
    grava(destino("/arquivo/indice.json"), indice_busca(selos))
    # fichas completas para o detalhe no Arquivo, uma por ano (/arquivo/fichas/1972.json): a ficha
    # baixa só o ano do selo aberto (o arquivo único tinha 2,7 MB, pesado no celular)
    for a in anos:
        grava(destino(f"/arquivo/fichas/{a}.json"),
              json.dumps([dados_modal(s) for s in selos if s["ano"] == a], ensure_ascii=False, separators=(",", ":")))
    grava(destino("/arquivo/"), pagina_arquivo(selos, anos, css, [js, js_busca]))
    grava(destino("/busca/"), redireciona("/arquivo/"))
    for chave in LISTAS_AJUSTES:
        grava(destino(f"/{chave}/"), pagina_lista_ajuste(chave, selos, css, js))

    # ---- conteúdo: coleções, textos e páginas
    por_rhm = {compacto(s["rhm"]): s for s in selos if s["rhm"]}
    aviso = lambda txt: avisos.append(f"[{LANG}] {txt}")
    sem_en = []
    colecoes = []
    for meta, corpo_md in le_pasta("colecoes"):
        if en:
            meta, corpo_md, ok = le_en("colecoes", meta, corpo_md)
            ok or sem_en.append(f"colecoes/{meta['slug']}")
        selos_c = []
        for cod in lista_rhm(meta.get("selos", "")):
            s = por_rhm.get(compacto(cod))
            if s:
                selos_c.append(s)
            elif not en:
                aviso(f"colecoes/{meta['slug']}.md: RHM {cod} não encontrado")
        colecoes.append((meta, selos_c, capa_img(meta, selos_c, por_rhm)))
        if not meta.get("data") and not en:
            aviso(f"colecoes/{meta['slug']}.md: sem 'data' (usada para ordenar)")
        grava(destino(f"/colecoes/{meta['slug']}/"),
              pagina_colecao(meta, corpo_md, selos_c, por_rhm, [] if en else avisos, css, js))
    # mais recentes primeiro (campo data: AAAA-MM-DD)
    colecoes.sort(key=lambda c: c[0].get("data", ""), reverse=True)
    grava(destino("/colecoes/"), pagina_colecoes(colecoes, css))

    # "rascunho: sim" no cabeçalho: o texto só entra com RASCUNHOS=1 (prévia local, nunca no site)
    textos = []
    for meta, corpo_md in le_pasta("textos"):
        if meta.get("rascunho") and not os.environ.get("RASCUNHOS"):
            continue
        if en:
            meta, corpo_md, ok = le_en("textos", meta, corpo_md)
            ok or sem_en.append(f"textos/{meta['slug']}")
        textos.append((meta, corpo_md))
    textos.sort(key=lambda t: t[0].get("data", ""), reverse=True)
    for meta, corpo_md in textos:
        grava(destino(f"/textos/{meta['slug']}/"), pagina_texto(meta, corpo_md, por_rhm, avisos, css, js))
    grava(destino("/textos/"), pagina_textos(textos, por_rhm, css))

    for secao in ("sobre", "contato"):
        arq = CONTEUDO / "paginas" / f"{secao}.md"
        meta, corpo_md = le_md(arq) if arq.exists() else ({"slug": secao}, "Em breve.")
        if en:
            meta, corpo_md, ok = le_en("paginas", meta, corpo_md)
            ok or secao != "sobre" or sem_en.append(f"paginas/{secao}")
        grava(destino(f"/{secao}/"), pagina_simples(secao, meta, corpo_md, por_rhm, avisos, css))
    grava(destino("/"), pagina_inicio(selos, colecoes, textos, por_rhm, css, js))
    for x in sem_en:
        aviso(f"{x}: sem versão em inglês (ficou o texto em português)")

    if SITE_URL:
        caminhos = (["/", "/arquivo/", "/colecoes/", "/textos/", "/sobre/"]
                    + [f"/ano/{a}/" for a in anos]
                    + [f"/colecoes/{m['slug']}/" for m, _, _ in colecoes]
                    + [f"/textos/{m['slug']}/" for m, _ in textos]
                    + [f"/selo/{s['slug']}/" for s in selos])
        grava(destino("/sitemap.xml"),
              '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
              + "".join(f"<url><loc>{SITE_URL}{L(c)[len(BASE):]}</loc></url>\n" for c in caminhos) + "</urlset>\n")
        if not en:
            grava(DIST / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\nSitemap: {SITE_URL}/en/sitemap.xml\n")

if __name__ == "__main__":
    main()
