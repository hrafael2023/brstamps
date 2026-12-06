"""Gera os gráficos e esquemas (SVG) do texto "Os formatos dos selos brasileiros"
a partir de data/selos.json. Rodar depois do importar.py, quando os dados mudarem:

    python3 tools/figuras_formatos.py          # português e inglês
    python3 tools/figuras_formatos.py --pt     # só português
    python3 tools/figuras_formatos.py --en     # só inglês

Saída: conteudo/textos/figuras/formatos-*.svg (entram no texto com {{figura nome}});
a versão em inglês vai para conteudo/textos/figuras/en/ (usada nas páginas /en/).
Base: selos individuais publicados, sem variantes; tamanho do catálogo (sem as pontas
do picote) ou, sem ele, a medida do scan menos 1,7 mm; selos sem medida ficam de fora.
"""
import collections
import json
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
ARGS = sys.argv[1:]
sys.argv = sys.argv[:1]
import build as B  # noqa: E402

SAIDA = RAIZ / "conteudo" / "textos" / "figuras"
OFF_SCAN = 1.7
PRINCIPAIS = [(41, 29), (44, 26), (40, 30), (38, 38)]
CORES = {(41, 29): "#0e6b4f", (44, 26): "#c58b2c", (40, 30): "#3d6fa6", (38, 38): "#b0514a", None: "#d3d8d2"}
COR_ORI = {"Horizontal": "#0e6b4f", "Vertical": "#3d6fa6", "Quadrado": "#c58b2c"}
INK, MUTED, LINE = "var(--ink)", "var(--muted)", "var(--line)"
FONTE = 0.85          # tamanho das letras dos gráficos (1 = o definido em cada figura)
EN = False            # True enquanto gera a versão em inglês


def L(pt, en):
    """Texto no idioma da figura sendo gerada."""
    return en if EN else pt


def dec(t):
    """Vírgula decimal em português, ponto em inglês."""
    return t if EN else t.replace(".", ",")


def num(v):
    return f"{v:,}" if EN else str(v)


def cm(x):
    return dec(f"{x / 10:.1f}")


def nome(f):
    return f"{cm(f[0])} × {cm(f[1])} cm"


def base():
    d = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    B.marca_variantes(d)
    B.marca_avulsos(d)
    out = []
    for s in d:
        if dict(s["ficha"]).get("Formato") != "Selo" or s.get("variante") or s["mm_fonte"] == "estimado":
            continue
        if s["mm_fonte"] == "losango":
            lado = round(s.get("mm_lado") or s["mm"][0] / 2 ** .5)
            out.append(dict(s=s, f=(lado, lado), ori="Losango", ano=s["ano"]))
            continue
        a, b = s["mm"]
        if s["mm_fonte"] == "scan":
            a, b = a - OFF_SCAN, b - OFF_SCAN
        a, b = round(a), round(b)
        ori = "Quadrado" if a == b else ("Horizontal" if a > b else "Vertical")
        out.append(dict(s=s, f=(max(a, b), min(a, b)), ori=ori, ano=s["ano"], w=a, h=b))
    return out


def svg(w, h, corpo, titulo):
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{titulo}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="inherit">{corpo}</svg>\n')


def txt(x, y, t, tam=15, cor=INK, anc="start", peso=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam * FONTE:.1f}" fill="{cor}" text-anchor="{anc}" '
            f'font-weight="{peso}">{t}</text>')


def selo(x, y, w, h, cor, dente=None):
    """Retângulo com picote: furinhos brancos ao longo da borda."""
    r = dente or max(1.6, min(w, h) / 22)
    p = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{cor}"/>']
    for (x0, y0, x1, y1) in ((x, y, x + w, y), (x, y + h, x + w, y + h), (x, y, x, y + h), (x + w, y, x + w, y + h)):
        comp = max(abs(x1 - x0), abs(y1 - y0))
        n = max(2, int(comp / (r * 3.2)))
        for i in range(n + 1):
            t = i / n
            p.append(f'<circle cx="{x0 + (x1 - x0) * t:.1f}" cy="{y0 + (y1 - y0) * t:.1f}" r="{r:.1f}" fill="var(--paper)"/>')
    return "".join(p)


# ---------------------------------------------------------------- figuras
def fig_principais(sel, cont):
    """Os quatro formatos principais desenhados na mesma escala."""
    k = 2.6
    W, H = 720, 235
    total = len(sel)
    larg = [(f[0] if f != (38, 38) else 38) * k for f in PRINCIPAIS]
    gap = (W - sum(larg)) / (len(PRINCIPAIS) + 1)
    x = gap
    p = []
    base_y = 145
    for f, lw in zip(PRINCIPAIS, larg):
        w, h = f[0] * k, f[1] * k
        p.append(selo(x, base_y - h, w, h, CORES[f]))
        cx = x + w / 2
        p.append(txt(cx, base_y + 34, nome(f), 18, INK, "middle", 700))
        p.append(txt(cx, base_y + 58, f"{num(cont[f])} {L('selos', 'stamps')}", 15, MUTED, "middle"))
        p.append(txt(cx, base_y + 80, dec(f"{cont[f] / total:.0%}"), 15, MUTED, "middle"))
        x += lw + gap
    return svg(W, H, "".join(p), L("Os quatro formatos mais comuns, na mesma escala",
                                         "The four most common formats, at the same scale"))


def fig_ranking(sel, cont):
    top = cont.most_common(12)
    resto = len(sel) - sum(v for _, v in top)
    n_resto = len(cont) - len(top)
    W, lh = 720, 38
    H = (len(top) + 1) * lh + 20
    x0, xmax = 180, W - 70
    mx = top[0][1]
    p = []
    for i, (f, v) in enumerate(top + [("outros", resto)]):
        y = 10 + i * lh
        rot = nome(f) if f != "outros" else L(f"outros {n_resto}", f"{n_resto} others")
        cor = CORES.get(f, CORES[None]) if f != "outros" else CORES[None]
        p.append(txt(x0 - 12, y + 21, rot, 15, INK if f != "outros" else MUTED, "end"))
        w = (xmax - x0) * v / mx if f != "outros" else (xmax - x0) * min(v, mx) / mx
        p.append(f'<rect x="{x0}" y="{y + 6}" width="{max(w, 2):.1f}" height="{lh - 12}" fill="{cor}"/>')
        p.append(txt(x0 + w + 8, y + 21, num(v), 15, INK, "start", 700 if i < 4 else 400))
    return svg(W, H, "".join(p), L("Os 12 formatos com mais selos", "The 12 formats with the most stamps"))


def fig_por_ano(sel):
    anos = list(range(1900, 2001))
    por = collections.defaultdict(collections.Counter)
    for x in sel:
        por[x["ano"]][x["f"] if x["f"] in PRINCIPAIS else None] += 1
    W, H = 720, 340
    x0, y0, x1, y1 = 44, 56, W - 10, H - 40
    mx = max(sum(c.values()) for c in por.values())
    passo = 10 if mx <= 80 else 20
    topo = (mx // passo + 1) * passo
    bw = (x1 - x0) / len(anos)
    p = []
    for v in range(0, topo + 1, passo):
        y = y1 - (y1 - y0) * v / topo
        p.append(f'<line x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}" stroke="{LINE}"/>')
        p.append(txt(x0 - 6, y + 4, str(v), 12, MUTED, "end"))
    ordem = PRINCIPAIS + [None]
    for i, a in enumerate(anos):
        y = y1
        for f in ordem:
            v = por[a][f]
            if not v:
                continue
            h = (y1 - y0) * v / topo
            p.append(f'<rect x="{x0 + i * bw + .5:.1f}" y="{y - h:.1f}" width="{bw - 1:.1f}" height="{h:.1f}" fill="{CORES[f]}"/>')
            y -= h
    for a in range(1900, 2001, 10):
        x = x0 + (a - 1900) * bw + bw / 2
        p.append(txt(x, y1 + 20, str(a), 12, MUTED, "middle"))
    lx = x0
    for f in ordem:
        p.append(f'<rect x="{lx}" y="12" width="14" height="14" fill="{CORES[f]}"/>')
        rot = nome(f)[:-3] if f else L("outros", "other")
        p.append(txt(lx + 20, 24, rot, 13))
        lx += 20 + len(rot) * 8.6 + 16
    return svg(W, H, "".join(p), L("Selos por ano, separados pelo formato", "Stamps per year, by format"))


def fig_decadas(sel):
    """O formato mais comum de cada década, na mesma escala."""
    decs = list(range(1900, 2001, 10))
    k = 1.3
    W, H = 720, 175
    col = W / len(decs)
    p = []
    for i, d in enumerate(decs):
        xs = [x for x in sel if d <= x["ano"] < d + 10 and x["ori"] != "Losango"]
        if not xs:
            continue
        c = collections.Counter(x["f"] for x in xs)
        f, v = c.most_common(1)[0]
        oris = collections.Counter(x["ori"] for x in xs if x["f"] == f)
        ori = oris.most_common(1)[0][0]
        w, h = (f[0], f[1]) if ori == "Horizontal" else (f[1], f[0])
        w, h = w * k, h * k
        cx = col * i + col / 2
        p.append(selo(cx - w / 2, 110 - h, w, h, CORES.get(f, CORES[None]), 1.3))
        p.append(txt(cx, 136, f"{d}" if d < 2000 else "2000", 14, INK, "middle", 700))
        p.append(txt(cx, 156, f"{cm(f[0])}×{cm(f[1])}", 12, MUTED, "middle"))
        p.append(txt(cx, 174, dec(f"{v / len(xs):.0%}"), 12, MUTED, "middle"))
    return svg(W, H, "".join(p), L("O formato mais comum de cada década", "The most common format of each decade"))


def fig_orientacao(sel):
    decs = list(range(1920, 2000, 10))
    W, lh = 720, 36
    H = len(decs) * lh + 60
    x0, x1 = 86, W - 20
    p = []
    lx = x0
    for o in ("Horizontal", "Vertical", "Quadrado"):
        p.append(f'<rect x="{lx}" y="8" width="14" height="14" fill="{COR_ORI[o]}"/>')
        rot = {"Horizontal": "Horizontal", "Vertical": "Vertical", "Quadrado": L("Quadrado e losango", "Square and diamond")}[o]
        p.append(txt(lx + 20, 20, rot, 13))
        lx += 175
    for i, d in enumerate(decs):
        xs = [x for x in sel if d <= x["ano"] < d + 10]
        c = collections.Counter("Quadrado" if x["ori"] == "Losango" else x["ori"] for x in xs)
        y = 40 + i * lh
        p.append(txt(x0 - 10, y + 22, f"{d}s", 14, INK, "end"))
        x = x0
        for o in ("Horizontal", "Vertical", "Quadrado"):
            w = (x1 - x0) * c[o] / len(xs)
            p.append(f'<rect x="{x:.1f}" y="{y + 6}" width="{w:.1f}" height="{lh - 10}" fill="{COR_ORI[o]}"/>')
            if w > 44:
                p.append(txt(x + w / 2, y + 24, dec(f"{c[o] / len(xs):.0%}"), 13, "#fff", "middle", 700))
            x += w
    return svg(W, H, "".join(p), L("Selos horizontais, verticais e quadrados por década",
                                         "Horizontal, vertical and square stamps by decade"))


def fig_extremos():
    k = 1.95
    itens = [  # (medida, rótulo, ano, w, h, cor, losango)
        (dec("1.8 × 1.8"), L("menor", "smallest"), L("taxa postal", "postal tax"), 18, 18, "#b0514a", False),
        (dec("4.1 × 2.9"), L("mais comum", "most common"), "", 41, 29, "#0e6b4f", False),
        (L("3,0 de lado", "3.0 per side"), L("losango", "diamond"), L("anos 1940", "1940s"), 30, 30, "#c58b2c", True),
        (dec("7.0 × 3.5"), L("mais largo", "widest"), "1947", 70, 35, "#3d6fa6", False),
        (dec("5.6 × 4.8"), L("maior área", "largest area"), "1974", 56, 48, "#3d6fa6", False),
        (dec("2.9 × 9.4"), L("mais comprido", "longest"), "1960", 29, 94, "#3d6fa6", False),
    ]
    W, H = 720, 290
    base_y = 200
    larg = [max((w * 1.42 if los else w) * k, 70) for _, _, _, w, h, _, los in itens]
    gap = (W - sum(larg)) / (len(itens) + 1)
    x = gap
    p = []
    for (med, rot, ano, w, h, cor, los), lw in zip(itens, larg):
        cx = x + lw / 2
        if los:
            d = w * k * 1.42 / 2
            p.append(f'<polygon points="{cx:.1f},{base_y - 2 * d:.1f} {cx + d:.1f},{base_y - d:.1f} {cx:.1f},{base_y} {cx - d:.1f},{base_y - d:.1f}" fill="{cor}"/>')
        else:
            p.append(selo(cx - w * k / 2, base_y - h * k, w * k, h * k, cor))
        p.append(txt(cx, base_y + 28, med, 16, INK, "middle", 700))
        p.append(txt(cx, base_y + 50, rot, 14, MUTED, "middle"))
        if ano:
            p.append(txt(cx, base_y + 68, ano, 13, MUTED, "middle"))
        x += lw + gap
    return svg(W, H, "".join(p), L("Os extremos: o menor, o maior e o mais comprido",
                                         "The extremes: the smallest, the largest and the longest"))


def fig_proporcoes(sel):
    grupos = [("1 : 1", 1.0, L("quadrado", "square")), (dec("1 : 1.3"), 4 / 3, dec("4.0 × 3.0")),
              (dec("1 : 1.4"), 41 / 29, dec("4.1 × 2.9")), (dec("1 : 1.7"), 44 / 26, dec("4.4 × 2.6"))]
    c = collections.Counter(round(x["f"][0] / x["f"][1], 1) for x in sel)
    alvo = {1.0: c[1.0], 4 / 3: c[1.3], 41 / 29: c[1.4], 44 / 26: c[1.7]}
    W, H, hh = 720, 210, 80
    col = W / len(grupos)
    p = []
    for i, (rot, r, ex) in enumerate(grupos):
        w = hh * r
        cx = col * i + col / 2
        p.append(f'<rect x="{cx - w / 2:.1f}" y="20" width="{w:.1f}" height="{hh}" fill="none" stroke="{INK}" stroke-width="2"/>')
        p.append(txt(cx, 130, rot, 18, INK, "middle", 700))
        p.append(txt(cx, 152, f"{L('ex.:', 'e.g.')} {ex}", 13, MUTED, "middle"))
        p.append(txt(cx, 172, f"{num(alvo[r])} {L('selos', 'stamps')}", 13, MUTED, "middle"))
    return svg(W, H, "".join(p), L("As proporções mais usadas", "The most used proportions"))


def figuras(sel, cont):
    return {
        "formatos-principais": fig_principais(sel, cont),
        "formatos-ranking": fig_ranking(sel, cont),
        "formatos-por-ano": fig_por_ano(sel),
        "formatos-decadas": fig_decadas(sel),
        "formatos-orientacao": fig_orientacao(sel),
        "formatos-extremos": fig_extremos(),
        "formatos-proporcoes": fig_proporcoes(sel),
    }


def main():
    global EN
    sel = base()
    cont = collections.Counter(x["f"] for x in sel)
    idiomas = [i for i in ("pt", "en") if f"--{i}" in ARGS] or ["pt", "en"]
    for idioma in idiomas:
        EN = idioma == "en"
        pasta = SAIDA / "en" if EN else SAIDA
        pasta.mkdir(parents=True, exist_ok=True)
        figs = figuras(sel, cont)
        for n, s in figs.items():
            (pasta / f"{n}.svg").write_text(s, encoding="utf-8")
        print(f"{len(figs)} figuras em {pasta.relative_to(RAIZ)}")
    EN = False
    total = len(sel)
    print(f"{total} selos, {len(cont)} formatos")
    for f, v in cont.most_common(4):
        print(f"  {nome(f)}: {v} ({v / total:.1%})")
    print("  1 selo só:", sum(v == 1 for v in cont.values()), "formatos")
    areas = {d: statistics.median([x['f'][0] * x['f'][1] / 100 for x in sel if d <= x['ano'] < d + 10 and x['ori'] != 'Losango'])
             for d in range(1900, 2001, 10)}
    print("  área mediana:", {d: round(a, 1) for d, a in areas.items()})


if __name__ == "__main__":
    main()
