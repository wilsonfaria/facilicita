# facilicita

Pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23).
Para cada item: **2 preços homologados no PNCP** + **1 preço da internet**, cada um com comprovante de data, hora e link.
Resultado: um `.zip` com a planilha (mapa de preços e fontes consultadas) e os comprovantes, baixado por um link com validade.

## Como funciona

```
Página web (CSV ou texto do descritivo, com login)
   │  texto livre → FORMATADOR_URL (n8n + OpenClaw/IA, prompt em prompts/formatador.md)
   ▼
API facilicita (FastAPI) ── fila: uma pesquisa por vez
   ├─ PNCP: lê contratações com resultado dos últimos 12 meses, escolhe itens compatíveis,
   │        pega ~6 preços homologados e usa os 2 mais próximos do grupo de preço mais comum
   ├─ Internet: SearXNG (no próprio VPS) → abre os resultados, lê o preço publicado
   │        (schema.org), pula páginas com CAPTCHA ou sem preço, tira print com data/hora/link,
   │        descarta preço abaixo de 50% da mediana do PNCP (WEB_PISO),
   │        usa a regra WEB_REGRA (maior | mediana) e guarda os 3 maiores
   └─ planilha + comprovantes → zip → /download/<id> (expira em VALIDADE_DIAS)
   │
   └─ CALLBACK_URL (opcional, n8n) é avisado quando termina
```

- As páginas de detalhe do PNCP pedem CAPTCHA a navegadores automáticos. O comprovante do PNCP é montado a partir da **API oficial**, com o endereço consultado e a data/hora. Nada tenta resolver CAPTCHA.
- O PNCP é consultado direto pela API (`PNCP_MODO=auto`); se a conexão for recusada, as consultas passam a ser feitas de dentro de uma página do portal aberta no Chromium.
- Usar o **maior** preço da internet aumenta o valor estimado e pode ser questionado como sobrepreço (a IN SEGES 65/2021 manda desconsiderar valores excessivos). A regra pode ser trocada para `mediana` no `.env`.

## Formato dos itens (CSV com `;`)

`item;descricao;unidade;quantidade;busca;obrigatorios;excluir;unidade_aceita;fator;busca_web;fator_web`

- `obrigatorios`: grupos separados por ` + ` (todos obrigatórios); alternativas por `|`. Só o começo da descrição (160 letras) é comparado.
- `excluir`: termos que eliminam o item, separados por `|`.
- `unidade_aceita`: unidades do PNCP aceitas (vazio = qualquer). `fator`: multiplica o preço do PNCP (ex.: 100 para pacote com 100 cotado por unidade).
- `busca_web` / `fator_web`: busca e fator para a internet (opcionais).

Exemplo: [itens_exemplo.csv](itens_exemplo.csv). Regras e exemplos: [prompts/formatador.md](prompts/formatador.md).

## API

| Método | Caminho | Uso |
|---|---|---|
| `POST` | `/api/pesquisas` | `arquivo` (CSV) ou `texto` (formulário) ou JSON `{"itens": [...]}` → `{id}` |
| `GET` | `/api/pesquisas/{id}` | status, progresso, log, link de download |
| `GET` | `/download/{id}` | zip (sem login: o id longo e aleatório é a chave; expira) |
| `GET` | `/saude` | verificação de funcionamento |

Página e API usam login básico (`APP_USER` / `APP_PASS`).

## Instalação no Coolify

1. **New Resource → Public Repository** → `https://github.com/wilsonfaria/facilicita`, branch `main`.
2. Build Pack **Docker Compose**, Base Directory `/`, arquivo `/docker-compose.yml`.
3. No serviço **facilicita**, domínio com a porta do container: `https://precos.seudominio.com.br:8000`. O SearXNG fica sem domínio (só rede interna).
4. **Environment Variables** (veja `.env.example`): `PUBLIC_URL` (o domínio, sem a porta), `APP_USER`, `APP_PASS`, `SEARXNG_SECRET` (`openssl rand -hex 32`), `FORMATADOR_URL`, `FORMATADOR_HEADER`, `FORMATADOR_TOKEN` e, se quiser, `CALLBACK_URL`.
5. Deploy. Conferir: `https://precos.seudominio.com.br/saude`.

Os arquivos gerados ficam no volume `facilicita-data`.

### Rodar sem o Coolify

```bash
git clone https://github.com/wilsonfaria/facilicita.git && cd facilicita
cp .env.example .env && nano .env
printf 'services:\n  facilicita:\n    ports:\n      - "127.0.0.1:8000:8000"\n' > docker-compose.override.yml
docker compose up -d --build
curl http://127.0.0.1:8000/saude
```

Depois publique `127.0.0.1:8000` por um proxy reverso com HTTPS (Caddy: `reverse_proxy 127.0.0.1:8000`). Atualizar: `git pull && docker compose up -d --build`.

## Teste de acesso ao PNCP

```bash
mkdir -p ~/teste_pncp && cd ~/teste_pncp && curl -fsSLO https://raw.githubusercontent.com/wilsonfaria/facilicita/main/teste_pncp.py
docker run --rm -v ~/teste_pncp:/app -w /app python:3.12-slim bash -c "apt-get update -qq && apt-get install -y -qq libatomic1 > /dev/null && pip install -q playwright && playwright install --with-deps chromium > /dev/null 2>&1 && python teste_pncp.py"
```

## Pendências

Veja [CONTINUAR.md](CONTINUAR.md).
