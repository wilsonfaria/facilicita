# Deploy (Coolify + Docker Compose + Traefik)

Dois serviços no `docker-compose.yml`:

- **facilicita**: FastAPI na porta 8000 (página, API, fila, Chromium). Dados no volume `facilicita-data`.
- **searxng**: metabuscador interno, sem domínio. A configuração vai dentro da imagem (`searxng/Dockerfile`),
  porque o Coolify não monta arquivos do repositório.

## Recurso no Coolify

| Campo             | Valor                                                                    |
| ----------------- | ------------------------------------------------------------------------ |
| Origem            | Public Repository → `https://github.com/wilsonfaria/facilicita`, `main`  |
| Build Pack        | Docker Compose, Base Directory `/`, arquivo `/docker-compose.yml`        |
| Domínio           | no serviço **facilicita**, com a porta do container: `https://precos.seudominio.com.br:8000` |
| Health check      | definido no compose (`/api/health`)                                      |
| Deploy            | push na `main` + Redeploy (ou webhook do GitHub)                         |

## Variáveis

Marque **Available at Buildtime** nas obrigatórias: o compose verifica `${VAR:?}` durante o build.

| Variável                                   | Obrigatória | Para quê                                                       |
| ------------------------------------------ | ----------- | -------------------------------------------------------------- |
| `PUBLIC_URL`                               | sim         | endereço público, sem a porta (links de download)              |
| `APP_USER`, `APP_PASS`                     | sim         | login da página e da API                                       |
| `SEARXNG_SECRET`                           | sim         | segredo do SearXNG (`openssl rand -hex 32`)                    |
| `FORMATADOR_URL`, `FORMATADOR_HEADER`, `FORMATADOR_TOKEN` | não | webhook do n8n que transforma texto em itens   |
| `CALLBACK_URL`                             | não         | webhook avisado quando a pesquisa termina                      |
| `WEB_REGRA`, `WEB_PISO`, `WEB_TETO`, `VALOR_ESTIMADO` | não | regras de preço sem referência (padrões: `maior`, `0.5`, `2`, `media`) |
| `PNCP_TOL_ABAIXO`, `PNCP_TOL_ACIMA`, `PNCP_MAX_CONSULTAS` | não | com referência: faixa do PNCP em torno da média das lojas (padrões: `0.2`, `0.5`, `20`) |
| `PNCP_CACHE`, `PNCP_CACHE_ITENS_DIAS`, `PNCP_CACHE_RESULTADOS_DIAS`, `PNCP_CACHE_BUSCA_HORAS` | não | cache das respostas do PNCP no volume de dados; `PNCP_CACHE=0` desliga (padrões: `1`, `30`, `7`, `24`). A internet nunca usa cache |
| `MAINTENANCE_MODE`                         | não         | `true` = página e API respondem 503                            |
| `TZ`                                       | não         | fuso do log, da planilha e dos comprovantes (padrão `America/Sao_Paulo`; sem ele o container fica em UTC) |

Lista completa e padrões: `.env.example`. Os comentários de cada uma estão no `docker-compose.yml`.

**Só chega ao container a variável listada no `environment` do `docker-compose.yml`.** Cadastrar no Coolify
uma variável que não está lá não tem efeito. Toda variável nova do `app/config.py` entra no compose como
`NOME: ${NOME:-padrão}`: assim o valor fica editável no Coolify e nada vai fixo na imagem. Segredos
(`APP_PASS`, `SEARXNG_SECRET`, `FORMATADOR_TOKEN`) ficam só no Coolify, nunca no repositório.
Mudou um valor no Coolify: **Redeploy** (ou Restart) para valer.

## Modo manutenção

1. Coolify → Environment Variables → `MAINTENANCE_MODE=true` → **Restart** (sem novo build).
2. Página responde `503` com aviso; API responde `503` em JSON; `/api/health` continua `200`.
3. Pesquisas na fila continuam quando o modo for desligado. Para sair: `MAINTENANCE_MODE=false` → Restart.

## Conferir depois do deploy

```bash
curl -s https://precos.seudominio.com.br/api/health          # {"status":"ok","maintenance":false}
curl -s -o /dev/null -w '%{http_code}\n' https://precos.seudominio.com.br/   # 401 sem login
curl -sI -u "$APP_USER:$APP_PASS" https://precos.seudominio.com.br/ | grep -i content-security-policy
```

## Rodar sem o Coolify

```bash
git clone https://github.com/wilsonfaria/facilicita.git && cd facilicita
cp .env.example .env && nano .env
printf 'services:\n  facilicita:\n    ports:\n      - "127.0.0.1:8000:8000"\n' > docker-compose.override.yml
docker compose up -d --build
curl http://127.0.0.1:8000/api/health
```

Depois publique `127.0.0.1:8000` por um proxy reverso com HTTPS (Caddy: `reverse_proxy 127.0.0.1:8000`).
Atualizar: `git pull && docker compose up -d --build`.
