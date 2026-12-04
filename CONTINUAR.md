# Prompt de continuação (cole no Claude Code do outro PC)

> Abra o Claude Code na pasta do clone deste repositório (`git clone https://github.com/wilsonfaria/facilicita.git`)
> e cole o texto abaixo como primeira mensagem.

---

Vamos continuar o projeto **facilicita** (este repositório). Leia `AGENTS.md`, `README.md`, `prompts/formatador.md` e o código em `app/` antes de começar.

## Contexto

- Sistema pessoal de pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23).
- Por item: **2 preços homologados do PNCP + 1 preço da internet**. Todo preço sai com data, hora e link de acesso.
- Resultado: zip (planilha "Mapa de preços" + "Fontes consultadas" + comprovantes PNG) num link de download que expira em 7 dias.
- Já existe e foi testado:
  - `app/` (FastAPI): página web (CSV ou texto), fila com uma pesquisa por vez, PNCP, internet via SearXNG + Chromium, planilha, zip, link de download e login básico.
  - `docker-compose.yml` com o serviço e o SearXNG interno. Feito para o Coolify (build pack Docker Compose); o proxy do Coolify publica com HTTPS.
- Teste local completo (03/12/2026, 2 itens: monitor e nobreak): ~1 min por item, 2 preços do PNCP + 1 da internet (Kalunga e outra loja) por item, planilha e zip com comprovantes OK.
- Teste no VPS (`teste_pncp.py`): o VPS consulta o PNCP **direto pela API** (status 200) e também pelo navegador.
- **Em produção desde 04/12/2026**, no Coolify (build pack Docker Compose). Caminho completo testado: texto livre → formatador no n8n → PNCP (2 preços) → internet (1 preço) → planilha e zip.
- Formatador: fluxo **"Facilicita: formatador de itens"** no n8n, publicado. Webhook `POST /webhook/facilicita-formatador` com Header Auth (`X-Facilicita-Token`) → Code com o prompt de `prompts/formatador.md` embutido → API do Gemini (`gemini-3.5-flash-lite`, resposta com schema JSON) → validação → `{"itens": [...]}`; erros voltam com 422 e `{"erro"}`. Usa o Gemini, e não o OpenClaw, porque o OpenClaw não tem entrada HTTP simples (ele só chama o n8n).
- 04/12/2026: **retomada**: cada item pronto é gravado em `parciais.json` na pasta da pesquisa. Pesquisa interrompida por reinício volta para a fila e pesquisa com erro ganha o botão "Retomar do item em que parou" (`POST /api/pesquisas/{id}/retomar`); nos dois casos os itens prontos não são refeitos e o registro continua.
- 04/12/2026: `opentelemetry-api==1.45.3` fixado no `requirements.txt`: a 1.46.0 mudou `get_logger` e o FastAPI 0.165.1 dava 500 em toda rota (Coolify mostrava 503).
- 04/12/2026: **cache do PNCP** (`app/cache.py`, SQLite em `DATA_DIR/cache_pncp.sqlite3`): itens de contratação por 30 dias, resultados homologados por 7, busca de editais por 24 h; erro e resposta vazia não entram. O comprovante e a aba "Fontes consultadas" mostram quando o dado foi lido de fato do PNCP. A internet não usa cache (preço e print do momento, IN 65/2021). `PNCP_CACHE=0` desliga.
- 04/12/2026: o zip guarda só o print da loja escolhida na internet; as demais lojas ficam na aba "Fontes consultadas", sem imagem.
- 04/12/2026: preço da internet abaixo de 50% da mediana do PNCP é descartado (`WEB_PISO`; ex.: preço mensal de licença anual).
- 04/12/2026: preço da internet acima de 2× a mediana do PNCP é descartado (`WEB_TETO`; ex.: nobreak 1200 VA a R$ 4.499,10 numa loja, contra R$ 978,78 na loja oficial).
- 04/12/2026: **modelo de referência** (coluna `referencia`): internet primeiro, média das lojas do modelo como preço de referência, PNCP só entre 80% e 150% dela. Motivo: o preço real do item que se quer comprar ancora a pesquisa; no teste, o conector RJ-45 tinha PNCP ~4× acima do mercado e o nobreak uma loja a 4× do preço normal.
- **Pendente no n8n (fazer no PC com a MCP do n8n):** o prompt do formatador ganhou o campo `referencia`; copiar `prompts/formatador.md` para a constante `PROMPT` do nó "Monta pedido ao Gemini" e incluir `referencia` no schema JSON da resposta.
- 04/12/2026: aplicados os **padrões do site-stack** sem trocar o Python (ADR 0001): `AGENTS.md`, docs e ADRs, tokens visuais e página nova (tema escuro, pesquisas recentes, arrastar CSV), CSP sem inline, headers, `MAINTENANCE_MODE`, `/api/health`, pytest + ruff + pip-audit + gitleaks + smoke test no CI, Renovate. FastAPI e python-multipart atualizados (vulnerabilidades).
- Correções feitas no deploy: imagem base fixada em `python:3.12-slim-bookworm` (o Playwright 1.49 não instala dependências no Debian 13) e SearXNG com o `settings.yml` dentro da imagem (`searxng/Dockerfile`), porque montar arquivo do repositório não funciona no Coolify.

## Decisões já tomadas (não mudar sem perguntar)

1. Entrada pela **página web**. CSV no formato padrão vai direto. Texto livre vai para o formatador (n8n + Gemini) e volta como `{"itens": [...]}`.
2. Ordem e escolha (decidido em 04/12/2026): com **modelo de referência** (coluna `referencia`), a internet vem primeiro: o modelo é cotado nas lojas, as lojas fora da curva saem, o preço de referência é a **média** das demais e o orçamento da internet é a loja mais próxima dessa média; depois o PNCP, aceitando só preços entre **80% e 150%** dessa média (`PNCP_TOL_ABAIXO=0.2`, `PNCP_TOL_ACIMA=0.5`), os 2 mais próximos dela. Sem referência (ou sem preço do modelo): PNCP pelo grupo de preços mais comum e internet pelo **maior** preço (`WEB_REGRA=maior`) entre 50% (`WEB_PISO`) e 2× (`WEB_TETO`) a mediana do PNCP.
3. Valor estimado do item = **média** dos 3 orçamentos (`VALOR_ESTIMADO`).
4. Licenças (ex.: Microsoft 365): preço do PNCP é **anual por usuário**; **não multiplicar** por 3.
5. **Nunca** resolver ou contornar CAPTCHA. As páginas de detalhe do PNCP pedem CAPTCHA, então o comprovante do PNCP é gerado a partir da API oficial. Páginas da internet com desafio anti-robô são puladas.
6. Uma pesquisa por vez, com pausa entre consultas, para não bloquear o IP do VPS no PNCP.
7. Repositório **público**: não subir `.env`, tokens nem dados de órgão ou cliente.

## Tarefas agora (este PC tem a MCP do n8n)

1. **Validar o resultado em produção** com os 5 itens (desktop i5, monitor 23,8", headset USB, nobreak 1200 VA, Microsoft 365). Conferir na aba "Fontes consultadas" se os 2 preços do PNCP são do produto certo e se o preço da internet vem de página de produto (não de acessório nem de listagem).
2. **Prompt do formatador**: em 04/12/2026 entrou a regra "nunca excluir o que faz parte do próprio produto" (o Gemini excluía `bateria` no nobreak). Conferir nas próximas pesquisas se o campo `excluir` continua bom. **Ao mudar `prompts/formatador.md`, atualizar também a constante `PROMPT` no nó "Monta pedido ao Gemini"** do fluxo no n8n.
3. **Aviso de conclusão (opcional)**: webhook no n8n para `CALLBACK_URL`, que recebe `{id, status, download, erro}` e avisa por Telegram (o bot do blog já existe) ou e-mail.
4. **Ajustes conhecidos**:
   - a busca na internet traz muitas páginas de listagem (ex.: `/busca`, `lista.mercadolivre`, `/s?k=`), que não têm preço de produto e são puladas; se faltar preço, priorizar páginas de produto;
   - conferir o tempo por item em produção;
   - a chave do Gemini é a mesma do fluxo do blog (limites e cobrança compartilhados); se precisar, criar uma chave só para o facilicita.

Deploy e variáveis: veja `docs/deploy.md`. Atualizar a produção: push na `main` e Redeploy no Coolify.

## Como testar localmente

```bash
docker run -d --name fac-searx -p 127.0.0.1:8888:8080 -e SEARXNG_SECRET=teste -v "$PWD/searxng/settings.yml:/etc/searxng/settings.yml:ro" searxng/searxng:latest
pip install -r requirements.txt && playwright install chromium
SEARXNG_URL=http://127.0.0.1:8888 DATA_DIR=./data python -m uvicorn app.main:app --port 8000
# abrir http://127.0.0.1:8000 e enviar itens_exemplo.csv
```
