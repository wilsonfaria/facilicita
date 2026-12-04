import json
import urllib.request

from playwright.sync_api import sync_playwright

U = '/api/search/?q=monitor&tipos_documento=edital&ordenacao=-data&pagina=1&tam_pagina=20&status=todos'
try:
    r = urllib.request.urlopen(urllib.request.Request('https://pncp.gov.br' + U, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
    print('1) acesso direto (sem navegador): OK', r.status)
except Exception as e:
    print('1) acesso direto (sem navegador): FALHOU', type(e).__name__)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto('https://pncp.gov.br/app/editais?q=&pagina=1', wait_until='domcontentloaded', timeout=60000)
    get = lambda u: pg.evaluate("async u => { const r = await fetch(u); return [r.status, await r.text()] }", u)
    s, t = get(U); print('2) busca pelo navegador:', s)
    x = [i for i in json.loads(t)['items'] if i.get('tem_resultado')][0]
    base = f"/api/pncp/v1/orgaos/{x['orgao_cnpj']}/compras/{x['ano']}/{x['numero_sequencial']}/itens"
    s, t = get(base + '?pagina=1&tamanhoPagina=50'); it = json.loads(t)[0]; print('3) itens:', s)
    s, t = get(f"{base}/{it['numeroItem']}/resultados"); res = json.loads(t)
    print('4) resultado:', s, '|', it['descricao'][:50], '| R$', res[0]['valorUnitarioHomologado'] if res else '-')
    b.close()
