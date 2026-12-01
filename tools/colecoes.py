#!/usr/bin/env python3
"""
Criador de coleções do brstamps — roda só no seu Mac (a chave da API nunca
vai para o site).

    tools/.venv/bin/python tools/colecoes.py

Abre o navegador numa página local onde você:
  1. descreve a coleção ("selos sobre futebol da década de 70");
  2. a IA (Claude) transforma o pedido em critérios (anos, temas do catálogo,
     emissão, palavras) e depois confere candidato por candidato;
  3. você ajusta a seleção, escolhe a capa, escreve (ou pede sugestão de)
     título e texto;
  4. salva em conteudo/colecoes/<nome>.md — e, se quiser, publica (git push).

Requer a variável ANTHROPIC_API_KEY no terminal (só para as funções de IA;
filtros manuais, edição e gravação funcionam sem ela).
"""

import json
import os
import re
import subprocess
import sys
import threading
import unicodedata
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Literal
from urllib.parse import unquote, urlparse

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data" / "selos.json"
PASTA_COLECOES = RAIZ / "conteudo" / "colecoes"
PUBLIC = RAIZ / "public"
PAGINA = Path(__file__).resolve().parent / "colecoes.html"
MODELO = "claude-opus-5-5"
LOTE_TRIAGEM = 120          # selos por chamada na triagem
MAX_CANDIDATOS = 600        # acima disso, pede critérios mais estreitos


# ------------------------------------------------------------------ dados
def norm(t):
    t = unicodedata.normalize("NFD", str(t))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def carrega():
    selos = json.loads(DADOS.read_text(encoding="utf-8"))
    for s in selos:
        f = dict(s["ficha"])
        s["serie"] = f.get("Série", "")
        s["descricao"] = f.get("Descrição", "")
        s["_texto"] = norm(" ".join([s["titulo"], s["serie"], s["descricao"],
                                     " ".join(s["temas"]), " ".join(s["desenhistas"])]))
    return selos


SELOS = carrega()
POR_ID = {s["id"]: s for s in SELOS}
POR_RHM = {re.sub(r"[^a-z0-9]", "", s["rhm"].lower()): s for s in SELOS if s["rhm"]}
TEMAS = sorted({t for s in SELOS for t in s["temas"]}, key=str.lower)
DESENHISTAS = sorted({x for s in SELOS for x in s["desenhistas"]}, key=str.lower)


def selo_publico(s):
    """O que a página precisa de cada selo."""
    if "meu" in s:
        src = s["meu"]["src"]
        img = src[str(sorted(int(w) for w in src)[0])]
    else:
        img = s["cat"]["src"]
    return {"id": s["id"], "ano": s["ano"], "data": s["data"], "titulo": s["titulo"], "rhm": s["rhm"],
            "tipo": s["tipo"], "temas": s["temas"], "desenhistas": s["desenhistas"],
            "serie": s["serie"], "img": "/" + img, "meu": "meu" in s}


def candidatos(c):
    """Aplica critérios: ano, emissão, e (temas OU palavras OU desenhistas)."""
    temas = {norm(t) for t in c.get("temas", [])}
    palavras = [norm(p) for p in c.get("palavras", []) if p.strip()]
    desenh = [norm(d) for d in c.get("desenhistas", []) if d.strip()]
    ano_de, ano_ate = c.get("ano_de") or 0, c.get("ano_ate") or 0
    emissao = c.get("emissao") or "todas"
    tem_conteudo = bool(temas or palavras or desenh)
    saida = []
    for s in SELOS:
        if ano_de and s["ano"] < ano_de:
            continue
        if ano_ate and s["ano"] > ano_ate:
            continue
        if emissao in ("comemorativo", "aereo") and s["tipo"] != emissao:
            continue
        if tem_conteudo:
            ok = (any(norm(t) in temas for t in s["temas"])
                  or any(p in s["_texto"] for p in palavras)
                  or any(d in norm(" ".join(s["desenhistas"])) for d in desenh))
            if not ok:
                continue
        saida.append(s)
    saida.sort(key=lambda s: (s["data"] or f"{s['ano']}", s["rhm"]))
    return saida


# ------------------------------------------------------------------ IA (Claude)
try:
    import anthropic
    from pydantic import BaseModel
except ImportError:  # roda sem IA se o SDK não estiver instalado
    anthropic = None
    BaseModel = object


if anthropic:
    class Criterios(BaseModel):
        ano_de: int             # 0 = sem limite
        ano_ate: int            # 0 = sem limite
        emissao: Literal["todas", "comemorativo", "aereo"]
        temas: List[str]        # só nomes da lista de temas do catálogo
        palavras: List[str]     # palavras-chave em português, sem acento obrigatório
        desenhistas: List[str]
        resumo: str             # uma frase explicando a interpretação

    class Decisao(BaseModel):
        id: int
        incluir: bool
        motivo: str

    class Triagem(BaseModel):
        decisoes: List[Decisao]

    class Textos(BaseModel):
        titulo: str
        descricao: str
        texto: str


def cliente():
    if not anthropic:
        raise RuntimeError("SDK da Anthropic não instalado. Use tools/.venv/bin/python tools/colecoes.py")
    return anthropic.Anthropic()


def pergunta(modelo_saida, sistema, conteudo, max_tokens=16000):
    """Uma chamada com saída estruturada (e fallback automático em recusa)."""
    r = cliente().beta.messages.parse(
        model=MODELO,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        system=sistema,
        messages=[{"role": "user", "content": conteudo}],
        output_format=modelo_saida,
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou o pedido. Tente reformular.")
    if r.stop_reason == "max_tokens":
        raise RuntimeError("A resposta ficou longa demais. Tente um pedido mais específico.")
    return r.parsed_output


SISTEMA_CRITERIOS = """Você ajuda a montar coleções temáticas num catálogo de selos \
comemorativos e aéreos do Brasil (1900–2000). Converta o pedido do usuário em critérios \
de busca.

Regras:
- ano_de / ano_ate: limites de ano (0 quando não houver). "Década de 70" = 1970 a 1979.
- emissao: "comemorativo", "aereo" ou "todas".
- temas: escolha SOMENTE nomes exatos da lista de temas abaixo que tenham relação com o \
pedido (pode ser vazia). Prefira incluir temas próximos a deixar algo de fora; a triagem \
posterior elimina o que não servir.
- palavras: termos em português para procurar no título, série e descrição dos selos \
(nomes próprios, assuntos). Use radicais curtos quando ajudar (ex.: "futebol", "copa").
- desenhistas: só se o pedido mencionar quem desenhou.
- resumo: uma frase curta, em português, dizendo como você interpretou o pedido.

Lista de temas do catálogo:
""" + "\n".join(TEMAS)

SISTEMA_TRIAGEM = """Você revisa candidatos para uma coleção temática de selos do Brasil. \
Para cada selo listado, decida se ele pertence à coleção descrita pelo usuário, usando \
apenas as informações fornecidas (título, série, temas, descrição, ano). Inclua quando o \
assunto principal ou um elemento central do selo corresponde ao pedido; exclua quando a \
relação é só incidental. O motivo deve ter no máximo 12 palavras, em português. Responda \
com uma decisão para CADA id recebido."""

SISTEMA_TEXTOS = """Você escreve para o brstamps, um arquivo visual de selos do Brasil \
voltado a designers. Escreva em português do Brasil, tom claro e sóbrio. Use SOMENTE as \
informações fornecidas sobre os selos; não invente fatos, datas ou números. \
titulo: curto (até 5 palavras). descricao: uma frase de até 20 palavras. \
texto: 1 ou 2 parágrafos curtos de apresentação, em Markdown simples (sem títulos)."""


def linha_selo(s):
    d = s["descricao"][:180]
    return (f'{s["id"]} | {s["ano"]} | {s["titulo"]} | série: {s["serie"]} | '
            f'temas: {", ".join(s["temas"])}' + (f" | {d}" if d else ""))


def ia_buscar(pedido):
    c = pergunta(Criterios, SISTEMA_CRITERIOS, f"Pedido: {pedido}", max_tokens=4000)
    crit = c.model_dump()
    validos = {t.lower(): t for t in TEMAS}
    crit["temas"] = [validos[t.lower()] for t in crit["temas"] if t.lower() in validos]
    cands = candidatos(crit)
    aviso = ""
    if len(cands) > MAX_CANDIDATOS:
        aviso = (f"{len(cands)} candidatos — muitos para conferir. Mostrei os {MAX_CANDIDATOS} "
                 f"primeiros; refine o pedido (ex.: um período menor).")
        cands = cands[:MAX_CANDIDATOS]
    decisoes = {}
    for i in range(0, len(cands), LOTE_TRIAGEM):
        lote = cands[i:i + LOTE_TRIAGEM]
        t = pergunta(Triagem, SISTEMA_TRIAGEM,
                     f"Coleção pedida: {pedido}\n\nSelos (id | ano | título | série | temas | descrição):\n"
                     + "\n".join(linha_selo(s) for s in lote))
        for d in t.decisoes:
            decisoes[d.id] = {"incluir": d.incluir, "motivo": d.motivo}
    resultado = []
    for s in cands:
        d = decisoes.get(s["id"], {"incluir": False, "motivo": "sem decisão da IA"})
        resultado.append({**selo_publico(s), **d})
    return {"criterios": crit, "selos": resultado, "aviso": aviso}


def ia_textos(pedido, ids):
    selos = [POR_ID[i] for i in ids if i in POR_ID]
    if not selos:
        raise RuntimeError("Selecione alguns selos antes de pedir os textos.")
    t = pergunta(Textos, SISTEMA_TEXTOS,
                 f"Ideia da coleção: {pedido or '(não informada)'}\n\n{len(selos)} selos selecionados "
                 f"(id | ano | título | série | temas | descrição):\n"
                 + "\n".join(linha_selo(s) for s in selos[:200]), max_tokens=4000)
    return t.model_dump()


# ------------------------------------------------------------------ arquivos .md
def slug(t):
    t = re.sub(r"[^a-z0-9]+", "-", norm(t)).strip("-")
    return t[:60] or "colecao"


def le_colecao(nome):
    arq = PASTA_COLECOES / f"{nome}.md"
    texto = arq.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", texto, re.S)
    meta, corpo, chave = {}, (m.group(2).strip() if m else texto), None
    for linha in (m.group(1).splitlines() if m else []):
        if re.match(r"^\s*-\s+", linha) and chave:
            meta.setdefault(chave, [])
            if isinstance(meta[chave], str):
                meta[chave] = [meta[chave]] if meta[chave] else []
            meta[chave].append(re.sub(r"^\s*-\s+", "", linha).strip())
        elif ":" in linha:
            chave, valor = linha.split(":", 1)
            chave = chave.strip().lower()
            meta[chave] = valor.strip()
    rhms = meta.get("selos", [])
    if isinstance(rhms, str):
        rhms = [x for x in re.split(r"[,\s]+", rhms) if x]
    selos = [POR_RHM.get(re.sub(r"[^a-z0-9]", "", r.lower())) for r in rhms]
    return {"slug": nome, "titulo": meta.get("titulo", ""), "descricao": meta.get("descricao", ""),
            "data": meta.get("data", ""), "capa": meta.get("capa", ""), "texto": corpo,
            "selos": [selo_publico(s) for s in selos if s]}


def salva_colecao(d):
    nome = slug(d.get("slug") or d.get("titulo") or "")
    arq = PASTA_COLECOES / f"{nome}.md"
    if arq.exists() and not d.get("sobrescrever"):
        return {"existe": True, "slug": nome}
    ids = [int(i) for i in d.get("ids", [])]
    selos = [POR_ID[i] for i in ids if i in POR_ID]
    if not selos:
        raise RuntimeError("A coleção precisa ter pelo menos um selo.")
    sem_rhm = [s["titulo"] for s in selos if not s["rhm"]]
    selos = [s for s in selos if s["rhm"]]
    limpa = lambda t: " ".join(str(t or "").split())
    linhas = ["---", f"titulo: {limpa(d.get('titulo')) or nome}", f"data: {d.get('data') or date.today().isoformat()}"]
    if limpa(d.get("descricao")):
        linhas.append(f"descricao: {limpa(d['descricao'])}")
    capa = POR_ID.get(int(d["capa"])) if str(d.get("capa") or "").isdigit() else None
    if capa and capa["rhm"]:
        linhas.append(f"capa: {capa['rhm']}")
    linhas.append("selos:")
    linhas += [f"  - {s['rhm']}" for s in selos]
    linhas.append("---")
    texto = (d.get("texto") or "").strip()
    PASTA_COLECOES.mkdir(parents=True, exist_ok=True)
    arq.write_text("\n".join(linhas) + "\n" + (texto + "\n" if texto else ""), encoding="utf-8")
    return {"ok": True, "slug": nome, "arquivo": str(arq.relative_to(RAIZ)), "total": len(selos),
            "sem_rhm": sem_rhm}


def publica(nome):
    arq = PASTA_COLECOES / f"{slug(nome)}.md"
    if not arq.exists():
        raise RuntimeError("Salve a coleção antes de publicar.")
    rel = str(arq.relative_to(RAIZ))
    passos = [["git", "add", rel],
              ["git", "commit", "-m", f"Coleção: {slug(nome)}"],
              ["git", "push"]]
    saida = []
    for p in passos:
        r = subprocess.run(p, cwd=RAIZ, capture_output=True, text=True)
        saida.append(f"$ {' '.join(p)}\n{(r.stdout + r.stderr).strip()}")
        if r.returncode != 0 and not (p[1] == "commit" and "nothing to commit" in r.stdout + r.stderr):
            raise RuntimeError("\n\n".join(saida))
    return {"ok": True, "log": "\n\n".join(saida)}


# ------------------------------------------------------------------ servidor
class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responde(self, cod, corpo, tipo="application/json; charset=utf-8"):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        caminho = unquote(urlparse(self.path).path)
        if caminho == "/":
            return self.responde(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
        if caminho == "/api/dados":
            colecoes = sorted(a.stem for a in PASTA_COLECOES.glob("*.md")) if PASTA_COLECOES.exists() else []
            return self.responde(200, {"selos": [selo_publico(s) for s in SELOS], "temas": TEMAS,
                                       "desenhistas": DESENHISTAS, "colecoes": colecoes,
                                       "ia": bool(anthropic and (os.environ.get("ANTHROPIC_API_KEY")
                                                                 or os.environ.get("ANTHROPIC_AUTH_TOKEN")))})
        if caminho.startswith("/api/colecao/"):
            nome = caminho.rsplit("/", 1)[1]
            if not (PASTA_COLECOES / f"{nome}.md").exists():
                return self.responde(404, {"erro": "Coleção não encontrada."})
            return self.responde(200, le_colecao(nome))
        if caminho.startswith("/img/"):
            arq = (PUBLIC / caminho.lstrip("/")).resolve()
            if PUBLIC.resolve() in arq.parents and arq.exists():
                return self.responde(200, arq.read_bytes(), "image/webp")
        self.responde(404, {"erro": "não encontrado"})

    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            rota = urlparse(self.path).path
            if rota == "/api/filtrar":
                r = {"selos": [selo_publico(s) for s in candidatos(d)]}
            elif rota == "/api/ia/buscar":
                r = ia_buscar(d.get("pedido", "").strip())
            elif rota == "/api/ia/textos":
                r = ia_textos(d.get("pedido", ""), [int(i) for i in d.get("ids", [])])
            elif rota == "/api/salvar":
                r = salva_colecao(d)
            elif rota == "/api/publicar":
                r = publica(d.get("slug", ""))
            else:
                return self.responde(404, {"erro": "rota desconhecida"})
            self.responde(200, r)
        except Exception as e:  # mensagens legíveis na página
            msg = str(e)
            if anthropic:
                if isinstance(e, anthropic.AuthenticationError):
                    msg = "Chave da API inválida. Confira ANTHROPIC_API_KEY."
                elif isinstance(e, anthropic.RateLimitError):
                    msg = "Limite de uso da API atingido. Espere um pouco e tente de novo."
                elif isinstance(e, anthropic.APIConnectionError):
                    msg = "Sem conexão com a API da Anthropic."
                elif isinstance(e, anthropic.APIStatusError):
                    msg = f"Erro da API ({e.status_code}): {e.message}"
            if "Could not resolve authentication" in msg or "api_key" in msg.lower():
                msg = "ANTHROPIC_API_KEY não definida no terminal. Veja tools/LEIAME-colecoes.md."
            self.responde(400, {"erro": msg})


def main():
    porta = 8742
    for p in range(porta, porta + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        sys.exit("Não consegui abrir o servidor local.")
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    tem_chave = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    print(f"Criador de coleções em {url}")
    print("IA: " + ("ativa" if anthropic and tem_chave else
                    "desligada (defina ANTHROPIC_API_KEY para usar)" if anthropic else
                    "desligada (rode com tools/.venv/bin/python)"))
    print("Feche com Ctrl+C.")
    if "--sem-navegador" not in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")


if __name__ == "__main__":
    main()
