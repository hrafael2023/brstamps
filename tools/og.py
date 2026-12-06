"""
Imagens de compartilhamento (Open Graph, 1200 × 630) do brstamps, geradas no build.

Sem texto (o título vem no og:title), então a mesma imagem serve ao português e ao inglês:
selos do acervo sobre um fundo liso, na proporção real entre eles, com sombra leve; a imagem
padrão leva também a marca do brstamps (e os selos com a mesma altura). Usa o Pillow; sem ele, o build segue sem og:image.
"""

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

L, A = 1200, 630
MARGEM_X, MARGEM_Y, ESPACO = 90, 85, 56

# a marca (o mesmo desenho do ícone do site, viewBox 17 10.5 80 80)
MARCA = ("M30.0 20.1 L30.0 22.2 L30.9 23.6 L32.4 24.8 L35.6 24.8 L38.6 22.2 L41.0 21.3 L42.2 21.3 L44.6 22.1 L48.2 25.7 L51.2 27.7 L52.8 28.1 L54.0 28.7 L55.8 28.9 L59.8 28.8 L61.5 28.1 L62.8 27.8 L65.6 25.9 L68.4 23.1 L69.6 22.1 L71.9 21.3 L73.1 21.3 L75.5 22.1 L77.1 23.7 L79.0 24.9 L81.5 24.9 L82.1 24.7 L83.8 23.2 L84.1 21.9 L84.1 20.2 L83.9 19.2 L80.8 15.9 L77.5 14.1 L73.8 13.2 L71.4 13.2 L67.9 13.9 L64.4 15.9 L60.6 19.7 L58.4 20.8 L55.9 20.8 L53.6 19.7 L50.0 16.1 L48.6 15.1 L47.5 14.7 L46.4 13.9 L42.9 13.2 L40.5 13.2 L37.1 13.9 L35.6 14.8 L35.0 14.9 L33.5 15.9 L31.0 18.3Z"
         "M30.0 39.5 L30.0 41.5 L31.1 43.2 L32.1 44.0 L33.8 44.5 L35.9 44.0 L38.1 42.0 L39.6 41.0 L41.4 40.7 L43.8 41.0 L45.4 42.0 L48.2 45.0 L50.9 46.8 L51.6 47.0 L53.2 47.8 L56.2 48.2 L61.0 47.8 L62.2 47.1 L63.4 46.8 L66.0 45.0 L68.6 42.2 L70.5 41.0 L72.2 40.7 L74.6 41.0 L76.2 42.0 L78.1 43.8 L80.1 44.5 L82.5 43.8 L83.9 42.3 L84.1 41.3 L84.0 38.8 L82.9 37.2 L81.8 36.1 L78.4 33.8 L76.2 33.0 L74.2 32.7 L69.6 32.8 L66.4 34.0 L63.4 36.1 L60.8 38.8 L59.8 39.6 L57.8 40.1 L55.6 40.0 L54.5 39.6 L53.4 38.8 L51.8 37.0 L49.5 35.0 L48.8 34.7 L47.9 34.0 L47.1 33.8 L45.8 33.1 L43.4 32.7 L38.8 32.8 L35.9 33.8 L34.0 35.0 L31.0 37.7Z"
         "M30.0 59.1 L30.0 61.1 L30.2 61.7 L31.4 63.2 L33.0 64.1 L34.4 64.2 L35.5 63.8 L36.8 63.1 L38.2 61.4 L40.1 60.4 L42.8 60.3 L45.1 61.4 L47.8 64.2 L50.1 66.1 L51.2 66.4 L52.4 67.2 L56.8 68.1 L58.8 67.9 L61.9 67.2 L62.8 66.6 L64.1 66.1 L66.4 64.3 L69.1 61.4 L71.0 60.4 L74.1 60.4 L76.1 61.6 L77.8 63.2 L79.8 64.2 L81.4 64.1 L82.6 63.3 L83.6 62.3 L84.1 61.1 L84.0 58.6 L82.9 56.9 L81.5 55.6 L78.1 53.3 L75.0 52.3 L73.4 52.2 L70.1 52.3 L67.1 53.3 L64.1 55.2 L61.4 58.1 L60.2 58.9 L58.0 59.8 L56.2 59.8 L54.4 59.2 L53.1 58.2 L50.5 55.4 L47.2 53.3 L45.9 53.1 L44.0 52.3 L39.4 52.3 L36.2 53.3 L34.4 54.3 L31.9 56.4 L30.9 57.6Z"
         "M30.0 78.7 L30.1 81.1 L30.9 82.2 L32.4 83.5 L35.5 83.5 L38.8 80.7 L40.8 80.0 L42.1 79.8 L44.6 80.7 L48.5 84.5 L51.4 86.3 L53.0 86.7 L54.2 87.3 L56.5 87.6 L59.4 87.5 L62.9 86.3 L65.8 84.5 L69.4 80.8 L71.6 80.0 L73.0 79.8 L75.2 80.6 L78.5 83.3 L79.2 83.6 L81.4 83.6 L82.0 83.3 L83.8 81.7 L84.1 80.6 L84.1 78.7 L83.9 77.8 L80.8 74.6 L79.4 73.6 L78.5 73.3 L77.4 72.6 L73.4 71.7 L70.9 71.8 L68.2 72.5 L65.8 73.6 L63.0 75.7 L60.4 78.5 L58.1 79.5 L55.6 79.3 L53.8 78.3 L50.8 75.3 L48.5 73.6 L47.6 73.3 L46.5 72.6 L42.5 71.7 L40.0 71.8 L36.9 72.6 L36.0 73.2 L34.9 73.6 L32.0 75.8 L30.9 77.1Z")


def _rgb(hexa):
    hexa = hexa.lstrip("#")
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))


def _marca(tam, cor):
    """O ícone do brstamps num quadrado de tam px (desenhado 4× maior e reduzido, para suavizar)."""
    k = 4
    im = Image.new("L", (tam * k, tam * k), 0)
    d = ImageDraw.Draw(im)
    for parte in MARCA.split("Z"):
        pts = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+)", parte)]
        if pts:
            d.polygon([((x - 17) / 80 * tam * k, (y - 10.5) / 80 * tam * k) for x, y in pts], fill=255)
    mascara = im.resize((tam, tam), Image.LANCZOS)
    cheia = Image.new("RGBA", (tam, tam), cor + (255,))
    cheia.putalpha(mascara)
    return cheia


def compoe(selos, destino, fundo="#f3f4f1", marca=False, alto_max=None):
    """selos: lista de (caminho da foto .webp com transparência, largura mm, altura mm).
    Grava destino (.jpg). Os selos ficam centralizados, lado a lado, na proporção real."""
    base = Image.new("RGB", (L, A), _rgb(fundo))
    area_x = L - 2 * MARGEM_X - (260 if marca else 0)
    area_y = alto_max or (A - 2 * MARGEM_Y)
    ims = []
    for caminho, mw, mh in selos:
        im = Image.open(caminho).convert("RGBA")
        im = im.crop(im.getbbox() or (0, 0, im.width, im.height))   # tira a borda transparente
        # na imagem padrão (com a marca) os selos têm a mesma altura; nas outras, a proporção real
        mw = 100 * im.width / im.height if marca or not mw else mw
        ims.append((im, mw, mw * im.height / im.width))   # altura pela foto (sem distorcer)
    if ims:
        # escala comum (px por mm): o mais alto cabe na altura, e a fila inteira cabe na largura
        maior_h = max(mh for _, _, mh in ims)
        soma_w = sum(mw for _, mw, _ in ims)
        k = min(area_y / maior_h, (area_x - ESPACO * (len(ims) - 1)) / soma_w)
        tamanhos = [(max(1, round(mw * k)), max(1, round(mh * k))) for _, mw, mh in ims]
        total = sum(w for w, _ in tamanhos) + ESPACO * (len(ims) - 1)
        x = (L - total) // 2 + (130 if marca else 0)
        sombra = Image.new("RGBA", (L, A), (0, 0, 0, 0))
        camada = Image.new("RGBA", (L, A), (0, 0, 0, 0))
        for (im, _, _), (w, h) in zip(ims, tamanhos):
            im = im.resize((w, h), Image.LANCZOS)
            y = (A - h) // 2
            alfa = im.getchannel("A")
            borrada = Image.new("RGBA", (w, h), (20, 30, 28, 0))
            borrada.putalpha(alfa.point(lambda v: v * 0.28))
            sombra.alpha_composite(borrada, (x + 6, y + 12))
            camada.alpha_composite(im, (x, y))
            x += w + ESPACO
        sombra = sombra.filter(ImageFilter.GaussianBlur(16))
        base = Image.alpha_composite(base.convert("RGBA"), sombra)
        base = Image.alpha_composite(base, camada)
    base = base.convert("RGBA")
    if marca:
        m = _marca(200, _rgb("#16201e"))
        base.alpha_composite(m, (MARGEM_X - 20, (A - 200) // 2))
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(destino, "JPEG", quality=86, optimize=True, progressive=True)
