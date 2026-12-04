# 0002 — Headers, CSP e modo manutenção no FastAPI

- Status: aceita
- Data: 2026-12-04

## Contexto

No site-stack, o `server.mjs` aplica headers de segurança e o modo manutenção a todas as respostas. O facilicita
precisa do mesmo: a página tem login e mostra dados de pesquisas, e um deploy com problema deve poder ser
pausado sem novo build.

## Decisão

- Middleware `borda` em `app/main.py`: HSTS, nosniff, `X-Frame-Options: DENY`, Referrer-Policy,
  Permissions-Policy, COOP e CSP em **todas** as respostas (inclusive erros, estáticos e download).
- CSP só com `'self'` (`script-src 'self'; style-src 'self'; frame-ancestors 'none'`...). Para isso a página não
  tem estilo nem script inline: tudo em `app/static/`. Um teste garante que não volte.
- `MAINTENANCE_MODE=true`: página responde 503 com `manutencao.html`, a API responde 503 em JSON, e
  `/api/health`, `/saude` e `/static/` continuam funcionando (o Coolify não reinicia o container).
- `/api/health` no formato do site-stack (`{"status":"ok","maintenance":false}`); `/saude` continua por
  compatibilidade.

## Consequências

- Recursos externos (fontes, scripts, imagens de outro domínio) exigem mudar a CSP.
- O modo manutenção não interrompe a pesquisa em andamento; ela termina normalmente.
