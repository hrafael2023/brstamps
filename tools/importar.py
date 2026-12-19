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

from datetime import datetime
from PIL import Image, ImageOps

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data" / "selos.json"
TAMANHOS = RAIZ / "data" / "tamanhos.json"     # {RHM: "21 x 26"} medidas à mão
LOSANGOS = RAIZ / "data" / "losangos.json"     # {RHM: lado em mm} selos em losango
TITULOS = RAIZ / "data" / "titulos_pt.json"   # {título no Colnect: título em português}
IMG = RAIZ / "public" / "img"
ENTRADAS = RAIZ / "data" / "entradas.json"   # {slug: data (unix) em que a 1ª foto entrou}: "Últimos selos" da home
COLECAO_PADRAO = Path.home() / "Downloads" / "colecao-selos"

EMISSOES = {"Comemorativa": "comemorativo", "Correio Aéreo": "aereo",
            "Semi-Postal": "semipostal", "Taxa Postal": "taxa"}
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


# "Selo destacado do Bloco B036…", "destacado da folha de lembranças", "Destacado do Bloco RHM BL081".
# No catálogo, "quadra RHM C1698/C1701" aparece no lugar de "Bloco" em várias descrições (erro da fonte).
# Quadra, tira, se-tenant e tríptico ficam de fora (esses são os avulsos de uma faixa).
DESTACADO_RE = re.compile(r"destacad[oa]\s+(?:d[oa]s?\s+)?(?:a\s+)?(?:bloco|folha|mini|rhm\s*bl|quadra rhm c1698/c1701)", re.I)

# "Selo de uma folhinha comemorativa", "Selo da folha de lembrança Mi BL40", "Selo da mini folha Mi: Bl 72",
# "Selo de recordação" (C-732, do B-31)
FOLHA_RE = re.compile(r"\bselo\s+d[ae]\s+(?:uma\s+)?(?:folhinha|folha|mini\s*folha|bloco|recorda[çc][ãa]o|lembran[çc]a)", re.I)


def destacado_de_bloco(d):
    if d.get("Formato") != "Selo":
        return False
    desc = re.sub(r"não\s+destacad[oa]", "", d.get("Descrição") or "", flags=re.I)   # "Selo não destacado da Folha…"
    return bool(DESTACADO_RE.search(desc) or FOLHA_RE.search(desc))


def padrao_rhm(cod):
    """Código RHM no padrão do site: faixa "C-primeiro-último" (C1395-C1397, C-1177-C-1182,
    1763/1764 → C-1395-1397, C-1177-1182…) e hífen depois da letra (C0795B → C-795B)."""
    c = re.sub(r"\s+", " ", (cod or "").strip())
    m = re.fullmatch(r"([A-Z]{1,3})-?0*(\d+[A-Za-z]*)\s*[-/–]\s*(?:\1-?)?0*(\d+[A-Za-z]*)", c)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    m = re.fullmatch(r"([A-Z]{1,3})-?0*(\d+)([A-Za-z]*)", c)
    return f"{m[1]}-{m[2]}{m[3]}" if m else c


def rhm(cod):
    m = re.search(r"RHM:\s*(?:BR\s*)?([^,]+)", cod or "")
    return padrao_rhm(m.group(1)) if m else ""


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
    """Grava num arquivo temporário e só depois renomeia: se a importação for
    interrompida no meio, não sobra imagem pela metade (ou com 0 bytes)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    im.save(tmp, "WEBP", quality=qualidade, method=6)
    tmp.replace(destino)


def ja_gerado(p):
    """Arquivo já gerado e não vazio."""
    return p.exists() and p.stat().st_size > 0


def imagem_catalogo(origem, base):
    """Imagem do Colnect -> WebP em cinza. Devolve (arquivo, largura, altura)."""
    h = hash_arquivo(origem)
    destino = IMG / "c" / f"{base}.{h}.webp"
    if ja_gerado(destino):                          # já feito: só lê o tamanho
        with Image.open(destino) as pronto:
            return destino, pronto.width, pronto.height
    im = Image.open(origem)
    im = ImageOps.exif_transpose(im).convert("L")
    if im.width > LARGURA_CAT:
        im = im.resize((LARGURA_CAT, round(im.height * LARGURA_CAT / im.width)),
                       Image.LANCZOS)
    salva_webp(im, destino, 72)
    return destino, im.width, im.height


def imagem_meu(origem, base):
    """Foto da coleção (PNG transparente) -> WebP em 3 larguras."""
    h = hash_arquivo(origem)
    with Image.open(origem) as cab:
        larg, alt = cab.size
    # larguras esperadas (nunca amplia): só reaproveita se TODAS existirem e não estiverem vazias
    esperadas = sorted({min(w, larg) for w in LARGURAS_MEU})
    feitos = {w: IMG / "m" / f"{base}.{h}.{w}.webp" for w in esperadas}
    if all(ja_gerado(f) for f in feitos.values()):  # já feito
        return feitos, larg, alt
    im = Image.open(origem).convert("RGBA")
    saidas = {}
    for w in LARGURAS_MEU:
        real = min(w, im.width)                  # nunca amplia
        if real in saidas:
            break
        destino = IMG / "m" / f"{base}.{h}.{real}.webp"
        if not ja_gerado(destino):
            alvo = im if im.width <= w else im.resize(
                (w, round(im.height * w / im.width)), Image.LANCZOS)
            salva_webp(alvo, destino, 82)
        saidas[real] = destino
    return saidas, im.width, im.height


def pixels(im):
    """Os pixels da imagem, em qualquer versão do Pillow (o getdata sai no Pillow 14)."""
    return im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()


def cor_dominante(arq):
    """Cor mais marcante da foto do selo (#rrggbb), para o fundo do cartão de coleção.
    Ignora o fundo transparente, o papel (claro e pouco saturado) e o quase preto; entre as
    cores que sobram, vale a mais frequente pesada pela saturação."""
    import colorsys
    try:
        im = Image.open(arq).convert("RGBA")
    except OSError:
        return None
    im.thumbnail((80, 80), reducing_gap=None)    # igual em todas as versões do Pillow
    px = [(r, g, b) for r, g, b, a in pixels(im) if a > 200]
    if not px:
        return None
    pal = Image.new("RGB", (len(px), 1)); pal.putdata(px)
    q = pal.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    cores = q.getpalette()[:24]
    melhor, nota = None, 0
    for n, i in q.getcolors():
        r, g, b = cores[i * 3:i * 3 + 3]
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if l > .86 or l < .1 or s < .12:
            continue
        p = n * (s + .05) * max(.2, 1.2 - abs(l - .45) * 2)   # tons médios pesam mais que os pastéis
        if p > nota:
            melhor, nota = (r, g, b), p
    if not melhor:   # selo sem cor viva (preto, sépia claro): a média
        n = len(px); melhor = tuple(sum(c[k] for c in px) // n for k in range(3))
    return "#%02x%02x%02x" % melhor


def categoria_pixel(r, g, b):
    """Em qual das 10 cores do site cai um pixel (as mesmas regras do cor_selos.py).
    Devolve {cor: peso}: perto da fronteira entre dois tons, o pixel conta um pouco para cada um."""
    import colorsys
    mx, mn = max(r, g, b) / 255, min(r, g, b) / 255
    c = mx - mn
    h, l, _ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if l < .16:
        return {"Preto": 1}
    if c < .06 or (l > .80 and c < .20):
        return {"Branco": 1} if l > .78 else {"Preto" if l < .30 else "Cinza": 1}

    def tom(h):
        h %= 360
        if h < 12 or h >= 340:
            return "Vermelho"
        if h < 40:
            return "Marrom" if (l < .42 or c < .30) else "Laranja"
        if h < 68:
            if l < .45 and c < .45:
                return "Verde" if h >= 48 else "Marrom"
            return "Amarelo"
        if h < 178:
            return "Verde"
        if h < 232:
            return "Azul"
        return "Roxo"
    pesos = {}
    for d in (-12, 0, 12):
        k = tom(h * 360 + d)
        pesos[k] = pesos.get(k, 0) + 1 / 3
    return pesos


def partes_cor(arq):
    """Quanto da foto cai em cada cor (%). Para as cores da tinta, a base é só a tinta (sem o
    papel claro); para Branco, a foto toda. A nota de 'color match' de um selo é partes[cor]."""
    try:
        im = Image.open(arq).convert("RGBA")
    except OSError:
        return None
    im.thumbnail((120, 120), reducing_gap=None)
    soma = {}
    total = 0
    for r, g, b, a in pixels(im):
        if a <= 200:
            continue
        total += 1
        for k, v in categoria_pixel(r, g, b).items():
            soma[k] = soma.get(k, 0) + v
    if not total:
        return None
    branco = soma.pop("Branco", 0)
    tinta = total - branco
    out = {k: round(100 * v / tinta) for k, v in soma.items() if tinta and round(100 * v / tinta)}
    out["Branco"] = round(100 * branco / total)
    return out


def proporcao(item):
    """Largura/altura da imagem mostrada no site (foto ou catálogo)."""
    im = item.get("meu") or item.get("cat")
    return im["w"] / im["h"] if im else None


def orienta(mm, prop):
    """Deixa (largura, altura) com a mesma orientação da imagem."""
    w, h = mm
    if prop and (w > h) != (prop > 1) and abs(prop - 1) > .08:
        w, h = h, w
    return [round(w, 1), round(h, 1)]


def calcula_tamanhos(selos):
    """Tamanho físico (mm) de cada selo, para a escala real.

    0º medida manual em data/tamanhos.json (por RHM), se houver;
    1º campo "Tamanho" do catálogo (mesmo critério para todos os selos), menos nos
       se-tenants/faixas com foto, em que o catálogo dá o tamanho de um selo só;
    2º medida do scan (inclui as pontas do picote, ~2,7 mm a mais);
    3º estimativa: selo da mesma série com proporção parecida, senão o
       tamanho típico da década com a proporção da imagem."""
    manuais = json.loads(TAMANHOS.read_text(encoding="utf-8")) if TAMANHOS.exists() else {}
    for it in selos:
        prop = proporcao(it)
        manual = re.match(r"\s*([\d.,]+)\s*[x×]\s*([\d.,]+)", str(manuais.get(it["rhm"], "")))
        if manual:
            mm = [float(manual.group(1).replace(",", ".")), float(manual.group(2).replace(",", "."))]
            it["mm"], it["mm_fonte"] = orienta(mm, prop), "manual"
            continue
        m = re.match(r"\s*([\d.,]+)\s*x\s*([\d.,]+)\s*mm", it["_tamanho"])
        # se-tenant/faixa (C-1363-1367): o "Tamanho" do catálogo é o de UM selo;
        # com foto da coleção, a medida do scan (a faixa inteira) vale mais
        if m and it.get("_mm_scan") and re.match(r"^[A-Z]+-\d+[A-Za-z]*-\d+", it["rhm"] or ""):
            m = None
        if m:
            mm = [float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))]
            it["mm"], it["mm_fonte"] = orienta(mm, prop), "catalogo"
        elif it.get("_mm_scan"):
            it["mm"], it["mm_fonte"] = orienta(it["_mm_scan"], prop), "scan"

    conhecidos = [it for it in selos if "mm" in it]
    lado_decada = {}
    for it in conhecidos:
        lado_decada.setdefault(it["ano"] // 10, []).append(max(it["mm"]))
    lado_geral = sorted(max(it["mm"]) for it in conhecidos)[len(conhecidos) // 2]

    for it in selos:
        if "mm" in it:
            continue
        prop = proporcao(it) or 1
        irmaos = [o for o in conhecidos if o["_serie"] and o["_serie"] == it["_serie"]
                  and abs(o["mm"][0] / o["mm"][1] - prop) / prop < .12]
        if irmaos:
            ws = sorted(o["mm"][0] for o in irmaos); hs = sorted(o["mm"][1] for o in irmaos)
            it["mm"] = [ws[len(ws) // 2], hs[len(hs) // 2]]
        else:
            lados = sorted(lado_decada.get(it["ano"] // 10, [])) or [lado_geral]
            lado = lados[len(lados) // 2]
            it["mm"] = [round(lado, 1), round(lado / prop, 1)] if prop >= 1 \
                else [round(lado * prop, 1), round(lado, 1)]
        it["mm_fonte"] = "estimado"

    # losango: a imagem é a caixa em volta do selo inclinado, lado × √2 (o catálogo dá o lado)
    losangos = json.loads(LOSANGOS.read_text(encoding="utf-8")) if LOSANGOS.exists() else {}
    for it in selos:
        lado = losangos.get(it["rhm"])
        if isinstance(lado, (int, float)):
            caixa = round(lado * 2 ** .5, 1)
            it["mm"], it["mm_lado"], it["mm_fonte"] = [caixa, caixa], lado, "losango"

    for it in selos:
        for k in ("_mm_scan", "_serie", "_tamanho"):
            it.pop(k, None)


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
    # se-tenants montados na revisão a partir dos avulsos (dados = junção dos avulsos)
    arq_st = col / "selos" / "setenants.json"
    if arq_st.exists():
        catalogo += json.loads(arq_st.read_text(encoding="utf-8"))
    arq_acervo = col / "selos" / "acervo.json"
    acervo = json.loads(arq_acervo.read_text(encoding="utf-8")) \
        if arq_acervo.exists() else {}

    titulos = json.loads(TITULOS.read_text(encoding="utf-8")) if TITULOS.exists() else {}
    # cor predominante (scans/cor_selos.py, na pasta colecao-selos)
    arq_cores = col / "selos" / "cores.json"
    cores = json.loads(arq_cores.read_text(encoding="utf-8")) if arq_cores.exists() else {}
    sem_traducao = set()
    usados = set()
    saida = []
    for s in sorted(catalogo, key=lambda s: (s["ano"], s.get("dados", {}).get("Cunhada em", ""), s["id"])):
        d = s.get("dados", {})
        tipo = EMISSOES.get(d.get("Emissão"))
        if not tipo or s["ano"] > ANO_MAX:
            continue
        cod_rhm = rhm(d.get("Código de Catálogo"))
        base = slug(cod_rhm) if cod_rhm else f"selo-{s['id']}"
        if base in usados:                       # RHM repetido: desempata
            base = f"{base}-{s['id']}"
        usados.add(base)

        titulo = titulos.get(s["nome"])
        if not titulo and s.get("componentes"):      # se-tenant montado: títulos dos avulsos
            por_id = {c["id"]: c for c in catalogo}
            ts = [titulos.get(por_id[i]["nome"], por_id[i]["nome"]) for i in s["componentes"] if i in por_id]
            ts = list(dict.fromkeys(ts))
            titulo = " · ".join(ts) if ts else None
        if not titulo:
            sem_traducao.add(s["nome"])
            titulo = s["nome"]
        ficha = [[c, d[c]] for c in CAMPOS_FICHA if d.get(c)]
        item = {
            "id": s["id"], "slug": base, "ano": s["ano"], "tipo": tipo,
            "titulo": titulo, "rhm": cod_rhm,
            "temas": lista(d.get("Temas")),
            "desenhistas": lista(d.get("Desenhistas")),
            "data": d.get("Cunhada em", ""),
            "cor": cores.get(str(s["id"]), {}).get("cor", ""),
            "ficha": ficha,
        }
        if destacado_de_bloco(d):
            item["destacado"] = True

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
                if fotos[0].get("mm"):
                    item["_mm_scan"] = fotos[0]["mm"]
                tom = cor_dominante(RAIZ / "public" / item["meu"]["src"][str(min(int(k) for k in item["meu"]["src"]))])
                if tom:
                    item["tom"] = tom
                # para o /admin/cores/: quanto da foto cai em cada cor e quando a foto entrou
                px = partes_cor(RAIZ / "public" / item["meu"]["src"][str(max(int(k) for k in item["meu"]["src"]))])
                if px:
                    item["meu"]["px"] = px
                item["meu"]["adicionado"] = int(origem.stat().st_mtime)
        item["_serie"] = d.get("Série", "")
        item["_tamanho"] = d.get("Tamanho", "")
        saida.append(item)

    calcula_tamanhos(saida)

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

    # cor escolhida à mão no /admin/cores/ sempre vence a análise automática
    import cores_manuais
    if DADOS.exists():
        antes = {i["id"]: i["slug"] for i in json.loads(DADOS.read_text(encoding="utf-8"))}
        for velho, novo in cores_manuais.segue_slugs(antes, {i["id"]: i["slug"] for i in saida}):
            print(f"  cor manual: {velho} agora é {novo}")
    cores_manuais.aplica(saida)

    DADOS.parent.mkdir(parents=True, exist_ok=True)
    DADOS.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8")
    # data de entrada das fotos novas (o servidor do site não tem o histórico completo do git)
    entradas = json.loads(ENTRADAS.read_text(encoding="utf-8")) if ENTRADAS.exists() else {}
    agora = int(datetime.now().timestamp())
    novos = [i["slug"] for i in saida if "meu" in i and i["slug"] not in entradas]
    if novos:
        entradas.update({s: agora for s in novos})
        ENTRADAS.write_text(json.dumps(entradas, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        print(f"  {len(novos)} foto(s) nova(s) registrada(s) em data/entradas.json")
    n_meu = sum(1 for i in saida if "meu" in i)
    fontes = {f: sum(i["mm_fonte"] == f for i in saida) for f in ("manual", "scan", "catalogo", "estimado")}
    print(f"Tamanhos: {fontes['catalogo']} do catálogo, {fontes['scan']} do scan, "
          f"{fontes['manual']} manuais, {fontes['estimado']} estimados "
          f"(corrija em data/tamanhos.json).")
    print(f"{len(saida)} selos (" + ", ".join(f"{sum(i['tipo'] == v for i in saida)} {v}" for v in EMISSOES.values()) + "), "
          f"{n_meu} na coleção. Imagens antigas removidas: {removidas}.")
    if sem_traducao:
        print(f"Títulos sem tradução ({len(sem_traducao)}) — aparecem em inglês; "
              f"acrescente-os em data/titulos_pt.json:")
        for t in sorted(sem_traducao)[:20]:
            print("   ", t)


if __name__ == "__main__":
    main()
