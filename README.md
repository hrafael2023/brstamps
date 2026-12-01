# brstamps

Catálogo visual dos **selos comemorativos e aéreos do Brasil (1900–2000)**,
ano a ano. Imagens em cinza são referências do catálogo; as coloridas são os
selos que já estão na coleção.

Site estático, gerado com Python puro (sem dependências para o build).

## Estrutura

```
brstamps/
├── build.py            gera o site em dist/ (só biblioteca padrão)
├── tools/importar.py   traz os dados e as fotos da pasta colecao-selos
├── data/selos.json     dados dos selos (gerado pelo importar)
├── src/estilo.css      estilo
├── src/app.js          ficha completa do selo (modal)
└── public/             copiado para o site como está
    ├── _headers        cache e cabeçalhos (Cloudflare Pages / Netlify)
    └── img/c/, img/m/  imagens: catálogo (cinza) e coleção (colorida)
```

## Títulos em português

O Colnect cadastra os títulos em inglês. As traduções ficam em
`data/titulos_pt.json` (`"título no Colnect": "título em português"`) e podem
ser corrigidas à mão. Se surgir um selo sem tradução, ele aparece em inglês e o
`tools/importar.py` lista os que faltam.

## Home

Busca, números do acervo, as 3 coleções mais recentes e as chamadas dos 3
textos mais recentes. Os anos ficam no Arquivo.

## Menu e páginas

| Menu | Endereço | Fonte |
|---|---|---|
| Arquivo | `/arquivo/` (+ `/ano/AAAA/`) | `data/selos.json` |
| Coleções | `/colecoes/` e `/colecoes/<arquivo>/` | `conteudo/colecoes/*.md` |
| Textos | `/textos/` e `/textos/<arquivo>/` | `conteudo/textos/*.md` |
| Sobre | `/sobre/` | `conteudo/paginas/sobre.md` |
| Contato | `/contato/` | `conteudo/paginas/contato.md` |

O nome do arquivo `.md` vira o endereço (`santos-dumont.md` → `/colecoes/santos-dumont/`).

### Nova coleção — `conteudo/colecoes/<nome>.md`

```markdown
---
titulo: Santos Dumont
data: 2026-11-30
descricao: O inventor nos selos brasileiros, do dirigível ao 14 Bis.
capa: C-271
selos:
  - A-18
  - A-20
  - C-270
---
Texto de abertura (opcional), em Markdown.
```

`data` (AAAA-MM-DD) define a ordem: as coleções mais recentes aparecem
primeiro, e a home mostra as 3 últimas. `selos` é a lista de números RHM, na ordem em que devem aparecer (também
aceita `selos: A-18, A-20, C-270`). `capa` é opcional; sem ela, usa o primeiro
selo que já está na coleção.

Também dá para criar coleções com ajuda de IA:
- pelo site, em `/admin/` (GitHub Action + token): [`tools/LEIAME-admin.md`](tools/LEIAME-admin.md)
- no Mac, com a ferramenta local: [`tools/LEIAME-colecoes.md`](tools/LEIAME-colecoes.md)

### Novo texto — `conteudo/textos/<nome>.md`

```markdown
---
titulo: Sobre este arquivo
data: 2026-11-30
resumo: Uma frase que aparece na lista de textos.
capa: C-92
---
Texto em Markdown: ## subtítulo, **negrito**, *itálico*, [link](/arquivo/),
listas com "- ", citações com "> ".

{{selo C-92}}            ← um selo no meio do texto
{{selos C-91 C-92 A-20}} ← vários lado a lado
```

Os textos aparecem do mais recente para o mais antigo (campo `data`); a home
mostra as chamadas dos 3 últimos.
Um RHM que não existir é avisado ao rodar `python3 build.py`.

## Busca

Campo no topo de todas as páginas e em destaque na home; resultados em
`/arquivo/` (título, ano, RHM, tema, desenhista; sem diferença de acento ou
maiúscula), com ordenação (mais antigo, mais recente, alfabética) e filtros
(ano, emissão, tema, desenhista). Tudo fica no endereço, ex.:
`/arquivo/?q=santos dumont&emissao=aereo`. O índice (`arquivo/indice.json`) é
gerado pelo `build.py` e só é baixado na página de busca.

## Escala real

As páginas de ano mostram os selos em escala (chave **Tamanho real** ligada;
um quadro da grade = 55 mm). A medida de cada selo vem, nesta ordem, de:

1. `data/tamanhos.json` — medidas manuais por RHM, ex.: `{"V-31": "21 x 26"}`
2. campo "Tamanho" do catálogo
3. medida do scan da coleção
4. estimativa (selo da mesma série com a mesma proporção, ou tamanho típico da década)

Medidas estimadas aparecem com "≈". O `tools/importar.py` mostra quantas são.

## Atualizar com novas fotos da coleção

Depois de exportar novos selos na pasta `colecao-selos`
(`python3 scans/selos_scan.py --aplicar`):

```bash
cd ~/github/brstamps
python3 tools/importar.py     # precisa de Pillow: pip3 install pillow
python3 build.py
```

Ver localmente:

```bash
python3 -m http.server 8000 -d dist
```

e abrir http://localhost:8000.

Depois é só fazer commit e push; a hospedagem gera o site de novo.

## Publicação atual: GitHub Pages

**https://hrafael2023.github.io/brstamps/**

A cada push na `main`, o workflow `.github/workflows/pages.yml` gera o site
(com `BASE_PATH=/brstamps`, porque o Pages serve o site numa subpasta) e publica.
Acompanhe em *Actions* no GitHub.

## Hospedagem definitiva (fora do GitHub)

Qualquer serviço de site estático serve. Configuração para **Cloudflare Pages**
(recomendado: CDN global, banda ilimitada, domínio próprio gratuito) ou Netlify:

| Campo | Valor |
|---|---|
| Comando de build | `python3 build.py` |
| Pasta de saída | `dist` |
| Variável de ambiente | `SITE_URL=https://seudominio.com.br` (sem `BASE_PATH`) |

`SITE_URL` ativa o link canônico, o `sitemap.xml` e o `robots.txt`.
