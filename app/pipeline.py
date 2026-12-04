"""Execução de uma pesquisa: PNCP (2 orçamentos) + internet (1 orçamento) por item."""
import datetime as dt
import os
import statistics
import zipfile

from playwright.sync_api import sync_playwright

from . import config
from .matching import escolher_pncp, fmt_brl, valor_estimado
from .pncp import PNCP
from .report import comprovante_pncp, planilha
from .web_search import cotar_item


def executar(itens, pasta, log=print, progresso=lambda feito, total: None, cancelado=lambda: False):
    """Roda a pesquisa e grava em `pasta`: planilha, comprovantes e o zip final. Devolve o caminho do zip."""
    quando = dt.datetime.now()
    prints = os.path.join(pasta, 'comprovantes')
    os.makedirs(prints, exist_ok=True)
    limite = (quando - dt.timedelta(days=30 * config.PNCP_MESES)).strftime('%Y-%m-%d')
    resultados = {}
    with sync_playwright() as p:
        nav = p.chromium.launch(headless=True, args=['--no-sandbox'])
        ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR',
                              user_agent='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36')
        tela = ctx.new_page()
        api = PNCP(navegador=ctx.new_page, log=log)

        log(f'Lendo contratações do PNCP publicadas desde {limite}...')
        consultas = [c.strip() for c in config.PNCP_CONSULTAS.split(';') if c.strip()]
        api.montar_acervo(consultas, config.PNCP_MAX_GERAL, limite, cancelado)
        api.montar_acervo(sorted({it['busca'] for it in itens if it.get('busca')}), config.PNCP_MAX_ITEM, limite, cancelado)

        for n, it in enumerate(itens, 1):
            if cancelado():
                break
            log(f'Item {it["item"]}: {it.get("descricao", "")[:70]}')
            amostras, compat = api.amostras_item(it, config.PNCP_AMOSTRAS)
            escolhidas, ref = escolher_pncp(amostras, config.PNCP_ORCAMENTOS, config.PNCP_FAIXA)
            for a in amostras:
                a['status'] = 'ok'
                a['usada'] = 'sim' if a in escolhidas else ''
            for k, a in enumerate(escolhidas, 1):
                try:
                    a['print'] = comprovante_pncp(tela, a, prints, quando, k)
                except Exception as e:
                    log(f'   comprovante PNCP falhou ({e.__class__.__name__})')
            med_pncp = statistics.median([a['valor_unitario'] for a in escolhidas]) if escolhidas else None
            web, candidatas = cotar_item(it, ctx, prints, log, cancelado, ref_pncp=med_pncp)
            for c in candidatas:
                c['usada'] = 'sim' if c is web else ''
            valores = [a['valor_unitario'] for a in escolhidas] + ([web['valor_unitario']] if web else [])
            obs = []
            if len(escolhidas) < config.PNCP_ORCAMENTOS:
                obs.append(f'PNCP: {len(escolhidas)} de {config.PNCP_ORCAMENTOS} orçamentos ({compat} contratações compatíveis)')
            if not web:
                obs.append('Internet: nenhum preço válido')
            if len(valores) < 3:
                obs.append('completar com outra fonte do art. 23')
            resultados[it['item']] = {'pncp': escolhidas, 'web': web, 'todas': amostras + candidatas,
                                      'estimado': valor_estimado(valores, config.VALOR_ESTIMADO), 'obs': '; '.join(obs)}
            log(f'   PNCP {len(escolhidas)} | internet {"ok" if web else "-"} | estimado {fmt_brl(resultados[it["item"]]["estimado"])}')
            progresso(n, len(itens))
        nav.close()

    params = (f'PNCP: contratações dos últimos {config.PNCP_MESES} meses, {config.PNCP_ORCAMENTOS} orçamentos por item; '
              f'internet: regra "{config.WEB_REGRA}"; valor estimado: {config.VALOR_ESTIMADO} dos orçamentos')
    xlsx = os.path.join(pasta, 'pesquisa_de_precos.xlsx')
    planilha(xlsx, itens, resultados, params, quando)
    zip_path = os.path.join(pasta, 'pesquisa_de_precos.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(xlsx, 'pesquisa_de_precos.xlsx')
        for f in sorted(os.listdir(prints)):
            z.write(os.path.join(prints, f), f'comprovantes/{f}')
    return zip_path
