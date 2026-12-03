"""Cores predominantes escolhidas à mão no /admin/cores/ (data/cores-manuais.json, {slug: cor}).

Regra: a cor manual SEMPRE vence a análise automática (scans/cor_selos.py -> cores.json ->
importar.py). Por isso ela é aplicada em todo lugar que lê a cor do selo:
  - importar.py grava data/selos.json já com a cor manual;
  - build.py e gerar_colecao.py aplicam de novo ao ler (o admin grava só este arquivo, e o
    site é gerado sem rodar o importar);
  - quando o endereço (slug) de um selo muda (ex.: RHM corrigido), o importar.py leva a
    cor manual para o slug novo, para ela não se perder.
"""
import json
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "data" / "cores-manuais.json"
CORES = ["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Roxo", "Marrom", "Preto", "Branco", "Cinza"]


def carrega():
    return json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {}


def aplica(selos, manuais=None):
    """Põe a cor manual em s["cor"]. Devolve quantos selos receberam cor manual."""
    manuais = carrega() if manuais is None else manuais
    n = 0
    for s in selos:
        cor = manuais.get(s.get("slug"))
        if cor in CORES:
            s["cor"] = cor
            n += 1
    return n


def segue_slugs(antes, depois):
    """antes/depois: {id: slug}. Leva as cores manuais de slugs que mudaram para o slug novo."""
    manuais = carrega()
    if not manuais:
        return []
    por_slug_antigo = {slug: i for i, slug in antes.items()}
    movidos = []
    for slug in list(manuais):
        i = por_slug_antigo.get(slug)
        novo = depois.get(i) if i is not None else None
        if novo and novo != slug and novo not in manuais:
            manuais[novo] = manuais.pop(slug)
            movidos.append((slug, novo))
    if movidos:
        ordenado = dict(sorted(manuais.items()))
        ARQ.write_text(json.dumps(ordenado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return movidos
