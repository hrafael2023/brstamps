"""Gera os gráficos (SVG) do texto "Os designers dos selos brasileiros" a partir de
data/selos.json. Rodar depois do importar.py, quando os dados mudarem:

    python3 tools/figuras_designers.py

Saída: conteudo/textos/figuras/designers-*.svg e a versão em inglês em figuras/en/.
Base: selos do conjunto padrão do site. As três atribuições de 1947 a Martha Poppe ficam
de fora: ela só entrou nos Correios em 1962.
"""
import collections
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tools"))
import build as B  # noqa: E402
from figuras_formatos import INK, LINE, MUTED, SAIDA, svg, txt  # noqa: E402

DUVIDOSOS = {"C-229", "C-234", "A-61"}
VERDE = "#0e6b4f"
TOP = 15


def base():
    d = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    B.marca_variantes(d)
    B.marca_avulsos(d)
    out = [s for s in d if B.padrao(s)]
    for s in out:
        if s["rhm"] in DUVIDOSOS:
            s["desenhistas"] = [n for n in s["desenhistas"] if n != "Martha Poppe"]
    return out


def fig_ranking(cont, en):
    W, lh, x0, xmax = 720, 34, 230, 650
    top = cont.most_common(TOP)
    p = []
    for i, (n, v) in enumerate(top):
        y = 8 + i * lh
        w = (xmax - x0) * v / top[0][1]
        p.append(txt(x0 - 12, y + 20, n, 15, INK, "end"))
        p.append(f'<rect x="{x0}" y="{y + 5}" width="{w:.1f}" height="{lh - 10}" fill="{VERDE}"/>')
        p.append(txt(x0 + w + 8, y + 20, v, 15, INK, "start", 700))
    return svg(W, TOP * lh + 16, "".join(p),
               "The 15 designers with the most stamps" if en else "Os 15 designers com mais selos")


def fig_tempo(sel, cont, en):
    """Uma linha por designer: a barra de cada ano cresce com o número de selos."""
    W, lh, x0, xmax, a0, a1 = 720, 38, 230, 710, 1930, 2001
    por = collections.defaultdict(collections.Counter)
    for s in sel:
        for n in s["desenhistas"]:
            por[n][s["ano"]] += 1
    nomes = sorted((n for n, _ in cont.most_common(TOP)),
                   key=lambda n: sum(a * v for a, v in por[n].items()) / cont[n])
    mx = max(max(por[n].values()) for n in nomes)
    passo = (xmax - x0) / (a1 - a0)
    fim = 12 + len(nomes) * lh
    p = []
    for a in range(1930, 2001, 10):
        x = x0 + (a - a0) * passo
        p.append(f'<line x1="{x:.1f}" y1="8" x2="{x:.1f}" y2="{fim}" stroke="{LINE}"/>')
        p.append(txt(x, fim + 20, a, 14, MUTED, "middle"))
    for i, n in enumerate(nomes):
        chao = 12 + (i + 1) * lh - 6
        p.append(txt(x0 - 12, chao - 6, n, 15, INK, "end"))
        p.append(f'<line x1="{x0}" y1="{chao}" x2="{xmax}" y2="{chao}" stroke="{LINE}"/>')
        for a, v in sorted(por[n].items()):
            h = 3 + 25 * v / mx
            p.append(f'<rect x="{x0 + (a - a0) * passo:.1f}" y="{chao - h:.1f}" width="{passo - 1:.1f}" '
                     f'height="{h:.1f}" fill="{VERDE}"/>')
    return svg(W, fim + 32, "".join(p),
               "Stamps per year by the 15 leading designers" if en else "Selos por ano dos 15 principais designers")


def main():
    sel = base()
    cont = collections.Counter(n for s in sel for n in s["desenhistas"])
    for en in (False, True):
        pasta = SAIDA / "en" if en else SAIDA
        (pasta / "designers-ranking.svg").write_text(fig_ranking(cont, en), encoding="utf-8")
        (pasta / "designers-tempo.svg").write_text(fig_tempo(sel, cont, en), encoding="utf-8")
    print(len(sel), "selos;", sum(bool(s["desenhistas"]) for s in sel), "com autor;", len(cont), "nomes")


if __name__ == "__main__":
    main()
