# 0001 — Python com os padrões do Site Stack

- Status: aceita
- Data: 2026-12-04

## Contexto

O facilicita nasceu em Python e está em produção (Coolify, desde 04/12/2026). O motor depende de Playwright com
Chromium (prints e leitura de preços), openpyxl (planilha) e da API do PNCP. Existem dois templates do time:

- **Site Stack** (Astro): sites e blogs estáticos, sem login nem banco.
- **App Stack** (Next.js + Postgres): aplicações com login, cadastros e fila.

A interface é uma página única: enviar itens, acompanhar a fila e baixar o zip.

## Decisão

- Manter o código em **Python** (FastAPI + uvicorn) e adotar os **padrões** do Site Stack: `AGENTS.md`, tokens
  visuais, headers de segurança e CSP sem `unsafe-inline`, modo manutenção, `/api/health`, CI com testes,
  audit, gitleaks e smoke test do container, Renovate, docs e ADRs, skills e plugins do time.
- Página sem framework e sem build: `app/static/` com HTML, CSS e JS servidos pelo próprio FastAPI.
- Avaliado e não adotado agora:
  - reescrever em TypeScript: projeto grande, com risco de regressão no que já funciona;
  - Astro estático na frente do FastAPI: vale quando a interface crescer (histórico detalhado, revisão dos
    itens antes de pesquisar, mapa de preços na tela). Nesse caso, gerar o Astro num estágio do Dockerfile e
    servir `dist/` pelo FastAPI, mantendo um container só.

## Consequências

- Um container para app e página; o SearXNG fica num segundo serviço interno.
- Sem banco: o estado das pesquisas fica em JSON no volume `/data` e expira com o link.
- Os tokens visuais são copiados em CSS puro; ao mudar a identidade no site-stack, copiar os valores para
  `app/static/tokens.css`.
