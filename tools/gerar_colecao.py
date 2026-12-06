#!/usr/bin/env python3
"""
Gera uma coleção a partir de um pedido em linguagem natural (roda no GitHub
Action "Coleção com IA", disparado pelo /admin do site).

    python3 tools/gerar_colecao.py --pedido "futebol nos anos 70" --ref abc123 --saida /tmp/res

O Claude recebe um resumo do catálogo (campos e contagens) e devolve só
FILTROS + título, descrição e aviso. Quem escolhe os selos é este script, de
forma determinística, a partir de data/selos.json.

Com --modo textos (botão "Sugerir textos com IA"), recebe os selos escolhidos
(--selos slug1,slug2,...) e devolve título, descrição e texto de abertura, em
português e em inglês (titulo_en, descricao_en, texto_en).

Com --modo traduzir (botão "Traduzir para inglês", e na hora de publicar se o
inglês estiver vazio), recebe --textos '{"titulo":..,"descricao":..,"texto":..}'
e devolve titulo_en, descricao_en e texto_en.

Grava <saida>/resultados/<ref>.json. Em caso de erro, grava o mesmo arquivo
com status "erro" e acrescenta o ref e o motivo em <saida>/resultados/falhas.json.
A chave vem de ANTHROPIC_API_KEY (secret do repositório).
"""

import argparse
import json
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal

import cores_manuais   # tools/cores_manuais.py

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data" / "selos.json"
MODELO = "claude-opus-5-5"
BLOCOS = {"Folha de lembrança", "Folha de Mini", "Painel completo"}


def norm(t):
    t = unicodedata.normalize("NFD", str(t))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def campo(s, nome):
    return dict(s["ficha"]).get(nome, "")


def valores(s, nome):
    return [v.strip() for v in campo(s, nome).split("|") if v.strip()]


def carrega():
    selos = json.loads(DADOS.read_text(encoding="utf-8"))
    cores_manuais.aplica(selos)   # a cor escolhida no /admin/cores/ vence a automática
    for s in selos:
        s["_assunto"] = norm(" ".join([s["titulo"], campo(s, "Série"), campo(s, "Descrição")]))
        s["_cores"] = [norm(c) for c in valores(s, "Cores")]
        s["_impressao"] = norm(campo(s, "Impressão"))
        s["_formato"] = campo(s, "Formato")
    return selos


# ------------------------------------------------------------------ resumo do catálogo
def resumo_catalogo(selos):
    def lista(cont):
        return "\n".join(f"- {v} ({n})" for v, n in sorted(cont.items(), key=lambda x: (-x[1], x[0].lower())))

    decadas = Counter(f"{s['ano'] // 10 * 10}s" for s in selos)
    return f"""Catálogo: {len(selos)} selos comemorativos, aéreos, semipostais e de taxa postal do Brasil, de {min(s['ano'] for s in selos)} a {max(s['ano'] for s in selos)}.
No acervo do dono do site: {sum('meu' in s for s in selos)}.

Emissão: {', '.join(f"{t} ({n})" for t, n in Counter(s['tipo'] for s in selos).most_common())}

Selos por década:
{lista(decadas)}

Formatos:
{lista(Counter(s['_formato'] for s in selos))}

Impressão:
{lista(Counter(campo(s, 'Impressão') for s in selos if campo(s, 'Impressão')))}

Cores de impressão do catálogo (um selo pode ter várias):
{lista(Counter(v for s in selos for v in valores(s, 'Cores')))}

Cor predominante (uma por selo, vista na imagem; só selos do acervo):
{lista(Counter(s.get('cor') for s in selos if s.get('cor') and 'meu' in s)) or '- (nenhum selo do acervo classificado)'}

Desenhistas:
{lista(Counter(x for s in selos for x in s['desenhistas']))}

Temas:
{lista(Counter(t for s in selos for t in s['temas']))}
"""


# ------------------------------------------------------------------ Claude
SISTEMA = """Você monta coleções temáticas para o brstamps, um arquivo de selos \
comemorativos, aéreos, semipostais e de taxa postal do Brasil (1900–2000). Converta o pedido do usuário em FILTROS \
sobre o catálogo descrito abaixo. Você não escolhe selos: um programa aplica os filtros.

Como o programa aplica os filtros (todos combinados com E):
- ano_de / ano_ate: limites de ano; 0 = sem limite. "Década de 70" = 1970 a 1979.
- emissao: "comemorativo", "aereo", "semipostal" (selos com sobretaxa beneficente), "taxa" (taxa postal obrigatória) ou "todas".
- ASSUNTO: o selo entra se tiver QUALQUER um dos temas OU contiver QUALQUER uma das \
palavras (no título, série ou descrição, sem diferenciar acentos). Se temas e palavras \
estiverem vazios, não há filtro de assunto.
  * temas: só nomes EXATOS da lista de temas do catálogo. Prefira o tema mais específico \
e acrescente temas próximos quando fizer sentido.
  * palavras: termos em português que aparecem nos títulos (nomes próprios, assuntos). \
Use radicais curtos quando ajudar ("futebol", "copa").
- desenhistas: o selo precisa ter um desses desenhistas (nomes exatos da lista). \
Use só se o pedido falar de quem desenhou.
- impressao: o selo precisa ter um desses tipos de impressão (nomes da lista). Só se pedido.
- cor_predominante: o selo precisa ter uma dessas cores predominantes (Vermelho, Laranja, \
Amarelo, Verde, Azul, Roxo, Marrom, Preto, Branco, Cinza). Só vale para selos do \
acervo do dono: com esse filtro, entram apenas os que ele tem. Use quando o pedido falar da cor \
do selo ("selos azuis", "paleta quente" = Vermelho, Laranja, Amarelo). Agrupe tons: rosa e \
vinho = Vermelho; dourado = Amarelo; sépia = Marrom; lilás = Roxo.
- cores: cores de impressão do catálogo (nomes da lista). Use só se o pedido falar de \
tinta/impressão específica; para "selos azuis", prefira cor_predominante.
- formato: "todos", "so_selos" (sem blocos/folhinhas) ou "so_blocos".
- colecao: "todos", "tenho" (só os que estão no acervo do dono, isto é, os selos que ele tem; \
"na minha coleção" também quer dizer isso) ou "faltam" (os que ainda não estão no acervo).
- quantidade: número máximo de selos (em ordem cronológica); 0 = todos.

Também escreva, em português do Brasil e sem inventar fatos:
- titulo: nome curto da coleção (até 5 palavras).
- descricao: uma frase de até 20 palavras.
- aviso: vazio, ou uma frase curta se o pedido for ambíguo, se algo pedido não existir \
no catálogo, ou se os filtros forem uma aproximação.

CATÁLOGO
"""


def pede_filtros(pedido, selos):
    import anthropic
    from pydantic import BaseModel

    class Filtros(BaseModel):
        ano_de: int
        ano_ate: int
        emissao: Literal["todas", "comemorativo", "aereo", "semipostal", "taxa"]
        temas: List[str]
        palavras: List[str]
        desenhistas: List[str]
        impressao: List[str]
        cores: List[str]
        cor_predominante: List[Literal["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Roxo", "Marrom", "Preto", "Branco", "Cinza"]]
        formato: Literal["todos", "so_selos", "so_blocos"]
        colecao: Literal["todos", "tenho", "faltam"]
        quantidade: int

    class Resposta(BaseModel):
        filtros: Filtros
        titulo: str
        descricao: str
        aviso: str

    r = anthropic.Anthropic().beta.messages.parse(
        model=MODELO,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=[{"type": "text", "text": SISTEMA + resumo_catalogo(selos),
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": f"Pedido: {pedido}"}],
        output_format=Resposta,
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou o pedido. Tente reformular.")
    if r.stop_reason == "max_tokens" or r.parsed_output is None:
        raise RuntimeError("A resposta do modelo veio incompleta. Tente de novo.")
    return r.parsed_output.model_dump()


SISTEMA_TEXTOS = """Você escreve para o brstamps, um arquivo visual de selos do Brasil \
voltado a designers. Escreva em português do Brasil, tom claro e sóbrio. Use SOMENTE as \
informações fornecidas sobre os selos; não invente fatos, datas ou números.
- titulo: curto (até 5 palavras).
- descricao: uma frase de até 20 palavras.
- texto: 1 ou 2 parágrafos curtos de apresentação, em Markdown simples (sem títulos).
Escreva também a versão em inglês (titulo_en, descricao_en, texto_en): tradução fiel e \
natural, título em Title Case, mantendo os nomes próprios."""

SISTEMA_TRADUZIR = """Você traduz para o inglês os textos de uma coleção do brstamps, um \
arquivo visual de selos do Brasil voltado a designers. Tradução fiel e natural, tom claro e \
sóbrio; não acrescente nem retire informações. Título em Title Case. Mantenha os nomes próprios \
em português (com a tradução entre parênteses só quando \
ajudar). Preserve o Markdown do texto."""

MAX_SELOS_TEXTOS = 200


def linha_selo(s):
    d = campo(s, "Descrição")[:180]
    return (f'{s["ano"]} | {s["titulo"]} | série: {campo(s, "Série")} | '
            f'temas: {", ".join(s["temas"])}' + (f" | {d}" if d else ""))


def pede_textos(pedido, slugs, selos):
    import anthropic
    from pydantic import BaseModel

    class Textos(BaseModel):
        titulo: str
        descricao: str
        texto: str
        titulo_en: str
        descricao_en: str
        texto_en: str

    por_slug = {s["slug"]: s for s in selos}
    escolhidos = [por_slug[x] for x in slugs if x in por_slug]
    if not escolhidos:
        raise RuntimeError("Selecione alguns selos antes de pedir os textos.")
    escolhidos.sort(key=lambda s: (s["data"] or str(s["ano"]), s["rhm"]))
    r = anthropic.Anthropic().beta.messages.parse(
        model=MODELO,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=SISTEMA_TEXTOS,
        messages=[{"role": "user", "content":
                   f"Ideia da coleção: {pedido or '(não informada)'}\n\n{len(escolhidos)} selos "
                   f"escolhidos (ano | título | série | temas | descrição):\n"
                   + "\n".join(linha_selo(s) for s in escolhidos[:MAX_SELOS_TEXTOS])}],
        output_format=Textos,
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou o pedido. Tente reformular.")
    if r.stop_reason == "max_tokens" or r.parsed_output is None:
        raise RuntimeError("A resposta do modelo veio incompleta. Tente de novo.")
    return r.parsed_output.model_dump()


def traduz(textos):
    import anthropic
    from pydantic import BaseModel

    class Ingles(BaseModel):
        titulo_en: str
        descricao_en: str
        texto_en: str

    pt = {k: str(textos.get(k) or "").strip() for k in ("titulo", "descricao", "texto")}
    if not pt["titulo"]:
        raise RuntimeError("Dê um título à coleção antes de traduzir.")
    r = anthropic.Anthropic().beta.messages.parse(
        model=MODELO,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=SISTEMA_TRADUZIR,
        messages=[{"role": "user", "content":
                   f"Título: {pt['titulo']}\nDescrição: {pt['descricao']}\n\nTexto:\n{pt['texto']}"}],
        output_format=Ingles,
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou a tradução.")
    if r.stop_reason == "max_tokens" or r.parsed_output is None:
        raise RuntimeError("A tradução veio incompleta. Tente de novo.")
    return r.parsed_output.model_dump()


# ------------------------------------------------------------------ filtros (determinístico)
def valida(filtros, selos):
    """Mantém só valores que existem no catálogo (nomes exatos, sem diferenciar caixa)."""
    existentes = {
        "temas": {t for s in selos for t in s["temas"]},
        "desenhistas": {x for s in selos for x in s["desenhistas"]},
        "impressao": {campo(s, "Impressão") for s in selos if campo(s, "Impressão")},
        "cores": {v for s in selos for v in valores(s, "Cores")},
    }
    descartados = []
    for chave, validos in existentes.items():
        mapa = {norm(v): v for v in validos}
        ok = []
        for v in filtros.get(chave, []):
            if norm(v) in mapa:
                ok.append(mapa[norm(v)])
            else:
                descartados.append(f"{chave}: {v}")
        filtros[chave] = ok
    filtros["palavras"] = [p for p in (filtros.get("palavras") or []) if p.strip()]
    return filtros, descartados


def aplica(filtros, selos):
    f = filtros
    temas = set(f["temas"])
    palavras = [norm(p) for p in f["palavras"]]
    desenh = set(f["desenhistas"])
    impressao = {norm(i) for i in f["impressao"]}
    cores = {norm(c) for c in f["cores"]}
    predominante = set(f.get("cor_predominante") or [])
    saida = []
    for s in selos:
        if f["ano_de"] and s["ano"] < f["ano_de"]:
            continue
        if f["ano_ate"] and s["ano"] > f["ano_ate"]:
            continue
        if f["emissao"] != "todas" and s["tipo"] != f["emissao"]:
            continue
        if temas or palavras:
            if not (temas & set(s["temas"]) or any(p in s["_assunto"] for p in palavras)):
                continue
        if desenh and not desenh & set(s["desenhistas"]):
            continue
        if impressao and s["_impressao"] not in impressao:
            continue
        if cores and not cores & set(s["_cores"]):
            continue
        if predominante and ("meu" not in s or s.get("cor") not in predominante):
            continue
        if f["formato"] == "so_selos" and s["_formato"] in BLOCOS:
            continue
        if f["formato"] == "so_blocos" and s["_formato"] not in BLOCOS:
            continue
        if f["colecao"] == "tenho" and "meu" not in s:
            continue
        if f["colecao"] == "faltam" and "meu" in s:
            continue
        saida.append(s)
    saida.sort(key=lambda s: (s["data"] or str(s["ano"]), s["rhm"]))
    if f["quantidade"] and f["quantidade"] > 0:
        saida = saida[:f["quantidade"]]
    return saida


# ------------------------------------------------------------------ saída
def grava(destino, dados):
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pedido", default="")
    ap.add_argument("--modo", default="filtros", choices=["filtros", "textos", "traduzir", ""])
    ap.add_argument("--selos", default="", help="slugs separados por vírgula (modo textos)")
    ap.add_argument("--textos", default="", help='JSON {"titulo","descricao","texto"} (modo traduzir)')
    ap.add_argument("--ref", required=True)
    ap.add_argument("--saida", required=True, type=Path, help="pasta do branch de resultados")
    a = ap.parse_args()
    pasta = a.saida / "resultados"
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    modo = a.modo or "filtros"
    base = {"ref": a.ref, "pedido": a.pedido, "criado": agora, "modo": modo}
    try:
        pedido = a.pedido.strip()
        if len(pedido) > 500:
            raise RuntimeError("Pedido longo demais (máximo 500 caracteres).")
        if modo == "traduzir":
            try:
                textos = json.loads(a.textos or "{}")
            except ValueError:
                raise RuntimeError("Textos para traduzir em formato inválido.")
            txt = traduz(textos)
            grava(pasta / f"{a.ref}.json", {**base, "status": "ok", **txt})
            print("Tradução:", txt["titulo_en"])
            return
        if modo == "textos":
            slugs = [x.strip() for x in a.selos.split(",") if x.strip()]
            txt = pede_textos(pedido, slugs, carrega())
            grava(pasta / f"{a.ref}.json", {**base, "status": "ok", **txt})
            print("Textos:", txt["titulo"])
            return
        if not pedido:
            raise RuntimeError("Pedido vazio.")
        selos = carrega()
        resp = pede_filtros(pedido, selos)
        filtros, descartados = valida(resp["filtros"], selos)
        escolhidos = aplica(filtros, selos)
        aviso = resp["aviso"].strip()
        if descartados:
            aviso = (aviso + " " if aviso else "") + "Ignorados por não existirem no catálogo: " + ", ".join(descartados) + "."
        if not escolhidos:
            aviso = (aviso + " " if aviso else "") + "Nenhum selo atende a esses filtros."
        grava(pasta / f"{a.ref}.json", {
            **base, "status": "ok", "titulo": resp["titulo"], "descricao": resp["descricao"],
            "aviso": aviso, "filtros": filtros, "total": len(escolhidos),
            "slugs": [s["slug"] for s in escolhidos],
        })
        print(f"{len(escolhidos)} selos. Filtros: {json.dumps(filtros, ensure_ascii=False)}")
    except Exception as e:  # registra a falha para o /admin mostrar
        motivo = str(e) or type(e).__name__
        if "Could not resolve authentication" in motivo:
            motivo = "Chave da API ausente: cadastre o secret ANTHROPIC_API_KEY no repositório."
        try:
            import anthropic
            if isinstance(e, anthropic.AuthenticationError):
                motivo = "Chave da API inválida ou ausente (secret ANTHROPIC_API_KEY)."
            elif isinstance(e, anthropic.RateLimitError):
                motivo = "Limite de uso da API atingido. Tente de novo em alguns minutos."
            elif isinstance(e, anthropic.APIStatusError):
                motivo = f"Erro da API da Anthropic ({e.status_code}): {e.message}"
        except ImportError:
            pass
        grava(pasta / f"{a.ref}.json", {**base, "status": "erro", "motivo": motivo})
        arq_falhas = pasta / "falhas.json"
        falhas = json.loads(arq_falhas.read_text(encoding="utf-8")) if arq_falhas.exists() else []
        falhas.append({"ref": a.ref, "pedido": a.pedido, "criado": agora, "motivo": motivo})
        grava(arq_falhas, falhas)
        print("FALHA:", motivo, file=sys.stderr)


if __name__ == "__main__":
    main()
