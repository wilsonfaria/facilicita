# Prompt de continuação (cole no Claude Code do outro PC)

> Abra o Claude Code na pasta do clone deste repositório (`git clone https://github.com/wilsonfaria/facilicita.git`)
> e cole o texto abaixo como primeira mensagem.

---

Vamos continuar o projeto **facilicita** (este repositório). Leia `README.md`, `prompts/formatador.md` e o código em `app/` antes de começar.

## Contexto

- Sistema pessoal de pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23).
- Por item: **2 preços homologados do PNCP + 1 preço da internet**. Todo preço sai com data, hora e link de acesso.
- Resultado: zip (planilha "Mapa de preços" + "Fontes consultadas" + comprovantes PNG) num link de download que expira em 7 dias.
- Já existe e foi testado:
  - `app/` (FastAPI): página web (CSV ou texto), fila com uma pesquisa por vez, PNCP, internet via SearXNG + Chromium, planilha, zip, link de download e login básico.
  - `docker-compose.yml` com o serviço e o SearXNG interno. O serviço publica só em `127.0.0.1:8000`, para ficar atrás do proxy reverso com HTTPS.
- Teste local completo (03/12/2026, 2 itens: monitor e nobreak): ~1 min por item, 2 preços do PNCP + 1 da internet (Kalunga e outra loja) por item, planilha e zip com comprovantes OK.
- Teste no VPS (`teste_pncp.py`): o VPS consulta o PNCP **direto pela API** (status 200) e também pelo navegador.

## Decisões já tomadas (não mudar sem perguntar)

1. Entrada pela **página web**. CSV no formato padrão vai direto. Texto livre vai para o formatador (n8n + OpenClaw) e volta como `{"itens": [...]}`.
2. 3º orçamento: **busca geral na internet com o maior preço** (`WEB_REGRA=maior`), escolhido só entre resultados que passam nos filtros do item; a planilha guarda os 3 maiores. Avisar uma vez que o maior preço pode ser questionado como sobrepreço (IN 65/2021); já está no README.
3. Valor estimado do item = **média** dos 3 orçamentos (`VALOR_ESTIMADO`).
4. Licenças (ex.: Microsoft 365): preço do PNCP é **anual por usuário**; **não multiplicar** por 3.
5. **Nunca** resolver ou contornar CAPTCHA. As páginas de detalhe do PNCP pedem CAPTCHA, então o comprovante do PNCP é gerado a partir da API oficial. Páginas da internet com desafio anti-robô são puladas.
6. Uma pesquisa por vez, com pausa entre consultas, para não bloquear o IP do VPS no PNCP.
7. Repositório **público**: não subir `.env`, tokens nem dados de órgão ou cliente.

## Tarefas agora (este PC tem as MCPs do n8n e do OpenClaw)

1. **Formatador no n8n**: fluxo com Webhook (POST `{"texto"}`, autenticação por header Bearer) → agente (OpenClaw ou nó de IA) com o prompt de `prompts/formatador.md` → validação do JSON → resposta `{"itens": [...]}`.
   - Antes de ligar, verificar pela MCP como o OpenClaw recebe chamadas por HTTP.
   - Se o OpenClaw não tiver entrada HTTP simples, usar o nó de IA do próprio n8n com o mesmo prompt.
   - Testar com um descritivo real e conferir se os campos saem como os exemplos do prompt.
2. **Aviso de conclusão (opcional)**: webhook no n8n para `CALLBACK_URL`, que recebe `{id, status, download, erro}` e avisa por e-mail ou Telegram.
3. **Deploy no VPS**:
   - `git clone`, depois `.env` a partir de `.env.example` com `PUBLIC_URL`, `APP_USER`, `APP_PASS`, `SEARXNG_SECRET`, `FORMATADOR_URL`, `FORMATADOR_TOKEN` e `CALLBACK_URL`;
   - `docker compose up -d --build`;
   - proxy reverso com HTTPS para `127.0.0.1:8000`.
   - O acesso ao VPS é só pelo console web (porta 22 fechada). Passar comandos curtos e baixar arquivos pelo GitHub.
4. **Validar em produção** com 5 itens (desktop i5, monitor 23,8", headset USB, nobreak 1200 VA, Microsoft 365) antes de rodar listas grandes. Conferir a aba "Fontes consultadas", a escolha dos 2 preços do PNCP e o preço da internet.
5. **Ajustes conhecidos**:
   - a busca na internet traz muitas páginas de listagem (ex.: `/busca`, `lista.mercadolivre`, `/s?k=`), que não têm preço de produto e são puladas; se faltar preço, priorizar páginas de produto;
   - conferir o tempo por item.

## Como testar localmente

```bash
docker run -d --name fac-searx -p 127.0.0.1:8888:8080 -e SEARXNG_SECRET=teste -v "$PWD/searxng/settings.yml:/etc/searxng/settings.yml:ro" searxng/searxng:latest
pip install -r requirements.txt && playwright install chromium
SEARXNG_URL=http://127.0.0.1:8888 DATA_DIR=./data python -m uvicorn app.main:app --port 8000
# abrir http://127.0.0.1:8000 e enviar itens_exemplo.csv
```
