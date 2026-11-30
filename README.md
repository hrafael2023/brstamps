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

## Hospedagem (fora do GitHub)

Qualquer serviço de site estático serve. Configuração para **Cloudflare Pages**
(recomendado: CDN global, banda ilimitada, domínio próprio gratuito) ou Netlify:

| Campo | Valor |
|---|---|
| Comando de build | `python3 build.py` |
| Pasta de saída | `dist` |
| Variável de ambiente | `SITE_URL=https://seudominio.com.br` |

`SITE_URL` ativa o link canônico, o `sitemap.xml` e o `robots.txt`.
