"""Gera os ícones PNG do app (instalação no Android e no iPhone) a partir do logo do build.py.

Uso: python3 tools/icones_app.py  →  grava em public/icones/
Rode de novo só se o logo mudar.
"""
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "public" / "icones"
FUNDO, TINTA = (17, 17, 17), (255, 255, 255)
VB_X, VB_Y, VB_LADO = 17, 10.5, 80   # viewBox do logo
SUPER = 4                            # desenha 4× maior e reduz, para bordas suaves


def subcaminhos():
    s = (RAIZ / "build.py").read_text(encoding="utf-8")
    d = re.search(r'class="marca-icone"[^>]*><path[^>]*\sd="([^"]+)"', s).group(1)
    for parte in re.findall(r"M[^M]+", d):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", parte)]
        yield list(zip(nums[0::2], nums[1::2]))


def icone(lado, ocupa):
    """lado em px; ocupa = fração do lado que o logo ocupa (o resto é margem)."""
    g = lado * SUPER
    escala = g * ocupa / VB_LADO
    margem = (g - VB_LADO * escala) / 2
    mascara = Image.new("1", (g, g), 0)
    for pts in subcaminhos():   # fill-rule evenodd: cada subcaminho inverte o que já está pintado
        m = Image.new("1", (g, g), 0)
        ImageDraw.Draw(m).polygon([(margem + (x - VB_X) * escala, margem + (y - VB_Y) * escala) for x, y in pts], fill=1)
        mascara = ImageChops.logical_xor(mascara, m)
    img = Image.new("RGB", (g, g), FUNDO)
    img.paste(Image.new("RGB", (g, g), TINTA), mask=mascara.convert("L"))
    return img.resize((lado, lado), Image.LANCZOS)


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    for nome, lado, ocupa in [("icone-192.png", 192, .72), ("icone-512.png", 512, .72),
                              ("icone-mascaravel-512.png", 512, .56),   # Android recorta em círculo: logo dentro da zona segura
                              ("apple-touch-icon.png", 180, .66)]:
        icone(lado, ocupa).save(SAIDA / nome, optimize=True)
        print(SAIDA / nome)
