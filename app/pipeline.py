"""Execução de uma pesquisa: 2 orçamentos do PNCP + 1 da internet por item.
Com modelo de referência a internet vem primeiro e o preço médio das lojas limita os preços do PNCP."""
import datetime as dt
import json
import os
import statistics
import zipfile

from playwright.sync_api import sync_playwright

from . import config
from .matching import escolher_pncp, escolher_por_referencia, fmt_brl, valor_estimado
from .pncp import PNCP
from .report import comprovante_pncp, planilha
from .web_search import cotar_item

PARCIAIS = 'parciais.json'   # resultado de cada item já pesquisado, gravado ao fim de cada item


def executar(itens, pasta, log=print, progresso=lambda feito, total: None, cancelado=lambda: False):
    """Roda a pesquisa e grava em `pasta`: planilha, comprovantes e o zip final. Devolve o caminho do zip."""
    quando = dt.datetime.now()
    prints = os.path.join(pasta, 'comprovantes')
    os.makedirs(prints, exist_ok=True)
    limite = (quando - dt.timedelta(days=30 * config.PNCP_MESES)).strftime('%Y-%m-%d')
    # itens já pesquisados numa execução anterior (pesquisa retomada depois de erro ou reinício)
    resultados = ler_parciais(pasta)
    pendentes = [it for it in itens if str(it['item']) not in resultados]
    if resultados:
        log(f'Retomando: {len(itens) - len(pendentes)} itens já pesquisados, {len(pendentes)} a pesquisar')
        progresso(len(itens) - len(pendentes), len(itens))
    if pendentes:
        _pesquisar(itens, pendentes, resultados, pasta, prints, limite, quando, log, progresso, cancelado)
    return _montar_zip(itens, resultados, pasta, prints, quando)


def ler_parciais(pasta):
    try:
        with open(os.path.join(pasta, PARCIAIS), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def gravar_parciais(pasta, resultados):
    tmp = os.path.join(pasta, PARCIAIS + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(resultados, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(pasta, PARCIAIS))


def _pesquisar(itens, pendentes, resultados, pasta, prints, limite, quando, log, progresso, cancelado):
    with sync_playwright() as p:
        nav = p.chromium.launch(headless=True, args=['--no-sandbox'])
        ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR',
                              timezone_id=os.getenv('TZ') or None,   # páginas abertas no mesmo fuso do servidor
                              user_agent='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36')
        tela = ctx.new_page()
        api = PNCP(navegador=ctx.new_page, log=log)

        log(f'Lendo contratações do PNCP publicadas desde {limite}...')
        consultas = [c.strip() for c in config.PNCP_CONSULTAS.split(';') if c.strip()]
        api.montar_acervo(consultas, config.PNCP_MAX_GERAL, limite, cancelado)
        api.montar_acervo(sorted({it['busca'] for it in pendentes if it.get('busca')}), config.PNCP_MAX_ITEM, limite, cancelado)

        for it in pendentes:
            if cancelado():
                break
            # comprovantes de uma tentativa interrompida deste item são refeitos do zero
            for f in os.listdir(prints):
                if f.startswith(f'i{it["item"]}_'):
                    os.remove(os.path.join(prints, f))
            log(f'Item {it["item"]}: {it.get("descricao", "")[:70]}')
            obs = []
            web, candidatas, ref = None, [], None
            if it.get('referencia'):
                # 1º a internet, pelo modelo de referência: a média das lojas é o preço real do item
                web, candidatas = cotar_item(it, ctx, prints, log, cancelado)
                ref = web.get('ref_lojas') if web else None
                if ref is None:
                    obs.append(f'Internet: modelo de referência "{it["referencia"]}" sem preço; usada a busca geral')
            if ref:
                # 2º o PNCP, só com preços próximos da referência
                faixa = (round(ref * (1 - config.PNCP_TOL_ABAIXO), 2), round(ref * (1 + config.PNCP_TOL_ACIMA), 2))
                amostras, compat = api.amostras_item(it, config.PNCP_AMOSTRAS, faixa, config.PNCP_MAX_CONSULTAS)
                aceitas = [a for a in amostras if a['status'] == 'ok']
                escolhidas = escolher_por_referencia(aceitas, config.PNCP_ORCAMENTOS, ref)
                if len(escolhidas) < config.PNCP_ORCAMENTOS:
                    obs.append(f'PNCP: só {len(escolhidas)} preço(s) entre {fmt_brl(faixa[0])} e {fmt_brl(faixa[1])} '
                               f'(referência {fmt_brl(ref)})')
            else:
                amostras, compat = api.amostras_item(it, config.PNCP_AMOSTRAS)
                escolhidas, _ = escolher_pncp(amostras, config.PNCP_ORCAMENTOS, config.PNCP_FAIXA)
            for a in amostras:
                a['usada'] = 'sim' if a in escolhidas else ''
            for k, a in enumerate(escolhidas, 1):
                try:
                    a['print'] = comprovante_pncp(tela, a, prints, quando, k)
                except Exception as e:
                    log(f'   comprovante PNCP falhou ({e.__class__.__name__})')
            if not ref:
                # sem referência (ou referência sem preço): internet pela busca geral, depois do PNCP
                med_pncp = statistics.median([a['valor_unitario'] for a in escolhidas]) if escolhidas else None
                web, outras = cotar_item({**it, 'referencia': ''}, ctx, prints, log, cancelado, ref_pncp=med_pncp)
                candidatas += outras
            for c in candidatas:
                c['usada'] = 'sim' if c is web else ''
            valores = [a['valor_unitario'] for a in escolhidas] + ([web['valor_unitario']] if web else [])
            if len(escolhidas) < config.PNCP_ORCAMENTOS and not ref:
                obs.append(f'PNCP: {len(escolhidas)} de {config.PNCP_ORCAMENTOS} orçamentos ({compat} contratações compatíveis)')
            if not web:
                obs.append('Internet: nenhum preço válido')
            if len(valores) < 3:
                obs.append('completar com outra fonte do art. 23')
            resultados[it['item']] = {'pncp': escolhidas, 'web': web, 'todas': amostras + candidatas,
                                      'estimado': valor_estimado(valores, config.VALOR_ESTIMADO), 'obs': '; '.join(obs),
                                      'ref_lojas': ref}
            log(f'   PNCP {len(escolhidas)} | internet {"ok" if web else "-"} | estimado {fmt_brl(resultados[it["item"]]["estimado"])}')
            gravar_parciais(pasta, resultados)   # item pronto: uma falha depois não obriga a refazê-lo
            progresso(len(resultados), len(itens))
        nav.close()


def _montar_zip(itens, resultados, pasta, prints, quando):
    params = (f'PNCP: contratações dos últimos {config.PNCP_MESES} meses, {config.PNCP_ORCAMENTOS} orçamentos por item; '
              f'com modelo de referência: internet primeiro (média das lojas) e PNCP entre '
              f'{1 - config.PNCP_TOL_ABAIXO:.0%} e {1 + config.PNCP_TOL_ACIMA:.0%} dessa média; '
              f'sem referência: internet pela regra "{config.WEB_REGRA}"; valor estimado: {config.VALOR_ESTIMADO} dos orçamentos')
    xlsx = os.path.join(pasta, 'pesquisa_de_precos.xlsx')
    planilha(xlsx, itens, resultados, params, quando)
    zip_path = os.path.join(pasta, 'pesquisa_de_precos.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(xlsx, 'pesquisa_de_precos.xlsx')
        for f in sorted(os.listdir(prints)):
            z.write(os.path.join(prints, f), f'comprovantes/{f}')
    return zip_path
