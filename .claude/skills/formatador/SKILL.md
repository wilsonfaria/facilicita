---
name: formatador
description: Ajustar o formatador de itens (texto livre → JSON de itens) do facilicita. Use ao mudar prompts/formatador.md, ao revisar os campos obrigatorios/excluir devolvidos pela IA ou ao mexer no fluxo "Facilicita: formatador de itens" do n8n.
---

# Formatador de itens

O texto colado na página vai para um webhook do n8n (`FORMATADOR_URL`, header `FORMATADOR_HEADER` com
`FORMATADOR_TOKEN`). O fluxo monta o pedido ao Gemini com o prompt de `prompts/formatador.md` **embutido** no nó
"Monta pedido ao Gemini" (constante `PROMPT`), valida e devolve `{"itens": [...]}` (erro: 422 com `{"erro"}`).

## Ao mudar o prompt

1. Edite `prompts/formatador.md` (fonte da verdade, versionada).
2. Atualize a constante `PROMPT` no nó "Monta pedido ao Gemini" com o mesmo texto (MCP do n8n:
   `update_workflow` com `setNodeParameter` em `jsCode`) e **publique** o fluxo.
3. Teste com os 5 itens de referência (desktop i5, monitor 23,8", headset USB, nobreak 1200 VA, Microsoft 365) e
   confira `obrigatorios` e `excluir` de cada um.
4. Faça o commit de `prompts/formatador.md`. O facilicita não precisa de redeploy (o prompt roda no n8n).

## O que conferir na resposta

- `obrigatorios`: grupos separados por ` + `, alternativas com `|`; só termos que aparecem no começo da descrição
  de um produto certo (`casa()` compara só os primeiros 160 caracteres, sem acentos e sem maiúsculas).
- `excluir`: só acessórios e produtos parecidos. **Nunca** partes do próprio produto (nobreak tem bateria
  interna; computador tem SSD; headset tem microfone). Termos reais em português, sem palavras grudadas.
- Licenças: unidade por usuário/ano, `fator` 1 (não multiplicar).
- Nada de dados de órgão ou cliente no repositório (repositório público).
