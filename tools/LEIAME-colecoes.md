# Criador de coleções (com IA)

Ferramenta local para montar coleções do brstamps. Roda **só no seu Mac**:
a chave da API da Anthropic nunca vai para o site nem para o GitHub.

## Primeira vez

O ambiente Python com o SDK da Anthropic fica em `tools/.venv` (fora do git).
Se ele não existir (por exemplo, num computador novo):

```bash
cd ~/github/brstamps && /opt/homebrew/bin/python3.14 -m venv tools/.venv && tools/.venv/bin/pip install anthropic
```

Defina a chave da API **no seu terminal** (substitua pelo valor da sua chave,
criada em console.anthropic.com → API Keys):

```bash
echo 'export ANTHROPIC_API_KEY="cole-a-chave-aqui"' >> ~/.zshrc && source ~/.zshrc
```

Assim ela fica salva para os próximos terminais. Não coloque a chave em
nenhum arquivo dentro do repositório.

## Usar

```bash
cd ~/github/brstamps && tools/.venv/bin/python tools/colecoes.py
```

O navegador abre a ferramenta. Feche com Ctrl+C no terminal.

1. **Pedir à IA** — descreva a coleção ("selos sobre futebol da década de 70",
   "aviação até 1950", "selos desenhados por Martha Poppe com animais").
   A IA:
   - converte o pedido em critérios (anos, emissão, temas do catálogo,
     palavras), mostrados como etiquetas;
   - confere cada candidato e marca os que pertencem à coleção, com o motivo.
   Os incluídos aparecem primeiro e já marcados; os descartados vêm depois,
   para você conferir.
2. **Ajustar** — clique num selo para marcar/desmarcar; a ★ escolhe a capa.
   "Filtrar à mão" busca sem IA, para acrescentar selos.
   A aba **Selecionados** mostra a coleção como vai ficar (ordem cronológica).
3. **Dados da coleção** — título, data, descrição e texto de abertura.
   "Sugerir textos com IA" propõe os três a partir dos selos selecionados
   (só com as informações do catálogo; revise antes de publicar).
4. **Salvar coleção** grava `conteudo/colecoes/<nome>.md`.
   **Salvar e publicar** também faz commit e push — em ~1 minuto está no site.

Para editar uma coleção existente, escolha-a em **Coleção** no topo.

## Custo

Usa o Claude Opus 5.5 ($4 por milhão de tokens de entrada, $20 de saída).
Uma busca típica (algumas dezenas de candidatos) custa alguns centavos de
dólar; pedidos muito amplos, com centenas de candidatos, custam mais — a
ferramenta confere no máximo 600 candidatos por busca e avisa quando o pedido
precisa ser mais específico. Se o modelo recusar um pedido, a API tenta de
novo automaticamente com outro modelo (fallback).
