#!/usr/bin/env python3
"""
Gera data/en.json: título, temas, técnicas de impressão e ficha de cada selo em INGLÊS,
para a versão em inglês do site (/en/). O português (data/selos.json) não muda.

Fontes, na pasta da coleção (~/Downloads/colecao-selos):
- selos/selos.json      o nome de cada selo no Colnect já é o original em inglês;
- data/titulos_en.json  títulos escritos à mão (vencem o Colnect);
- selos/selos_en.json   temas, ficha e descrição em inglês, lidos das páginas do Colnect
                        em inglês (paginas-en/) pelo colnect_en.py. Sem ele, só os títulos.

Uso:  python3 tools/dados_en.py [--colecao ~/Downloads/colecao-selos]
"""
import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from build import FICHA_EN   # rótulos da ficha: português -> inglês

ROTULOS_EN = set(FICHA_EN.values())
# técnicas com o mesmo nome dos artigos e do filtro (o Colnect separa "Offset" de "Offset lithography")
IMPRESSAO_EN = {"Offset lithography": "Offset", "Typography": "Letterpress"}


def impressao_en(v):
    for de, para in IMPRESSAO_EN.items():
        v = re.sub(rf"\b{de}\b", para, v)
    return v


def lista(valor):
    return [v.strip() for v in (valor or "").split("|") if v.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--colecao", default=str(Path.home() / "Downloads" / "colecao-selos"))
    col = Path(ap.parse_args().colecao).expanduser()
    catalogo = {s["id"]: s for s in json.loads((col / "selos" / "selos.json").read_text(encoding="utf-8"))}
    arq_en = col / "selos" / "selos_en.json"
    en = json.loads(arq_en.read_text(encoding="utf-8")) if arq_en.exists() else {}
    site = json.loads((RAIZ / "data" / "selos.json").read_text(encoding="utf-8"))
    manuais = json.loads((RAIZ / "data" / "titulos_en.json").read_text(encoding="utf-8"))

    saida, sem_catalogo, sem_en, rotulos_novos = {}, [], [], set()
    for s in site:
        c = catalogo.get(s["id"])
        if not c:
            if s["slug"] in manuais:
                saida[s["slug"]] = {"titulo": manuais[s["slug"]]}
            else:
                sem_catalogo.append(s["slug"])
            continue
        # título: o nome do Colnect (inglês); se-tenant montado = nomes dos avulsos
        if c.get("componentes"):
            nomes = [catalogo[i]["nome"] for i in c["componentes"] if i in catalogo]
            titulo = " · ".join(dict.fromkeys(nomes)) or c["nome"]
        else:
            titulo = en.get(str(s["id"]), {}).get("nome") or c["nome"]
        titulo = re.sub(r"[\s,;:]+$", "", titulo)   # vírgula solta no fim (erro da fonte)
        item = {"titulo": manuais.get(s["slug"], titulo)}
        d = en.get(str(s["id"]), {}).get("dados")
        if d:
            item["temas"] = lista(d.get("Themes"))
            item["ficha"] = [[k, impressao_en(v) if k == "Printing" else v] for k, v in d.items()]
            imp = impressao_en(d.get("Printing", ""))
            item["impressoes"] = [x.strip() for x in re.split(r"\s+and\s+|,", imp) if x.strip()]
            rotulos_novos |= set(d) - ROTULOS_EN
        else:
            sem_en.append(s["slug"])
        saida[s["slug"]] = item

    # selos montados fora do Colnect (sem página em inglês): temas e valores da ficha traduzidos
    # pelas correspondências português -> inglês dos selos que têm as duas versões
    from collections import Counter, defaultdict
    pares = defaultdict(Counter)
    por_slug = {s["slug"]: s for s in site}
    for slug, item in saida.items():
        if "ficha" not in item:
            continue
        s = por_slug[slug]
        valores = dict(item["ficha"])
        for c, v in s["ficha"]:
            if FICHA_EN.get(c) in valores:
                pares[c][(v, valores[FICHA_EN[c]])] += 1
    # temas: o Colnect ordena diferente em cada idioma, então não dá para parear por posição.
    # Começa pelos selos de um tema só e deduz o resto por eliminação (sobrou 1 de cada lado).
    tema_en = {}
    grupos = [(set(por_slug[sl]["temas"]), set(it["temas"])) for sl, it in saida.items()
              if "ficha" in it and len(por_slug[sl]["temas"]) == len(it["temas"])]
    mudou = True
    while mudou:
        mudou = False
        for pt, en in grupos:
            falta_pt = [x for x in pt if x not in tema_en]
            falta_en = en - {tema_en[x] for x in pt if x in tema_en}
            if len(falta_pt) == 1 and len(falta_en) == 1:
                tema_en[falta_pt[0]] = falta_en.pop()
                mudou = True
    # exceção: o Colnect em português chama de "Gatos" também o tema "Kites" (pipas, no C-1332)
    tema_en["Gatos"] = "Cats"
    # aparecem sempre juntos, e a eliminação não consegue separar
    tema_en.setdefault("Fórmula 1", "Formula One")
    tema_en.setdefault("Corrida de Veículos Motorizados", "Motor Racing")
    # temas que só aparecem nos selos fora do Colnect: sem par para a eliminação
    for pt, en in {"Carros de corrida": "Racing Cars", "Pilotos de corrida": "Racing Drivers",
                   "Aves de capoeira": "Poultry", "Cisnes": "Swans"}.items():
        tema_en.setdefault(pt, en)
    for a, b in tema_en.items():
        pares["_tema"][(a, b)] += 1

    def traduz(campo, v):
        opcoes = [(n, b) for (a, b), n in pares[campo].items() if a == v]
        return max(opcoes)[1] if opcoes else v
    def traduz_valor(campo, v):
        if campo == "Temas":
            return " | ".join(traduz("_tema", x.strip()) for x in v.split("|"))
        if campo == "Descrição":
            return re.sub(r"^Se-tenant formado pelos selos (.+)\.$", r"Se-tenant made up of stamps \1.", v)
        if " / " in v:   # se-tenant montado: um valor por selo
            return " / ".join(traduz_valor(campo, x) for x in v.split(" / "))
        if " | " in v and campo == "Cores":
            return " | ".join(traduz("Cores", x) for x in v.split(" | "))
        return traduz(campo, v)
    for slug, item in saida.items():
        if "ficha" in item:
            continue
        s = por_slug[slug]
        item["temas"] = [traduz("_tema", x) for x in s["temas"]]
        item["ficha"] = [[FICHA_EN.get(c, c), traduz_valor(c, v)] for c, v in s["ficha"]]
        item["impressoes"] = [x.strip() for x in re.split(r"\s+and\s+|,", dict(item["ficha"]).get("Printing", "")) if x.strip()]
        restos = [v for c, v in s["ficha"] if traduz_valor(c, v) == v and c not in ("Desenhistas", "Código de Catálogo", "Cunhada em", "Tamanho")]
        if restos:
            print(f"  {slug}: ficou em português: {restos}")

    (RAIZ / "data" / "en.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"data/en.json: {len(saida)} selos com título em inglês, {sum('ficha' in v for v in saida.values())} com ficha em inglês.")
    if sem_catalogo:
        print(f"  {len(sem_catalogo)} selos fora do catálogo do Colnect (ficam em português): {', '.join(sem_catalogo[:10])}…")
    if not en:
        print("  selos/selos_en.json não existe: salve as páginas em inglês e rode colnect_en.py.")
    elif sem_en:
        print(f"  {len(sem_en)} selos sem página em inglês: {', '.join(sem_en[:10])}…")
    if rotulos_novos:
        print("  rótulos do Colnect em inglês que a ficha não conhece (acrescente em FICHA_EN, no build.py):",
              ", ".join(sorted(rotulos_novos)))


if __name__ == "__main__":
    main()
