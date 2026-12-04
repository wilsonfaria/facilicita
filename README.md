# facilicita

Pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23).
Para cada item: **2 preços homologados no PNCP** + **1 preço da internet**, cada um com comprovante de data, hora e link.
Resultado: um `.zip` com a planilha (mapa de preços e fontes consultadas) e os comprovantes, baixado por um link com validade.

## Como funciona

```
Página web (CSV ou texto do descritivo, com login)
   │  texto livre → FORMATADOR_URL (n8n + Gemini, prompt em prompts/formatador.md)
   ▼
API facilicita (FastAPI) ── fila: uma pesquisa por vez
   ├─ com modelo de referência (coluna referencia):
   │   1. Internet: SearXNG busca o modelo → abre as lojas, lê o preço publicado (schema.org),
   │      só vale loja cujo produto traz o código do modelo; tira as lojas fora da curva;
   │      preço de referência = média das lojas; orçamento = loja mais próxima da média
   │   2. PNCP: contratações com resultado dos últimos 12 meses, itens compatíveis, só preços
   │      entre 80% e 150% da referência (PNCP_TOL_ABAIXO / PNCP_TOL_ACIMA); usa os 2 mais próximos
   ├─ sem referência:
   │   1. PNCP: ~6 preços homologados, usa os 2 mais próximos do grupo de preço mais comum
   │   2. Internet: busca geral, descarta preço abaixo de 50% (WEB_PISO) ou acima de 2× (WEB_TETO)
   │      a mediana do PNCP, usa a regra WEB_REGRA (maior | mediana) e guarda os 3 maiores
   ├─ páginas com CAPTCHA ou sem preço são puladas; todo preço da internet tem print com data/hora/link
   └─ planilha + comprovantes → zip → /download/<id> (expira em VALIDADE_DIAS)
   │
   └─ CALLBACK_URL (opcional, n8n) é avisado quando termina
```

- As páginas de detalhe do PNCP pedem CAPTCHA a navegadores automáticos. O comprovante do PNCP é montado a partir da **API oficial**, com o endereço consultado e a data/hora. Nada tenta resolver CAPTCHA.
- O PNCP é consultado direto pela API (`PNCP_MODO=auto`); se a conexão for recusada, as consultas passam a ser feitas de dentro de uma página do portal aberta no Chromium.
- Com referência, o preço real do modelo nas lojas limita os preços do PNCP: contratações muito acima ou abaixo do mercado ficam de fora (aparecem como "fora da faixa" na aba Fontes consultadas).
- Sem referência, usar o **maior** preço da internet aumenta o valor estimado e pode ser questionado como sobrepreço (IN SEGES 65/2021). A regra pode ser trocada para `mediana` no `.env`.

## Formato dos itens (CSV com `;`)

`item;descricao;unidade;quantidade;busca;obrigatorios;excluir;unidade_aceita;fator;busca_web;fator_web;referencia`

- `obrigatorios`: grupos separados por ` + ` (todos obrigatórios); alternativas por `|`. Só o começo da descrição (160 letras) é comparado.
- `excluir`: termos que eliminam o item, separados por `|`.
- `unidade_aceita`: unidades do PNCP aceitas (vazio = qualquer). `fator`: multiplica o preço do PNCP (ex.: 100 para pacote com 100 cotado por unidade).
- `busca_web` / `fator_web`: busca e fator para a internet (opcionais).
- `referencia`: modelo comercial que atende o item, com marca e código (ex.: `Intelbras Attiv 1200VA`). Opcional, mas recomendado: muda a ordem da pesquisa (veja acima). Deixe vazio em licenças de software (lojas mostram preço mensal).

Exemplo: [itens_exemplo.csv](itens_exemplo.csv). Regras e exemplos: [prompts/formatador.md](prompts/formatador.md).

## API

| Método | Caminho | Uso |
|---|---|---|
| `POST` | `/api/pesquisas` | `arquivo` (CSV) ou `texto` (formulário) ou JSON `{"itens": [...]}` → `{id}` |
| `GET` | `/api/pesquisas/{id}` | status, progresso, log, link de download |
| `POST` | `/api/pesquisas/{id}/retomar` | volta para a fila uma pesquisa com erro, do item em que parou (409 se não estiver em erro) |
| `GET` | `/download/{id}` | zip (sem login: o id longo e aleatório é a chave; expira) |
| `GET` | `/api/pesquisas` | pesquisas recentes |
| `GET` | `/api/health` | verificação de funcionamento (sem login; `/saude` também responde) |

Página e API usam login básico (`APP_USER` / `APP_PASS`).

## Instalação

Coolify (build pack Docker Compose), variáveis, modo manutenção e instalação sem o Coolify: [docs/deploy.md](docs/deploy.md).

## Desenvolvimento

Segue os padrões do [Site Stack](https://github.com/wilsonfaria/site-stack) (regras em [AGENTS.md](AGENTS.md)).

```bash
uv venv && uv pip install -r requirements-dev.txt
uv run --no-project ruff check .     # lint
uv run --no-project pytest           # testes
```

O CI roda lint, testes, `pip-audit`, gitleaks e um smoke test do container. Segurança: [docs/security-checklist.md](docs/security-checklist.md). Decisões: [docs/adr/](docs/adr/).

## Teste de acesso ao PNCP

```bash
mkdir -p ~/teste_pncp && cd ~/teste_pncp && curl -fsSLO https://raw.githubusercontent.com/wilsonfaria/facilicita/main/teste_pncp.py
docker run --rm -v ~/teste_pncp:/app -w /app python:3.12-slim bash -c "apt-get update -qq && apt-get install -y -qq libatomic1 > /dev/null && pip install -q playwright && playwright install --with-deps chromium > /dev/null 2>&1 && python teste_pncp.py"
```

## Pendências

Veja [CONTINUAR.md](CONTINUAR.md).
