"""Gera os gráficos e esquemas (SVG) do texto sobre os tipos de impressão
a partir de data/selos.json:

    python3 tools/figuras_impressao.py          # português
    python3 tools/figuras_impressao.py --en     # inglês, em figuras/en/

Saída: conteudo/textos/figuras/impressao-*.svg ({{figura nome}} no texto);
com --en, conteudo/textos/figuras/en/impressao-*.svg (páginas em inglês).
Base: selos individuais publicados, sem variantes. Técnica = começo do campo
"Impressão" do catálogo (Offset e Baixo-relevo conta como Offset).
"""
import collections
import colorsys
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EN_PEDIDO = "--en" in sys.argv[1:]   # lido antes do import (figuras_formatos limpa sys.argv)
sys.path.insert(0, str(RAIZ / "tools"))
import figuras_formatos as F  # noqa: E402  (helpers svg/txt e build)

B = F.B
txt, svg = F.txt, F.svg
INK, MUTED, LINE = F.INK, F.MUTED, F.LINE
SAIDA = F.SAIDA
TECNICAS = ["Tipografia", "Recesso", "Fotogravura", "Offset"]
COR_TEC = {"Tipografia": "#b0514a", "Recesso": "#3d6fa6", "Fotogravura": "#c58b2c", "Offset": "#0e6b4f"}
COR_FAM = {"Azul": "#3d6fa6", "Verde": "#3f8a5c", "Vermelho": "#c0453b", "Marrom": "#8a5a3c", "Amarelo": "#e0b93a",
           "Laranja": "#de7c34", "Roxo": "#7b5aa6", "Cinza": "#9aa09c", "Branco": "#e9e6dc", "Preto": "#2b2b2b"}

EN = False   # --en: textos das figuras em inglês
INGLES = {
    "Tipografia": "Letterpress", "Recesso": "Recess", "Fotogravura": "Photogravure", "Offset": "Offset",
    "Azul": "Blue", "Verde": "Green", "Vermelho": "Red", "Marrom": "Brown", "Amarelo": "Yellow",
    "Laranja": "Orange", "Roxo": "Purple", "Cinza": "Gray", "Branco": "White", "Preto": "Black",
    "papel": "paper",
    "a tinta fica nas": "ink sits on the",
    "partes em relevo": "raised parts",
    "a tinta fica nos sulcos": "ink sits in grooves",
    "gravados a buril": "cut with a burin",
    "alvéolos rasos e fundos:": "shallow and deep cells:",
    "mais ou menos tinta = meio-tom": "more or less ink = halftone",
    "chapa plana; a imagem passa": "flat plate; the image passes",
    "por um cilindro de borracha": "via a rubber cylinder",
    "Como cada técnica deposita a tinta": "How each technique lays down the ink",
    "Técnica de impressão dos selos em cada década": "Printing technique of the stamps in each decade",
    "Só técnicas com 8 selos ou mais na década.": "Only techniques with 8 or more stamps in the decade.",
    "Parte dos selos multicoloridos, por técnica e década": "Share of multicolored stamps, by technique and decade",
    "cinza": "gray", "saturado": "saturated",
    "↕ claro em cima, escuro embaixo": "↕ light at the top, dark at the bottom",
    "Tom predominante de cada selo da coleção, por técnica": "Dominant tone of each stamp in the collection, by technique",
    "Família de cor predominante por técnica": "Dominant color family by technique",
}


def tr(t):
    return INGLES[t] if EN else t


def tecnica(s):
    i = dict(s["ficha"]).get("Impressão") or ""
    return next((t for t in TECNICAS if i.startswith(t)), None)


def multicolor(s):
    c = dict(s["ficha"]).get("Cores")
    return None if not c else "Multicolorido" in c


def base():
    d = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    B.marca_variantes(d)
    return [s for s in d if dict(s["ficha"]).get("Formato") == "Selo" and not s.get("variante") and tecnica(s)]


def sat_lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    return s, l


# ---------------------------------------------------------------- figuras
def fig_esquema():
    """Corte da chapa de cada técnica: onde fica a tinta."""
    W, H = 720, 250
    col = W / 4
    p = []
    tinta = "#1f2a44"
    for i, t in enumerate(TECNICAS):
        x0 = col * i + 18
        w = col - 36
        y = 120                      # topo da chapa
        chapa = []
        if t == "Tipografia":        # relevo: a tinta fica no alto
            for k in range(4):
                xx = x0 + 8 + k * (w - 16) / 4
                chapa.append(f'<rect x="{xx:.1f}" y="{y}" width="{(w - 16) / 8:.1f}" height="22" fill="#b9bdb8"/>')
                chapa.append(f'<rect x="{xx:.1f}" y="{y - 5}" width="{(w - 16) / 8:.1f}" height="5" fill="{tinta}"/>')
            chapa.append(f'<rect x="{x0}" y="{y + 22}" width="{w}" height="26" fill="#b9bdb8"/>')
            leg = [tr("a tinta fica nas"), tr("partes em relevo")]
        elif t == "Recesso":         # sulcos gravados: a tinta fica no fundo
            chapa.append(f'<rect x="{x0}" y="{y}" width="{w}" height="48" fill="#b9bdb8"/>')
            for k in range(6):
                xx = x0 + 10 + k * (w - 20) / 6
                chapa.append(f'<polygon points="{xx:.1f},{y} {xx + 10:.1f},{y} {xx + 5:.1f},{y + 16}" fill="{tinta}"/>')
            leg = [tr("a tinta fica nos sulcos"), tr("gravados a buril")]
        elif t == "Fotogravura":     # alvéolos de profundidades diferentes
            chapa.append(f'<rect x="{x0}" y="{y}" width="{w}" height="48" fill="#b9bdb8"/>')
            for k, prof in enumerate([4, 8, 13, 18, 13, 8, 4, 10]):
                xx = x0 + 8 + k * (w - 16) / 8
                chapa.append(f'<rect x="{xx:.1f}" y="{y}" width="{(w - 16) / 8 - 4:.1f}" height="{prof}" fill="{tinta}"/>')
            leg = [tr("alvéolos rasos e fundos:"), tr("mais ou menos tinta = meio-tom")]
        else:                        # offset: chapa plana, tinta x água, passa pela blanqueta
            chapa.append(f'<rect x="{x0}" y="{y}" width="{w}" height="48" fill="#b9bdb8"/>')
            for k, c in enumerate(["#0e6b4f", "#c58b2c", "#c0453b", "#3d6fa6"]):
                xx = x0 + 8 + k * (w - 16) / 4
                chapa.append(f'<rect x="{xx:.1f}" y="{y - 4}" width="{(w - 16) / 4 - 6:.1f}" height="4" fill="{c}"/>')
            leg = [tr("chapa plana; a imagem passa"), tr("por um cilindro de borracha")]
        p.append(f'<rect x="{x0}" y="{y - 34}" width="{w}" height="10" fill="var(--paper)" stroke="{INK}" stroke-width="1"/>')
        p.append(txt(x0 + w / 2, y - 42, tr("papel"), 11, MUTED, "middle"))
        p.extend(chapa)
        p.append(txt(x0 + w / 2, 34, tr(t), 17, INK, "middle", 700))
        for j, l in enumerate(leg):
            p.append(txt(x0 + w / 2, 196 + j * 18, l, 12.5, MUTED, "middle"))
    return svg(W, H, "".join(p), tr("Como cada técnica deposita a tinta"))


def fig_decadas(sel):
    decs = list(range(1920, 2000, 10))
    W, lh = 720, 34
    H = len(decs) * lh + 50
    x0, x1 = 80, W - 20
    p, lx = [], x0
    for t in TECNICAS:
        p.append(f'<rect x="{lx}" y="8" width="13" height="13" fill="{COR_TEC[t]}"/>')
        p.append(txt(lx + 19, 19, tr(t), 12.5))
        lx += 150
    for i, d in enumerate(decs):
        xs = [s for s in sel if d <= s["ano"] < d + 10]
        c = collections.Counter(tecnica(s) for s in xs)
        y = 34 + i * lh
        p.append(txt(x0 - 10, y + 20, f"{d}s", 13, INK, "end"))
        x = x0
        for t in TECNICAS:
            w = (x1 - x0) * c[t] / len(xs)
            p.append(f'<rect x="{x:.1f}" y="{y + 5}" width="{w:.1f}" height="{lh - 9}" fill="{COR_TEC[t]}"/>')
            if w > 40:
                p.append(txt(x + w / 2, y + 22, f"{c[t] / len(xs):.0%}", 12, "#fff", "middle", 700))
            x += w
    return svg(W, H, "".join(p), tr("Técnica de impressão dos selos em cada década"))


def fig_multicolor(sel):
    """% de selos multicoloridos por técnica, dentro de cada década."""
    decs = [1940, 1950, 1960, 1970, 1980]
    W, H = 720, 280
    x0, y0, x1, y1 = 50, 40, W - 10, H - 50
    p, lx = [], x0
    for t in TECNICAS:
        p.append(f'<rect x="{lx}" y="6" width="13" height="13" fill="{COR_TEC[t]}"/>')
        p.append(txt(lx + 19, 17, tr(t), 12.5))
        lx += 150
    for v in (0, 25, 50, 75, 100):
        y = y1 - (y1 - y0) * v / 100
        p.append(f'<line x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}" stroke="{LINE}"/>')
        p.append(txt(x0 - 6, y + 4, f"{v}%", 11, MUTED, "end"))
    gw = (x1 - x0) / len(decs)
    bw = (gw - 30) / 4
    for i, d in enumerate(decs):
        gx = x0 + i * gw + 15
        for j, t in enumerate(TECNICAS):
            xs = [s for s in sel if tecnica(s) == t and d <= s["ano"] < d + 10 and multicolor(s) is not None]
            x = gx + j * bw
            if len(xs) < 8:
                continue
            m = sum(multicolor(s) for s in xs) / len(xs)
            h = max((y1 - y0) * m, 1.5)
            p.append(f'<rect x="{x:.1f}" y="{y1 - h:.1f}" width="{bw - 3:.1f}" height="{h:.1f}" fill="{COR_TEC[t]}"/>')
            if m >= .05:
                p.append(txt(x + (bw - 3) / 2, y1 - h - 5, f"{m:.0%}", 10.5, INK, "middle"))
        p.append(txt(x0 + i * gw + gw / 2, y1 + 20, f"{d}s", 13, INK, "middle", 700))
    p.append(txt(x0, H - 8, tr("Só técnicas com 8 selos ou mais na década."), 11, MUTED))
    return svg(W, H, "".join(p), tr("Parte dos selos multicoloridos, por técnica e década"))


def fig_tons(sel):
    """Cada ponto é um selo da coleção, na cor predominante medida na foto."""
    W, H = 720, 250
    painel = W / 4
    p = []
    for i, t in enumerate(TECNICAS):
        x0 = i * painel + 14
        w = painel - 28
        y0, y1 = 34, 200
        p.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{y1 - y0}" fill="var(--tile)"/>')
        xs = [s for s in sel if tecnica(s) == t and "meu" in s and s.get("tom")]
        for s in xs:
            sa, lu = sat_lum(s["tom"])
            cx = x0 + 4 + (w - 8) * min(sa, 1)
            cy = y1 - 4 - (y1 - y0 - 8) * lu
            p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.6" fill="{s["tom"]}" fill-opacity=".9"/>')
        p.append(txt(x0 + w / 2, 22, f"{tr(t)} ({len(xs):,})" if EN else f"{t} ({len(xs)})", 13, INK, "middle", 700))
        p.append(txt(x0, y1 + 16, tr("cinza"), 10.5, MUTED))
        p.append(txt(x0 + w, y1 + 16, tr("saturado"), 10.5, MUTED, "end"))
    p.append(txt(14, H - 10, tr("↕ claro em cima, escuro embaixo"), 11, MUTED))
    return svg(W, H, "".join(p), tr("Tom predominante de cada selo da coleção, por técnica"))


def fig_familias(sel):
    W, lh = 720, 40
    H = len(TECNICAS) * lh + 70
    x0, x1 = 110, W - 20
    ordem = ["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Roxo", "Marrom", "Cinza", "Preto", "Branco"]
    p = []
    for i, t in enumerate(TECNICAS):
        xs = [s for s in sel if tecnica(s) == t and s.get("cor")]
        c = collections.Counter(s["cor"] for s in xs)
        y = 10 + i * lh
        p.append(txt(x0 - 10, y + 24, tr(t), 13, INK, "end"))
        x = x0
        for f in ordem:
            w = (x1 - x0) * c[f] / len(xs)
            if not w:
                continue
            p.append(f'<rect x="{x:.1f}" y="{y + 8}" width="{w:.1f}" height="{lh - 14}" fill="{COR_FAM[f]}"/>')
            if w > 34:
                cor_t = INK if f in ("Amarelo", "Branco") else "#fff"
                p.append(txt(x + w / 2, y + 25, f"{c[f] / len(xs):.0%}", 11, cor_t, "middle", 700))
            x += w
    lx, ly = x0, len(TECNICAS) * lh + 26
    for j, f in enumerate(ordem):
        p.append(f'<rect x="{lx}" y="{ly}" width="11" height="11" fill="{COR_FAM[f]}"/>')
        p.append(txt(lx + 15, ly + 10, tr(f), 11))
        lx += 60
    return svg(W, H, "".join(p), tr("Família de cor predominante por técnica"))


def main():
    global EN
    EN = EN_PEDIDO
    saida = SAIDA / "en" if EN else SAIDA
    sel = base()
    saida.mkdir(parents=True, exist_ok=True)
    figs = {"impressao-esquema": fig_esquema(), "impressao-decadas": fig_decadas(sel),
            "impressao-multicolor": fig_multicolor(sel), "impressao-tons": fig_tons(sel),
            "impressao-familias": fig_familias(sel)}
    for n, s in figs.items():
        (saida / f"{n}.svg").write_text(s, encoding="utf-8")
    c = collections.Counter(tecnica(s) for s in sel)
    print(f"{len(sel)} selos: " + ", ".join(f"{t} {c[t]}" for t in TECNICAS) + f"; {len(figs)} figuras")


if __name__ == "__main__":
    main()
