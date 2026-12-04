# Checklist de segurança

Mesma lista de 20 itens do site-stack/app-stack, aplicada ao facilicita (login básico, sem banco).

| #   | Item                         | Como o facilicita resolve                                                                                    | Verificação                 |
| --- | ---------------------------- | ------------------------------------------------------------------------------------------------------------ | --------------------------- |
| 1   | Esconder chaves de API       | Tokens só em variáveis de ambiente do Coolify; nada vai para a página; `.env` no `.gitignore`                | revisão                     |
| 2   | Segredos no Git              | gitleaks no CI sobre todo o histórico; `.claude/settings.json` nega leitura do `.env`                        | CI                          |
| 3   | Chave pública do banco       | N/A (não há banco)                                                                                           | —                           |
| 4   | RLS                          | N/A (não há banco; um usuário só)                                                                            | —                           |
| 5   | Criptografar dados sensíveis | Não guarda dados pessoais; pesquisas expiram em `VALIDADE_DIAS` e são apagadas                               | `jobs._limpar`              |
| 6   | Autenticação no servidor     | HTTP Basic em todas as rotas, menos `/download/<id>` (id aleatório de 40 caracteres, expira) e saúde         | `tests/test_api.py`         |
| 7   | Acesso aos logs              | Logs só no stdout do container (Coolify); o log da pesquisa não tem senha nem token                          | revisão                     |
| 8   | Adulteração de campos        | `itens.validar` aceita só as colunas conhecidas e exige as obrigatórias; id de pesquisa só hexadecimal       | `tests/test_itens.py`       |
| 9   | Cookies de sessão            | N/A (não usa cookies; Basic sobre HTTPS)                                                                     | —                           |
| 10  | Hash de senhas               | Senha única em variável de ambiente; comparação em tempo constante (`secrets.compare_digest`)                | revisão                     |
| 11  | Limitar tentativas           | Não há limite por IP no app. Se a página for divulgada, limitar no Traefik (middleware `rateLimit`)          | pendente                    |
| 12  | Proteção contra bots         | Página com login; busca na internet **nunca** resolve CAPTCHA (página pulada)                                | `web_search.eh_desafio`     |
| 13  | Queries parametrizadas       | N/A (não há banco); parâmetros do PNCP e do SearXNG codificados por `httpx`/`urllib`                         | revisão                     |
| 14  | Validar entradas             | CSV/texto/JSON validados; texto limitado a 60.000 caracteres; no máximo 200 itens                            | `tests/test_itens.py`       |
| 15  | Escapar conteúdo             | A página usa só `textContent` para dados do servidor (sem `innerHTML`)                                       | revisão de `app.js`         |
| 16  | Upload de arquivos           | Só CSV, lido em memória e decodificado como texto; nunca gravado com o nome enviado                          | revisão                     |
| 17  | Respostas enxutas            | Erros do formatador e do PNCP voltam só com o tipo do erro; OpenAPI e `/docs` desligados                     | revisão                     |
| 18  | Headers de segurança         | CSP só `'self'` (sem inline) + HSTS, nosniff, `X-Frame-Options`, `frame-ancestors`, Referrer, Permissions    | `tests/test_api.py`, CI     |
| 19  | Forçar HTTPS                 | Traefik/Coolify + HSTS                                                                                       | `curl -I http://...`        |
| 20  | Escanear dependências        | `pip-audit` no CI + Renovate + plugin `supply-chain-risk-auditor`                                            | CI                          |

Extra: o webhook do formatador exige o header `X-Facilicita-Token` (Header Auth no n8n); sem ele, 403.
