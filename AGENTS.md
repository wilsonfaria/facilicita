# Padrão de desenvolvimento — facilicita

Pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23): por item, 2 preços homologados do PNCP
+ 1 preço da internet, com comprovantes. Segue os **padrões** do [Site Stack](https://github.com/wilsonfaria/site-stack)
(regras para agentes, tokens visuais, headers e CSP, modo manutenção, CI, Renovate, docs e ADRs), mas o código é
**Python**: o motor depende de Playwright/Chromium, openpyxl e da API do PNCP (veja `docs/adr/0001-stack.md`).
Regras abaixo valem para pessoas e agentes.

## Stack

| Camada     | Escolha                                                                                         |
| ---------- | ----------------------------------------------------------------------------------------------- |
| Linguagem  | Python 3.12 (imagem `python:3.12-slim-bookworm`)                                                |
| API/página | FastAPI + uvicorn · página única em `app/static/` (HTML, CSS e JS sem framework, sem build)     |
| Motor      | PNCP (API oficial) · SearXNG interno + Playwright/Chromium · openpyxl para a planilha           |
| Fila       | thread única em `app/jobs.py`, estado em JSON no volume `/data` (uma pesquisa por vez)          |
| Formatador | n8n + Gemini (texto livre → itens); prompt em `prompts/formatador.md` (skill `formatador`)      |
| Estilo     | `app/static/tokens.css` (mesmos tokens do site-stack/app-stack) + `app/static/app.css`          |
| Testes     | pytest (unidade + API com TestClient) · ruff · pip-audit · gitleaks · smoke test do container   |
| Deploy     | Docker Compose · Coolify · Traefik (`docs/deploy.md`)                                           |

## Comandos

```bash
uv venv && uv pip install -r requirements-dev.txt   # ambiente de desenvolvimento
uv run --no-project ruff check .                    # lint
uv run --no-project pytest                          # testes (não abrem navegador nem acessam a rede)
uvx pip-audit -r requirements.txt                   # vulnerabilidades nas dependências
```

**Uma tarefa só está pronta quando `ruff check` e `pytest` passam.** Mudou a página? Confira em desktop,
celular e tema escuro, sem erros nem violações de CSP no console.

## Estrutura

```
app/
  main.py          rotas, login básico, headers de segurança, CSP, modo manutenção, /api/health
  jobs.py          fila (uma pesquisa por vez), estado em /data/jobs/<id>/status.json, limpeza
  pipeline.py      roda uma pesquisa: com referência, internet → PNCP; sem, PNCP → internet; planilha → zip
  pncp.py          consulta ao PNCP (direto pela API ou de dentro do portal no Chromium)
  cache.py         cache das respostas do PNCP em SQLite no DATA_DIR (itens 30 dias, resultados 7, busca 24 h)
  web_search.py    3º orçamento: SearXNG → páginas de produto → preço → print só da loja escolhida; média das lojas do modelo; sem referência, piso/teto e regra
  matching.py      comparação de descrições (casa) e estatísticas de preço
  itens.py         leitura de CSV e chamada ao formatador
  report.py        planilha e comprovante do PNCP
  config.py        variáveis de ambiente
  static/          index.html, app.js, app.css, tokens.css, manutencao.html
prompts/           prompt do formatador (embutido no fluxo do n8n)
searxng/           imagem do SearXNG com settings.yml
tests/             pytest
docs/              deploy, segurança, ADRs
```

## Regras

### Pesquisa de preços (não mudar sem perguntar)

1. Ordem e escolha (decidido em 04/12/2026): com **modelo de referência** (coluna `referencia`), a internet vem primeiro: o modelo é cotado nas lojas, as lojas fora da curva saem, o preço de referência é a **média** das demais e o orçamento da internet é a loja mais próxima dessa média; depois o PNCP, aceitando só preços entre **80% e 150%** dessa média (`PNCP_TOL_ABAIXO=0.2`, `PNCP_TOL_ACIMA=0.5`), os 2 mais próximos dela.
   Sem referência (ou sem preço do modelo): PNCP pelo grupo de preços mais comum e internet pelo **maior** preço
   (`WEB_REGRA=maior`) entre 50% (`WEB_PISO`) e 2× (`WEB_TETO`) a mediana do PNCP.
2. Valor estimado = **média** dos 3 orçamentos (`VALOR_ESTIMADO`).
3. Licenças: preço do PNCP é anual por usuário; **não multiplicar**.
4. **Nunca** resolver ou contornar CAPTCHA ou desafio anti-robô: a página é pulada.
5. Uma pesquisa por vez, com pausa entre consultas, para não bloquear o IP no PNCP.
6. Todo preço sai com data, hora, link e comprovante.

### Código

- Código, nomes e mensagens em português (como o resto do projeto); commits em inglês ou português, curtos.
- Configuração só por variável de ambiente em `app/config.py`, com padrão seguro; documente em `.env.example`.
- Funções com regra de negócio ficam puras e testadas em `tests/` (ex.: `casa`, `escolher_pncp`, `referencia_lojas`, `aplicar_piso`).
- Testes não abrem navegador nem acessam a rede.
- O `.env`, tokens e dados de órgão ou cliente **nunca** vão para o Git (repositório público).

### Segurança (`docs/security-checklist.md`)

- Headers e CSP ficam no middleware `borda` de `app/main.py` e valem para todas as respostas.
- CSP só com `'self'`: **nada de `<style>`, `style="..."`, `<script>` inline ou `onclick`** (há teste para isso).
  Recurso externo novo exige mudar a CSP e justificar.
- Dados do servidor entram na página só por `textContent`, nunca por `innerHTML`.
- `/download/<id>` é público de propósito (o id longo e aleatório é a chave e expira); o resto exige login.

### Interface

- Cores **semânticas** de `tokens.css` (`--primary`, `--muted-foreground`, `--success`...). A marca muda só em
  `--brand-hue`. Misturas de cor com `color-mix(in srgb, ...)` (em oklch o branco desvia o tom).
- Tema escuro automático (`prefers-color-scheme`). Foco visível, contraste AA, `prefers-reduced-motion`.
- Um `h1` por página; abas, barra de progresso e alertas com os papéis ARIA corretos.

## Skills (`.claude/skills/`)

| Skill                   | Quando usar                                                   |
| ----------------------- | ------------------------------------------------------------- |
| `formatador`            | Mudar o prompt ou o fluxo do n8n que transforma texto em itens |
| `grill-me` / `grilling` | Questionar um plano até não sobrar suposição                  |
| `web-design-guidelines` | Auditoria de UI/acessibilidade da página                      |

Plugins do time em `.claude/settings.json`: Superpowers, Anthropic example-skills (frontend-design),
Humanizer e Trail of Bits supply-chain-risk-auditor. Modelos: advisor Opus, subagentes Haiku.
