#!/usr/bin/env python3
"""
Importa a coleção (pasta colecao-selos) para o site.

- Filtra só os selos COMEMORATIVOS e AÉREOS (Emissão no Colnect).
- Gera data/selos.json (dados enxutos para o site).
- Gera as imagens em WebP dentro de public/img/:
    c/  imagem do catálogo em CINZA (placeholder)
    m/  foto do MEU exemplar, colorida, fundo transparente (400/800/1600 px)
  Os nomes levam um hash do arquivo de origem: quando uma foto muda, o nome
  muda, então o navegador pode guardar as imagens em cache para sempre.

Uso (de dentro do repositório):
    python3 tools/importar.py
    python3 tools/importar.py --colecao ~/Downloads/colecao-selos
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data" / "selos.json"
TITULOS = RAIZ / "data" / "titulos_pt.json"   # {título no Colnect: título em português}
IMG = RAIZ / "public" / "img"
COLECAO_PADRAO = Path.home() / "Downloads" / "colecao-selos"

EMISSOES = {"Comemorativa": "comemorativo", "Correio Aéreo": "aereo"}
ANO_MAX = 2000
LARGURAS_MEU = (400, 800, 1600)     # foto da coleção
LARGURA_CAT = 300                   # imagem do Colnect (já vem com ~300 px)

# campos mostrados na ficha completa, nesta ordem
CAMPOS_FICHA = [
    "Série", "Código de Catálogo", "Temas", "Desenhistas", "Cunhada em",
    "Prazo de validade", "Valor de Face", "Quantidade Emitida", "Tamanho",
    "Cores", "Picote", "Impressão", "Papel", "Filigrana", "Goma", "Tiragens",
    "Formato", "Emissão", "Sobreimpressos", "Itens relacionados", "Descrição",
]


def rhm(cod):
    m = re.search(r"RHM:\s*(?:BR\s*)?([^,]+)", cod or "")
    return m.group(1).strip() if m else ""


def slug(texto):
    s = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    return s or "x"


def lista(valor):
    return [v.strip() for v in (valor or "").split("|") if v.strip()]


def hash_arquivo(p):
    h = hashlib.sha1()
    h.update(p.read_bytes())
    return h.hexdigest()[:8]


def salva_webp(im, destino, qualidade):
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.save(destino, "WEBP", quality=qualidade, method=6)


def imagem_catalogo(origem, base):
    """Imagem do Colnect -> WebP em cinza. Devolve (arquivo, largura, altura)."""
    h = hash_arquivo(origem)
    destino = IMG / "c" / f"{base}.{h}.webp"
    if destino.exists():                         # já feito: só lê o tamanho
        with Image.open(destino) as pronto:
            return destino, pronto.width, pronto.height
    im = Image.open(origem)
    im = ImageOps.exif_transpose(im).convert("L")
    if im.width > LARGURA_CAT:
        im = im.resize((LARGURA_CAT, round(im.height * LARGURA_CAT / im.width)),
                       Image.LANCZOS)
    if not destino.exists():
        salva_webp(im, destino, 72)
    return destino, im.width, im.height


def imagem_meu(origem, base):
    """Foto da coleção (PNG transparente) -> WebP em 3 larguras."""
    h = hash_arquivo(origem)
    with Image.open(origem) as cab:
        larg, alt = cab.size
    feitos = sorted((IMG / "m").glob(f"{base}.{h}.*.webp"))
    if feitos:                                   # já feito
        return ({int(f.name.split(".")[-2]): f for f in feitos}, larg, alt)
    im = Image.open(origem).convert("RGBA")
    saidas = {}
    for w in LARGURAS_MEU:
        real = min(w, im.width)                  # nunca amplia
        if real in saidas:
            break
        destino = IMG / "m" / f"{base}.{h}.{real}.webp"
        if not destino.exists():
            alvo = im if im.width <= w else im.resize(
                (w, round(im.height * w / im.width)), Image.LANCZOS)
            salva_webp(alvo, destino, 82)
        saidas[real] = destino
    return saidas, im.width, im.height


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--colecao", type=Path, default=COLECAO_PADRAO,
                    help="pasta colecao-selos (padrão: ~/Downloads/colecao-selos)")
    a = ap.parse_args()
    col = a.colecao.expanduser()
    selos_json = col / "selos" / "selos.json"
    if not selos_json.exists():
        sys.exit(f"Não achei {selos_json}")
    catalogo = json.loads(selos_json.read_text(encoding="utf-8"))
    arq_acervo = col / "selos" / "acervo.json"
    acervo = json.loads(arq_acervo.read_text(encoding="utf-8")) \
        if arq_acervo.exists() else {}

    titulos = json.loads(TITULOS.read_text(encoding="utf-8")) if TITULOS.exists() else {}
    sem_traducao = set()
    usados = set()
    saida = []
    for s in sorted(catalogo, key=lambda s: (s["ano"], s.get("dados", {}).get("Cunhada em", ""), s["id"])):
        d = s.get("dados", {})
        tipo = EMISSOES.get(d.get("Emissão"))
        if not tipo or s["ano"] > ANO_MAX:
            continue
        cod_rhm = rhm(d.get("Código de Catálogo"))
        base = slug(cod_rhm) if cod_rhm else f"colnect-{s['id']}"
        if base in usados:                       # RHM repetido: desempata
            base = f"{base}-{s['id']}"
        usados.add(base)

        titulo = titulos.get(s["nome"])
        if not titulo:
            sem_traducao.add(s["nome"])
            titulo = s["nome"]
        ficha = [[c, d[c]] for c in CAMPOS_FICHA if d.get(c)]
        if titulo != s["nome"]:
            ficha.append(["Título no Colnect", s["nome"]])
        item = {
            "id": s["id"], "slug": base, "ano": s["ano"], "tipo": tipo,
            "titulo": titulo, "rhm": cod_rhm,
            "temas": lista(d.get("Temas")),
            "desenhistas": lista(d.get("Desenhistas")),
            "data": d.get("Cunhada em", ""),
            "ficha": ficha,
            "fonte": s.get("url", ""),
        }

        # imagem do catálogo (cinza)
        if s.get("arquivos_imagem"):
            origem = col / "selos" / s["arquivos_imagem"][0]
            if origem.exists():
                arq, w, h = imagem_catalogo(origem, base)
                item["cat"] = {"src": arq.relative_to(RAIZ / "public").as_posix(),
                               "w": w, "h": h}

        # foto do meu exemplar (colorida)
        fotos = acervo.get(str(s["id"]), [])
        if fotos:
            origem = col / "collection" / f"{fotos[0]['nome']}.png"
            if origem.exists():
                saidas, w, h = imagem_meu(origem, base)
                item["meu"] = {
                    "src": {str(k): v.relative_to(RAIZ / "public").as_posix()
                            for k, v in saidas.items()},
                    "w": w, "h": h,
                }
        saida.append(item)

    # remove imagens que não são mais usadas (fotos trocadas, selos removidos)
    em_uso = set()
    for it in saida:
        if "cat" in it:
            em_uso.add(it["cat"]["src"])
        if "meu" in it:
            em_uso.update(it["meu"]["src"].values())
    removidas = 0
    for f in IMG.rglob("*.webp"):
        if f.relative_to(RAIZ / "public").as_posix() not in em_uso:
            f.unlink()
            removidas += 1

    DADOS.parent.mkdir(parents=True, exist_ok=True)
    DADOS.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8")
    n_meu = sum(1 for i in saida if "meu" in i)
    print(f"{len(saida)} selos ({sum(i['tipo'] == 'comemorativo' for i in saida)} "
          f"comemorativos, {sum(i['tipo'] == 'aereo' for i in saida)} aéreos), "
          f"{n_meu} na coleção. Imagens antigas removidas: {removidas}.")
    if sem_traducao:
        print(f"Títulos sem tradução ({len(sem_traducao)}) — aparecem em inglês; "
              f"acrescente-os em data/titulos_pt.json:")
        for t in sorted(sem_traducao)[:20]:
            print("   ", t)


if __name__ == "__main__":
    main()
