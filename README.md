# facilicita

Pesquisa de preços para contratações públicas (Lei 14.133/2021, art. 23): PNCP + busca na internet, com comprovantes de data, hora e link.

## Teste de acesso ao PNCP no servidor

```bash
mkdir -p ~/teste_pncp && cd ~/teste_pncp && curl -fsSLO https://raw.githubusercontent.com/wilsonfaria/facilicita/main/teste_pncp.py
docker run --rm -v ~/teste_pncp:/app -w /app python:3.12-slim bash -c "pip install -q playwright && playwright install --with-deps chromium > /dev/null 2>&1 && python teste_pncp.py"
```
