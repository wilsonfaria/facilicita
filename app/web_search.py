"""Orçamento da internet.

Com modelo de referência (coluna `referencia`): a busca é pelo modelo, só valem as lojas cujo produto
traz o código do modelo (se a referência não tiver código, valem os termos obrigatórios do item), e o preço de referência do item é a média das lojas do grupo de preços mais
frequente (sem as lojas fora da curva). O orçamento é a loja mais próxima dessa média. Esse preço
de referência define a faixa aceita dos preços do PNCP (pipeline).

Sem referência:
1. Busca o item num SearXNG (metabuscador que roda no próprio VPS).
2. Abre cada resultado num Chromium e lê o preço publicado na página
   (dados estruturados schema.org/JSON-LD, ou metadados de preço).
3. Páginas com desafio anti-robô (CAPTCHA, Cloudflare etc.) ou sem preço legível são puladas;
   nunca se tenta resolver um desafio.
4. Tira um print da página com uma faixa de data, hora e endereço, como comprovante.
5. Descarta preços abaixo de WEB_PISO × mediana dos preços do PNCP do item (ex.: preço mensal de
   uma licença anual) e acima de WEB_TETO × essa mediana (preço excessivo, IN SEGES 65/2021).
6. Escolhe o preço pela regra configurada (WEB_REGRA = maior | mediana) entre os resultados
   que passam pelos mesmos filtros do item, e guarda os 3 maiores encontrados.
"""
import datetime as dt
import statistics
import urllib.parse

import httpx

from . import config
from .matching import casa, casa_modelo, codigos_modelo, norm, referencia_lojas

DESAFIO = ['captcha', 'recaptcha', 'hcaptcha', 'just a moment', 'cloudflare', 'access denied', 'acesso negado',
           'verifique se voce e humano', 'verify you are human', 'are you a robot', 'voce e um robo', 'unusual traffic',
           'attention required', 'pardon our interruption', 'bot detection']

EXTRAI_PRECO = r"""() => {
  const out = {nome: '', preco: null, moeda: '', origem: ''};
  const num = v => { if (v === null || v === undefined) return null;
    let s = String(v).trim(); if (!s) return null;
    if (/^\d+(\.\d+)?$/.test(s)) return parseFloat(s);
    s = s.replace(/[^\d.,]/g, ''); if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = parseFloat(s); return isNaN(n) ? null : n; };
  const visit = (o) => {
    if (!o || typeof o !== 'object' || out.preco !== null) return;
    if (Array.isArray(o)) { o.forEach(visit); return; }
    if (o['@graph']) visit(o['@graph']);
    const t = [].concat(o['@type'] || []).join(' ');
    if (/Product/i.test(t)) {
      let of = o.offers; if (Array.isArray(of)) of = of[0];
      if (of) {
        let p = num(of.price); if (p === null) p = num(of.lowPrice);
        if (p === null && of.priceSpecification) p = num([].concat(of.priceSpecification)[0].price);
        if (p !== null) { out.preco = p; out.moeda = of.priceCurrency || ''; out.nome = o.name || ''; out.origem = 'schema.org'; }
      }
    }
  };
  document.querySelectorAll('script[type="application/ld+json"]').forEach(s => { try { visit(JSON.parse(s.textContent)); } catch (e) {} });
  if (out.preco === null) {
    const m = document.querySelector('meta[property="product:price:amount"], meta[property="og:price:amount"], meta[itemprop="price"], [itemprop="price"]');
    if (m) { out.preco = num(m.getAttribute('content') || m.textContent); out.origem = 'metadados';
      const c = document.querySelector('meta[property="product:price:currency"], meta[property="og:price:currency"], meta[itemprop="priceCurrency"]');
      out.moeda = c ? c.getAttribute('content') : ''; }
  }
  if (!out.nome) { const og = document.querySelector('meta[property="og:title"]'); out.nome = og ? og.getAttribute('content') : document.title; }
  out.titulo = document.title || '';
  out.texto = (document.body ? document.body.innerText : '').slice(0, 3000);
  return out;
}"""

FAIXA = """(t) => { const d = document.createElement('div'); d.id = '__comprovante';
  d.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:2147483647;background:#0B4F8A;color:#fff;' +
    'font:13px Arial,sans-serif;padding:6px 10px;box-shadow:0 2px 6px rgba(0,0,0,.4);word-break:break-all';
  d.textContent = t; document.body.appendChild(d); }"""


def buscar_searxng(texto):
    if not config.SEARXNG_URL:
        return []
    r = httpx.get(f'{config.SEARXNG_URL}/search', params={'q': f'{texto} preço comprar', 'format': 'json', 'language': 'pt-BR'},
                  timeout=40, headers={'Accept': 'application/json'})
    r.raise_for_status()
    vistos, out = set(), []
    for x in r.json().get('results', []):
        url = x.get('url') or ''
        host = urllib.parse.urlparse(url).hostname or ''
        if not url.startswith('http') or any(host == d or host.endswith('.' + d) for d in config.WEB_DOMINIOS_BLOQUEADOS):
            continue
        if url in vistos:
            continue
        vistos.add(url)
        out.append({'url': url, 'titulo_busca': x.get('title', '')})
    return out


def eh_desafio(info):
    t = norm((info.get('titulo') or '') + ' ' + (info.get('texto') or '')[:1500])
    return any(k in t for k in DESAFIO)


def aplicar_piso(candidatas, ref_pncp, fracao):
    """Marca como pulada a candidata com preço abaixo de `fracao` × `ref_pncp` (ex.: preço mensal de licença anual)."""
    if not ref_pncp or fracao <= 0:
        return
    piso = ref_pncp * fracao
    for c in candidatas:
        if c['status'] == 'ok' and c['valor_unitario'] < piso:
            c['status'] = (f'pulado: abaixo de {fracao:.0%} da mediana do PNCP '
                           f'(R$ {piso:,.2f})'.replace(',', 'X').replace('.', ',').replace('X', '.'))


def aplicar_teto(candidatas, ref_pncp, multiplo):
    """Marca como pulada a candidata com preço acima de `multiplo` × `ref_pncp` (preço excessivo)."""
    if not ref_pncp or multiplo <= 0:
        return
    teto = ref_pncp * multiplo
    for c in candidatas:
        if c['status'] == 'ok' and c['valor_unitario'] > teto:
            c['status'] = (f'pulado: acima de {multiplo:g}× a mediana do PNCP '
                           f'(R$ {teto:,.2f})'.replace(',', 'X').replace('.', ',').replace('X', '.'))


def escolher_por_lojas(candidatas, faixa):
    """Com modelo de referência: média das lojas sem as fora da curva; orçamento = loja mais próxima da média.
    Devolve (escolhida, media)."""
    validas = [c for c in candidatas if c['status'] == 'ok']
    media, grupo = referencia_lojas([c['valor_unitario'] for c in validas], faixa)
    if media is None:
        return None, None
    for c in validas:
        if c['valor_unitario'] not in grupo:
            c['status'] = 'pulado: preço fora da curva entre as lojas do modelo'
    validas = [c for c in validas if c['status'] == 'ok']
    escolhida = min(validas, key=lambda c: abs(c['valor_unitario'] - media))
    for c in validas:
        c['top3'] = 'sim'
    escolhida['escolhida'] = 'sim'
    return escolhida, media


def gravar_print(escolhida, candidatas, pasta_prints, item, log=print):
    """Grava só o print da loja escolhida; as demais lojas ficam na planilha sem imagem."""
    for c in candidatas:
        png = c.pop('_png', None)
        c['print'] = ''
        if c is escolhida and png:
            nome = f'i{item}_web.png'
            try:
                with open(f'{pasta_prints}/{nome}', 'wb') as f:
                    f.write(png)
                c['print'] = f'comprovantes/{nome}'
            except OSError as e:
                log(f'Internet: print falhou ({e.__class__.__name__})')


def cotar_item(it, contexto, pasta_prints, log=print, cancelado=lambda: False, ref_pncp=None):
    """Devolve (escolhida, candidatas). Cada candidata tem valor, url, nome, data/hora e print.
    ref_pncp: mediana dos preços do PNCP do item; preços abaixo de WEB_PISO × ref_pncp ou acima de
    WEB_TETO × ref_pncp são descartados."""
    referencia = (it.get('referencia') or '').strip()
    # com código de modelo na referência, a loja vale pelo código (e pelos termos excluídos), não pelos termos genéricos
    codigos = codigos_modelo(referencia) if referencia else []
    termo = referencia or it.get('busca_web') or it.get('descricao') or it.get('busca')
    try:
        fator = float(str(it.get('fator_web') or 1).replace(',', '.'))
    except ValueError:
        fator = 1.0
    try:
        resultados = buscar_searxng(termo)
    except Exception as e:
        log(f'Internet: busca falhou ({e.__class__.__name__})')
        return None, []
    if not resultados:
        log('Internet: nenhum resultado (SearXNG não configurado ou sem respostas)')
        return None, []
    candidatas = []
    page = contexto.new_page()
    try:
        for res in resultados[: config.WEB_MAX_PAGINAS * 2]:
            if cancelado() or len([c for c in candidatas if c['status'] == 'ok']) >= config.WEB_MAX_PAGINAS:
                break
            url = res['url']
            reg = {'fonte': 'Internet', 'item': it['item'], 'link': url, 'site': urllib.parse.urlparse(url).hostname, 'status': ''}
            try:
                page.goto(url, wait_until='domcontentloaded', timeout=30000)
                page.wait_for_timeout(2500)
                info = page.evaluate(EXTRAI_PRECO)
            except Exception as e:
                reg['status'] = f'erro ao abrir ({e.__class__.__name__})'
                candidatas.append(reg)
                continue
            reg['descricao_fonte'] = (info.get('nome') or '')[:300]
            if eh_desafio(info):
                reg['status'] = 'pulado: página com desafio anti-robô'
            elif info.get('preco') is None or info['preco'] <= 0:
                reg['status'] = 'pulado: preço não encontrado na página'
            elif info.get('moeda') and info['moeda'].upper() not in ('BRL', 'R$'):
                reg['status'] = f'pulado: moeda {info["moeda"]}'
            elif not casa(info.get('nome') or res['titulo_busca'], '' if codigos else it.get('obrigatorios', ''),
                          it.get('excluir', ''), janela=0):
                reg['status'] = 'pulado: produto não corresponde aos termos do item'
            elif codigos and not casa_modelo(info.get('nome') or res['titulo_busca'], referencia):
                reg['status'] = 'pulado: não é o modelo de referência'
            else:
                agora = dt.datetime.now()
                reg.update({'status': 'ok', 'valor_original': float(info['preco']), 'fator': fator,
                            'valor_unitario': round(float(info['preco']) * fator, 2), 'origem_preco': info.get('origem'),
                            'data_hora_acesso': agora.strftime('%d/%m/%Y %H:%M:%S')})
                try:
                    preco_txt = f'{float(info["preco"]):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
                    page.evaluate(FAIXA, f'Acesso em {reg["data_hora_acesso"]} — {url} — preço lido: R$ {preco_txt}')
                    # guarda em memória: só o print da loja escolhida vai para o zip
                    reg['_png'] = page.screenshot(full_page=False)
                except Exception as e:
                    reg['print'] = ''
                    log(f'Internet: print falhou ({e.__class__.__name__})')
            candidatas.append(reg)
    finally:
        page.close()
    if referencia:
        escolhida, media = escolher_por_lojas(candidatas, config.PNCP_FAIXA)
        if escolhida:
            escolhida['ref_lojas'] = media
        gravar_print(escolhida, candidatas, pasta_prints, it['item'], log)
        return escolhida, candidatas
    aplicar_piso(candidatas, ref_pncp, config.WEB_PISO)
    aplicar_teto(candidatas, ref_pncp, config.WEB_TETO)
    validas = sorted([c for c in candidatas if c['status'] == 'ok'], key=lambda c: c['valor_unitario'], reverse=True)
    if not validas:
        gravar_print(None, candidatas, pasta_prints, it['item'], log)
        return None, candidatas
    if config.WEB_REGRA == 'mediana':
        med = statistics.median([c['valor_unitario'] for c in validas])
        escolhida = min(validas, key=lambda c: abs(c['valor_unitario'] - med))
    else:
        escolhida = validas[0]
    for i, c in enumerate(validas):
        c['top3'] = 'sim' if i < 3 else ''
    escolhida['escolhida'] = 'sim'
    gravar_print(escolhida, candidatas, pasta_prints, it['item'], log)
    return escolhida, candidatas
