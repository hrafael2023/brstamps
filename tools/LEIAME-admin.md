# /admin — criar coleções com IA pelo site

O site continua estático (GitHub Pages). A IA roda num GitHub Action; a chave
da Anthropic fica nos *secrets* do repositório e nunca chega ao navegador.

```
/admin  ──(token do GitHub)──►  Action "Coleção com IA"  ──►  Claude devolve FILTROS
   ▲                                     │                     o script escolhe os selos
   └──── lê resultados/<ref>.json ◄──────┘  (branch admin-resultados)
   └──── publica conteudo/colecoes/<nome>.md na main ──► site se atualiza sozinho
```

## Configuração (uma vez)

1. **Chave da Anthropic como secret do repositório**
   GitHub → repositório `brstamps` → **Settings → Secrets and variables →
   Actions → New repository secret**
   - Name: `ANTHROPIC_API_KEY`
   - Secret: a sua chave (console.anthropic.com → API Keys)

2. **Token do GitHub para o /admin** (é ele que funciona como "senha")
   GitHub → **Settings (do seu perfil) → Developer settings → Personal access
   tokens → Fine-grained tokens → Generate new token**
   - Repository access: **Only select repositories** → `brstamps`
   - Permissions → Repository permissions: **Actions: Read and write** e
     **Contents: Read and write**
   - Escolha uma validade (ex.: 1 ano) e gere. Copie o token.

3. Abra **/admin/** no site, cole o token, crie uma senha (mínimo de 8
   caracteres) e clique em **Salvar e entrar**. O token fica guardado
   **criptografado** naquele navegador (localStorage): a chave sai da senha
   por PBKDF2-SHA256 (600 mil iterações) e cifra o token com AES-GCM
   (`src/admin-cofre.js`). A senha não é guardada em lugar nenhum.
   Nas próximas vezes, basta a senha. Depois de entrar, o token fica aberto só
   naquela aba até fechá-la ou clicar em **Sair**. Em outro computador, cole o
   token e crie a senha de novo. **Esqueci a senha** e **Trocar token** apagam
   o token salvo.

Sem o token, a página /admin não faz nada: quem não o tem não consegue
disparar a IA nem publicar. A senha protege o token salvo no navegador; quando
o site for para um servidor próprio, o ideal é proteger também a página /admin
com login no servidor (senha em hash, conferida pelo servidor).

## Usar

1. **Pedir à IA**: descreva a coleção e clique em **Gerar com IA**. O botão
   mostra "Na fila…" / "Gerando…" (cerca de 30–60 s). O Claude devolve só os
   filtros (anos, emissão, temas, palavras, designers, impressão, cores,
   cor predominante, formato, se está na coleção, quantidade), mostrados como etiquetas; quem
   escolhe os selos é o script, sempre do mesmo jeito.
2. Ajuste: clique para marcar/desmarcar, ★ para a capa; **Buscar no arquivo**
   acrescenta selos sem IA. Para editar uma coleção, escolha-a em **Coleção**.
3. **Sugerir textos com IA** (em *Dados da coleção*): com os selos marcados,
   a IA escreve título, descrição e texto de abertura usando só as informações
   desses selos (até 200), em português e em inglês. Também roda no Action,
   ~30–60 s. Revise antes de publicar.
4. **Em inglês (/en/)**: título, descrição e texto da versão em inglês.
   **Traduzir para inglês** traduz os campos em português. Se ficarem vazios,
   a tradução é feita sozinha ao publicar: o site tem sempre os dois idiomas.
5. **Publicar coleção** grava `conteudo/colecoes/<nome>.md` e
   `conteudo/en/colecoes/<nome>.md` (com `url:`, o endereço em inglês) na main;
   em ~1 min está no site. **Deletar coleção** apaga os dois.

## Onde ficam os resultados

No branch `admin-resultados` (fora da main, para não republicar o site a cada
busca): `resultados/<ref>.json` e `resultados/falhas.json` (pedidos que deram
erro, com o motivo). O andamento de cada pedido aparece em **Actions** no
GitHub ("Coleção com IA").

## Custo

Claude Opus 5.5 com esforço baixo (US$ 4 por milhão de tokens de entrada,
US$ 20 por milhão de saída). Estimativa por pedido:
- **Gerar com IA**: ~US$ 0,03–0,05 (o resumo do catálogo, ~7 mil tokens, fica
  em cache por 5 min; pedidos seguidos nesse intervalo saem por ~US$ 0,02).
- **Sugerir textos**: ~US$ 0,02 com 30 selos; ~US$ 0,06 com 200.
- **Traduzir para inglês**: ~US$ 0,01.

Os minutos de Actions são gratuitos em repositório público.

## Ferramenta local

`tools/colecoes.py` continua funcionando no Mac (com triagem da IA selo a
selo) — veja `tools/LEIAME-colecoes.md`.
